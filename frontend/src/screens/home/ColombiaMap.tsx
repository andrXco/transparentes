import { useState } from "react";
import { geoMercator, geoPath, type ExtendedFeature } from "d3-geo";
import colombia from "./colombia.geo.json";

// Mainland outline from Natural Earth 1:50m (world-atlas 2), projected with d3-geo.
const outline = colombia as ExtendedFeature;

const WIDTH = 430;
const HEIGHT = 520;
const projection = geoMercator().fitExtent(
  [
    [24, 16],
    [WIDTH - 24, HEIGHT - 16],
  ],
  outline,
);
const shape = geoPath(projection)(outline) ?? "";

type City = {
  id: "manizales" | "pereira" | "cali";
  name: string;
  deliveries: number;
  coordinates: [number, number];
  labelOffset: number;
};

const CITIES: City[] = [
  { id: "manizales", name: "Manizales", deliveries: 30, coordinates: [-75.517, 5.07], labelOffset: -34 },
  { id: "pereira", name: "Pereira", deliveries: 42, coordinates: [-75.696, 4.813], labelOffset: 2 },
  { id: "cali", name: "Cali", deliveries: 54, coordinates: [-76.532, 3.452], labelOffset: 40 },
];

const placed = CITIES.map((city) => {
  const [x, y] = projection(city.coordinates) ?? [0, 0];
  return { ...city, x, y };
});
const labelX = Math.max(...placed.map((city) => city.x)) + 64;

export default function ColombiaMap() {
  const [active, setActive] = useState<City["id"] | null>(null);
  return (
    <svg
      aria-label="Mapa de Colombia con Cali, Pereira y Manizales destacadas"
      className={active ? "has-active" : undefined}
      role="img"
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
    >
      <path className="map-shape" d={shape} />
      {placed.map((city) => {
        const labelY = city.y + city.labelOffset;
        return (
          <g
            key={city.id}
            className={`map-location${active === city.id ? " is-active" : ""}`}
            tabIndex={0}
            aria-label={`${city.name}: ${city.deliveries} entregas`}
            onMouseEnter={() => setActive(city.id)}
            onMouseLeave={() => setActive(null)}
            onFocus={() => setActive(city.id)}
            onBlur={() => setActive(null)}
          >
            <title>{`${city.name} · ${city.deliveries} entregas`}</title>
            <path
              className="map-leader"
              d={`M${city.x} ${city.y} L${labelX - 22} ${labelY} H${labelX - 6}`}
            />
            <circle className="map-halo" cx={city.x} cy={city.y} r="7" />
            <circle className="map-dot" cx={city.x} cy={city.y} r="3" />
            <text className="map-name" x={labelX} y={labelY + 1}>
              {city.name}
            </text>
            <text className="map-value" x={labelX} y={labelY + 16}>
              {city.deliveries} entregas
            </text>
          </g>
        );
      })}
    </svg>
  );
}
