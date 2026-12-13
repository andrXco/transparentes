"""Download a bounded set of public OSM ways. No buildings, people or businesses."""
import json
from pathlib import Path

import httpx

from app.catalog import CENTERS

CACHE = Path(".local/osm")
WIDTH = 0.116
HEIGHT = 0.082


def fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    for code, (lat, lon) in CENTERS.items():
        path = CACHE / f"{code}.json"
        if path.exists():
            continue
        box = f"{lat-HEIGHT/2:.5f},{lon-WIDTH/2:.5f},{lat+HEIGHT/2:.5f},{lon+WIDTH/2:.5f}"
        query = f"""[out:json][timeout:90][bbox:{box}];
        (
        way[highway~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|primary_link|trunk_link)$"];
        way[waterway~"^(river|canal|stream)$"];
        way[natural~"^(water|wood|scrub|grassland)$"];
        way[landuse~"^(forest|grass|meadow|recreation_ground|village_green)$"];
        way[leisure~"^(park|garden|nature_reserve)$"];
        );
        out geom({box});"""
        res = httpx.get("https://overpass-api.de/api/interpreter", params={"data": query},
                        headers={"User-Agent": "Transparentes-Colombia/0.1 (GovTech offline maps)"},
                        timeout=120, follow_redirects=True)
        res.raise_for_status()
        body = res.json()
        if "remark" in body or not body.get("elements"):
            raise ValueError(body.get("remark", "empty result"))
        path.write_text(json.dumps(body))
        print(code, len(body["elements"]), "ways", flush=True)


if __name__ == "__main__":
    fetch()
