"""State machine shared by seed generation, assisted intake and the API."""
from app.catalog import SCORES, WEIGHTS, ZONES
from app.policy import digest, priority_tenths, reference

REASONS = {
    "register": "Solicitud recibida. Una persona verificará la actividad y la pérdida.",
    "duplicate": "Otra solicitud cubre la misma unidad, el mismo sismo y la misma pérdida.",
    "validate": "Actividad y daño corroborados con apoyo en territorio.",
    "allocate": "Se reservó el valor de la pérdida verificada dentro del presupuesto.",
    "deliver": "Entrega reportada por la entidad. Falta confirmación independiente.",
    "mismatch": "El valor reportado difiere de la reserva. Se requiere conciliación.",
    "reconcile": "La constancia de recepción coincide con el valor reservado y la entrega.",
    "resolve": "Se vinculó al apoyo original después de revisar la coincidencia.",
    "followup": "Seguimiento voluntario de la actividad económica.",
}


class Problem(Exception):
    def __init__(self, message, status=409):
        self.message = message
        self.status = status
        super().__init__(message)


def require(condition, message, status=409):
    if not condition:
        raise Problem(message, status)


def new_case(values, ref, at, related=None):
    evidence = values["evidence"]
    return {
        "ref": ref, **{k: values[k] for k in ("org", "zone", "sector", "loss", "amount", "channel", "evidence")},
        "indicators": {k: values[k] for k in WEIGHTS},
        "priority": priority_tenths(values)/10,
        "created_at": at, "updated_at": at, "version": 1,
        "status": "review" if related else "pending", "evidence_score": SCORES[evidence],
        "risk": 75 if related else 0, "related": related, "receipt": None,
        "followups": [], "events": [], "alerts": [],
    }


def record(case, action, at, payload, actor):
    if action in ("mismatch", "duplicate"):
        case["alerts"].append({"kind": action, "score": case["risk"], "status": "open", "at": at})
    if action in ("deliver", "resolve"):
        for a in case["alerts"]:
            a["status"] = "resolved"
    event = {
        "claim": case["ref"], "sequence": len(case["events"]) + 1, "actor": actor,
        "action": action, "reason": REASONS[action], "at": at, "payload": payload,
        "previous": case["events"][-1]["digest"] if case["events"] else "0"*64,
    }
    case["events"].append({**event, "digest": digest(event)})


def register(case):
    record(case, "duplicate" if case["related"] else "register", case["created_at"],
           {k: case[k] for k in ("zone", "sector", "loss", "amount", "channel", "org", "priority",
                                "indicators", "evidence", "related")}, case["org"])


def receipt_data(case, code, at):
    data = {
        "code": code, "city": ZONES[case["zone"]].city, "month": at[:7],
        **{k: case[k] for k in ("sector", "org", "loss", "amount", "channel")},
    }
    return {**data, "digest": digest(data)}


def advance(case, request, at, receipt_code=None):
    """No side effects outside the case. The repository enforces budget and uniqueness."""
    action = request["action"]
    status = case["status"]
    require(request["version"] == case["version"], "El caso cambió. Vuelve a abrirlo.")
    require(status in {
        "resolve": ("review",), "validate": ("pending",), "allocate": ("eligible",),
        "deliver": ("allocated", "discrepancy"), "reconcile": ("delivered",), "followup": ("verified",),
    }[action], "Este paso no corresponde al estado actual del caso.")
    method = request.get("method")
    actor = "coordinator"
    payload = {}
    if action == "resolve":
        case.update(status="linked", risk=0)
        payload["related"] = case["related"]
    if action == "validate":
        require(method in ("visit", "witness"), "Indica cómo se verificó la actividad.", 422)
        case.update(status="eligible", evidence_score=max(case["evidence_score"], SCORES[method]))
        actor = "field"
        payload["method"] = method
    if action == "allocate":
        case["status"] = "allocated"
        payload["amount"] = case["amount"]
    if action == "deliver":
        require(request.get("amount") and request.get("provider"), "Faltan valor o referencia de entrega.", 422)
        payload.update(amount=request["amount"], channel=case["channel"])
        actor = case["org"]
        if request["amount"] != case["amount"]:
            case.update(status="discrepancy", risk=70)
            action = "mismatch"
        else:
            case.update(status="delivered", risk=0)
    if action == "reconcile":
        require(method in ("signed", "community"), "Se necesita una constancia independiente.", 422)
        require(request.get("amount") == case["amount"], "El valor recibido no coincide con la reserva.")
        proof = receipt_data(case, receipt_code or reference("VR"), at)
        case.update(status="verified", receipt=proof)
        payload.update(method=method, amount=case["amount"], receipt_digest=proof["digest"])
        actor = "control"
    if action == "followup":
        fields = ("day", "operating", "jobs", "revenue", "needs")
        require(all(request.get(k) is not None for k in fields), "Completa la visita de seguimiento.", 422)
        require(not any(f["day"] == request["day"] for f in case["followups"]),
                "Ese periodo ya tiene una observación.")
        payload = {k: request[k] for k in fields}
        case["followups"].append({**payload, "at": at})
        case["followups"].sort(key=lambda row: row["day"])
        actor = "field"
    case.update(updated_at=at, version=case["version"]+1)
    record(case, action, at, payload, actor)


def check_chain(case):
    previous = "0"*64
    for index, event in enumerate(case["events"], 1):
        if (event["previous"] != previous or event["sequence"] != index
                or event["claim"] != case["ref"] or event["digest"] != digest(
                    {k: v for k, v in event.items() if k != "digest"})):
            return False
        previous = event["digest"]
    return bool(case["events"]) and len(case["events"]) == case["version"]


def verify_chain(case):
    """Check chain, transition semantics and current snapshot against original events."""
    if not check_chain(case):
        return False
    first = case["events"][0]
    try:
        values = first["payload"]
        rebuilt = new_case({**values, **values["indicators"]}, case["ref"], first["at"], values["related"])
        register(rebuilt)
        for event in case["events"][1:]:
            action = event["action"]
            advance(rebuilt, {
                **event["payload"], "action": "deliver" if action == "mismatch" else action,
                "version": rebuilt["version"], "provider": "audit-replay",
            }, event["at"], (case["receipt"] or {}).get("code"))
        return all(rebuilt[key] == case[key] for key in rebuilt)
    except (KeyError, TypeError, ValueError, Problem):
        return False
