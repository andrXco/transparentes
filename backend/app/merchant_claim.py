from datetime import UTC, datetime
from hmac import compare_digest
from secrets import token_urlsafe
from uuid import UUID, uuid4

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import InstitutionalCredential, Settings
from app.errors import ApiError
from app.identity import SyntheticIdentity, identity_key
from app.merchants import MerchantRegistration, issue_merchant_access, token_digest


class ClaimCode(BaseModel):
    code: str
    expires_at: datetime


class ClaimRedemption(SyntheticIdentity):
    case_id: UUID
    code: str = Field(default="", max_length=256)


def issue_code(
    connection: Connection, case_id: UUID, actor: InstitutionalCredential, settings: Settings,
) -> ClaimCode:
    scope = {"case_id": str(case_id), "organization_id": actor.organization_id}
    merchant_id = connection.execute(
        text("""
            SELECT s.merchant_id FROM support AS s JOIN program AS p ON p.id = s.program_id
            WHERE s.case_id = :case_id AND p.organization_id = :organization_id
        """), scope,
    ).scalar_one_or_none()
    if merchant_id is None:
        raise ApiError(404, "not_found")

    now = int(datetime.now(UTC).timestamp())
    expires_at = now + settings.claim_code_ttl_seconds
    code = token_urlsafe(32)
    connection.execute(
        text("""
            UPDATE merchant_claim SET invalidated_at = :now
            WHERE case_id = :case_id AND invalidated_at IS NULL
        """), {"now": now, **scope},
    )
    connection.execute(
        text("""
            INSERT INTO merchant_claim
                (id, case_id, merchant_id, organization_id, actor_id, code_digest, issued_at, expires_at)
            VALUES (:id, :case_id, :merchant, :organization_id, :actor, :digest, :now, :expires)
        """),
        {"id": str(uuid4()), "merchant": merchant_id, "actor": actor.actor_id,
         "digest": token_digest(code), "now": now, "expires": expires_at, **scope},
    )
    return ClaimCode(code=code, expires_at=datetime.fromtimestamp(expires_at, UTC))


def redeem_code(
    connection: Connection, data: ClaimRedemption, origin: str, settings: Settings,
) -> MerchantRegistration | ApiError:
    now = int(datetime.now(UTC).timestamp())
    case_id = str(data.case_id)
    scopes = [f"case:{case_id}", f"origin:{token_digest(origin)}"]
    limited = connection.execute(
        text("""
            SELECT 1 FROM merchant_claim_limit
            WHERE scope IN (:case, :origin) AND expires_at > :now AND failures >= :limit
            LIMIT 1
        """), {"case": scopes[0], "origin": scopes[1], "now": now, "limit": settings.claim_attempt_limit},
    ).scalar_one_or_none()
    if limited:
        return ApiError(429, "rate_limited")

    version, fingerprint = identity_key(data, settings)
    challenge = connection.execute(
        text("""
            SELECT c.id, c.code_digest, m.id AS merchant_id
            FROM merchant_claim AS c
            JOIN merchant AS m ON m.id = c.merchant_id
            JOIN support AS s ON s.case_id = c.case_id AND s.merchant_id = m.id
            JOIN program AS p ON p.id = s.program_id AND p.organization_id = c.organization_id
            LEFT JOIN merchant_access AS a ON a.merchant_id = m.id
            WHERE c.case_id = :case AND c.invalidated_at IS NULL AND c.expires_at > :now
                AND m.key_version = :version AND m.identity_digest = :fingerprint
                AND a.merchant_id IS NULL
        """), {"case": case_id, "now": now, "version": version, "fingerprint": fingerprint},
    ).mappings().one_or_none()
    presented = token_digest(data.code)
    expected = challenge["code_digest"] if challenge else "0" * 64
    if not compare_digest(presented, expected) or challenge is None:
        connection.execute(text("DELETE FROM merchant_claim_limit WHERE expires_at <= :now"), {"now": now})
        connection.execute(
            text("""
                INSERT INTO merchant_claim_limit (scope, failures, expires_at)
                VALUES (:scope, 1, :expires)
                ON CONFLICT (scope) DO UPDATE SET failures = failures + 1
            """), [{"scope": scope, "expires": now + settings.claim_attempt_window_seconds} for scope in scopes],
        )
        return ApiError(404, "not_found")

    merchant_id = challenge["merchant_id"]
    registration = issue_merchant_access(connection, UUID(merchant_id))
    connection.execute(
        text("""
            UPDATE merchant_claim SET invalidated_at = :now
            WHERE merchant_id = :merchant AND invalidated_at IS NULL
        """), {"now": now, "merchant": merchant_id},
    )
    return registration
