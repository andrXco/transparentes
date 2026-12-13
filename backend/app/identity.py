from hmac import digest
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import Settings
from app.errors import ApiError


class SyntheticIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
    document_type: Annotated[str, Field(pattern=r"^[A-Z0-9]{1,12}$")]
    document_number: Annotated[str, Field(pattern=r"^DEMO-[A-Z0-9-]{1,59}$")]

    @field_validator("country", "document_type", "document_number", mode="before")
    @classmethod
    def normalize(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


def identity_key(identity: SyntheticIdentity, settings: Settings) -> tuple[int, str]:
    if settings.identity_key is None:
        raise ApiError(503, "unavailable")
    key = settings.identity_key.get_secret_value().encode("utf-8")
    canonical = f"{identity.country}\x1f{identity.document_type}\x1f{identity.document_number}"
    return settings.identity_key_version, digest(key, canonical.encode("ascii"), "sha256").hex()


def merchant_id_by_identity(connection: Connection, key_version: int, fingerprint: str) -> str | None:
    return connection.execute(
        text("""
            SELECT id FROM merchant WHERE key_version = :version AND identity_digest = :digest
        """),
        {"version": key_version, "digest": fingerprint},
    ).scalar_one_or_none()
