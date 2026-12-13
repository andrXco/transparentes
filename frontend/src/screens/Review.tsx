import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Review({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <button className="back-link" onClick={() => go("registry")}>
          <Icon name="back" /> Volver al registro
        </button>
        <PageHeading
          eyebrow="Pereira · Registro asistido · Venta ambulante"
          title="Revisar solicitud TRZ-0042"
          description="Compara la necesidad actual con los apoyos previos antes de decidir."
        />
        <div className="two-column-layout review-layout">
          <section className="panel">
            <div className="status-line">
              <span className="status-review">
                <Icon name="alert" size={15} /> Revisión humana
              </span>
            </div>
            <h2 className="support-title">Conciliar apoyos previos</h2>
            <dl className="detail-list">
              <div>
                <dt>Necesidad actual</dt>
                <dd>Herramientas de trabajo</dd>
              </div>
              <div>
                <dt>Monto solicitado</dt>
                <dd>$2.500.000 COP</dd>
              </div>
              <div>
                <dt>Apoyo previo</dt>
                <dd>Ayuda alimentaria</dd>
              </div>
              <div>
                <dt>Resultado</dt>
                <dd>Apoyo complementario</dd>
              </div>
            </dl>
            <Field label="Justificación">
              <textarea
                rows={3}
                defaultValue="El kit permite retomar la actividad comercial y no duplica el apoyo anterior."
              />
            </Field>
            <div className="button-row">
              <Button onClick={() => go("delivery")}>
                Asignar y registrar entrega <Icon name="arrow" />
              </Button>
              <Button variant="secondary" onClick={() => go("registry")}>
                Enviar a revisión adicional
              </Button>
            </div>
          </section>
          <Notice title="Revisar antes de decidir" icon="alert">
            Compara el tipo, el periodo y el origen del apoyo. Una coincidencia requiere revisión y
            puede corresponder a una necesidad complementaria.
          </Notice>
        </div>
      </main>
    </>
  );
}
