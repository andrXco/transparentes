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
                aria-label="Mapa de Colombia con Cali, Pereira y Manizales destacadas"
                role="img"
                viewBox="0 0 430 520"
              >
                <text className="map-sea" x="62" y="40">Mar Caribe</text>
                <text className="map-sea" transform="translate(30 250) rotate(-80)">Océano Pacífico</text>
                <path
                  className="map-shape"
                  d="M246 9 256 28 232 43 209 71 203 107 212 110 224 137 223 161 238 173 272 172 302 199 314 200 371 197 361 224 367 269 377 281 361 299 383 331 379 347 301 351 320 365 295 367 295 388 314 416 298 509 275 497 295 466 254 455 209 457 188 421 152 389 128 380 104 371 74 371 50 356 31 338 38 311 59 305 71 284 80 266 74 251 76 218 71 197 59 167 76 143 75 123 92 142 94 127 110 101 128 100 130 71 146 55 170 46 197 44 209 37 230 23Z"
                />
                <path className="map-river" d="M104 326 119 296 137 266 154 227 176 173 164 131 154 104 151 56" />
                <path className="map-river" d="M98 311 104 280 118 239 125 203 137 158 154 125" />
                <g className="map-location map-manizales">
                  <circle cx="130" cy="231" r="6.5" />
                  <circle cx="130" cy="231" r="2.8" />
                  <path d="M137 226 166 206H236" />
                  <text x="170" y="200">Manizales</text>
                  <text className="map-value" x="170" y="221">30 entregas</text>
                </g>
                <g className="map-location map-pereira">
                  <circle cx="125" cy="240" r="6.5" />
                  <circle cx="125" cy="240" r="2.8" />
                  <path d="M135 241H252" />
                  <text x="170" y="258">Pereira · 42 entregas</text>
                </g>
                <g className="map-location map-cali">
                  <circle cx="100" cy="280" r="6.5" />
                  <circle cx="100" cy="280" r="2.8" />
                  <path d="M109 284 140 298H240" />
                  <text x="150" y="315">Cali · 54 entregas</text>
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
