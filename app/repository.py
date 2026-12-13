"""Relational persistence with an explicit boundary between public and case data."""
import json
from collections import defaultdict

from sqlalchemy import and_, insert, select, update

from app import db
from app.catalog import ACTIVITIES, EPISODE, WEIGHTS
from app.domain import advance, new_case, receipt_data, register, require, verify_chain
from app.policy import canonical, digest, estimate, now, reference, scoped_token


def token(secret, subject):
    return scoped_token(secret, f"beneficiary:{EPISODE}", subject)


def store_unit(add, unit, values, identity, sources, at, status="pending"):
    add(db.beneficiaries, dict(id=unit, identity_token=identity, verification_status=status))
    add(db.units, dict(id=unit, beneficiary_id=unit, zone_id=values["zone"], sector=values["sector"],
                       ciiu=ACTIVITIES[values["sector"]][0]))
    for source in sources:
        add(db.observations, dict(id=f"{unit}-{source}", unit_id=unit, source_id=source,
                                 observed_at=at, method=values["evidence"]))


def store_case(add, unit, case):
    ref = case["ref"]
    add(db.damage, dict(id=ref, unit_id=unit, episode=EPISODE, loss=case["loss"],
                        estimated_loss=case["amount"], evidence=case["evidence"], **case["indicators"]))
    add(db.claims, dict(id=ref, unit_id=unit, program_id=case["org"], damage_id=ref,
                        channel=case["channel"], created_at=case["created_at"],
                        priority_tenths=round(case["priority"]*10), related_id=case["related"],
                        **mutable(case)))


def mutable(case):
    return {k: case[k] for k in ("status", "updated_at", "version", "evidence_score", "risk")}


def store_event(add, case, unit, event, provider_token=None):
    ref = case["ref"]
    index = f'{ref}-{event["sequence"]}'
    at = event["at"]
    action = event["action"]
    payload = event["payload"]
    add(db.audit, dict(id=index, claim_id=ref, payload=canonical(payload),
                       **{k: event[k] for k in ("sequence", "actor", "action", "at", "reason", "previous", "digest")}))
    if action == "allocate":
        add(db.allocations, dict(id=ref, claim_id=ref, unit_id=unit, episode=EPISODE, loss=case["loss"],
                                 amount=case["amount"], channel=case["channel"], reason=event["reason"],
                                 created_at=at))
    if action in ("deliver", "mismatch"):
        add(db.payments, dict(id=index, allocation_id=ref, provider_token=provider_token,
                              status="reported" if action == "deliver" else "mismatch",
                              amount=payload["amount"], at=at))
    if action == "reconcile":
        add(db.receipts, dict(id=case["receipt"]["code"], claim_id=ref, verified_at=at,
                              confirmation=payload["method"], digest=case["receipt"]["digest"]))
    if action in ("duplicate", "mismatch"):
        add(db.alerts, dict(id=index, claim_id=ref, kind=action, score=case["risk"],
                            model_version="rules-v1", review_status="open", at=at))
    if action == "followup":
        add(db.impacts, dict(id=index, unit_id=unit, claim_id=ref, at=at, **payload))


C, U, D, R = db.claims.c, db.units.c, db.damage.c, db.receipts.c
BASE_QUERY = select(
    C.id.label("ref"), C.program_id.label("org"), U.zone_id.label("zone"), U.sector, D.loss,
    D.estimated_loss.label("amount"), C.channel, D.evidence, C.created_at, C.updated_at,
    C.status, C.version, C.priority_tenths, C.evidence_score, C.risk, C.related_id.label("related"),
).select_from(db.claims.join(db.units, U.id == C.unit_id).join(db.damage, D.id == C.damage_id))


def format_case(row):
    case = dict(row)
    case["priority"] = case.pop("priority_tenths")/10
    return case


def cases(conn, city=None, limit=None):
    stmt = BASE_QUERY
    if city:
        stmt = stmt.join(db.zones, db.zones.c.id == U.zone_id).where(db.zones.c.divipola == city)
    stmt = stmt.order_by(C.updated_at.desc(), C.id)
    if limit:
        stmt = stmt.limit(limit)
    return [format_case(row) for row in conn.execute(stmt).mappings()]


