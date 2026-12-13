from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRANSPARENTES_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
    )

    database_path: Path = Path("data/transparentes.sqlite3")

    @property
    def sqlite_path(self) -> Path:
        return (BACKEND_DIR / self.database_path).resolve()
