"""Offline adapters that read the versioned snapshots in ``backend/snapshots``."""

import csv
from pathlib import Path

from pydantic import ValidationError

from app.application.ports import IndicatorRecord, ProviderError


class SnapshotProvider:
    """Serve one provider's rows from a snapshot CSV, without network access."""

    def __init__(self, path: Path, provider: str) -> None:
        self._path = path
        self._provider = provider

    def indicators(self, city_divipola: str) -> list[IndicatorRecord]:
        try:
            with self._path.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except OSError:
            raise ProviderError(f"Snapshot {self._path.name} is not readable") from None
        try:
            records = [IndicatorRecord.model_validate(row) for row in rows]
        except ValidationError:
            raise ProviderError(f"Snapshot {self._path.name} breaks the indicator contract") from None
        return [
            record for record in records
            if record.provider == self._provider and record.city_divipola == city_divipola
        ]