def detail(conn, ref):
    row = conn.execute(BASE_QUERY.where(C.id == ref)).mappings().first()
    require(row, "No se encontró el caso.", 404)
    case = format_case(row)
    case["indicators"] = dict(conn.execute(select(*(D[k] for k in WEIGHTS)).where(D.id == ref)).mappings().one())
    a = db.audit.c
    latest = select(a.claim_id.label("claim"), a.sequence, a.actor, a.action, a.reason,
                    a.at, a.payload, a.previous, a.digest).where(a.claim_id == ref).order_by(a.sequence)
    case["events"] = [{**event, "payload": json.loads(event["payload"])}
                      for event in conn.execute(latest).mappings()]
    alerts = db.alerts.c
    case["alerts"] = [dict(x) for x in conn.execute(select(
        alerts.kind, alerts.score, alerts.review_status.label("status"), alerts.at,
    ).where(alerts.claim_id == ref).order_by(alerts.at, alerts.id)).mappings()]
    f = db.impacts.c
    case["followups"] = [dict(x) for x in conn.execute(select(
        f.day, f.operating, f.jobs, f.revenue, f.needs, f.at,
    ).where(f.claim_id == ref).order_by(f.day)).mappings()]
    receipt = conn.execute(select(db.receipts).where(R.claim_id == ref)).mappings().first()
    case["receipt"] = None
    if receipt:
        case["receipt"] = {**receipt_data(case, receipt["id"], receipt["verified_at"]), "digest": receipt["digest"]}
    if case["related"]:
        case["match"] = dict(conn.execute(select(C.program_id.label("org"), C.status)
                                         .where(C.id == case["related"])).mappings().one())
    case["audit_ok"] = verify_chain(case)
    return case


def writer(conn):
    def add(table, row):
        conn.execute(insert(table).values(**row))
    return add


def intake(conn, secret, values):
    add = writer(conn)
    at = now()
    identity = token(secret, values["subject"])
    row = conn.execute(select(U.id, U.zone_id, U.sector).join(db.beneficiaries).where(
        db.beneficiaries.c.identity_token == identity)).first()
    related = None
    if not row:
        unit = reference("UN")
        store_unit(add, unit, values, identity, ["field"], at)
    else:
        unit = row.id
        require(row.zone_id == values["zone"] and row.sector == values["sector"],
                "La ficha corresponde a otra zona o actividad. Verifica la ficha con el equipo de campo.")
        related = conn.scalar(select(C.id).join(db.damage, D.id == C.damage_id).where(
            C.unit_id == unit, D.episode == EPISODE, D.loss == values["loss"],
            C.related_id.is_(None)))
    ref = reference("TC")
    case = new_case(values, ref, at, related)
    register(case)
    store_case(add, unit, case)
    store_event(add, case, unit, case["events"][0])
    return detail(conn, ref)


def act(conn, secret, ref, request):
    case = detail(conn, ref)
    require(case["audit_ok"], "El historial requiere revisión antes de actualizarlo.")
    unit = conn.scalar(select(C.unit_id).where(C.id == ref))
    advance(case, request, now())
    action = request["action"]
    provider = None
    if action == "deliver":
        provider = scoped_token(secret, "payment:v1", request["provider"])
        require(not conn.scalar(select(db.payments.c.id).where(db.payments.c.provider_token == provider)),
                "La referencia de entrega ya fue utilizada. Revisa el comprobante.")
    if action == "allocate":
        p = db.programs.c
        result = conn.execute(update(db.programs).where(
            and_(p.id == case["org"], p.reserved + case["amount"] <= p.budget)
        ).values(reserved=p.reserved + case["amount"]))
        require(result.rowcount == 1, "El presupuesto disponible no cubre esta reserva.")
    if action == "validate":
        conn.execute(update(db.beneficiaries).where(db.beneficiaries.c.id == unit)
                     .values(verification_status="verified"))
    if action in ("deliver", "resolve") and case["status"] != "discrepancy":
        conn.execute(update(db.alerts).where(db.alerts.c.claim_id == ref).values(review_status="resolved"))
    conn.execute(update(db.claims).where(C.id == ref).values(**mutable(case)))
    store_event(writer(conn), case, unit, case["events"][-1], provider)
    return detail(conn, ref)


def once(engine, key, path, values, operation):
    with db.write(engine) as conn:
        fingerprint = digest({"path": path, "values": values})
        table = db.requests
        previous = conn.execute(select(table).where(table.c.id == key)).mappings().first()
        if previous:
            require(previous["payload_hash"] == fingerprint, "La clave de envío ya se usó para otros datos.")
            return json.loads(previous["response"])
        result = operation(conn)
        conn.execute(insert(table).values(id=key, payload_hash=fingerprint, response=canonical(result),
                                          created_at=now()))
        return result


