"""Deterministic pilot calculations. Amounts are whole Colombian pesos."""

VERSION = "brecha-declarada/1"
MAX_COP = 999_999_000


def amount(value):
    if value is None:
        return None
    if type(value) is not int or not 0 <= value <= MAX_COP:
        raise ValueError("Invalid COP amount")
    return value


def calculate_declared_needs(costs):
    """Unknown components leave the total unknown, including a wholly missing breakdown."""
    parts = [amount(v) for v in costs.values()]
    return sum(parts) if parts and None not in parts else None


def calculate_unmet_need(declared, received):
    received = amount(received)
    if declared is not None and (type(declared) is not int or declared < 0):
        raise ValueError("Invalid declared amount")
    if declared is None or received is None:
        return None
    return max(0, declared - received)


def calculate_form_completeness(answers, applicable):
    fields = set(applicable)
    if not fields:
        return None
    return sum(answers.get(k) not in (None, "", "omitir") for k in fields) / len(fields)


def get_territorial_context(code, rows=()):
    """No external access at intake. Only explicit aggregate releases may populate context."""
    indicators = []
    if code in ("66001", "17001", "76001"):
        for row in rows:
            if (
                row.get("territory_code") == code
                and row.get("territory_level") == "municipality"
                and row.get("source") == "DANE_IPM"
                and row.get("unit") == "percent"
                and row.get("metric") == "ipm"
                and row.get("group_key") == "all"
                and row.get("domain") in ("total", "urban", "rural")
            ):
                indicators.append(
                    {
                        k: row.get(k)
                        for k in (
                            "source",
                            "source_as_of",
                            "source_url",
                            "snapshot_id",
                            "period",
                            "domain",
                            "group_key",
                            "metric",
                            "unit",
                            "value",
                        )
                    }
                )
    return {"municipality": code, "historical_indicators": indicators, "used_for_decision": False}


def summarize_case_assessment(answers, applicable, *, as_of, context_rows=()):
    costs = {k: answers.get(k) for k in ("essential_cost", "recovery_cost") if k in applicable}
    total = calculate_declared_needs(costs)
    received = amount(answers.get("received"))
    gap = calculate_unmet_need(total, received)
    reasons = [
        "La brecha descuenta solo la ayuda declarada para los mismos gastos."
        if gap is not None
        else "Faltan costos o ayudas para calcular la brecha."
    ]
    if gap == 0:
        reasons.append("Las ayudas indicadas cubren o superan los costos declarados.")
    if answers.get("kind") == "negocio" and answers.get("verification") == "available":
        reasons.append("La persona indicó que podría aportar soportes para revisión de su negocio.")
    reasons.append("La información es autodeclarada y requiere revisión humana.")
    return {
        "assessment_version": VERSION,
        "form_version": answers["version"],
        "assessed_at": as_of,
        "sources": [{"source": "synthetic_self_report", "as_of": as_of}],
        "need": answers.get("need"),
        "costs": costs,
        "declared_needs": total,
        "received": received,
        "requested": amount(answers.get("requested")),
        "unmet_need": gap,
        "recommendation": None,
        "approval": None,
        "disbursement": None,
        "eligibility": None,
        "form_completeness": calculate_form_completeness(answers, applicable),
        "missing_fields": [k for k in applicable if answers.get(k) in (None, "omitir")],
        "evidence_completeness": None,
        "territorial_context": get_territorial_context(answers.get("city"), context_rows),
        "reasons": reasons,
        "review_status": "pending_simulation",
    }
