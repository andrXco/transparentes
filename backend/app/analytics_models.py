"""Public response models matching the shared OpenAPI contract."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field

Municipality = Annotated[str, Field(pattern=r"^[0-9]{5}$")]
Period = Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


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
    geography_code: str
    geography_level: Literal["municipality", "department", "country"]
    provider: str
    dataset: str
    indicator: str
    period: Period
    unit: str
    value: float
    fetched_at: AwareDatetime
    simulated: bool


class PublicTerritories(BaseModel):
    indicators: list[TerritoryIndicator]
