import { useState, type FormEvent } from "react";
import { Icon, Button, Field, Stat, PublicHeader, PageHeading, Notice } from "../components/ui";
import type { Page } from "../navigation";
import {
  ALL, NO_FILTERS, applyFilters, barWidth, filterOptions, formatCop, formatCount, formatCutoff,
  formatDay, formatIndicator, groupBy, levelLabel, municipalityLabel, periodLabel, supportTypeLabel,
  totals, type Filters,
} from "./observatory/model";
import { usePublicData, type PublicData } from "./observatory/usePublicData";

const ERRORS: Record<string, string> = {
  unavailable: "La proyección pública no está disponible en este momento.",
  network_error: "No pudimos conectar con el servidor.",
};

export function DataProvenance({ summary }: { summary: PublicData["summary"] }) {
  return (
    <p className="data-provenance">
      {summary.simulated && <span className="data-badge">Datos ficticios de demostración</span>}
      <span>
        Fuente: {summary.source} · Corte: {formatCutoff(summary.cutoff_at)}
      </span>
    </p>
  );
}

function Territories({ data, codes }: { data: PublicData; codes: string[] }) {
  if (codes.length === 0) return null;
  return (
    <section className="territory-section">
      <div className="panel-heading">
        <div>
          <span>Contexto territorial</span>
          <h2>Indicadores oficiales de cada ciudad</h2>
        </div>
        <small>Cada indicador conserva su nivel geográfico, periodo y fuente</small>
      </div>
      {data.territoriesFailed && (
        <p className="territory-warning" role="status">
          No pudimos cargar el contexto territorial de todas las ciudades.
        </p>
      )}
      <div className="territory-grid">
        {codes.map((code) => (
          <article className="panel territory-card" key={code}>
            <h3>{municipalityLabel(code, data.names)}</h3>
            {(data.territories.get(code) ?? []).length === 0 ? (
              <p className="territory-empty">Sin indicadores publicados.</p>
            ) : (
              <ul>
                {data.territories.get(code)!.map((item) => (
                  <li key={`${item.geography_code}-${item.indicator}-${item.period}`}>
                    <div>
                      <span>{item.indicator}</span>
                      <strong>{formatIndicator(item)}</strong>
                    </div>
                    <small>
                      {levelLabel(item.geography_level)}: {item.geography_name} ·{" "}
                      {periodLabel(item.period, item.period_type)}
                      {item.simulated && " · Dato ficticio"}
                    </small>
                    <small>
                      <a href={item.dataset_url} target="_blank" rel="noopener noreferrer">
                        {item.provider}
                      </a>{" "}
                      · corte de la fuente {formatDay(item.source_as_of)}
                    </small>
                  </li>
                ))}
              </ul>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}

function Dashboard({ data, go }: { data: PublicData; go: (page: Page) => void }) {
  const [draft, setDraft] = useState<Filters>(NO_FILTERS);
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const options = filterOptions(data.summary.cells, data.names);
  const cells = applyFilters(data.summary.cells, filters);
  const total = totals(cells);
  const byCity = groupBy(cells, (cell) => cell.municipality, (code) => municipalityLabel(code, data.names));
  const byType = groupBy(cells, (cell) => cell.support_type, supportTypeLabel);
  const maxCity = Math.max(0, ...byCity.map((group) => group.count));
  const codes =
    filters.municipality !== ALL ? [filters.municipality] : options.municipalities.map((option) => option.value);

  const apply = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
  };
  const choose = (key: keyof Filters) => (event: { target: { value: string } }) =>
    setDraft({ ...draft, [key]: event.target.value });

  return (
    <>
      <DataProvenance summary={data.summary} />
      <form className="filter-panel" onSubmit={apply}>
        <Field label="Ciudad">
          <select value={draft.municipality} onChange={choose("municipality")}>
            <option value={ALL}>Todas</option>
            {options.municipalities.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </Field>
        <Field label="Tipo de apoyo">
          <select value={draft.supportType} onChange={choose("supportType")}>
            <option value={ALL}>Todos</option>
            {options.supportTypes.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </Field>
        <Field label="Periodo">
          <select value={draft.period} onChange={choose("period")}>
            <option value={ALL}>Todos</option>
            {options.periods.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </Field>
        <Button type="submit">Aplicar filtros</Button>
      </form>
      <div className="stats-grid" aria-live="polite">
        <Stat value={formatCount(total.count)} label="Entregas publicadas" />
        <Stat value={formatCop(total.amount)} label="Monto entregado" tone="navy" />
        <Stat value={formatCount(total.municipalities)} label="Ciudades visibles" tone="lime" />
      </div>
      {cells.length === 0 ? (
        <section className="panel empty-table" role="status">
          No hay datos publicados para esta combinación. Puede que no haya entregas o que no alcancen el
          mínimo de privacidad; el observatorio no distingue entre ambos casos.
        </section>
      ) : (
        <div className="dashboard-grid">
          <section className="panel chart-panel">
            <div className="panel-heading">
              <div>
                <span>Distribución territorial</span>
                <h2>Entregas publicadas por ciudad</h2>
              </div>
              <small>{formatCount(total.count)} en total</small>
            </div>
            {byCity.map((group) => (
              <div className="bar-row" key={group.key}>
                <span>{group.label}</span>
                <div>
                  <i style={{ width: `${barWidth(group.count, maxCity)}%` }} />
                </div>
                <strong>{formatCount(group.count)}</strong>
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
            {byType.map((group) => (
              <div key={group.key}>
                <span>{group.label}</span>
                <strong>
                  {formatCount(group.count)} {group.count === 1 ? "entrega" : "entregas"} · {formatCop(group.amount)}
                </strong>
              </div>
            ))}
            <Button variant="secondary" onClick={() => go("report")}>
              Reportar irregularidad <Icon name="arrow" />
            </Button>
          </section>
        </div>
      )}
      <div className="observatory-notice">
        <Notice title="Cifras protegidas por privacidad" icon="lock">
          Solo se publican las combinaciones de ciudad, tipo de apoyo y mes con suficientes entregas y comercios
          distintos para no identificar a nadie (regla D6). Las demás no aparecen y no se pueden deducir: los
          totales suman únicamente las cifras publicadas.
        </Notice>
      </div>
      <Territories data={data} codes={codes} />
    </>
  );
}

export default function Observatory({ go }: { go: (page: Page) => void }) {
  const state = usePublicData();

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Información pública agregada"
          title="Observatorio público"
          description="Consulta qué apoyos se entregaron, cuánto, cuándo y dónde."
        />
        {state.status === "loading" && (
          <section className="panel empty-table" role="status" aria-live="polite">
            Cargando los datos públicos…
          </section>
        )}
        {state.status === "error" && (
          <section className="panel empty-table observatory-error" role="alert">
            <p>{ERRORS[state.code] ?? "No pudimos cargar los datos públicos."}</p>
            <Button variant="secondary" onClick={state.retry}>
              Reintentar
            </Button>
          </section>
        )}
        {state.status === "ready" && <Dashboard data={state.data} go={go} />}
      </main>
    </>
  );
}
