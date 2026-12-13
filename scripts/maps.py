"""Build our own offline, unlabelled cartography from the OSM extracts."""
import json
from collections import defaultdict
from pathlib import Path

from shapely import LineString, MultiLineString, box, line_merge

from scripts.fetch_maps import CACHE, CENTERS

FRAME = box(0, 0, 1160, 820)
OUT = Path("web/assets")
ROADS = {
    "tertiary": "local", "primary": "avenue", "secondary": "avenue",
    "motorway": "route", "trunk": "route", "trunk_link": "avenue", "primary_link": "avenue"
}
COLORS = {
    "green": "#caddc5", "park": "#c4dfc1", "lake": "#8cc9e3",
    "stream": "#a2d6e6", "river": "#83c7df",
    "street": "#fff", "local": "#fff", "avenue": "#fff", "route": "#fffdf6",
}
WIDTHS = {"street": 1.8, "local": 2.5, "avenue": 4, "route": 6, "stream": 1.8, "river": 5.5}


def xy(city, lat, lon):
    origin_lat, origin_lon = CENTERS[city]
    return round(580 + (lon - origin_lon)*10000), round(410 - (lat - origin_lat)*10000)


def category(tags):
    if "highway" in tags:
        return ROADS.get(tags["highway"], "street")
    if "waterway" in tags:
        return "river" if tags["waterway"] == "river" else "stream"
    if tags.get("natural") == "water":
        return "lake"
    return "park" if "leisure" in tags else "green"


def svg_path(coords):
    points = []
    for x, y in coords:
        p = (round(x), round(y))
        if not points or p != points[-1]:
            points.append(p)
    if len(points) < 2:
        return ""
    return "M" + " ".join(f"{x} {y}" for x, y in points)


def build(city):
    source = json.loads((CACHE / f"{city}.json").read_text())
    paths = defaultdict(list)
    for way in source["elements"]:
        kind = category(way["tags"])
        coords = []
        for p in [*way["geometry"], None]:
            if p:
                coords.append(xy(city, p["lat"], p["lon"]))
                continue
            if len(coords) > 1:
                line = LineString(coords)
                if line.length > (3 if kind == "street" else 0):
                    if kind in WIDTHS:
                        segment = line.intersection(FRAME)
                        if segment.geom_type == "MultiLineString":
                            paths[kind].extend(segment.geoms)
                        elif segment.geom_type == "LineString" and not segment.is_empty:
                            paths[kind].append(segment)
                    elif line.is_closed:
                        paths[kind].append(line)
            coords = []

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 820">',
           f'<title>© OpenStreetMap contributors · ODbL 1.0 · {source["osm3s"]["timestamp_osm_base"]}</title>',
           '<rect width="1160" height="820" fill="#e8ede9"/>']
    for kind,color in COLORS.items():
        parts = paths[kind]
        if not parts:
            continue
        if kind in WIDTHS:
            merged = line_merge(MultiLineString(parts))
            parts = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
        d = "".join(svg_path(it.simplify(1.3, preserve_topology=False).coords) for it in parts)
        if kind in WIDTHS:
            width = WIDTHS[kind]
            svg.append(f'<path id="{kind}" d="{d}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
        else:
            svg.append(f'<path d="{d}" fill="{color}"/>')
    svg.append("</svg>")
    path = OUT / f"{city}.svg"
    path.write_text("".join(svg))
    print(city, path.stat().st_size)


if __name__ == "__main__":
    for code in CENTERS:
        build(code)
