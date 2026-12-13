"""Closed demo vocabulary. These are illustrative activities and policies."""
from dataclasses import dataclass

import h3

CITIES = {"76001": "Cali", "66001": "Pereira", "17001": "Manizales"}
CENTERS = {"76001": (3.439, -76.512), "66001": (4.806, -75.704), "17001": (5.058, -75.495)}
SECTORS = {
    "food": "Alimentos",
    "health": "Salud e higiene",
    "services": "Servicios productivos",
}
# Illustrative CIIU classes for the three example activities, not sector crosswalks.
ACTIVITIES = {
    "food": ("4711", "Tienda de alimentos"),
    "health": ("4773", "Artículos de higiene"),
    "services": ("9522", "Taller de reparación"),
}
ORGS = {"city": "Red Municipal", "fund": "Fondo Semilla", "network": "Alianza Vecinal"}
LOSSES = {"stock": "Inventario", "tools": "Equipos y herramientas", "space": "Punto de venta"}
CHANNELS = {"goods": "En especie", "cash": "Efectivo en ventanilla", "transfer": "Transferencia"}
EVIDENCE = {"assisted": "Relato asistido", "witness": "Testimonio comunitario", "visit": "Visita de campo"}
# A single example episode. A different incident must have a different scope.
EPISODE = "CO-2026-08-10-demo"
BUDGET = 2_000_000_000
WEIGHTS = {"damage": 30, "vulnerability": 30, "criticality": 25, "unmet": 15}
SCORES = {"assisted": 15, "witness": 45, "visit": 85}
# Neighbourhood names locate illustrative survey cells, not administrative boundaries.
# x,y in a 1160 x 820 cartographic frame. Class 0 has inadequate overlap.
AREAS = {
    "76001": [
        ("Siloé", 139, 580, 4), ("Alameda", 299, 496, 3), ("San Nicolás", 458, 337, 4),
        ("El Calvario", 422, 414, 4), ("Obrero", 509, 408, 3), ("Sucre", 545, 331, 2),
        ("San Pedro", 371, 343, 2), ("San Antonio", 248, 425, 1), ("El Peñón", 233, 277, 1),
        ("Granada", 320, 272, 2), ("Versalles", 407, 266, 1), ("Porvenir", 581, 254, 3),
        ("Las Delicias", 668, 249, 2), ("Chapinero", 632, 325, 1), ("El Rodeo", 770, 391, 4),
        ("Nueva Floresta", 719, 320, 3), ("Aguablanca", 683, 397, 3), ("Saavedra Galindo", 596, 402, 2),
        ("Santa Elena", 473, 485, 4), ("Junín", 386, 491, 3), ("La Esperanza", 560, 479, 2),
        ("El Jardín", 647, 473, 0), ("Mariano Ramos", 698, 545, 3), ("El Vallado", 785, 539, 4),
        ("República de Israel", 611, 550, 2), ("Cristóbal Colón", 524, 556, 1),
        ("Tequendama", 263, 573, 0), ("El Lido", 204, 505, 2), ("El Poblado", 857, 385, 3),
        ("El Diamante", 821, 462, 2), ("Manuela Beltrán", 908, 456, 1)
    ],
    "66001": [
        ("Centro", 593, 324, 4), ("San Judas", 522, 475, 3), ("La Libertad", 679, 318, 4),
        ("El Lago", 507, 329, 3), ("Cuba", 263, 491, 4), ("Boston", 608, 470, 2),
        ("Pinares", 694, 464, 1), ("La Circunvalar", 730, 389, 2), ("Álamos", 644, 394, 1),
        ("Corocito", 766, 313, 2), ("Otún", 629, 248, 3), ("Río Otún", 542, 253, 2),
        ("San Andrés", 456, 259, 1), ("Libertadores", 420, 334, 0), ("Maraya", 385, 410, 3),
        ("La Rebeca", 816, 383, 2), ("Olaya Herrera", 557, 399, 1), ("San Nicolás", 471, 405, 2),
        ("El Plumón", 298, 415, 3), ("San Joaquín", 227, 566, 2), ("El Dorado", 349, 485, 4),
        ("Sector occidental", 212, 420, 0), ("La Isla", 435, 480, 2), ("El Poblado", 486, 551, 3),
        ("El Rocío", 572, 545, 1), ("La Julita", 658, 540, 2), ("Providencia", 780, 459, 3),
    ],
    "17001": [
        ("Galería", 318, 241, 4), ("Centro", 368, 311, 3), ("La Enea", 915, 571, 4),
        ("San José", 404, 236, 4), ("La Asunción", 576, 225, 3), ("Chipre", 232, 246, 2),
        ("Los Agustinos", 282, 316, 2), ("Fundadores", 454, 306, 3), ("Las Delicias", 490, 230, 1),
        ("Campohermoso", 247, 391, 2), ("Estambul", 297, 462, 0), ("Ladera centro-sur", 434, 527, 3),
        ("El Carmen", 333, 386, 4), ("Fátima", 505, 376, 2), ("Vélez", 419, 381, 1),
        ("La Leonora", 627, 295, 3), ("Belén", 541, 301, 1), ("Palogrande", 591, 371, 2),
        ("La Estrella", 677, 366, 1), ("Cable", 713, 290, 2), ("Milán", 763, 360, 1),
        ("Baja Suiza", 799, 285, 3), ("La Sultana", 849, 355, 4), ("Malhabar", 556, 446, 3),
        ("Aranjuez", 642, 441, 2), ("Lusitania", 778, 506, 0), ("La Toscana", 748, 215, 2),
    ],
}


@dataclass(frozen=True)
class Zone:
    id: str
    name: str
    city: str
    level: int

    @property
    def geojson(self):
        ring = [[round(lon, 6), round(lat, 6)] for lat, lon in h3.cell_to_boundary(self.id)]
        return {"type": "Polygon", "coordinates": [[*ring, ring[0]]]}


def _zones():
    for city, areas in AREAS.items():
        lat, lon = CENTERS[city]
        for name, x, y, level in areas:
            key = h3.latlng_to_cell(lat + (410 - y) / 10000, lon + (x - 580) / 10000, 8)
            yield Zone(key, name, city, level)


ZONES = {z.id: z for z in _zones()}
if len(ZONES) != sum(map(len, AREAS.values())):
    raise ValueError("Two catalogue entries refer to the same H3 cell")


def catalog():
    return {
        "cities": CITIES, "sectors": SECTORS, "orgs": ORGS, "losses": LOSSES,
        "channels": CHANNELS, "centers": CENTERS, "weights": WEIGHTS, "evidence": EVIDENCE,
        "scores": SCORES, "episode": EPISODE, "budget": BUDGET, "synthetic": True,
        "zones": [{
            "id": z.id, "name": z.name, "city": z.city, "geometry": z.geojson,
        } for z in ZONES.values()],
    }
