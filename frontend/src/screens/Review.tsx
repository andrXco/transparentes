import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Schemas } from "../api/client";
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
    if (error.status === 413) return "El archivo supera el máximo de 5 MB.";
    if (error.status === 422) return "Revisa los datos ingresados.";
    if (error.status === 503) return "El servicio no está disponible en este momento. Intenta más tarde.";
    if (error.code === "network_error") return "No se pudo conectar con el servicio. Verifica si se registró el cambio antes de reintentar.";
  }
  return "La operación no pudo completarse. Verifica el estado antes de reintentar.";
}

type ReviewAction = "duplicate" | "review_started" | "approved" | "rejected" | "claim";

export const supportStatus: Record<Schemas["Support"]["status"], string> = {
  registered: "Registrado",
  under_review: "En revisión",
  approved: "Aprobado",
  delivered: "Entregado",
  rejected: "Rechazado",
};

const eventLabel: Record<string, string> = {
  ...supportStatus,
  review_started: "Revisión iniciada",
  corrected: "Entrega corregida",
  recovery_reported: "Resultado registrado",
  receipt_confirmed: "Recepción confirmada",
};

let selectedSupportId = "";

export function selectInstitutionalSupport(id: string) {
  selectedSupportId = id;
}

export function getSelectedInstitutionalSupport() {
  return selectedSupportId;
}

