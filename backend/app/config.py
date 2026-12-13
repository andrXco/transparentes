from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PilotMunicipality = Literal["66001", "76001", "17001"]


class InstitutionalCredential(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    actor_id: Annotated[str, Field(min_length=1, max_length=64)]
    organization_id: Annotated[str, Field(min_length=1, max_length=64)]
    token: Annotated[SecretStr, Field(min_length=32, max_length=256)]
    municipalities: list[PilotMunicipality] = Field(default_factory=list)


SUPPRESSION_THRESHOLD = 5
SUPPRESSION_MIN_MERCHANTS = 5


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRANSPARENTES_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
    )

    database_path: Path = Path("data/transparentes.sqlite3")
    institution_credentials: list[InstitutionalCredential] = Field(default_factory=list)
    identity_key: Annotated[SecretStr, Field(min_length=32)] | None = None
    identity_key_version: Annotated[int, Field(ge=1)] = 1
    checkpoint_public_key: str | None = None
    checkpoint_manifest_path: Path | None = None
    checkpoint_signature_path: Path | None = None
    suppression_threshold: int = Field(default=SUPPRESSION_THRESHOLD, ge=1)
    suppression_min_merchants: int = Field(default=SUPPRESSION_MIN_MERCHANTS, ge=5)
    duplicate_window_days: Annotated[int, Field(ge=0, le=timedelta.max.days)] = 30
    claim_code_ttl_seconds: int = Field(default=86400, ge=1, le=604800)
    claim_attempt_limit: int = Field(default=5, ge=1)
    claim_attempt_window_seconds: int = Field(default=900, ge=1, le=86400)
    territory_source: Literal["snapshot", "http"] = "snapshot"
    territory_snapshot_path: Path = Path("snapshots/territorios/indicadores.csv")
    croma_api_key: Annotated[SecretStr, Field(min_length=16)] | None = None
    socrata_app_token: SecretStr | None = None
    frontend_dist_path: Path = Path("../frontend/dist")
    evidence_path: Path = Path("data/evidence")
    # Receiving program of citizen requests per pilot municipality (#67).
    citizen_programs: dict[PilotMunicipality, Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        default_factory=dict
    )

    @field_validator("institution_credentials")
    @classmethod
    def unique_credentials(cls, credentials):
        actors = {credential.actor_id for credential in credentials}
        tokens = {credential.token.get_secret_value() for credential in credentials}
        if len(actors) != len(credentials) or len(tokens) != len(credentials):
            raise ValueError("Institutional actors and tokens must be unique")
        return credentials

    @model_validator(mode="after")
    def http_providers_need_credentials(self):
        if self.territory_source == "http" and self.croma_api_key is None:
            raise ValueError("TRANSPARENTES_CROMA_API_KEY is required when TRANSPARENTES_TERRITORY_SOURCE=http")
        return self

    @field_validator("checkpoint_manifest_path", "checkpoint_signature_path", mode="before")
    @classmethod
    def empty_checkpoint_paths_are_unset(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def sqlite_path(self) -> Path:
        return (BACKEND_DIR / self.database_path).resolve()

    @property
    def territory_snapshot_file(self) -> Path:
        return (BACKEND_DIR / self.territory_snapshot_path).resolve()

    @property
    def frontend_dist(self) -> Path:
        return (BACKEND_DIR / self.frontend_dist_path).resolve()

    @property
    def evidence_dir(self) -> Path:
        return (BACKEND_DIR / self.evidence_path).resolve()

    @property
    def checkpoint_manifest_file(self) -> Path | None:
        if self.checkpoint_manifest_path is None:
            return None
        return (BACKEND_DIR / self.checkpoint_manifest_path).resolve()

    @property
    def checkpoint_signature_file(self) -> Path | None:
        if self.checkpoint_signature_path is None:
            return None
        return (BACKEND_DIR / self.checkpoint_signature_path).resolve()
