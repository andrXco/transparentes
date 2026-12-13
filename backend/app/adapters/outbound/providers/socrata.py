"""Aggregates from datos.gov.co through the Socrata SODA API."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import quote, urlencode

from pydantic import BaseModel, Field, SecretStr, TypeAdapter, ValidationError

from app.adapters.outbound.providers.http import USER_AGENT, HttpRequest, Transport
from app.application.ports import IndicatorRecord, ProviderError

PROVIDER = "Confecámaras vía datos.gov.co"
BASE_URL = "https://www.datos.gov.co"
RUES = "c82u-588k"
RUES_DATASET = "RUES - Personas Naturales, Personas Jurídicas y ESAL (c82u-588k)"
# RUES has no municipality field: each pilot city maps to its chamber of commerce jurisdiction.
CHAMBERS = {"66001": ("27", "Pereira"), "76001": ("08", "Cali"), "17001": ("20", "Manizales")}


class Count(BaseModel):
    count: Annotated[int, Field(ge=0)]


class Metadata(BaseModel):
    rowsUpdatedAt: Annotated[int, Field(gt=0)]


COUNT_RESPONSE = TypeAdapter(list[Count])


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class SocrataOpenDataProvider:
    def __init__(
        self,
        transport: Transport,
        *,
        app_token: SecretStr | None = None,
        base_url: str = BASE_URL,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._transport = transport
        self._app_token = app_token
        self._base_url = base_url.rstrip("/")
        self._clock = clock

    def indicators(self, city_divipola: str) -> list[IndicatorRecord]:
        if city_divipola not in CHAMBERS:
            return []
        chamber, name = CHAMBERS[city_divipola]
        metadata = self._get(f"/api/views/{RUES}.json", Metadata)
        source_as_of = datetime.fromtimestamp(metadata.rowsUpdatedAt, UTC)
        where = (
            f"codigo_camara='{chamber}' AND estado_matricula='ACTIVA' "
            "AND organizacion_juridica='PERSONA NATURAL'"
        )
        resource = f"/resource/{RUES}.json"
        params = {"$select": "count(*)", "$where": where}
        counts = self._get(f"{resource}?{urlencode(params, quote_via=quote)}", COUNT_RESPONSE)
        if len(counts) != 1:
            raise ProviderError("datos.gov.co did not return a single count")
        return [IndicatorRecord(
            city_divipola=city_divipola,
            geography_code=f"camara-{chamber}",
            geography_name=f"Cámara de Comercio de {name} (jurisdicción)",
            geography_level="chamber_jurisdiction",
            provider=PROVIDER,
            dataset=RUES_DATASET,
            dataset_url=self._base_url + resource,
            query=f"$select=count(*)&$where={where}",
            indicator_code="active_natural_person_registrations",
            indicator="Matrículas mercantiles activas de personas naturales",
            period=source_as_of.strftime("%Y-%m"),
            period_type="register_extract",
            unit="registrations",
            value=counts[0].count,
            source_as_of=source_as_of,
            fetched_at=self._clock(),
            simulated=False,
        )]

    def _get(self, path: str, schema):
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if self._app_token is not None:
            headers["X-App-Token"] = self._app_token.get_secret_value()
        response = self._transport(HttpRequest("GET", self._base_url + path, headers=headers))
        if response.status != 200:
            raise ProviderError(f"datos.gov.co answered HTTP {response.status}")
        adapter = schema if isinstance(schema, TypeAdapter) else TypeAdapter(schema)
        try:
            return adapter.validate_json(response.body)
        except ValidationError:
            raise ProviderError("datos.gov.co answered outside the expected contract") from None
