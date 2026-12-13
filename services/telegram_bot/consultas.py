"""Read-only, typed-by-source queries shared by commands and buttons."""

import re
from collections import Counter, defaultdict

import requests

CITIES = {"66001": "Pereira", "76001": "Cali", "17001": "Manizales"}
SOURCES = {
    "pobreza": "DANE_IPM",
    "impacto": "RUD_CONSOLIDATED",
    "historico": "RUD_ARCHIVE",
    "economia": "DANE_CENU",
}
IPM = {
    "ipm": "Pobreza multidimensional",
    "informal_work": "Privación por trabajo informal",
    "illiteracy": "Analfabetismo",
    "low_educational_attainment": "Bajo logro educativo",
    "early_childhood_care_barriers": "Barreras al cuidado de la primera infancia",
    "health_access_barriers": "Barreras de acceso a salud",
    "economic_dependency": "Dependencia económica",
    "critical_overcrowding": "Hacinamiento crítico",
    "inadequate_sanitation": "Eliminación inadecuada de excretas",
    "school_non_attendance": "Inasistencia escolar",
    "inadequate_wall_materials": "Material inadecuado de paredes",
    "inadequate_floor_materials": "Material inadecuado de pisos",
    "school_lag": "Rezago escolar",
    "no_improved_water_source": "Sin fuente de agua mejorada",
    "no_health_insurance": "Sin aseguramiento en salud",
    "child_labour": "Trabajo infantil",
}
RUD_METRICS = (
    "registered_people",
    "registered_families",
    "destroyed_dwellings",
    "damaged_dwellings",
    "habitable_dwellings",
    "uninhabitable_dwellings",
)
ROLES = ("damage", "road_barrier", "transportation", "area_of_interest", "assessment_extent")
CATEGORIES = {"Destroyed": "destroyed", "Damaged": "damaged", "Possibly damaged": "possibly_damaged"}


def check_city(code):
    if code not in CITIES:
        raise ValueError("Unknown municipality")


def valid_block(code, block):
    return code == "66001" and bool(re.fullmatch(r"66001[0-9]{17}", block))


def group_metrics(rows):
    """Keep releases, scales and reference dates distinct, even for equal metric IDs."""
    groups = defaultdict(list)
    for row in rows:
        key = tuple(
            row.get(field)
            for field in (
                "territory_code",
                "territory_level",
                "zone_id",
                "source",
                "snapshot_id",
                "period",
                "source_as_of",
                "domain",
                "group_key",
                "product_id",
            )
        )
        groups[key].append(row)
    return list(groups.values())


def classify_damage(features):
    """Count observations within a single product and release, never unique buildings."""
    counts = Counter()
    seen = set()
    release = None
    for feature in features:
        props = feature["properties"]
        key = (props["product_id"], props["snapshot_id"], props["feature_id"])
        if release is not None and key[:2] != release:
            raise ValueError("Mixed releases")
        release = key[:2]
        if key in seen:
            raise ValueError("Duplicate observation")
        seen.add(key)
        counts[CATEGORIES.get(props.get("damage_category"), "unclassified")] += 1
    return dict(counts)


