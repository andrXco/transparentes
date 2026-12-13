import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, type ApiErrorCode, type Schemas } from "../api/client";
import { readCredential } from "../api/session";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";
import { getSelectedInstitutionalSupport, institutionalError, uuidPattern } from "./Review";

type DeliveryType = Extract<Schemas["EventInput"]["type"], "delivered" | "corrected" | "recovery_reported">;
const labels: Record<DeliveryType, string> = {
  delivered: "Entrega",
  corrected: "Corrección",
  recovery_reported: "Resultado",
};

type Evidence = Schemas["DeliveryEvidence"] & { supportId: string; eventId: string };
const MAX_EVIDENCE_BYTES = 5_242_880;
const evidenceTypes = ["application/pdf", "image/jpeg", "image/png"];
const extensions: Record<Schemas["DeliveryEvidence"]["media_type"], string> = {
  "application/pdf": "pdf",
  "image/jpeg": "jpg",
  "image/png": "png",
};

// The typed client only sends JSON. Upload (multipart) and download (binary) use the same
// rules here: same origin, institutional bearer from sessionStorage and the error envelope.
async function evidenceRequest(url: string, init: RequestInit): Promise<Response> {
  const credential = readCredential("institution");
  if (!credential) throw new ApiError(401, "missing_credential");
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: { Authorization: `Bearer ${credential}` },
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, "network_error");
  }
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => undefined);
    const code = (payload as { error?: { code?: ApiErrorCode } } | undefined)?.error?.code;
    throw new ApiError(response.status, code ?? "unexpected_response");
  }
  return response;
}

function evidencePath(supportId: string, eventId: string): string {
  return `/v1/supports/${encodeURIComponent(supportId)}/events/${encodeURIComponent(eventId)}/evidence`;
}

function evidenceError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 413) return "El archivo supera el máximo de 5 MB.";
    if (error.status === 409) return "Solo se puede adjuntar evidencia a un evento de entrega o de corrección.";
    if (error.status === 404) return "No se encontró el apoyo o el evento indicado para esta entidad.";
    if (error.status === 422) return "El archivo debe ser un PDF, JPG o PNG válido y no estar vacío.";
    if (error.status === 503) return "El archivo no está disponible o no coincide con su huella SHA-256. No se entregó.";
  }
  return institutionalError(error);
}

function formatBytes(size: number): string {
  return size < 1024 * 1024 ? `${Math.max(1, Math.round(size / 1024))} KB` : `${(size / 1024 / 1024).toFixed(1)} MB`;
}

