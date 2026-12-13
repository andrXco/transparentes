from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, URL

from app.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    database_path = settings.sqlite_path
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(database_path)), hide_parameters=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys = ON")

    return engine
