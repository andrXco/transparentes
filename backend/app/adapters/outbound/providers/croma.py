"""DANE statistics through the Croma API (``https://api.croma.run``)."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, Field, SecretStr, ValidationError

from app.adapters.outbound.providers.http import USER_AGENT, HttpRequest, Transport
from app.application.ports import IndicatorRecord, ProviderError

PROVIDER = "DANE vía Croma"
BASE_URL = "https://api.croma.run"
LABOUR_MARKET = "/co/dane/labour-market/v1"
MUNICIPAL_IPM = "/co/dane/municipal-ipm/v1"
GEIH_DATASET = "GEIH - Mercado laboral por ciudades y áreas metropolitanas"
IPM_DATASET = "Índice de Pobreza Multidimensional municipal - Censo 2018"
# Croma returns GEIH newest first and paginates (236 rolling quarters for Pereira A.M. on 2026-12-13).
# The adapter reads every page, up to MAX_PAGES requests per query, and fails instead of truncating.
PER_PAGE = 500
MAX_PAGES = 5
IPM_INDICATORS = {
    "ipm": "Índice de Pobreza Multidimensional (total)",
    "informal_work": "Privación por trabajo informal (IPM)",
}


Row = TypeVar("Row")
Model = TypeVar("Model", bound=BaseModel)


class LabourMarketRow(BaseModel):
    territory_code: str
    territory_name: str
    territory_level: Literal["metropolitan_area"]
    indicator_code: Literal["unemployment_rate"]
    indicator: str
    unit: Literal["percent"]
    period_type: Literal["rolling_quarter"]
    period: Annotated[str, Field(pattern=r"^\d{4}-\d{2}$")]
    value: float
    source_document_url: Annotated[str, Field(pattern=r"^https://")]


class Deprivation(BaseModel):
    indicator_code: str
    total: float


class IpmRow(BaseModel):
    territory_code: str
    territory_name: str
    year: int
    ipm: float
    deprivations: list[Deprivation]
    source_document_url: Annotated[str, Field(pattern=r"^https://")]


class Page(BaseModel, Generic[Row]):
    as_of: AwareDatetime
    total: Annotated[int, Field(ge=0)] | None = None
    page: Annotated[int, Field(ge=1)] = 1
    total_pages: Annotated[int, Field(ge=0)] = 1
    results: list[Row]


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def describe(path: str, body: dict[str, str]) -> str:
    return " ".join([f"POST {path}", *(f"{key}={value}" for key, value in body.items())])


class CromaTerritoryProvider:
    def __init__(
        self,
        api_key: SecretStr,
        transport: Transport,
        *,
        base_url: str = BASE_URL,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._api_key = api_key
        self._transport = transport
        self._base_url = base_url.rstrip("/")
        self._clock = clock

    def indicators(self, city_divipola: str) -> list[IndicatorRecord]:
        fetched_at = self._clock()
        return [self._unemployment(city_divipola, fetched_at), *self._ipm(city_divipola, fetched_at)]

    def _unemployment(self, city: str, fetched_at: datetime) -> IndicatorRecord:
        body = {
            "territory_code": city,
            "territory_level": "metropolitan_area",
            "indicator_code": "unemployment_rate",
            "period_type": "rolling_quarter",
        }
        as_of, results = self._collect(LABOUR_MARKET, body, LabourMarketRow)
        rows = [row for row in results if row.territory_code == city]
        if not rows:
            raise ProviderError("Croma returned no unemployment rate for the city")
        row = max(rows, key=lambda candidate: candidate.period)
        return IndicatorRecord(
            city_divipola=city,
            geography_code=row.territory_code,
            geography_name=row.territory_name,
            geography_level=row.territory_level,
            provider=PROVIDER,
            dataset=GEIH_DATASET,
            dataset_url=row.source_document_url,
            query=describe(LABOUR_MARKET, body),
            indicator_code=row.indicator_code,
            indicator=row.indicator,
            period=row.period,
            period_type=row.period_type,
            unit=row.unit,
            value=round(row.value, 4),
            source_as_of=as_of.replace(microsecond=0),
            fetched_at=fetched_at,
            simulated=False,
        )

    def _ipm(self, city: str, fetched_at: datetime) -> list[IndicatorRecord]:
        body = {"territory_code": city}
        as_of, results = self._collect(MUNICIPAL_IPM, body, IpmRow)
        rows = [row for row in results if row.territory_code == city]
        if len(rows) != 1:
            raise ProviderError("Croma did not return exactly one municipal IPM row for the city")
        row = rows[0]
        values = {"ipm": row.ipm} | {
            deprivation.indicator_code: deprivation.total for deprivation in row.deprivations
        }
        if "informal_work" not in values:
            raise ProviderError("Croma IPM row has no informal work deprivation")
        return [
            IndicatorRecord(
                city_divipola=city,
                geography_code=row.territory_code,
                geography_name=row.territory_name.title(),
                geography_level="municipality",
                provider=PROVIDER,
                dataset=IPM_DATASET,
                dataset_url=row.source_document_url,
                query=describe(MUNICIPAL_IPM, body),
                indicator_code=code,
                indicator=name,
                period=str(row.year),
                period_type="census_year",
                unit="percent",
                value=values[code],
                source_as_of=as_of.replace(microsecond=0),
                fetched_at=fetched_at,
                simulated=False,
            )
            for code, name in IPM_INDICATORS.items()
        ]

    def _post(self, path: str, body: dict[str, object], schema: type[Model]) -> Model:
        response = self._transport(HttpRequest(
            "POST",
            self._base_url + path,
            headers={
                "Authorization": f"Bearer {self._api_key.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
            body=json.dumps(body).encode(),
        ))
        if response.status != 200:
            raise ProviderError(f"Croma {path} answered HTTP {response.status}")
        try:
            page = schema.model_validate_json(response.body)
        except ValidationError:
            raise ProviderError(f"Croma {path} answered outside the expected contract") from None
        return page

    def _collect(self, path: str, body: dict[str, str], row: type[Model]) -> tuple[datetime, list[Model]]:
        """Read every page of a query, one cutoff for all of them, within MAX_PAGES requests."""
        as_of: datetime | None = None
        rows: list[Model] = []
        for number in range(1, MAX_PAGES + 1):
            page = self._post(path, body | {"page": number, "per_page": PER_PAGE}, Page[row])
            if page.page != number:
                raise ProviderError(f"Croma {path} returned page {page.page} instead of {number}")
            if as_of is not None and page.as_of != as_of:
                raise ProviderError(f"Croma {path} changed its cutoff while paging")
            as_of = page.as_of
            rows.extend(page.results)
            if number >= page.total_pages:
                if page.total is not None and len(rows) != page.total:
                    raise ProviderError(f"Croma {path} returned {len(rows)} of {page.total} rows")
                return as_of, rows
        raise ProviderError(f"Croma {path} has more than {MAX_PAGES} pages of {PER_PAGE} rows")
