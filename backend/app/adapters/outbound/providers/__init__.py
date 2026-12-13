from app.adapters.outbound.providers import croma, socrata
from app.adapters.outbound.providers.croma import CromaTerritoryProvider
from app.adapters.outbound.providers.http import Transport, urllib_transport
from app.adapters.outbound.providers.snapshot import SnapshotProvider
from app.adapters.outbound.providers.socrata import SocrataOpenDataProvider
from app.application.ports import OpenDataProvider, TerritoryProvider
from app.config import Settings


def build_providers(
    settings: Settings, transport: Transport | None = None
) -> tuple[TerritoryProvider, OpenDataProvider]:
    """Snapshots by default; HTTP adapters only when ``TRANSPARENTES_TERRITORY_SOURCE=http``."""
    if settings.territory_source == "snapshot":
        path = settings.territory_snapshot_file
        return SnapshotProvider(path, croma.PROVIDER), SnapshotProvider(path, socrata.PROVIDER)
    transport = transport or urllib_transport()
    assert settings.croma_api_key is not None  # enforced by Settings
    return (
        CromaTerritoryProvider(settings.croma_api_key, transport),
        SocrataOpenDataProvider(transport, app_token=settings.socrata_app_token),
    )
