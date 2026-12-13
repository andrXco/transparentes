from app.application.ports import IndicatorRecord, OpenDataProvider, ProviderError, TerritoryProvider


def territory_context(
    city_divipola: str, territory: TerritoryProvider, open_data: OpenDataProvider
) -> list[IndicatorRecord]:
    """Collect the statistical context of a city, kept apart from fictitious operational data."""
    records = [*territory.indicators(city_divipola), *open_data.indicators(city_divipola)]
    for record in records:
        if record.city_divipola != city_divipola:
            raise ProviderError("A provider returned an indicator for another city")
        if record.simulated:
            raise ProviderError("Territorial context only accepts official, non-simulated indicators")
    return sorted(records, key=lambda record: (record.provider, record.indicator_code))
