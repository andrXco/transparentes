import { Icon, Button, Stat, PublicHeader } from "../components/ui";
import type { Page } from "../navigation";
import { formatCop, formatCount, formatDay, totals } from "./observatory/model";
import { usePublicData } from "./observatory/usePublicData";
import ColombiaMap from "./home/ColombiaMap";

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
              <ColombiaMap />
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