def summary(conn):
    """Count distinct units, even if two programs report overlapping or complementary support."""
    o = db.observations.c
    buckets = defaultdict(lambda: defaultdict(set))
    for zone, sector, unit, source in conn.execute(select(
        U.zone_id, U.sector, U.id, o.source_id,
    ).select_from(db.units.outerjoin(db.observations))):
        group = buckets[zone, sector]
        group["all"].add(unit)
        group[source].add(unit)
    verified = select(U.zone_id, U.sector, U.id, D.estimated_loss).select_from(
        db.units.join(db.claims, C.unit_id == U.id).join(db.damage, D.id == C.damage_id)
        .join(db.receipts, R.claim_id == C.id)).where(C.status == "verified")
    totals = defaultdict(int)
    for zone, sector, unit, amount in conn.execute(verified):
        buckets[zone, sector]["served"].add(unit)
        totals[zone, sector] += amount
    groups = []
    for (zone, sector), b in sorted(buckets.items()):
        registered = len(b["all"])
        samples = [len(b["municipal"]), len(b["community"]), len(b["municipal"] & b["community"])]
        groups.append({
            "zone": zone, "sector": sector, "registered": registered,
            "served": len(b["served"]), "amount": totals[zone, sector], "samples": samples,
            "estimate": estimate(*samples, registered),
        })
    return {"synthetic": True, "groups": groups}


def deliveries(conn, city=None):
    stmt = BASE_QUERY.add_columns(R.id.label("code"), R.verified_at, R.digest).join(
        db.receipts, R.claim_id == C.id).where(C.status == "verified")
    if city:
        stmt = stmt.join(db.zones, db.zones.c.id == U.zone_id).where(db.zones.c.divipola == city)
    result = []
    for row in conn.execute(stmt.order_by(R.verified_at.desc(), R.id)).mappings():
        public = receipt_data(row, row["code"], row["verified_at"])
        if public["digest"] == row["digest"]:
            result.append(public)
    return result


def verify(conn, request):
    code = request["code"]
    if code.startswith("TC-"):
        case = conn.execute(select(C.status, C.updated_at).where(C.id == code)).first()
        require(case, "No encontramos ese código. Comprueba las letras y los números.", 404)
        return {"type": "case", "status": case.status, "month": case.updated_at[:7]}
    row = conn.execute(select(R.claim_id).where(R.id == code)).first()
    require(row, "No encontramos ese código. Comprueba las letras y los números.", 404)
    case = detail(conn, row.claim_id)
    require(case["audit_ok"] and case["status"] == "verified", "No se pudo validar el historial.")
    receipt = case["receipt"]
    return {
        "type": "receipt", "receipt": receipt, "audit_ok": True,
        "matches": request.get("amount") in (None, receipt["amount"]),
    }


def recovery(conn):
    """One verified business per denominator. Use its latest observation per period."""
    f = db.impacts.c
    denominators = defaultdict(set)
    for zone, sector, unit in conn.execute(select(U.zone_id, U.sector, U.id).join(
            db.claims, C.unit_id == U.id).where(C.status == "verified")):
        from app.catalog import ZONES
        denominators[ZONES[zone].city, sector].add(unit)
    observations = {}
    for row in conn.execute(select(db.impacts).order_by(f.at, f.id)).mappings():
        observations[row["unit_id"], row["day"]] = row
    result = []
    for (city, sector), units in sorted(denominators.items()):
        for day in (30, 60, 90):
            items = [observations[u, day] for u in units if (u, day) in observations]
            result.append({
                "city": city, "sector": sector, "day": day, "served": len(units), "responses": len(items),
                "jobs": sum(it["jobs"] for it in items),
                **{state: sum(it["operating"] == state for it in items) for state in ("open", "partial", "closed")},
                "sales_high": sum(it["revenue"] == "high" for it in items),
                "sales_known": sum(it["revenue"] != "unknown" for it in items),
                "needs": {need: sum(it["needs"] == need for it in items)
                          for need in ("stock", "tools", "space", "none", "unknown")},
            })
    return result


def graph(conn, ref):
    """Scoped graph with no stored identifiers for people or providers in the response."""
    case = detail(conn, ref)
    unit_id = conn.scalar(select(C.unit_id).where(C.id == ref))
    nodes = {"unit": {"kind": "unit", "label": "Unidad con ficha coincidente"}}
    links = []
    for r in conn.execute(BASE_QUERY.where(U.id == unit_id)).mappings():
        code = r["ref"]
        org = r["org"]
        nodes[org] = {"kind": "institution", "label": org}
        nodes[code] = {"kind": "claim", "label": code, "loss": r["loss"], "status": r["status"]}
        links.extend([{"from": org, "to": code, "kind": "reported", "observed": True},
                      {"from": code, "to": "unit", "kind": "matched_profile", "observed": False}])
        if r["related"]:
            links.append({"from": code, "to": r["related"], "kind": "possible_overlap", "observed": False})
        if r["status"] == "verified":
            nodes[code+"-receipt"] = {"kind": "receipt", "label": "Entrega verificada"}
            links.append({"from": code, "to": code+"-receipt", "kind": "confirmed", "observed": True})
    return {"case": case["ref"], "nodes": [{"id": key, **v} for key, v in nodes.items()], "edges": links}
