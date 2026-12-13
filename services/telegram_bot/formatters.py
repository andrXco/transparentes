"""Telegram HTML and inline keyboards. Dynamic content is always escaped."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from html import escape
from urllib.parse import urlsplit

if __package__:
    from .consultas import CITIES, IPM, RUD_METRICS, group_metrics
else:
    from consultas import CITIES, IPM, RUD_METRICS, group_metrics

TOPICS = {
    "impacto": "Impacto",
    "economia": "Economía",
    "pobreza": "Pobreza",
    "danos": "Daños",
    "conectividad": "Conectividad",
    "fuentes": "Fuentes",
    "historico": "Histórico RUD",
}
LABELS = {
    "registered_people": "Personas registradas",
    "registered_families": "Familias registradas",
    "destroyed_dwellings": "Viviendas destruidas",
    "damaged_dwellings": "Viviendas averiadas",
    "habitable_dwellings": "Viviendas habitables",
    "uninhabitable_dwellings": "Viviendas no habitables",
    "economic_units.total": "Unidades económicas censadas",
    "dwelling_internet_exclusion": "Viviendas sin acceso a internet",
    "damage": "Observaciones de edificaciones",
    "road_barrier": "Barreras viales",
    "transportation": "Elementos de transporte",
    "area_of_interest": "Áreas de interés",
    "assessment_extent": "Áreas evaluadas",
    "destroyed": "Destruidas",
    "damaged": "Dañadas",
    "possibly_damaged": "Posiblemente dañadas",
    "unclassified": "Sin clasificación",
}
UNITS = {
    "people": "personas",
    "persons": "personas",
    "families": "familias",
    "dwellings": "viviendas",
    "economic_units": "unidades económicas",
    "percent": "%",
    "records": "registros",
}
PUBLISHERS = {
    "DANE_IPM": "DANE · Índice de Pobreza Multidimensional (IPM)",
    "RUD_CONSOLIDATED": "Registro Único de Damnificados (RUD) · consolidado",
    "RUD_ARCHIVE": "RUD · archivo histórico de terceros",
    "DANE_CENU": "DANE · Censo Económico Nacional Urbano (CENU)",
    "CNPV": "DANE · Censo Nacional de Población y Vivienda",
    "COPERNICUS": "Copernicus EMS",
}
MISSING = "Sin dato"


def safe(value, limit=100):
    if value is None or value == "":
        return MISSING
    return escape(str(value)[:limit], quote=True)


def number(value):
    if isinstance(value, bool) or value is None:
        return MISSING
    try:
        n = Decimal(str(value))
    except InvalidOperation:
        return MISSING
    if not n.is_finite() or abs(n.adjusted()) > 40:
        return MISSING
    return format(n, ",.2f").rstrip("0").rstrip(".").translate(str.maketrans(",.", ".,"))


def date_label(value):
    if not value:
        return MISSING
    try:
        dt = datetime.fromisoformat(str(value))
        return (
            dt.strftime("%d/%m/%Y")
            if len(str(value)) == 10
            else dt.isoformat(" ", timespec="seconds").replace(
                dt.date().isoformat(), dt.strftime("%d/%m/%Y")
            )
        )
    except ValueError:
        return safe(value, 40)


def source_label(row):
    name = safe(PUBLISHERS.get(row.get("source"), row.get("source")))
    url = row.get("source_url")
    if isinstance(url, str) and len(url) <= 360:
        try:
            parsed = urlsplit(url)
            if (
                parsed.scheme == "https"
                and parsed.hostname
                and not parsed.username
                and not any(c.isspace() for c in url)
            ):
                return f'<a href="{escape(url, quote=True)}">{name}</a>'
        except ValueError:
            pass
    return name


def bounded(title, sections, footer=""):
    text = title
    for part in sections:
        if len((text + part + footer).encode("utf-16-le")) // 2 > 3900:
            text += "\n\n<i>Hay más resultados. Se muestran solo los primeros grupos.</i>"
            break
        text += "\n\n" + part
    return text + footer


def format_metrics(code, topic, rows):
    title = f"<b>{TOPICS[topic]} · {CITIES[code]}</b>"
    rows = [r for r in rows if r.get("territory_code", code) == code and r.get("metric") in LABELS]
    if not rows:
        return title + "\nNo hay datos disponibles para esta consulta."
    groups = sorted(group_metrics(rows), key=lambda g: str(g[0].get("period") or ""), reverse=True)
    sections = []
    for group in groups:
        row = group[0]
        level = row.get("territory_level", "municipality")
        scope = {
            "municipality": "Municipio",
            "product": "Producto satelital",
            "census_block": "Manzana censal",
        }.get(level, "Escala sin identificar")
        if row.get("zone_id") or row.get("product_id"):
            scope += " · " + safe(row.get("zone_id") or row.get("product_id"))
        lines = [f"<b>{scope}</b> · Periodo {date_label(row.get('period'))}"]
        if len(groups) > 1 and row.get("snapshot_id"):
            lines.append("Versión <code>" + safe(row["snapshot_id"], 12) + "</code>")
        metrics = {r["metric"] for r in group}
        section = None
        for r in sorted(group, key=lambda x: list(LABELS).index(x["metric"])):
            if r["metric"] in RUD_METRICS and len(group) > 1:
                heading = "Vivienda" if r["metric"].endswith("_dwellings") else "Población"
                if heading != section:
                    lines.append(f"\n<b>{heading}</b>")
                    section = heading
            value = number(r.get("value"))
            unit = safe(UNITS.get(r.get("unit"), r.get("unit"))) if r.get("unit") else "unidad sin dato"
            lines.append(
                f"{LABELS[r['metric']]} · <b>{value}</b> {unit}"
                if value != MISSING
                else f"{LABELS[r['metric']]} · <b>{MISSING}</b>"
            )
            if r.get("denominator") is not None:
                lines.append(f"Viviendas con respuesta conocida · {number(r['denominator'])}")
        if row.get("source") in ("RUD_ARCHIVE", "RUD_CONSOLIDATED") and level == "municipality":
            absent = [LABELS[k].lower() for k in RUD_METRICS if k not in metrics]
            if absent:
                lines.append("Sin información sobre " + ", ".join(absent) + ".")
        if any(r["metric"] == "damage" for r in group) and not any(
            r["metric"] in ("destroyed", "damaged", "possibly_damaged", "unclassified") for r in group
        ):
            lines.append("Desglose por categoría no disponible.")
        lines.extend(
            ["\nFuente · " + source_label(row), "Actualización · " + date_label(row.get("source_as_of"))]
        )
        sections.append("\n".join(lines))
    note = {
        "impacto": "Registros acumulados. No indican cuántas personas recibieron ayuda.",
        "historico": "Cortes acumulados, del más reciente al más antiguo. No sumes las fechas.",
        "economia": "El censo incluye unidades económicas de distintos grados de formalidad.",
        "danos": "Las observaciones corresponden a cada producto. El área de interés no indica cobertura efectiva.",
        "conectividad": "Porcentaje entre viviendas con respuesta conocida en esta manzana.",
    }.get(topic)
    return bounded(title, sections, "\n\n<i>" + note + "</i>" if note else "")


def format_sources(code, rows, layers):
    sections = []
    for r in rows:
        period = date_label(r.get("first_period"))
        if r.get("last_period") != r.get("first_period"):
            period += " – " + date_label(r.get("last_period"))
        sections.append(
            f"<b>{source_label(r)}</b> · Municipio\nPeriodo {period}\nVersión <code>{safe(r.get('snapshot_id'), 12)}</code>"
        )
    for r in layers:
        sections.append(
            f"<b>{source_label(dict(r, source='COPERNICUS'))}</b> · {safe(LABELS.get(r.get('layer_role')))}\nProducto {safe(r.get('product_id'))} · {date_label(r.get('observed_at'))}\nVersión <code>{safe(r.get('snapshot_id'), 12)}</code>"
        )
    return bounded(
        f"<b>Fuentes · {CITIES[code]}</b>",
        sections or ["Catálogo sin datos disponibles."],
        "\n\n<i>El catálogo informa periodos y versiones. No publica la fecha de actualización.</i>",
    )


def button(label, data):
    return {"text": label, "callback_data": data}


def cities():
    return [
        [button(city, "city:" + code) for code, city in CITIES.items()],
        [button("Volver al panel", "panel")],
    ]


def topics(code):
    choices = [button(label, f"q:{code}:{key}") for key, label in TOPICS.items()]
    return [choices[i : i + 2] for i in range(0, len(choices), 2)] + [
        [button("Cambiar municipio", "cities"), button("Panel", "panel")]
    ]


def poverty(code, rows):
    title = f"<b>Pobreza multidimensional · {CITIES[code]}</b>"
    releases = {}
    domains = {"total": "Total municipal", "urban": "Urbano", "rural": "Rural"}
    for row in rows:
        if (
            row.get("territory_code") != code
            or row.get("territory_level") != "municipality"
            or row.get("source") != "DANE_IPM"
            or row.get("metric") not in IPM
            or row.get("domain") not in domains
            or row.get("unit") != "percent"
        ):
            continue
        key = tuple(
            row.get(k) for k in ("period", "snapshot_id", "group_key", "source_url", "source_as_of")
        )
        values = releases.setdefault(key, {})
        item = (row["metric"], row["domain"])
        # Even exact duplicate rows cannot be assumed to be independent observations.
        values[item] = row.get("value") if item not in values else None
    if not releases:
        return title + "\nNo hay datos municipales de pobreza disponibles para esta consulta."
    sections = []
    for (period, sid, group, url, updated), values in releases.items():
        lines = [f"<b>Datos históricos de {safe(period)}</b>"]
        if group and group != "all":
            lines.append("Grupo · " + safe(group))
        if len(releases) > 1:
            lines.append("Versión · " + safe(sid, 12))

        def percent(metric, domain, values=values):
            value = number(values.get((metric, domain)))
            return value + " %" if value != MISSING else "—"

        for domain, label in domains.items():
            lines.append(f"{label} · <b>{percent('ipm', domain)}</b>")
        lines.append("\n<b>Privaciones</b>\n<i>Total municipal · Urbano · Rural</i>")
        for metric, label in IPM.items():
            if metric != "ipm":
                lines.append(label + "\n" + " · ".join(percent(metric, d) for d in domains))
        lines.extend(
            [
                "\nFuente · " + source_label(dict(source="DANE_IPM", source_url=url)),
                "Actualización · " + date_label(updated),
            ]
        )
        sections.append("\n".join(lines))
    return bounded(
        title,
        sections,
        "\n\n<i>— indica que falta el dato. Cada columna describe su ámbito. La privación por trabajo informal no mide la tasa laboral individual.</i>",
    )


def home():
    return [
        [button("Persona u hogar", "new:hogar")],
        [button("Registrar negocio", "new:negocio")],
        [button("Reporte urgente", "new:urgente")],
        [button("Mi estado", "status"), button("Ayuda", "help")],
    ]


def panel():
    return [
        [button("Estadísticas por municipio", "cities")],
        *[
            [button(label, "choose:" + key) for key, label in pair]
            for pair in [list(TOPICS.items())[0:2], list(TOPICS.items())[2:4], list(TOPICS.items())[4:6]]
        ],
        [button("Evaluaciones de prueba", "reviews")],
        [button("Cerrar sesión", "logout")],
    ]


def choose_city(topic):
    return [
        [button(city, "q:" + code + ":" + topic) for code, city in CITIES.items()],
        [button("Volver al panel", "panel")],
    ]
