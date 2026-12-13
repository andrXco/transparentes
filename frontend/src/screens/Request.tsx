import { type FormEvent } from "react";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Request({ go }: { go: (page: Page) => void }) {
  const submit = (event: FormEvent) => {
    event.preventDefault();
    go("received");
  };

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Paso 1 de 2"
          title="Solicitar apoyo"
          description="Cuéntanos qué necesitas para volver a trabajar."
        />
        <div className="two-column-layout">
          <form className="panel form-panel" onSubmit={submit}>
            <div className="panel-title">
              <span>01</span>
              <div>
                <h2>Tu actividad y necesidad</h2>
                <p>Completa los datos principales de tu solicitud.</p>
              </div>
            </div>
            <div className="form-grid">
              <Field label="Número de cédula">
                <input defaultValue="1.088.245.610" inputMode="numeric" required />
              </Field>
              <Field label="Teléfono de contacto">
                <input defaultValue="310 555 0184" inputMode="tel" type="tel" required />
              </Field>
              <Field label="Ciudad">
                <select defaultValue="Pereira">
                  <option>Pereira</option>
                  <option>Manizales</option>
                  <option>Cali</option>
                </select>
              </Field>
              <Field label="Actividad económica">
                <select defaultValue="Venta ambulante">
                  <option>Venta ambulante</option>
                  <option>Servicios personales</option>
                  <option>Producción artesanal</option>
                </select>
              </Field>
              <Field label="Dirección de residencia" className="full-field">
                <input defaultValue="Carrera 8 # 24-16, barrio Cuba" required />
              </Field>
              <Field label="Punto habitual de trabajo" className="full-field">
                <input
                  defaultValue="Sector Plaza de Bolívar, costado de la carrera 7"
                  required
                />
              </Field>
              <Field label="¿Qué necesitas para retomar tu actividad?">
                <input defaultValue="Reponer herramientas de trabajo" required />
              </Field>
              <Field label="Monto solicitado (COP)">
                <input
                  aria-label="Monto solicitado en pesos colombianos"
                  defaultValue="2.500.000"
                  inputMode="numeric"
                  required
                />
              </Field>
              <Field label="Apoyos que ya recibiste">
                <input defaultValue="Ayuda alimentaria" />
              </Field>
            </div>
            <label className="check-field">
              <input type="checkbox" defaultChecked required />
              <span>
                Acepto el tratamiento de mis datos para gestionar esta solicitud. Mi información
                personal no será publicada.
              </span>
            </label>
            <div className="button-row">
              <Button type="submit">
                Enviar solicitud <Icon name="arrow" />
              </Button>
              <Button variant="secondary" onClick={() => go("home")}>
                Volver al inicio
              </Button>
            </div>
          </form>
          <div className="side-stack">
            <Notice title="¿Necesitas ayuda?" icon="eye">
              Puedes registrar tu solicitud con atención asistida. Este formulario muestra un
              ejemplo del proceso completo.
            </Notice>
            <div className="privacy-card">
              <Icon name="lock" />
              <div>
                <strong>Tu caso es privado</strong>
                <p>El observatorio solo presenta cifras agregadas y nunca datos personales.</p>
              </div>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}
