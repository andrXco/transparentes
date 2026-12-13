"""Transparent policy and small-area estimates. No model can approve or deny a case."""
import base64
import hashlib
import hmac
import json
import math
import re
import secrets
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.catalog import WEIGHTS, ZONES

REFERENCE = r"^TC-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}$"
RECEIPT = r"^VR-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}$"
SUBJECT = r"^SIM-([A-F0-9]{16}|CALI|PEREIRA|MANIZALES)$"
PROVIDER = r"^TX-[0-9A-F]{16}$"
PERCENT = Annotated[int, Field(ge=0, le=100)]
COP = Annotated[int, Field(ge=10_000, le=20_000_000, multiple_of=1000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Need(Strict):
    damage: PERCENT
    vulnerability: PERCENT
    criticality: PERCENT
    unmet: PERCENT


class Claim(Need):
    subject: str = Field(pattern=SUBJECT)
    org: Literal["city", "fund", "network"]
    zone: str
    sector: Literal["food", "health", "services"]
    loss: Literal["stock", "tools", "space"]
    amount: COP
    evidence: Literal["assisted", "witness", "visit"]
    channel: Literal["goods", "cash", "transfer"]

    @field_validator("subject", mode="before")
    @classmethod
    def normalize_subject(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("zone")
    @classmethod
    def known_zone(cls, value):
        if value not in ZONES:
            raise ValueError("Selecciona una zona del catálogo")
        return value


class Action(Strict):
    action: Literal["validate", "allocate", "deliver", "reconcile", "resolve", "followup"]
    version: int = Field(ge=1)
    method: Literal["visit", "witness", "signed", "community"] | None = None
    amount: COP | None = None
    provider: str | None = Field(default=None, pattern=PROVIDER)
    day: Literal[30, 60, 90] | None = None
    operating: Literal["open", "partial", "closed"] | None = None
    jobs: int | None = Field(default=None, ge=0, le=100)
    revenue: Literal["low", "medium", "high", "unknown"] | None = None
    needs: Literal["stock", "tools", "space", "none", "unknown"] | None = None


class Verification(Strict):
    code: str = Field(min_length=8, max_length=32)
    amount: COP | None = None

    @field_validator("code")
    @classmethod
    def normalize(cls, value):
        code = value.strip().upper()
        if not re.fullmatch(RECEIPT, code) and not re.fullmatch(REFERENCE, code):
            raise ValueError("Revisa el código del comprobante")
        return code


def now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def scoped_token(secret, scope, raw):
    return hmac.new(secret, f"{scope}\0{raw.strip().upper()}".encode(), hashlib.sha256).hexdigest()


def reference(prefix, seed=None):
    raw = secrets.token_bytes(10) if seed is None else hashlib.sha256(seed.encode()).digest()[:10]
    value = base64.b32encode(raw).decode()
    return prefix + "-" + "-".join(value[i:i+4] for i in range(0, 16, 4))


def priority_tenths(scores):
    """Nearest tenth, half up. Identity, evidence and integrity never enter the formula."""
    return (sum(scores[k] * weight for k, weight in WEIGHTS.items()) + 5) // 10


def estimate(n1, n2, overlap, registered):
    """Chapman and a rough 95% normal interval, only for illustrative field planning."""
    if min(n1, n2, overlap) < 0 or overlap > min(n1, n2) or registered < n1+n2-overlap:
        raise ValueError("Inconsistent registers")
    if overlap < 2:
        return None
    center = (n1+1)*(n2+1)/(overlap+1)-1
    variance = (n1+1)*(n2+1)*(n1-overlap)*(n2-overlap)/((overlap+1)**2*(overlap+2))
    width = 1.96 * math.sqrt(variance)
    return [max(registered, math.floor(center-width)), max(registered, math.floor(center+0.5)),
            max(registered, math.ceil(center+width))]


def allocate_portfolio(options, budget):
    """Exact 0/1 knapsack over pre-validated candidates. Recommendations only."""
    # Sparse Pareto frontier. One best plan per spend, then drop dominated plans.
    plans = {0: (0, ())}
    for item in sorted(options, key=lambda v: v["ref"]):
        if item["status"] != "eligible":
            continue
        cost = item["amount"]
        for spent, (points, refs) in list(plans.items()):
            total = spent + cost
            score = points + round(item["priority"]*10)
            if total <= budget and score > plans.get(total, (-1, ()))[0]:
                plans[total] = (score, (*refs, item["ref"]))
        best = -1
        for total in sorted(plans):
            if plans[total][0] <= best:
                del plans[total]
            else:
                best = plans[total][0]
    spent = max(plans)
    score, refs = plans[spent]
    return {"spent": spent, "unspent": budget-spent, "points": score/10, "refs": list(refs)}
