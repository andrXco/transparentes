import { useState } from "react";
import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Passport({ go }: { go: (page: Page) => void }) {
  const [verified, setVerified] = useState(
    () => sessionStorage.getItem("traza-identity-verified") === "true",
  );
  const [confirmed, setConfirmed] = useState(false);
  const [showAct, setShowAct] = useState(false);
  const downloadAct = () => {
    const content = [
      "ACTA DE ENTREGA · TRAZA",
      "Referencia: TRZ-0042",
      "Documento de la persona receptora: C.C. •••• 5610",
      "Apoyo entregado: Kit de reactivación",
      "Cantidad: 1 kit",
      "Lugar y fecha: Pereira · 12 dic. 2026",
      `Estado: ${confirmed ? "Recepción confirmada" : "Pendiente de confirmación"}`,
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([content], { type: "text/plain;charset=utf-8" }));
    link.download = "acta-entrega-TRZ-0042.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  };

  if (!verified) {
    return (
      <>
        <PublicHeader go={go} />
        <main className="page-shell content-page identity-page">
          <div className="identity-icon">
            <Icon name="lock" size={26} />
          </div>
          <PageHeading
            eyebrow="Verificación de identidad"
            title="Antes de consultar"
            description="Ingresa la referencia de la solicitud y la cédula registrada para acceder al caso."
          />
          <form
            className="panel identity-form"
            onSubmit={(event) => {
              event.preventDefault();
              sessionStorage.setItem("traza-identity-verified", "true");
              setVerified(true);
            }}
          >
            <Field label="Número de solicitud">
              <input defaultValue="TRZ-0042" required />
            </Field>
            <Field label="Número de cédula">
              <input inputMode="numeric" placeholder="Ingresa tu cédula" required />
            </Field>
            <Button type="submit" className="full-button">
              Verificar y consultar <Icon name="arrow" />
            </Button>
          </form>
        </main>
      </>
    );
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Referencia verificada · TRZ-0042"
          title="Mi pasaporte de apoyo"
          description="Consulta el avance, revisa la evidencia y confirma la recepción."
        />
        {confirmed && (
          <div className="inline-success">
            <Icon name="check" /> Recepción confirmada. El observatorio ya refleja esta actualización.
          </div>
        )}
        <div className="two-column-layout passport-layout">
          <section className="panel">
            <div className="status-line">
              <span className={confirmed ? "status-confirmed" : "status-pending"}>
                {confirmed ? "Entrega confirmada" : "Entrega reportada"}
              </span>
              <span>1 kit</span>
            </div>
            <h2 className="support-title">Kit de reactivación</h2>
            <dl className="detail-list">
              <div>
                <dt>Cantidad</dt>
                <dd>1 kit</dd>
              </div>
              <div>
                <dt>Lugar y fecha</dt>
                <dd>Pereira · 12 dic. 2026</dd>
              </div>
              <div>
                <dt>Comprobante</dt>
                <dd>
                  <button className="inline-link" onClick={() => setShowAct(!showAct)}>
                    {showAct ? "Ocultar acta" : "Ver acta de entrega"}
                  </button>
                </dd>
              </div>
            </dl>
            <div className="button-row">
              <Button onClick={() => setConfirmed(true)} className={confirmed ? "button-disabled" : ""}>
                <Icon name="check" /> {confirmed ? "Recepción confirmada" : "Confirmar recepción"}
              </Button>
              <Button variant="secondary" onClick={() => go("report")}>
                Reportar diferencia
              </Button>
            </div>
          </section>
          <section className="panel">
            <h2>Historial del caso</h2>
            <div className="timeline">
              {[
                ["Solicitud registrada", "10 dic. · 8:42 a. m."],
                ["Apoyo asignado", "11 dic. · 3:15 p. m."],
                ["Entrega reportada", "12 dic. · 11:20 a. m."],
                [confirmed ? "Recepción confirmada" : "Pendiente de tu confirmación", "Estado actual"],
              ].map(([title, date], index) => (
                <div className={index < 3 || confirmed ? "timeline-complete" : ""} key={title}>
                  <span>{index < 3 || confirmed ? <Icon name="check" size={13} /> : index + 1}</span>
                  <div>
                    <strong>{title}</strong>
                    <small>{date}</small>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
        {showAct && (
          <section className="delivery-act" aria-label="Acta de entrega">
            <div className="act-stamp">
              <img src="/assets/traza/mark.svg" alt="" />
              <span>TRZ</span>
            </div>
            <div className="act-content">
              <div className="act-heading">
                <div>
                  <span>Documento de soporte</span>
                  <h2>Acta de entrega</h2>
                </div>
                <strong>TRZ-0042</strong>
              </div>
              <dl className="act-details">
                <div>
                  <dt>Persona receptora</dt>
                  <dd>C.C. •••• 5610</dd>
                </div>
                <div>
                  <dt>Apoyo entregado</dt>
                  <dd>Kit de reactivación · 1 unidad</dd>
                </div>
                <div>
                  <dt>Lugar y fecha</dt>
                  <dd>Pereira · 12 de diciembre de 2026</dd>
                </div>
                <div>
                  <dt>Responsable institucional</dt>
                  <dd>Laura Gómez · Secretaría de Desarrollo</dd>
                </div>
              </dl>
              <div className="act-signatures">
                <div>
                  <span>LG</span>
                  <strong>Firma institucional</strong>
                  <small>Registrada digitalmente</small>
                </div>
                <div className={confirmed ? "is-signed" : ""}>
                  <span>{confirmed ? "MR" : "—"}</span>
                  <strong>Confirmación de recepción</strong>
                  <small>{confirmed ? "Confirmada por la beneficiaria" : "Pendiente"}</small>
                </div>
              </div>
              <div className="button-row">
                <Button onClick={downloadAct}>
                  Descargar acta <Icon name="arrow" />
                </Button>
                <Button variant="secondary" onClick={() => setShowAct(false)}>
                  Cerrar
                </Button>
              </div>
            </div>
          </section>
        )}
      </main>
    </>
  );
}