class TerritorialReader:
    def __init__(self, url):
        if not url.startswith("https://") or "?" in url or "#" in url:
            raise ValueError("Configure a fixed HTTPS map origin")
        self.url = url.rstrip("/")

    def _get(self, path, **params):
        token = requests.get(
            "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity",
            params={"audience": self.url, "format": "full"},
            headers={"Metadata-Flavor": "Google"},
            timeout=5,
            allow_redirects=False,
        )
        token.raise_for_status()
        response = requests.get(
            self.url + "/api/v1/" + path,
            params=params,
            headers={"Authorization": "Bearer " + token.text},
            timeout=(5, 20),
            allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Invalid response")
        return data

    def query(self, source, code="66001"):
        check_city(code)
        if source not in SOURCES.values():
            raise ValueError("Unsupported statistical source")
        allowed = ("economic_units.total",) if source == "DANE_CENU" else RUD_METRICS
        if source == "DANE_IPM":
            allowed = IPM
        params = {"source": source, "limit": 1000}
        rows = []
        for _ in range(10):
            data = self._get(f"municipalities/{code}/impact", **params)
            sid = data.get("snapshot_id")
            if (
                data.get("municipality_code", code) != code
                or data.get("source", source) != source
                or params.get("snapshot_id", sid) != sid
            ):
                raise ValueError("Mismatched scope")
            for r in data["records"]:
                if (
                    r.get("metric") not in allowed
                    or r.get("source") != source
                    or r.get("territory_level", "municipality") != "municipality"
                    or r.get("territory_code", code) != code
                    or (source != "DANE_IPM" and r.get("group_key", "all") != "all")
                    or (
                        source == "DANE_IPM"
                        and (
                            r.get("domain") not in ("total", "urban", "rural")
                            or r.get("unit") != "percent"
                        )
                    )
                    or r.get("snapshot_id", sid) != sid
                ):
                    continue
                fields = (
                    "source",
                    "period",
                    "metric",
                    "value",
                    "unit",
                    "source_as_of",
                    "source_url",
                    "domain",
                    "group_key",
                )
                rows.append(
                    {
                        **{k: r.get(k) for k in fields},
                        "territory_code": code,
                        "territory_level": "municipality",
                        "snapshot_id": sid,
                    }
                )
            offset = data.get("next_offset")
            if offset is None:
                return rows
            if not sid or type(offset) is not int or offset <= params.get("offset", 0):
                raise ValueError("Invalid pagination")
            params.update(snapshot_id=sid, offset=offset)
        raise ValueError("Incomplete series")

    def sources(self, code):
        check_city(code)
        data = self._get(f"municipalities/{code}/sources")
        if data.get("municipality_code") != code:
            raise ValueError("Mismatched municipality")
        return [
            {k: r.get(k) for k in ("source", "snapshot_id", "first_period", "last_period", "records")}
            for r in data["sources"]
            if r.get("source") in SOURCES.values()
        ]

    def connectivity(self, code, block):
        if not valid_block(code, block):
            raise ValueError("Invalid block")
        data = self._get(f"zones/{block}/metrics", municipality=code)
        if data.get("zone_id") != block:
            raise ValueError("Mismatched block")
        return [
            {
                "metric": m["metric"],
                "value": m.get("value")
                if m.get("denominator") and float(m["denominator"]) > 0
                else None,
                "unit": m.get("unit"),
                "source": "CNPV",
                "territory_level": "census_block",
                "territory_code": code,
                "zone_id": block,
                "period": data.get("reference_period"),
                "source_url": data.get("source_url"),
                "snapshot_id": data.get("snapshot_id"),
                "denominator": m.get("denominator"),
            }
            for m in data["metrics"]
            if m.get("metric") == "dwelling_internet_exclusion"
        ]

    def layers(self, code):
        if code != "66001":
            return []
        data = self._get("disaster/layers", municipality=code)
        if data.get("municipality_code") != code:
            raise ValueError("Mismatched municipality")
        return [
            {
                k: r.get(k)
                for k in (
                    "layer_role",
                    "product_id",
                    "snapshot_id",
                    "observed_at",
                    "records",
                    "source_url",
                )
            }
            for r in data["layers"]
            if r.get("layer_role") in ROLES
        ]

    def damage(self, code):
        rows = []
        for layer in self.layers(code):
            role = layer["layer_role"]
            base = dict(
                territory_level="product",
                territory_code=code,
                source="COPERNICUS",
                snapshot_id=layer["snapshot_id"],
                period=layer["observed_at"],
                product_id=layer["product_id"],
                unit="records",
                source_url=layer["source_url"],
            )
            rows.append(dict(base, metric=role, value=layer["records"]))
            if role != "damage" or not layer["snapshot_id"] or not layer["product_id"]:
                continue
            # Only detail a complete, consistent collection. Keep the catalog if detail is missing.
            try:
                data = self._get(
                    "map/damage",
                    municipality=code,
                    role=role,
                    snapshot_id=layer["snapshot_id"],
                    limit=1000,
                )
                if (
                    data["snapshot_id"] != layer["snapshot_id"]
                    or data["next_offset"] is not None
                    or data.get("total_matching", len(data["features"])) != len(data["features"])
                ):
                    continue
                features = [
                    f
                    for f in data["features"]
                    if f["properties"]["product_id"] == layer["product_id"]
                    and f["properties"]["snapshot_id"] == layer["snapshot_id"]
                    and f["properties"]["observed_at"] == layer["observed_at"]
                ]
                if len(features) != int(layer["records"]):
                    continue
                counts = classify_damage(features)
            except (requests.RequestException, ValueError, KeyError, TypeError):
                continue
            rows.extend(dict(base, metric=k, value=n) for k, n in counts.items())
        return rows
