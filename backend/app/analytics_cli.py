"""Analytics refresh command, ready to be registered by app.cli after #23."""

import argparse
import sys
from collections.abc import Sequence

import duckdb
from sqlalchemy.exc import SQLAlchemyError

from app.analytics import refresh_projection
from app.config import Settings
from app.database import create_database_engine


def refresh(settings: Settings | None = None) -> int:
    configuration = settings or Settings()
    engine = create_database_engine(configuration)
    try:
        cells = refresh_projection(engine)
    except (SQLAlchemyError, duckdb.Error, ValueError, OSError):
        print(
            "Analytics refresh failed. The last successful public snapshot was retained.",
            file=sys.stderr,
        )
        return 1
    finally:
        engine.dispose()
    print(f"Analytics refresh succeeded. Published {cells} aggregate cells.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.analytics_cli")
    parser.add_argument("command", choices=["refresh"])
    parser.parse_args(argv)
    return refresh()


if __name__ == "__main__":
    raise SystemExit(main())
