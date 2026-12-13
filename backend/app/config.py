from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class InstitutionalCredential(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    actor_id: Annotated[str, Field(min_length=1, max_length=64)]
    organization_id: Annotated[str, Field(min_length=1, max_length=64)]
    token: Annotated[SecretStr, Field(min_length=32, max_length=256)]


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

    @field_validator("institution_credentials")
    @classmethod
    def unique_credentials(cls, credentials):
        actors = {credential.actor_id for credential in credentials}
        tokens = {credential.token.get_secret_value() for credential in credentials}
        if len(actors) != len(credentials) or len(tokens) != len(credentials):
            raise ValueError("Institutional actors and tokens must be unique")
        return credentials

    @property
    def sqlite_path(self) -> Path:
        return (BACKEND_DIR / self.database_path).resolve()