export default function Review({ go }: { go: (page: Page) => void }) {
  const [action, setAction] = useState<ReviewAction>("duplicate");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [claim, setClaim] = useState<{ code: string; expires_at: string }>();
  const credential = readCredential("institution");
  const [supportId, setSupportId] = useState(selectedSupportId);
  const [detail, setDetail] = useState<Schemas["SupportDetail"]>();
  const [detailError, setDetailError] = useState("");
  const [loadingDetail, setLoadingDetail] = useState(Boolean(credential && supportId));
  const [revision, setRevision] = useState(0);
  const currentDetail = detail?.id === supportId ? detail : undefined;
  const [resolving, setResolving] = useState("");
  const [resolutionPending, setResolutionPending] = useState(false);
  const [resolutionError, setResolutionError] = useState("");

  useEffect(() => {
    if (!credential || !supportId) return;
    const controller = new AbortController();
    setLoadingDetail(true);
    setDetailError("");
    api.get("/v1/supports/{id}", {
      path: { id: supportId }, auth: "institution", signal: controller.signal,
    }).then((support) => {
      if (!controller.signal.aborted) setDetail(support);
    }).catch((failure) => {
      if (controller.signal.aborted) return;
      setDetail(undefined);
      setDetailError(institutionalError(failure));
    }).finally(() => {
      if (!controller.signal.aborted) setLoadingDetail(false);
    });
    return () => controller.abort();
  }, [credential, supportId, revision]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (!currentDetail) return;
    const form = new FormData(event.currentTarget);
    const id = action === "claim" ? currentDetail.case_id : currentDetail.id;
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
      setRevision((current) => current + 1);
    } catch (failure) {
      setError(institutionalError(failure));
    } finally {
      setPending(false);
    }
  }

  async function resolveAlert(event: FormEvent<HTMLFormElement>, alertId: string) {
    event.preventDefault();
    if (resolutionPending || !currentDetail) return;
    const reason = String(new FormData(event.currentTarget).get("resolution") ?? "").trim();
    if (!reason) {
      setResolutionError("Indica el motivo de la resolución.");
      return;
    }
    if (!window.confirm("¿Confirmas que resuelves esta alerta? La decisión queda registrada con tu motivo.")) return;
    setResolutionError("");
    setMessage("");
    setResolutionPending(true);
    try {
      const result = await api.post("/v1/supports/{id}/duplicate-alerts/{alert_id}/resolution", {
        path: { id: currentDetail.id, alert_id: alertId }, auth: "institution", body: { reason },
      });
      setResolving("");
      setMessage(result.status === "clear" ? "Alerta resuelta. El apoyo no tiene alertas pendientes." :
        "Alerta resuelta. Alertas pendientes: " + result.alerts.filter((alert) => alert.status === "pending").length + ".");
      setRevision((current) => current + 1);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 409) {
        setResolutionError("La alerta ya estaba resuelta. Se actualizó el detalle del apoyo.");
        setResolving("");
        setRevision((current) => current + 1);
      } else if (failure instanceof ApiError && failure.status === 404) {
        setResolutionError("La alerta no pertenece a este apoyo o ya no existe.");
      } else if (failure instanceof ApiError && failure.status === 503) {
        setResolutionError("La revisión de duplicidades no está disponible en este momento. Intenta más tarde.");
      } else {
        setResolutionError(institutionalError(failure));
      }
    } finally {
      setResolutionPending(false);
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
            <form onSubmit={(event) => {
              event.preventDefault();
              setSupportId(String(new FormData(event.currentTarget).get("supportId")).trim().toLowerCase());
              setClaim(undefined);
              setMessage("");
              setError("");
              setRevision((current) => current + 1);
            }}>
              <fieldset disabled={!credential || pending || loadingDetail}>
                <Field label="ID del apoyo">
                  <input name="supportId" defaultValue={supportId} pattern={uuidPattern} required />
                </Field>
                <Button type="submit" variant="secondary">Consultar apoyo</Button>
              </fieldset>
            </form>
            {loadingDetail && <p role="status">Cargando el detalle del apoyo…</p>}
            {detailError && <p role="alert">{detailError}</p>}
            {currentDetail && <div className="my-4 space-y-3">
              <h3 className="break-all">{currentDetail.support_type}</h3>
              <p className="break-all">Caso {currentDetail.case_id}</p>
              <p>Ciudad {currentDetail.municipality} · {supportStatus[currentDetail.status]}</p>
              <h3>Historial del apoyo</h3>
              <ul>
                {currentDetail.events.map((record) => <li key={record.id} className="break-all">
                  {new Date(record.occurred_at).toLocaleString("es-CO")} · {eventLabel[record.type] ?? record.type}
                  {record.amount_cop != null && <> · {record.amount_cop.toLocaleString("es-CO")} COP</>}
                  {record.reason && <> · {record.reason}</>}
                </li>)}
              </ul>
              <h3>Alertas de duplicidad ({currentDetail.open_alerts} abiertas)</h3>
              {currentDetail.alerts.length === 0 && <p>Sin alertas.</p>}
              <ul>
                {currentDetail.alerts.map((alert) => <li key={alert.alert_id} className="break-all">
                  {alert.status === "pending" ? "Pendiente" : "Resuelta"} · {alert.kind} · Ciudad {alert.candidate_municipality} · Programa {alert.candidate_program_id}
                  {alert.status === "pending" && resolving !== alert.alert_id && (
                    <div className="button-row"><Button variant="secondary" onClick={() => {
                      if (resolutionPending) return;
                      setResolving(alert.alert_id);
                      setResolutionError("");
                    }}>Resolver alerta</Button></div>
                  )}
                  {alert.status === "pending" && resolving === alert.alert_id && (
                    <form onSubmit={(event) => resolveAlert(event, alert.alert_id)}>
                      <fieldset disabled={resolutionPending}>
                        <Field label="Motivo de la resolución">
                          <textarea name="resolution" rows={3} minLength={1} maxLength={500} required />
                        </Field>
                        <div className="button-row">
                          <Button type="submit">{resolutionPending ? "Registrando…" : "Confirmar resolución"}</Button>
                          <Button variant="secondary" onClick={() => { setResolving(""); setResolutionError(""); }}>Cancelar</Button>
                        </div>
                      </fieldset>
                    </form>
                  )}
                </li>)}
              </ul>
              {resolutionError && <p role="alert">{resolutionError}</p>}
            </div>}
            <form onSubmit={submit} onChange={() => { setClaim(undefined); setMessage(""); setError(""); }}>
              <fieldset disabled={pending || loadingDetail || !credential || !currentDetail}>
                <Field label="Operación">
                  <select value={action} onChange={(event) => setAction(event.target.value as ReviewAction)}>
                    <option value="duplicate">Comprobar duplicidades</option>
                    <option value="review_started">Iniciar revisión</option>
                    <option value="approved">Aprobar apoyo</option>
                    <option value="rejected">Rechazar apoyo</option>
                    <option value="claim">Emitir código de registro asistido</option>
                  </select>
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
            <div className="button-row"><Button variant="secondary" onClick={() => {
              selectInstitutionalSupport(currentDetail?.id ?? "");
              go("delivery");
            }}>Registrar entrega <Icon name="arrow" /></Button></div>
          </section>
          <div className="side-stack">
            <Notice title="Revisar antes de decidir" icon="alert">Una coincidencia requiere revisión y puede corresponder a una necesidad complementaria.</Notice>
            <Notice title="En implementación" icon="alert">La consulta de integridad (#69) y la asignación de casos a funcionarios (#89) estarán disponibles cuando se integren.</Notice>
          </div>
        </div>
      </main>
    </>
  );
}
