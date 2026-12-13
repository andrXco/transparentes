"""Ports the application layer uses to read territorial context.

Use cases depend on these protocols only. Adapters in ``app.adapters`` read
versioned snapshots or call the providers over HTTP.
"""

from typing import Annotated, Literal, Protocol

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

GeographyLevel = Literal["municipality", "metropolitan_area", "chamber_jurisdiction", "department", "country"]


class ProviderError(Exception):
    """A provider could not answer or answered outside its expected contract."""


class IndicatorRecord(BaseModel):
    """One official statistic with the provenance needed to trace it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    city_divipola: Annotated[str, Field(pattern=r"^\d{5}$")]
    geography_code: Annotated[str, Field(min_length=1)]
    geography_name: Annotated[str, Field(min_length=1)]
    geography_level: GeographyLevel
    provider: Annotated[str, Field(min_length=1)]
    dataset: Annotated[str, Field(min_length=1)]
    dataset_url: Annotated[str, Field(pattern=r"^https://")]
    query: Annotated[str, Field(min_length=1)]
    indicator_code: Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]
    indicator: Annotated[str, Field(min_length=1)]
    period: Annotated[str, Field(pattern=r"^\d{4}(-\d{2})?$")]
    period_type: Annotated[str, Field(min_length=1)]
    unit: Annotated[str, Field(min_length=1)]
    value: float
    source_as_of: AwareDatetime
    fetched_at: AwareDatetime
    simulated: bool


class TerritoryProvider(Protocol):
    """Official statistics for a pilot city (DANE through Croma)."""

    def indicators(self, city_divipola: str) -> list[IndicatorRecord]: ...


class OpenDataProvider(Protocol):
    """Aggregates from datos.gov.co datasets (Socrata) for a pilot city."""

    def indicators(self, city_divipola: str) -> list[IndicatorRecord]: ...