function EvidencePanel({ supportId, eventId, credential }: { supportId: string; eventId: string; credential: boolean }) {
  const [targetEvent, setTargetEvent] = useState(eventId);
  const [file, setFile] = useState<File>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [uploaded, setUploaded] = useState<Evidence[]>([]);
  const input = useRef<HTMLInputElement>(null);
  const [lastEventId, setLastEventId] = useState(eventId);
  if (eventId !== lastEventId) {
    setLastEventId(eventId);
    if (eventId) setTargetEvent(eventId);
  }

  function choose(selected: File | undefined) {
    setError("");
    setFile(undefined);
    if (!selected) return;
    if (selected.size === 0) setError("El archivo está vacío.");
    else if (selected.size > MAX_EVIDENCE_BYTES) setError("El archivo supera el máximo de 5 MB.");
    else if (selected.type && !evidenceTypes.includes(selected.type)) setError("Adjunta un PDF, JPG o PNG.");
    else setFile(selected);
  }

  function openPicker(event: KeyboardEvent<HTMLLabelElement>) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      input.current?.click();
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || !file) return;
    const target = targetEvent.trim().toLowerCase();
    if (!new RegExp(`^${uuidPattern}$`).test(supportId) || !new RegExp(`^${uuidPattern}$`).test(target)) {
      setError("Indica el ID del apoyo y el del evento de entrega o corrección.");
      return;
    }
    if (!window.confirm(`¿Confirmas que adjuntas «${file.name}» como evidencia del evento ${target}?`)) return;
    setPending(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await evidenceRequest(evidencePath(supportId, target), { method: "POST", body: form });
      const saved = await response.json() as Schemas["DeliveryEvidence"];
      setUploaded((current) => [
        { ...saved, supportId, eventId: target },
        ...current.filter((item) => item.evidence_id !== saved.evidence_id),
      ]);
      setFile(undefined);
      if (input.current) input.current.value = "";
    } catch (failure) {
      setError(evidenceError(failure));
    } finally {
      setPending(false);
    }
  }

  async function download(item: Evidence) {
    setError("");
    try {
      const response = await evidenceRequest(
        `${evidencePath(item.supportId, item.eventId)}/${encodeURIComponent(item.evidence_id)}`, { method: "GET" },
      );
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `evidencia-${item.sha256.slice(0, 12)}.${extensions[item.media_type]}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) {
      setError(evidenceError(failure));
    }
  }

  return (
    <form className="panel form-panel" onSubmit={upload}>
      <div className="panel-title"><span>05</span><div><h2>Comprobante</h2><p>PDF, JPG o PNG de hasta 5 MB. Se guarda con su huella SHA-256.</p></div></div>
      <fieldset disabled={pending || !credential}>
        <div className="form-grid">
          <Field label="ID del evento de entrega o corrección" className="full-field">
            <input required pattern={uuidPattern} value={targetEvent} onChange={(event) => { setTargetEvent(event.target.value); setError(""); }} />
          </Field>
          <Field label="Archivo" className="full-field">
            <label className="upload-field" role="button" tabIndex={0} onKeyDown={openPicker}>
              <Icon name="upload" /> {file ? `${file.name} · ${formatBytes(file.size)}` : "Selecciona un PDF, JPG o PNG"}
              <input ref={input} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                onChange={(event) => choose(event.target.files?.[0])} />
            </label>
          </Field>
        </div>
        <div className="button-row"><Button type="submit"><Icon name="upload" /> {pending ? "Adjuntando…" : "Adjuntar evidencia"}</Button></div>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {uploaded.length > 0 && <ul aria-label="Evidencias adjuntadas en esta sesión">
        {uploaded.map((item) => <li key={item.evidence_id}>
          <span role="status"><Icon name="check" /> Evidencia guardada · {extensions[item.media_type].toUpperCase()} · {formatBytes(item.size_bytes)} · SHA-256 <span className="break-all">{item.sha256}</span></span>
          <div className="button-row"><Button variant="secondary" onClick={() => { void download(item); }}>Descargar</Button></div>
        </li>)}
      </ul>}
      <p>El detalle del apoyo todavía no lista evidencias anteriores: solo se pueden descargar las adjuntadas en esta sesión.</p>
    </form>
  );
}

export default function Delivery({ go }: { go: (page: Page) => void }) {
  const [id, setId] = useState(getSelectedInstitutionalSupport);
  const [type, setType] = useState<DeliveryType>("delivered");
  const [pending, setPending] = useState(false);
  const [saved, setSaved] = useState<Schemas["InstitutionEvent"]>();
  const [error, setError] = useState("");
  const credential = readCredential("institution");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    setError("");
    const form = new FormData(event.currentTarget);
    const date = new Date(String(form.get("date")));
    if (!Number.isFinite(date.getTime())) {
      setError("Indica una fecha y hora válidas.");
      return;
    }
    const body: Schemas["EventInput"] = { type, occurred_at: date.toISOString() };
    if (type !== "recovery_reported") {
      const amount = Number(form.get("amount"));
      if (!Number.isSafeInteger(amount) || amount < 0) {
        setError("Indica un monto entero en pesos colombianos.");
        return;
      }
      body.amount_cop = amount;
    }
    if (type === "corrected") {
      body.reason = String(form.get("reason")).trim();
      if (!body.reason) {
        setError("Indica el motivo de la corrección.");
        return;
      }
      body.corrects_event_id = String(form.get("corrects"));
    }
    if (type === "recovery_reported") {
      const result = form.get("result");
      if (result !== "reactivated" && result !== "not_reactivated" && result !== "unknown") return;
      body.recovery_result = result;
    }
    if (!window.confirm("¿Confirmas que quieres guardar este evento en el caso?")) return;
    setPending(true);
    setSaved(undefined);
    try {
      setSaved(await api.post("/v1/supports/{id}/events", { path: { id }, body, auth: "institution" }));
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
        <PageHeading eyebrow="Espacio institucional" title="Registrar entrega"
          description="Registra la entrega, una corrección o el resultado del apoyo." />
        {error && <p role="alert">{error}</p>}
        {saved && <div className="inline-success" role="status"><Icon name="check" /> {labels[type]} registrada. Evento {saved.id}.</div>}
        <div className="two-column-layout">
          <form className="panel form-panel" onSubmit={submit}>
            <div className="panel-title"><span>04</span><div><h2>Evidencia de entrega</h2><p>Este registro actualizará el pasaporte privado.</p></div></div>
            <fieldset disabled={pending || !credential}>
              <div className="form-grid">
                <Field label="ID del apoyo" className="full-field">
                  <input required pattern={uuidPattern} value={id} onChange={(event) => { setId(event.target.value); setSaved(undefined); }} />
                </Field>
                <Field label="Operación">
                  <select value={type} onChange={(event) => { setType(event.target.value as DeliveryType); setSaved(undefined); }}>
                    {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                </Field>
                <Field label="Fecha y hora local"><input name="date" type="datetime-local" required /></Field>
                {type !== "recovery_reported" && (
                  <Field label="Monto (COP)"><input name="amount" type="number" min="0" max={Number.MAX_SAFE_INTEGER} step="1" required /></Field>
                )}
                {type === "corrected" && (
                  <>
                    <Field label="ID del último evento de entrega o corrección"><input name="corrects" required pattern={uuidPattern} /></Field>
                    <Field label="Motivo" className="full-field"><textarea name="reason" required maxLength={300} rows={3} /></Field>
                  </>
                )}
                {type === "recovery_reported" && (
                  <Field label="Resultado">
                    <select name="result"><option value="reactivated">Reactivado</option><option value="not_reactivated">Sin reactivación</option><option value="unknown">Desconocido</option></select>
                  </Field>
                )}
              </div>
              <div className="button-row"><Button type="submit"><Icon name="check" /> {pending ? "Guardando…" : "Guardar evento"}</Button></div>
            </fieldset>
            {!credential && <Button onClick={() => go("login")}>Ingresar credencial institucional</Button>}
          </form>
          <EvidencePanel supportId={id.trim().toLowerCase()} credential={Boolean(credential)}
            eventId={saved && (saved.type === "delivered" || saved.type === "corrected") ? saved.id : ""} />
          <div className="side-stack">
            <Notice title="Confirmación del comerciante" icon="check">El registro aparecerá en la consulta privada del caso.</Notice>
            <Notice title="En implementación" icon="alert">La consulta de integridad (#69) estará disponible cuando se integre.</Notice>
          </div>
        </div>
      </main>
    </>
  );
}
