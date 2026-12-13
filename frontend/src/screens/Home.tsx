import { Icon, Button, Stat, PublicHeader } from "../components/ui";
import type { Page } from "../navigation";
import { formatCop, formatCount, formatDay, totals } from "./observatory/model";
import { usePublicData } from "./observatory/usePublicData";

export default function Home({ go }: { go: (page: Page) => void }) {
  const state = usePublicData();
  const summary = state.status === "ready" ? state.data.summary : undefined;
  const total = summary ? totals(summary.cells) : undefined;
  const pending = state.status === "loading" ? "…" : "—";
  return (
    <>
      <PublicHeader go={go} />
      <main>
        <section className="home-query">
          <div className="query-shell">
            <h1>¿Cómo va tu solicitud?</h1>
            <p>Ingresa la referencia que recibiste al completar el registro.</p>
            <form
              className="query-form"
              onSubmit={(event) => {
                event.preventDefault();
                sessionStorage.setItem("traza-identity-verified", "true");
                go("passport");
              }}
            >
              <div className="query-fields">
                <label>
                  <span>Número de solicitud</span>
                  <input defaultValue="TRZ-0042" required />
                </label>
                <label>
                  <span>Número de cédula</span>
                  <input inputMode="numeric" placeholder="Ingresa tu cédula" required />
                </label>
              </div>
              <button type="submit">
                Consultar estado <Icon name="arrow" />
              </button>
            </form>
          </div>
        </section>

        <section className="impact-section page-shell">
          <div className="section-heading-row">
            <div>
              <span className="section-eyebrow">Resultados públicos</span>
              <h2>Tres ciudades, un avance visible</h2>
              <p>
                {summary?.simulated === false
                  ? "Entregas publicadas por las ciudades del piloto."
                  : "Datos ficticios de demostración de las ciudades del piloto."}
              </p>
            </div>
            <Button variant="secondary" onClick={() => go("observatory")}>
              Ver observatorio <Icon name="arrow" />
            </Button>
          </div>
          <div className="impact-layout">
            <div className="impact-stats">
              <Stat value={total ? formatCount(total.count) : pending} label="Entregas publicadas" />
              <Stat value={total ? formatCount(total.municipalities) : pending} label="Ciudades con datos" />
              <Stat value={total ? formatCop(total.amount) : pending} label="Monto entregado" />
              <div className="impact-progress" aria-live="polite">
                <div>
                  <span>{summary?.simulated ? "Datos ficticios · corte" : "Corte de los datos"}</span>
                  <strong>{summary ? formatDay(summary.cutoff_at) : pending}</strong>
                </div>
                <p>
                  {state.status === "error"
                    ? "No pudimos cargar los datos públicos. Inténtalo de nuevo más tarde."
                    : summary
                      ? `Fuente: ${summary.source}. Solo se publican las cifras que protegen la privacidad de las personas.`
                      : "Cargando los datos públicos…"}
                </p>
              </div>
            </div>
            <figure className="colombia-map">
              <figcaption>
                <div>
                  <span>Presencia territorial</span>
                  <strong>Colombia</strong>
                </div>
                <small>
                  {total
                    ? `${total.municipalities} ${total.municipalities === 1 ? "ciudad" : "ciudades"} con datos`
                    : "Ciudades del piloto"}
                </small>
              </figcaption>
              <svg
                aria-label="Mapa ilustrado de Colombia con Cali, Pereira y Manizales destacadas"
                role="img"
                viewBox="0 0 430 520"
              >
                <path
                  className="map-shape"
                  d="M176 22 229 39 254 69 289 85 310 122 343 138 337 180 363 215 341 245 349 281 320 304 314 345 286 363 275 404 246 427 229 484 194 499 174 465 146 444 145 404 122 381 128 344 99 319 111 282 89 246 102 213 86 180 114 154 109 119 142 98 148 61Z"
                />
                <path className="map-river" d="M235 81c-31 61-20 103-51 151-24 37-25 81-18 129" />
                <g className="map-location map-manizales">
                  <circle cx="145" cy="235" r="15" />
                  <circle cx="145" cy="235" r="5" />
                  <path d="M159 229h77" />
                  <text x="168" y="221">Manizales</text>
                  <text className="map-value" x="168" y="243">30 entregas</text>
                </g>
                <g className="map-location map-pereira">
                  <circle cx="137" cy="258" r="15" />
                  <circle cx="137" cy="258" r="5" />
                  <path d="M151 263h98" />
                  <text x="163" y="279">Pereira · 42 entregas</text>
                </g>
                <g className="map-location map-cali">
                  <circle cx="124" cy="299" r="15" />
                  <circle cx="124" cy="299" r="5" />
                  <path d="M138 304h91" />
                  <text x="150" y="320">Cali · 54 entregas</text>
                </g>
              </svg>
              <p>Información agregada. Sin datos personales.</p>
            </figure>
          </div>
          <div className="request-banner">
            <img src="/assets/traza/hero-artesana.png" alt="" />
            <div>
              <span>¿Aún no tienes una referencia?</span>
              <h3>Cuéntanos qué necesitas.</h3>
            </div>
            <Button onClick={() => go("request")}>
              Solicitar apoyo <Icon name="arrow" />
            </Button>
          </div>
        </section>
      </main>
    </>
  );
}
