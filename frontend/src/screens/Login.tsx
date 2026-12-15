import { useState, type FormEvent } from "react";
import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import { api } from "../api/client";
import { clearSession, saveCredential } from "../api/session";
import type { Page } from "../navigation";
import { institutionalError } from "./Review";

export default function Login({ go }: { go: (page: Page) => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const credential = String(new FormData(event.currentTarget).get("credential") ?? "").trim();
    if (!credential) {
      setError("Ingresa la credencial institucional.");
      return;
    }
    setPending(true);
    setError("");
    try {
      saveCredential("institution", credential);
      await api.get("/v1/supports", { auth: "institution", query: { limit: 1 } });
      go("registry");
    } catch (failure) {
      clearSession();
      setError(institutionalError(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="login-page">
        <section className="login-panel">
          <div className="login-icon">
            <Icon name="lock" size={25} />
          </div>
          <PageHeading
            eyebrow="Equipo autorizado"
            title="Acceso institucional"
            description="Ingresa con la credencial de tu entidad."
          />
          <form onSubmit={submit}>
            <fieldset disabled={pending}>
            <Field label="Credencial institucional">
              <input type="password" name="credential" autoComplete="current-password" required />
            </Field>
            <Button type="submit" className="full-button">
              {pending ? "Validando…" : "Continuar a operaciones"} <Icon name="arrow" />
            </Button>
            </fieldset>
            {error && <p role="alert">{error}</p>}
          </form>
          <a className="inline-link login-help" href="mailto:soporte@traza.gov.co">
            ¿Problemas para ingresar?
          </a>
        </section>
        <aside className="login-aside">
          <img src="/assets/traza/logo-dark.svg" alt="traza." />
          <h2>Decisiones con respaldo, entregas con evidencia.</h2>
          <p>Un espacio para conciliar apoyos y mantener la información conectada.</p>
        </aside>
      </main>
    </>
  );
}
