from alembic import context
from sqlalchemy.engine import URL

from app.config import Settings
from app.database import create_database_engine

settings = Settings()

if context.is_offline_mode():
    url = URL.create("sqlite", database=str(settings.sqlite_path))
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_database_engine(settings)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            context.configure(connection=connection, transactional_ddl=True)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
