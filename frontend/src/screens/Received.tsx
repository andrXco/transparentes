import { Icon, Button, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export default function Received({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page narrow-page">
        <div className="identity-icon">
          <Icon name="lock" size={26} />
        </div>
        <PageHeading
          title="Solicitud de apoyo no disponible"
          description="Cuando se habilite el envío de solicitudes, podrás ver aquí tu referencia y los siguientes pasos."
        />
        <div className="button-row centered-buttons">
          <Button onClick={() => go("request")}>
            Ir al registro <Icon name="arrow" />
          </Button>
          <Button variant="secondary" onClick={() => go("home")}>
            Volver al inicio
          </Button>
        </div>
      </main>
    </>
  );
}
