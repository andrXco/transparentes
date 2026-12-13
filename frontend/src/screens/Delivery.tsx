import { useState } from "react";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Delivery({ go }: { go: (page: Page) => void }) {
  const [saved, setSaved] = useState(false);
  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <button className="back-link" onClick={() => go("registry")}>
          <Icon name="back" /> Volver al registro
        </button>
        <PageHeading
          eyebrow="Caso TRZ-0042 · Kit de reactivación asignado"
          title="Registrar entrega"
          description="Deja evidencia de qué se entregó, cuándo y dónde."
        />
        {saved && (
          <div className="inline-success">
            <Icon name="check" /> Entrega guardada. El comerciante ya puede verla en su pasaporte.
          </div>
        )}
        <div className="two-column-layout">
          <form
            className="panel form-panel"
            onSubmit={(event) => {
              event.preventDefault();
              setSaved(true);
            }}
          >
            <div className="panel-title">
              <span>04</span>
              <div>
                <h2>Evidencia de entrega</h2>
                <p>Este registro actualizará el pasaporte privado.</p>
              </div>
            </div>
            <div className="form-grid">
              <Field label="Qué se entregó">
                <input defaultValue="Kit de reactivación" required />
              </Field>
              <Field label="Cantidad">
                <input defaultValue="1 kit" required />
              </Field>
              <Field label="Fecha">
                <input type="date" defaultValue="2026-12-12" required />
              </Field>
              <Field label="Lugar">
                <input defaultValue="Pereira" required />
              </Field>
              <Field label="Comprobante" className="full-field">
                <label className="upload-field">
                  <Icon name="upload" />
                  <span>Adjuntar acta o evidencia</span>
                  <input type="file" />
                </label>
              </Field>
            </div>
            <div className="button-row">
              <Button type="submit">
                <Icon name="check" /> {saved ? "Entrega guardada" : "Guardar entrega"}
              </Button>
              <Button variant="secondary" onClick={() => go("registry")}>
                Volver al registro
              </Button>
            </div>
          </form>
          <div className="side-stack">
            <Notice title="Confirmación del comerciante" icon="check">
              El registro aparecerá en la consulta privada del caso. La confirmación de recepción
              alimentará el tablero público agregado.
            </Notice>
            <div className="flow-preview">
              <span>Actualización conectada</span>
              <div>
                <strong>Gobierno</strong>
                <Icon name="arrow" />
                <strong>Pasaporte</strong>
                <Icon name="arrow" />
                <strong>Observatorio</strong>
              </div>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}
