import { useState } from "react";
import { Icon, Button, Field, Stat, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Observatory({ go }: { go: (page: Page) => void }) {
  const [city, setCity] = useState("Todas");
  const totals =
    city === "Todas"
      ? ["420", "126", "3"]
      : city === "Cali"
        ? ["168", "54", "1"]
        : city === "Pereira"
          ? ["142", "42", "1"]
          : ["110", "30", "1"];

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Información pública agregada"
          title="Observatorio público"
          description="Consulta qué apoyos se entregaron, cuánto, cuándo y dónde."
        />
        <section className="filter-panel">
          <Field label="Ciudad">
            <select value={city} onChange={(event) => setCity(event.target.value)}>
              <option>Todas</option>
              <option>Cali</option>
              <option>Pereira</option>
              <option>Manizales</option>
            </select>
          </Field>
          <Field label="Tipo de apoyo">
            <select>
              <option>Todos</option>
              <option>Kits de reactivación</option>
              <option>Herramientas</option>
            </select>
          </Field>
          <Field label="Periodo">
            <select>
              <option>Diciembre 2026</option>
              <option>Noviembre 2026</option>
            </select>
          </Field>
          <Button>Aplicar filtros</Button>
        </section>
        <div className="stats-grid">
          <Stat value={totals[0]} label="Solicitudes registradas" />
          <Stat value={totals[1]} label="Entregas confirmadas" />
          <Stat value={totals[2]} label="Ciudades visibles" />
        </div>
        <div className="dashboard-grid">
          <section className="panel chart-panel">
            <div className="panel-heading">
              <div>
                <span>Distribución territorial</span>
                <h2>Entregas confirmadas por ciudad</h2>
              </div>
              <small>126 en total</small>
            </div>
            {[
              ["Cali", 54, 100],
              ["Pereira", 42, 78],
              ["Manizales", 30, 56],
            ].map(([name, value, width]) => (
              <div className="bar-row" key={name}>
                <span>{name}</span>
                <div>
                  <i style={{ width: `${width}%` }} />
                </div>
                <strong>{value}</strong>
              </div>
            ))}
          </section>
          <section className="panel support-types">
            <div className="panel-heading">
              <div>
                <span>Detalle</span>
                <h2>Tipos de apoyo</h2>
              </div>
            </div>
            <div>
              <span>Kits de reactivación</span>
              <strong>84 entregas</strong>
            </div>
            <div>
              <span>Herramientas</span>
              <strong>42 entregas</strong>
            </div>
            <Button variant="secondary" onClick={() => go("report")}>
              Reportar irregularidad <Icon name="arrow" />
            </Button>
          </section>
        </div>
      </main>
    </>
  );
}
