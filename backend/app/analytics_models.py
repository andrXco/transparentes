"""Public response models matching the shared OpenAPI contract."""

import re
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator

Municipality = Annotated[str, Field(pattern=r"^[0-9]{5}$")]
Period = Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]

# D11: territorial indicators keep the geography and period their source publishes.
# Supplies and the public summary keep Period (YYYY-MM).
GeographyLevel = Literal["municipality", "metropolitan_area", "chamber_jurisdiction", "department", "country"]
TerritoryPeriodType = Literal["year", "census_year", "quarter", "rolling_quarter", "month"]
TERRITORY_PERIOD_PATTERN = r"^[0-9]{4}(-(0[1-9]|1[0-2])|-Q[1-4])?$"
TerritoryPeriod = Annotated[str, Field(pattern=TERRITORY_PERIOD_PATTERN)]
PERIOD_FORMATS: dict[str, str] = {
    "year": r"[0-9]{4}",
    "census_year": r"[0-9]{4}",
    "quarter": r"[0-9]{4}-Q[1-4]",
    "rolling_quarter": r"[0-9]{4}-(0[1-9]|1[0-2])",  # last month of the three
    "month": r"[0-9]{4}-(0[1-9]|1[0-2])",
}


class SummaryCell(BaseModel):
    municipality: Municipality
    period: Period
    support_type: Annotated[str, Field(min_length=1, max_length=40)]
    count: Annotated[int, Field(ge=0)]
    amount_cop: Annotated[int, Field(ge=0, le=9_007_199_254_740_991)]


class PublicSummary(BaseModel):
    cutoff_at: AwareDatetime
    simulated: bool
    source: str
    cells: list[SummaryCell]


class TerritoryIndicator(BaseModel):
    geography_code: Annotated[str, Field(min_length=1)]
    geography_name: Annotated[str, Field(min_length=1)]
    geography_level: GeographyLevel
    provider: Annotated[str, Field(min_length=1)]
    dataset: Annotated[str, Field(min_length=1)]
    dataset_url: Annotated[str, Field(pattern=r"^https://")]
    indicator: Annotated[str, Field(min_length=1)]
    period: TerritoryPeriod
    period_type: TerritoryPeriodType
    unit: Annotated[str, Field(min_length=1)]
    value: float
    source_as_of: AwareDatetime
    fetched_at: AwareDatetime
    simulated: bool

    @model_validator(mode="after")
    def period_matches_its_type(self):
        if not re.fullmatch(PERIOD_FORMATS[self.period_type], self.period):
            raise ValueError(f"Period {self.period!r} does not match period_type {self.period_type}")
        return self


class PublicTerritories(BaseModel):
    indicators: list[TerritoryIndicator]
