"""Fetch a versioned, aggregate DANE baseline. Never use an aggregate to create a person."""
import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.catalog import CITIES
from app.db import CENU_BASELINE

SOURCE = (
    "https://censoeconomiconacionalurbano.dane.gov.co/backend/api/v1/"
    "geography/departments-municipalities?module=general_distribution"
)


def extract(raw: bytes, date: str) -> dict:
    records = {}
    for department in json.loads(raw)["departments"]:
        for city in department["municipalities"]:
            code = city["id"]
            if code not in CITIES:
                continue
            count = city["economic_units_count"]
            if code in records or type(count) is not int or count <= 0 or not code.startswith(department["id"]):
                raise ValueError(f"Unexpected or duplicated DANE municipality {code}")
            records[code] = {"name": city["name"], "units": count}
    if set(records) != CITIES.keys():
        raise ValueError("Missing a pilot city")
    return {
        "publisher": "DANE", "dataset": "CENU 2024 · Distribución general",
        "source": SOURCE, "retrieved_at": date, "sha256": hashlib.sha256(raw).hexdigest(),
        "resolution": "municipality", "cities": records,
    }


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--file", type=Path, help="Reprocess a saved public API response")
    args.add_argument("--output", type=Path, default=CENU_BASELINE)
    options = args.parse_args()
    if options.file:
        raw = options.file.read_bytes()
        date = datetime.fromtimestamp(options.file.stat().st_mtime, UTC)
    else:
        raw = httpx.get(SOURCE, timeout=35).raise_for_status().content
        date = datetime.now(UTC)
    parsed = extract(raw, date.isoformat(timespec="seconds"))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
