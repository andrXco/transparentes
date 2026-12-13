import { useState, type FormEvent } from "react";
import { ApiError, api } from "../api/client";
import { Icon, Button, Field, Notice, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

const MUNICIPALITIES = [
  { code: "66001", name: "Pereira" },
  { code: "76001", name: "Cali" },
  { code: "17001", name: "Manizales" },
] as const;

const REPORT_CATEGORIES = [
  { value: "diferencia_en_cifras", label: "Diferencia en las cifras" },
  { value: "entrega_no_realizada", label: "Entrega no realizada" },
  { value: "cantidad_diferente", label: "Cantidad diferente" },
  { value: "informacion_incorrecta", label: "Información incorrecta" },
] as const;

type Municipality = (typeof MUNICIPALITIES)[number]["code"];

const initialForm = {
  municipality: "" as Municipality | "",
  category: "",
  caseReference: "",
  description: "",
};

function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "No pudimos enviar el reporte. Inténtalo de nuevo.";
  }

  if (error.status === 429) {
    return "Por ahora no podemos recibir más reportes. Inténtalo de nuevo más tarde.";
  }
  if (error.status === 422) {
    return "Revisa la ciudad, el tipo de diferencia y la descripción del reporte.";
  }
  if (error.status === 401 || error.status === 404) {
    return "No pudimos procesar el reporte. Revisa los datos e inténtalo de nuevo.";
  }
  if (error.code === "network_error") {
    return "No pudimos conectar con el servicio. Revisa tu conexión e inténtalo de nuevo.";
  }
  return "No pudimos enviar el reporte. Inténtalo de nuevo.";
}

export default function Report({ go }: { go: (page: Page) => void }) {
  const [form, setForm] = useState(initialForm);
  const [receiptId, setReceiptId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const updateForm = (field: keyof typeof initialForm, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
    setMessage(null);
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const description = form.description.trim();
    const caseReference = form.caseReference.trim();
    if (!form.municipality) {
      setMessage("Selecciona la ciudad relacionada con el reporte.");
      return;
    }
    if (!form.category) {
      setMessage("Selecciona el tipo de diferencia.");
      return;
    }
    if (!description) {
      setMessage("Describe lo ocurrido para poder enviar el reporte.");
      return;
    }
    if (description.length > 1000) {
      setMessage("La descripción debe tener máximo 1000 caracteres.");
      return;
    }
    if (caseReference.length > 64) {
      setMessage("La referencia del caso debe tener máximo 64 caracteres.");
      return;
    }

    setSubmitting(true);
    setMessage(null);
    try {
      const result = await api.post("/v1/reports", {
        body: {
          municipality: form.municipality,
          category: form.category,
          case_reference: caseReference || undefined,
          description,
        },
      });
      setForm(initialForm);
      setReceiptId(result.receipt_id);
    } catch (error: unknown) {
      setMessage(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  if (receiptId) {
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
            description="Tu reporte fue recibido para revisión institucional. Guarda el número de acuse para consultarlo si lo necesitas."
          />
          <p className="inline-success" role="status" aria-live="polite">
            Número de acuse: <strong>{receiptId}</strong>
          </p>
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
          <form className="panel form-panel" onSubmit={submit} noValidate>
            <div className="form-grid">
              <Field label="Ciudad">
                <select
                  autoComplete="off"
                  required
                  aria-required="true"
                  value={form.municipality}
                  onChange={(event) => updateForm("municipality", event.target.value)}
                  disabled={submitting}
                >
                  <option value="">Selecciona una ciudad</option>
                  {MUNICIPALITIES.map(({ code, name }) => (
                    <option key={code} value={code}>
                      {name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Tipo de diferencia">
                <select
                  required
                  aria-required="true"
                  value={form.category}
                  onChange={(event) => updateForm("category", event.target.value)}
                  disabled={submitting}
                >
                  <option value="">Selecciona un tipo de diferencia</option>
                  {REPORT_CATEGORIES.map(({ value, label }) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Referencia del caso (opcional)" className="full-field">
                <input
                  autoComplete="off"
                  maxLength={64}
                  placeholder="Ej. TRZ-0042"
                  value={form.caseReference}
                  onChange={(event) => updateForm("caseReference", event.target.value)}
                  disabled={submitting}
                />
              </Field>
              <Field label="Describe lo ocurrido" className="full-field">
                <textarea
                  rows={5}
                  required
                  aria-required="true"
                  maxLength={1000}
                  placeholder="Incluye únicamente la información necesaria..."
                  value={form.description}
                  onChange={(event) => updateForm("description", event.target.value)}
                  disabled={submitting}
                />
              </Field>
            </div>
            {message && (
              <p
                className="report-form-message"
                role="alert"
                aria-live="assertive"
                style={{
                  marginTop: "1rem",
                  padding: "0.75rem 0.9rem",
                  border: "1px solid #efb5a8",
                  borderRadius: "0.65rem",
                  backgroundColor: "#fff1ed",
                  color: "#8a3324",
                  fontSize: "0.88rem",
                }}
              >
                {message}
              </p>
            )}
            <div className="button-row">
              <button
                type="submit"
                className={`app-button app-button-primary${submitting ? " button-disabled" : ""}`}
                disabled={submitting}
                aria-busy={submitting}
              >
                {submitting ? "Enviando reporte…" : "Enviar reporte"}
                {!submitting && <Icon name="arrow" />}
              </button>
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
