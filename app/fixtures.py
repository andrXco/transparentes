"""Reproducible fictional businesses. No DANE aggregates enter the claims generator."""
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from random import Random

from sqlalchemy import insert, select

from app import db
from app.catalog import BUDGET, CHANNELS, CITIES, LOSSES, ORGS, SECTORS, ZONES
from app.domain import advance, new_case, register
from app.policy import canonical, digest, reference, scoped_token
from app.repository import store_case, store_event, store_unit, token

SEED = 20260810
AS_OF = "2026-12-12T14:00:00Z"
SAMPLES = {0: (6, 5, 1), 1: (8, 7, 6), 2: (9, 8, 5), 3: (11, 9, 4), 4: (12, 10, 3)}
DEMO = {"76001": "SIM-CALI", "66001": "SIM-PEREIRA", "17001": "SIM-MANIZALES"}
DEMO_ZONE = {city: next(z.id for z in ZONES.values() if z.city == city and z.level == 4
                       and z.name != "Siloé") for city in CITIES}


def iso(dt):
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def generate():
    rng = Random(SEED)
    for zone in ZONES.values():
        for sector in SECTORS:
            a, b, m = SAMPLES[zone.level]
            a += rng.randrange(3)
            b += rng.randrange(3)
            if zone.level == 4 and zone.id == DEMO_ZONE[zone.city]:
                a, b = 14, 12
            for i in range(a+b-m):
                profile = f"{zone.id}-{sector}-{i}"
                subject = "SIM-" + digest(profile).upper()[:16]
                example = zone.id == DEMO_ZONE[zone.city] and sector == "food" and i == 0
                sources = (["municipal"] if i < a else []) + (["community"] if i >= a-m else [])
                values = {
                    "org": rng.choice(list(ORGS)), "zone": zone.id, "sector": sector,
                    "loss": rng.choice(list(LOSSES)), "amount": rng.randrange(4, 34)*50000,
                    "channel": rng.choice(list(CHANNELS)), "evidence": rng.choice(["assisted", "visit", "witness"]),
                    "damage": rng.randint(35, 100), "vulnerability": rng.randint(30, 100),
                    "criticality": rng.randint(20, 100), "unmet": rng.randint(25, 100),
                }
                served = rng.random() < {0: .28, 1: .82, 2: .58, 3: .43, 4: .24}[zone.level]
                stage = 4 if served else rng.choices([0, 1, 2, 3], weights=[8, 4, 1, 1])[0]
                start = datetime(2026, 8, 13, tzinfo=UTC) + timedelta(
                    days=rng.randrange(112), hours=rng.randrange(24), minutes=rng.randrange(60))
                if example:
                    subject = DEMO[zone.city]
                    values.update(org="city", loss="stock", amount=850000, channel="goods", damage=85,
                                  vulnerability=90, criticality=75, unmet=100, evidence="witness")
                    stage = 4
                    start = datetime(2026, 12, 6, 15, tzinfo=UTC)
                ref = reference("TC", profile)
                case = new_case(values, ref, iso(start))
                register(case)
                for n, action in enumerate(("validate", "allocate", "deliver", "reconcile")[:stage], 1):
                    advance(case, {"action": action, "version": n, "method": "signed" if n == 4 else "visit",
                                   "amount": case["amount"], "provider": profile}, iso(start+timedelta(days=n)),
                            reference("VR", "receipt:"+profile))
                if stage == 4:
                    for day in (30, 60, 90):
                        at = iso(start+timedelta(days=4+day))
                        if at > AS_OF or rng.random() < 0.18:
                            continue
                        state = rng.choices(["open", "partial", "closed"], weights={
                            30: [4, 4, 2], 60: [6, 3, 1], 90: [7, 2, 1],
                        }[day])[0]
                        advance(case, {
                            "action": "followup", "version": case["version"], "day": day, "operating": state,
                            "jobs": rng.randrange(1, 6) if state != "closed" else 0,
                            "revenue": rng.choice(["medium", "high", "unknown"]) if state == "open" else "low",
                            "needs": rng.choice(["none", "none", "stock", "unknown"]) if state == "open"
                                     else rng.choice(list(LOSSES)),
                        }, at)
                yield case, subject, sources


def seed(conn, secret):
    if conn.scalar(select(db.institutions.c.id).limit(1)):
        return
    rows = defaultdict(list)

    def add(table, row):
        rows[table].append(row)

    for key, name in ORGS.items():
        add(db.institutions, dict(id=key, name=name, kind="synthetic"))
        add(db.programs, dict(id=key, institution_id=key, eligibility="verified-loss-v1",
                             budget=BUDGET, reserved=0))
    for source in ("municipal", "community", "field"):
        add(db.sources, dict(id=source, publisher="Demo", url="urn:synthetic:"+source, retrieved_at=AS_OF,
                             content_hash=digest([source, SEED])))
    baseline = json.loads(db.CENU_BASELINE.read_text(encoding="utf-8"))
    add(db.sources, dict(id="cenu", publisher=baseline["publisher"], url=baseline["source"],
                         retrieved_at=baseline["retrieved_at"], content_hash=baseline["sha256"]))
    for zone in ZONES.values():
        add(db.zones, dict(id=zone.id, divipola=zone.city, name=zone.name, geometry=canonical(zone.geojson)))
    reserved = defaultdict(int)
    for case, subject, sources in generate():
        unit = reference("UN", subject)
        store_unit(add, unit, case, token(secret, subject), sources, case["created_at"],
                   "pending" if case["status"] == "pending" else "verified")
        store_case(add, unit, case)
        for event in case["events"]:
            store_event(add, case, unit, event, scoped_token(secret, "fixture-payment", case["ref"]))
            if event["action"] == "allocate":
                reserved[case["org"]] += case["amount"]
    for program in rows[db.programs]:
        program["reserved"] = reserved[program["id"]]
    # Respect insertion order for portable foreign keys.
    for table in db.meta.sorted_tables:
        if rows[table]:
            conn.execute(insert(table), rows[table])


def samples():
    return {city: {"zone": DEMO_ZONE[city], "subject": DEMO[city], "sector": "food", "loss": "stock",
                   "org": "fund", "amount": 850000, "channel": "goods", "damage": 85, "vulnerability": 90,
                   "criticality": 75, "unmet": 100, "evidence": "assisted"} for city in CITIES}
