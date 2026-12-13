import { useState } from "react";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Report({ go }: { go: (page: Page) => void }) {
  const [sent, setSent] = useState(false);
  if (sent) {
    return (
      <>
        <PublicHeader go={go} />
        <main className="page-shell content-page narrow-page">
          <div className="success-mark">
            <Icon name="check" size={34} />
          </div>
          <PageHeading
            eyebrow="Reporte recibido"
            title="Gracias por ayudarnos a verificar"
            description="Tu reporte fue enviado para revisión institucional con la referencia REP-0186."
          />
          <Button onClick={() => go("observatory")}>
            Volver al observatorio <Icon name="arrow" />
          </Button>
        </main>
      </>
    );
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Canal de control social"
          title="Reportar una irregularidad"
          description="Cuéntanos qué información no coincide. No publiques datos personales."
        />
        <div className="two-column-layout">
          <form
            className="panel form-panel"
            onSubmit={(event) => {
              event.preventDefault();
              setSent(true);
            }}
          >
            <div className="form-grid">
              <Field label="Ciudad">
                <select>
                  <option>Pereira</option>
                  <option>Cali</option>
                  <option>Manizales</option>
                </select>
              </Field>
              <Field label="Tipo de diferencia">
                <select>
                  <option>Entrega no realizada</option>
                  <option>Cantidad diferente</option>
                  <option>Información incorrecta</option>
                </select>
              </Field>
              <Field label="Referencia del caso (opcional)" className="full-field">
                <input placeholder="Ej. TRZ-0042" />
              </Field>
              <Field label="Describe lo ocurrido" className="full-field">
                <textarea rows={5} placeholder="Incluye únicamente la información necesaria..." required />
              </Field>
            </div>
            <div className="button-row">
              <Button type="submit">
                Enviar reporte <Icon name="arrow" />
              </Button>
              <Button variant="secondary" onClick={() => go("observatory")}>
                Cancelar
              </Button>
            </div>
          </form>
          <Notice title="Protegemos tu identidad" icon="lock">
            El reporte se revisa de forma confidencial. La información pública seguirá siendo
            agregada y no mostrará datos de las personas.
          </Notice>
        </div>
      </main>
    </>
  );
}
