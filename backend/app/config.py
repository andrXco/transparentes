from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, SecretStr, field_validator

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class InstitutionalCredential(BaseModel):
    actor_id: Annotated[str, Field(min_length=1, max_length=64)]
    organization_id: Annotated[str, Field(min_length=1, max_length=64)]
    token: Annotated[SecretStr, Field(min_length=32, max_length=256)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRANSPARENTES_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
    )

    database_path: Path = Path("data/transparentes.sqlite3")
    institution_credentials: list[InstitutionalCredential] = Field(default_factory=list)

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
