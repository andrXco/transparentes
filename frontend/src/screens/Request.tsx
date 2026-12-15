import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api/client";
import { saveCredential } from "../api/session";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import {
  caseKey,
  demoIdentity,
  DemoDocumentInput,
  DocumentTypeFields,
  signOutMerchant,
} from "./Passport";
import type { Page } from "../navigation";

export default function Request({ go }: { go: (page: Page) => void }) {
  const [pending, setPending] = useState(false);
  const [credential, setCredential] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || credential) return;
    const form = event.currentTarget;
    setPending(true);
    setError("");
    try {
      const registration = await api.post("/v1/merchants", {
        body: demoIdentity(new FormData(form)),
      });
      saveCredential("merchant", registration.access_token);
      sessionStorage.removeItem(caseKey);
      form.reset();
      setCredential(registration.access_token);
    } catch (failure) {
      setError(
        failure instanceof ApiError && failure.status === 409
          ? "Ya existe un registro para esos datos. Si tienes una credencial, úsala para consultar."
          : failure instanceof ApiError && failure.status === 422
            ? "Revisa el país, el tipo y el número del documento ficticio."
            : "El registro no está disponible en este momento. Inténtalo de nuevo.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          title="Solicitar apoyo"
          description="Puedes registrar una identidad ficticia del piloto. La solicitud de apoyo aún no está disponible."
        />
        <div className="two-column-layout">
          <form className="panel form-panel" onSubmit={submit} aria-busy={pending}>
            <div className="panel-title">
              <span>01</span>
              <div>
                <h2>Registro del comerciante</h2>
                <p>Usa los datos de prueba del piloto.</p>
              </div>
            </div>
            {credential ? (
              <>
                <div className="inline-success" role="status">
                  <Icon name="check" /> Registro completado.
                </div>
                <Field label="Tu credencial">
                  <input value={credential} readOnly aria-describedby="credential-note" />
                </Field>
                <p id="credential-note">
                  Guárdala en un lugar seguro. Se muestra una sola vez y la necesitarás para
                  consultar en otra sesión.
                </p>
              </>
            ) : (
              <>
                <div className="form-grid">
                  <Field label="Documento ficticio">
                    <DemoDocumentInput />
                  </Field>
                  <DocumentTypeFields />
                </div>
                {error && <p role="alert">{error}</p>}
                <button type="submit" className="app-button app-button-primary" disabled={pending}>
                  {pending ? "Registrando…" : "Registrar comerciante"} <Icon name="arrow" />
                </button>
              </>
            )}
            <div className="button-row">
              {credential && (
                <Button variant="secondary" onClick={() => signOutMerchant(go)}>
                  Cerrar sesión
                </Button>
              )}
              <Button variant="secondary" onClick={() => go("home")}>
                Volver al inicio
              </Button>
            </div>
          </form>
          <div className="side-stack">
            <Notice title="Solicitud de apoyo no disponible" icon="eye">
              El registro del comerciante está habilitado. La caracterización y el envío de
              solicitudes se habilitarán más adelante.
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
