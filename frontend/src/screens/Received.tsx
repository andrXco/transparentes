import { Icon, Button, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Received({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page narrow-page">
        <div className="success-mark">
          <Icon name="check" size={34} />
        </div>
        <PageHeading
          eyebrow="Solicitud registrada"
          title="Recibimos tu solicitud"
          description="Guarda esta referencia para consultar el avance de tu caso."
        />
        <div className="reference-card">
          <span>Tu referencia privada</span>
          <strong>TRZ-0042</strong>
          <p>Pereira · Venta ambulante · Kit de trabajo</p>
        </div>
        <div className="steps-panel">
          <h2>¿Qué sigue ahora?</h2>
          <div className="mini-steps">
            <div className="is-complete">
              <span>
                <Icon name="check" size={15} />
              </span>
              <div>
                <strong>Solicitud registrada</strong>
                <p>Tu información fue recibida correctamente.</p>
              </div>
            </div>
            <div>
              <span>2</span>
              <div>
                <strong>Revisión institucional</strong>
                <p>El equipo validará la necesidad y apoyos previos.</p>
              </div>
            </div>
            <div>
              <span>3</span>
              <div>
                <strong>Asignación y entrega</strong>
                <p>Podrás revisar la evidencia y confirmar la recepción.</p>
              </div>
            </div>
          </div>
        </div>
        <div className="button-row centered-buttons">
          <Button onClick={() => go("passport")}>
            Ver mi pasaporte <Icon name="arrow" />
          </Button>
          <Button variant="secondary" onClick={() => go("home")}>
            Volver al inicio
          </Button>
        </div>
      </main>
    </>
  );
}
