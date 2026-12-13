from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.errors import ApiError
from app.support_models import Status, SupportDetail, SupportPage

_SUMMARIES = """
    SELECT s.id, s.case_id, s.program_id, s.municipality, s.support_type, s.status,
           (SELECT recorded_at FROM support_event WHERE support_id = s.id
            ORDER BY sequence LIMIT 1) AS registered_at,
           (SELECT recorded_at FROM support_event WHERE support_id = s.id
            ORDER BY sequence DESC LIMIT 1) AS updated_at,
           (SELECT COUNT(*) FROM duplicate_alert
            WHERE support_id = s.id AND resolution IS NULL) AS open_alerts,
           (SELECT assigned_to FROM support_assignment WHERE support_id = s.id
            ORDER BY sequence DESC LIMIT 1) AS assigned_to
    FROM support AS s JOIN program AS p ON p.id = s.program_id
    WHERE p.organization_id = :organization_id
"""


def list_supports(
    connection: Connection,
    organization_id: str,
    municipality: str | None,
    status: Status | None,
    has_open_alert: bool | None,
    assigned_to: str | None,
    limit: int,
    offset: int,
) -> SupportPage:
    rows = connection.execute(
        text(f"""
            SELECT * FROM (
                {_SUMMARIES}
                AND (:municipality IS NULL OR s.municipality = :municipality)
                AND (:status IS NULL OR s.status = :status)
            ) AS summary
            WHERE (:has_open_alert IS NULL OR (open_alerts > 0) = :has_open_alert)
              AND (:assigned_to IS NULL OR assigned_to = :assigned_to)
            ORDER BY registered_at DESC, id
            LIMIT :fetch OFFSET :offset
        """),
        {
            "organization_id": organization_id, "municipality": municipality, "status": status,
            "has_open_alert": has_open_alert, "assigned_to": assigned_to,
            "fetch": limit + 1, "offset": offset,
        },
    ).mappings().all()
    return SupportPage(
        items=rows[:limit], next_offset=offset + limit if len(rows) > limit else None,
    )


def read_support(connection: Connection, organization_id: str, support_id: str) -> SupportDetail:
    parameters = {"organization_id": organization_id, "support_id": support_id}
    summary = connection.execute(
        text(f"{_SUMMARIES} AND s.id = :support_id"), parameters,
    ).mappings().one_or_none()
    if summary is None:
        raise ApiError(404, "not_found")

    events = connection.execute(
        text("""
            SELECT id, type, occurred_at, recorded_at, amount_cop, recovery_result,
                   reason, corrects_event_id
            FROM support_event WHERE support_id = :support_id ORDER BY sequence
        """),
        parameters,
    ).mappings().all()
    alerts = connection.execute(
        text("""
            SELECT alert.id AS alert_id, alert.reason_code AS kind,
                   CASE WHEN alert.resolution IS NULL THEN 'pending' ELSE 'resolved' END AS status,
                   candidate.municipality AS candidate_municipality,
                   candidate.program_id AS candidate_program_id
            FROM duplicate_alert AS alert JOIN support AS candidate ON candidate.id = alert.candidate_id
            WHERE alert.support_id = :support_id ORDER BY alert.id
        """),
        parameters,
    ).mappings().all()
    return SupportDetail(**summary, events=events, alerts=alerts)
