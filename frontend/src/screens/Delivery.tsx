import { useState, type FormEvent } from "react";
import { api, type Schemas } from "../api/client";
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
                <Field label="Comprobante" className="full-field">
                  <span className="upload-field"><Icon name="upload" /> Adjunto pendiente de decisión (#81)</span>
                </Field>
              </div>
              <div className="button-row"><Button type="submit"><Icon name="check" /> {pending ? "Guardando…" : "Guardar evento"}</Button></div>
            </fieldset>
            {!credential && <Button onClick={() => go("login")}>Ingresar credencial institucional</Button>}
          </form>
          <div className="side-stack">
            <Notice title="Confirmación del comerciante" icon="check">El registro aparecerá en la consulta privada del caso.</Notice>
            <Notice title="Integridad no disponible" icon="alert">La consulta estará disponible cuando se integre #69.</Notice>
          </div>
        </div>
      </main>
    </>
  );
}
