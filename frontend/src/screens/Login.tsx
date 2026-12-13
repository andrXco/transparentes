import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import { saveCredential } from "../api/session";
import type { Page } from "../navigation";

export default function Login({ go }: { go: (page: Page) => void }) {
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
            description="La validación de acceso estará disponible cuando se integre #65. Puedes proporcionar tu credencial para las operaciones institucionales disponibles."
          />
          <form
            onSubmit={(event) => {
              event.preventDefault();
              // The credential stays in this tab only; the API validates it once #65 lands.
              const credential = String(new FormData(event.currentTarget).get("credential") ?? "").trim();
              if (!credential) return;
              saveCredential("institution", credential);
              go("registry");
            }}
          >
            <Field label="Credencial institucional">
              <input type="password" name="credential" autoComplete="current-password" required />
            </Field>
            <Button type="submit" className="full-button">
              Continuar a operaciones <Icon name="arrow" />
            </Button>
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
