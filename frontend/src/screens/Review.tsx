import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api/client";
import { readCredential } from "../api/session";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export const uuidPattern = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";

export function institutionalError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return "Credencial institucional ausente o inválida. Vuelve al acceso institucional.";
    if (error.status === 403) return "La credencial no tiene permiso para esta operación.";
    if (error.status === 404) return "No se encontró el recurso solicitado.";
    if (error.code === "duplicate_review_required") return "La entrega requiere resolver primero las alertas de duplicidad del apoyo.";
    if (error.code === "invalid_transition") return "El estado actual del apoyo o el evento indicado no permite esta operación.";
    if (error.status === 422) return "Revisa los datos ingresados.";
    if (error.code === "network_error") return "No se pudo conectar con el servicio. Verifica si se registró el cambio antes de reintentar.";
  }
  return "La operación no pudo completarse. Verifica el estado antes de reintentar.";
}

type ReviewAction = "duplicate" | "review_started" | "approved" | "rejected" | "claim";

export default function Review({ go }: { go: (page: Page) => void }) {
  const [action, setAction] = useState<ReviewAction>("duplicate");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [claim, setClaim] = useState<{ code: string; expires_at: string }>();
  const credential = readCredential("institution");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = new FormData(event.currentTarget);
    const id = String(form.get("id"));
    const reason = String(form.get("reason") ?? "").trim();
    if (action !== "duplicate" && !window.confirm("¿Confirmas esta operación para el caso indicado?")) return;
    setMessage("");
    setClaim(undefined);
    setError("");
    setPending(true);
    try {
      if (action === "duplicate") {
        const result = await api.post("/v1/supports/{id}/duplicate-check", { path: { id }, auth: "institution", body: undefined });
        setMessage(result.status === "clear" ? "Comprobación completada sin revisión pendiente." :
          "Se requiere revisión. Alertas pendientes: " + result.alerts.filter((alert) => alert.status === "pending").length + ".");
      } else if (action === "claim") {
        setClaim(await api.post("/v1/supports/{case_id}/merchant-claim", { path: { case_id: id }, auth: "institution", body: undefined }));
      } else {
        await api.post("/v1/supports/{id}/events", {
          path: { id }, auth: "institution",
          body: { type: action, occurred_at: new Date().toISOString(), ...(reason ? { reason } : {}) },
        });
        setMessage("Evento de revisión registrado.");
      }
    } catch (failure) {
      setError(institutionalError(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <button className="back-link" onClick={() => go("registry")}><Icon name="back" /> Volver al registro</button>
        <PageHeading eyebrow="Espacio institucional" title="Revisar solicitud"
          description="Comprueba posibles duplicidades antes de decidir sobre el apoyo." />
        <div className="two-column-layout review-layout">
          <section className="panel">
            <div className="status-line"><span className="status-review"><Icon name="alert" size={15} /> Revisión humana</span></div>
            <h2 className="support-title">Conciliar apoyos previos</h2>
            <p>El detalle y el historial del caso estarán disponibles cuando se integre #65.</p>
            <form onSubmit={submit} onChange={() => { setClaim(undefined); setMessage(""); setError(""); }}>
              <fieldset disabled={pending || !credential}>
                <Field label="Operación">
                  <select value={action} onChange={(event) => setAction(event.target.value as ReviewAction)}>
                    <option value="duplicate">Comprobar duplicidades</option>
                    <option value="review_started">Iniciar revisión</option>
                    <option value="approved">Aprobar apoyo</option>
                    <option value="rejected">Rechazar apoyo</option>
                    <option value="claim">Emitir código de registro asistido</option>
                  </select>
                </Field>
                <Field label={action === "claim" ? "ID del caso" : "ID del apoyo"}>
                  <input key={action === "claim" ? "case" : "support"} name="id" pattern={uuidPattern} required />
                </Field>
                {action !== "duplicate" && action !== "claim" && (
                  <Field label="Justificación"><textarea name="reason" rows={3} maxLength={300} /></Field>
                )}
                <div className="button-row"><Button type="submit">{pending ? "Procesando…" : "Ejecutar operación"}</Button></div>
              </fieldset>
            </form>
            {!credential && <Button onClick={() => go("login")}>Ingresar credencial institucional</Button>}
            {error && <p role="alert">{error}</p>}
            {message && <p role="status">{message}</p>}
            {claim && <p role="status">Entrega al titular el código de un solo uso <strong>{claim.code}</strong>. Vence el {new Date(claim.expires_at).toLocaleString("es-CO")}.</p>}
            <div className="button-row"><Button variant="secondary" onClick={() => go("delivery")}>Registrar entrega <Icon name="arrow" /></Button></div>
          </section>
          <div className="side-stack">
            <Notice title="Revisar antes de decidir" icon="alert">Una coincidencia requiere revisión y puede corresponder a una necesidad complementaria.</Notice>
            <Notice title="Operaciones no disponibles" icon="alert">La resolución de alertas depende de #66 y la consulta de integridad depende de #69.</Notice>
          </div>
        </div>
      </main>
    </>
  );
}
