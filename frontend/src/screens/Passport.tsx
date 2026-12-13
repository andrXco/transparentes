import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Schemas } from "../api/client";
import { clearSession, readCredential, saveCredential } from "../api/session";
import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

export const caseKey = "traza.merchant-case";
export function signOutMerchant(go: (page: Page) => void) {
  clearSession();
  sessionStorage.removeItem(caseKey);
  go("home");
}

const casePattern = "[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}";

export function demoIdentity(form: FormData): Schemas["Identity"] {
  return {
    country: String(form.get("country")).toUpperCase(),
    document_type: String(form.get("document_type")).toUpperCase(),
    document_number: String(form.get("document_number")).toUpperCase(),
  };
}

export function DemoDocumentInput() {
  return (
    <input
      name="document_number"
      placeholder="DEMO-…"
      pattern="[Dd][Ee][Mm][Oo]\\-[A-Za-z0-9\\-]{1,59}"
      title="Usa un documento ficticio que empiece por DEMO-"
      required
    />
  );
}

export function DocumentTypeFields() {
  return (
    <>
      <Field label="País (código de dos letras)">
        <input name="country" defaultValue="CO" pattern="[A-Za-z]{2}" maxLength={2} required />
      </Field>
      <Field label="Tipo de documento">
        <input
          name="document_type"
          defaultValue="CC"
          pattern="[A-Za-z0-9]{1,12}"
          maxLength={12}
          required
        />
      </Field>
    </>
  );
}

function caseError(error: unknown) {
  if (error instanceof ApiError) {
    if ([401, 403, 404].includes(error.status))
      return "No pudimos verificar el acceso al caso. Revisa los datos e inténtalo de nuevo.";
    if (error.status === 422) return "Revisa el formato de los datos.";
    if (error.status === 429) return "Se alcanzó el límite de intentos. Inténtalo más tarde.";
    if (error.status === 409)
      return "La entrega aún no se puede confirmar. Vuelve a consultar el caso.";
  }
  return "El servicio no está disponible en este momento. Inténtalo de nuevo.";
}

export function CaseLookup({
  home = false,
  onFound,
}: {
  home?: boolean;
  onFound: (support: Schemas["OwnSupport"]) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [storedCredential] = useState(() => Boolean(readCredential("merchant")));

  async function lookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = new FormData(event.currentTarget);
    const case_id = String(form.get("case_id")).trim();
    const previous = readCredential("merchant");
    const credential = String(form.get("credential") ?? "").trim();
    if (credential) saveCredential("merchant", credential);
    setPending(true);
    setError("");
    try {
      const lookupRequest = api.post("/v1/me/supports/{case_id}/lookup", {
        path: { case_id },
        body: demoIdentity(form),
        auth: "merchant",
      });
      // The API client reads sessionStorage before sending the request.
      if (credential) {
        sessionStorage.removeItem("traza.merchant-credential");
        if (previous) saveCredential("merchant", previous);
      }
      const support = await lookupRequest;
      if (credential) saveCredential("merchant", credential);
      sessionStorage.setItem(caseKey, support.case_id);
      onFound(support);
    } catch (failure) {
      setError(caseError(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form
      className={home ? "query-form" : "panel identity-form"}
      onSubmit={lookup}
      aria-busy={pending}
    >
      <div className={home ? "query-fields col-span-full" : "form-grid"}>
        <Field label="Número de solicitud">
          <input name="case_id" pattern={casePattern} placeholder="Referencia del caso" required />
        </Field>
        <Field label="Documento ficticio">
          <DemoDocumentInput />
        </Field>
        <DocumentTypeFields />
        <Field label="Credencial del titular" className="full-field col-span-full">
          <input
            name="credential"
            type="password"
            autoComplete="off"
            placeholder={
              storedCredential ? "Usar la credencial de esta sesión" : "Ingresa tu credencial"
            }
            required={!storedCredential}
          />
        </Field>
      </div>
      {error && (
        <div role="alert" className="col-span-full">
          {error}
        </div>
      )}
      <button
        type="submit"
        className={home ? "col-span-full" : "app-button app-button-primary full-button"}
        disabled={pending}
      >
        {pending ? "Consultando…" : "Consultar estado"} <Icon name="arrow" />
      </button>
    </form>
  );
}

function IssuedCredential({ value }: { value: string }) {
  return (
    <div className="panel">
      <p role="status">Código canjeado. Guarda la credencial para consultar en otra sesión.</p>
      <Field label="Tu credencial">
        <input value={value} readOnly />
      </Field>
    </div>
  );
}

const statusLabels: Record<Schemas["OwnSupport"]["status"], string> = {
  registered: "Solicitud registrada",
  under_review: "En revisión",
  approved: "Apoyo aprobado",
  delivered: "Entrega reportada",
  rejected: "Solicitud rechazada",
};

const eventLabels: Record<Schemas["VisibleEvent"]["type"], string> = {
  registered: "Solicitud registrada",
  review_started: "Revisión iniciada",
  approved: "Apoyo aprobado",
  rejected: "Solicitud rechazada",
  delivered: "Entrega reportada",
  corrected: "Entrega corregida",
  recovery_reported: "Resultado de reactivación reportado",
  merchant_confirmed: "Recepción confirmada",
};

const dateFormat = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});
const moneyFormat = new Intl.NumberFormat("es-CO", {
  style: "currency",
  currency: "COP",
  maximumFractionDigits: 0,
});
const municipalities: Record<string, string> = {
  "66001": "Pereira",
  "17001": "Manizales",
  "76001": "Cali",
};

export default function Passport({ go }: { go: (page: Page) => void }) {
  const [savedCase, setSavedCase] = useState(() =>
    readCredential("merchant") ? sessionStorage.getItem(caseKey) : null,
  );
  const [support, setSupport] = useState<Schemas["OwnSupport"] | null>(null);
  const [loading, setLoading] = useState(Boolean(savedCase));
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [retryCase, setRetryCase] = useState<string | null>(null);
  const [showAct, setShowAct] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [reload, setReload] = useState(0);
  const [issuedCredential, setIssuedCredential] = useState("");

  useEffect(() => {
    if (!savedCase) return;
    const controller = new AbortController();
    api
      .get("/v1/me/supports/{case_id}", {
        path: { case_id: savedCase },
        auth: "merchant",
        body: undefined,
        signal: controller.signal,
      })
      .then(setSupport)
      .catch((failure: unknown) => {
        if (controller.signal.aborted) return;
        setError(caseError(failure));
        if (!(failure instanceof ApiError) || ![401, 403, 404, 422].includes(failure.status)) {
          setRetryCase(savedCase);
        } else {
          sessionStorage.removeItem(caseKey);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [savedCase, reload]);

  async function redeem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = new FormData(event.currentTarget);
    const case_id = String(form.get("case_id"));
    setError("");
    setPending(true);
    try {
      const registration = await api.post("/v1/merchants/claim", {
        body: { ...demoIdentity(form), case_id, code: String(form.get("code")).trim() },
      });
      saveCredential("merchant", registration.access_token);
      sessionStorage.setItem(caseKey, case_id);
      setIssuedCredential(registration.access_token);
      setLoading(true);
      setSavedCase(case_id);
      setReload((count) => count + 1);
    } catch (failure) {
      setError(caseError(failure));
    } finally {
      setPending(false);
    }
  }

  async function confirmReceipt(case_id: string) {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      const event = await api.post("/v1/me/supports/{case_id}/confirmation", {
        path: { case_id },
        auth: "merchant",
        body: undefined,
      });
      setSupport((current) =>
        current?.case_id === case_id ? { ...current, events: [...current.events, event] } : current,
      );
      setConfirming(false);
    } catch (failure) {
      setError(caseError(failure));
      if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) {
        sessionStorage.removeItem(caseKey);
        setSupport(null);
      }
    } finally {
      setPending(false);
    }
  }

  if (!support) {
    return (
      <>
        <PublicHeader go={go} />
        <main className="page-shell content-page identity-page" aria-busy={loading}>
          <div className="identity-icon">
            <Icon name="lock" size={26} />
          </div>
          <PageHeading
            eyebrow="Verificación de identidad"
            title="Antes de consultar"
            description="Usa la referencia de tu caso y un documento ficticio del piloto."
          />
          {readCredential("merchant") && !loading && !pending && (
            <Button variant="secondary" onClick={() => signOutMerchant(go)}>
              Cerrar sesión
            </Button>
          )}
          {loading ? (
            <p role="status">Cargando el historial…</p>
          ) : (
            <>
              {issuedCredential && <IssuedCredential value={issuedCredential} />}
              {error && <p role="alert">{error}</p>}
              {retryCase && (
                <Button
                  onClick={() => {
                    setLoading(true);
                    setError("");
                    setReload((count) => count + 1);
                    setRetryCase(null);
                  }}
                >
                  Reintentar historial
                </Button>
              )}
              <CaseLookup
                onFound={(found) => {
                  setError("");
                  setSupport(found);
                }}
              />
              <form className="panel identity-form mt-4" onSubmit={redeem} aria-busy={pending}>
                <h2>Canjear código de registro asistido</h2>
                <Field label="Número de solicitud">
                  <input name="case_id" pattern={casePattern} required />
                </Field>
                <Field label="Documento ficticio">
                  <DemoDocumentInput />
                </Field>
                <DocumentTypeFields />
                <Field label="Código de la entidad">
                  <input name="code" type="password" maxLength={256} required />
                </Field>
                <button
                  type="submit"
                  className="app-button app-button-primary full-button"
                  disabled={pending}
                >
                  {pending ? "Canjeando…" : "Canjear código"}
                </button>
              </form>
            </>
          )}
        </main>
      </>
    );
  }

  const { case_id, status, events } = support;
  const municipality = municipalities[support.municipality] ?? support.municipality;
  const latestFirst = [...events].reverse();
  const delivered = latestFirst.find((event) => event.type === "delivered");
  const amount = latestFirst.find(
    (event) =>
      (event.type === "corrected" || event.type === "delivered") && event.amount_cop != null,
  )?.amount_cop;
  const confirmation = events.find((event) => event.type === "merchant_confirmed");
  const details = delivered
    ? [
        ["Apoyo entregado", support.support_type],
        [
          "Lugar y fecha",
          `${municipality} · ${dateFormat.format(new Date(delivered.occurred_at))}`,
        ],
        ...(amount == null ? [] : [["Monto registrado", moneyFormat.format(amount)]]),
        [
          "Confirmación de recepción",
          confirmation ? dateFormat.format(new Date(confirmation.occurred_at)) : "Pendiente",
        ],
      ]
    : [];

  function downloadAct() {
    const text = [
      "ACTA DE ENTREGA · TRAZA",
      `Referencia: ${case_id}`,
      ...details.map(([label, value]) => `${label}: ${value}`),
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    link.download = `acta-entrega-${case_id}.txt`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow={`Referencia verificada · ${case_id}`}
          title="Mi pasaporte de apoyo"
          description="Consulta el avance, revisa el acta y confirma la recepción."
        />
        {issuedCredential && <IssuedCredential value={issuedCredential} />}
        <div className="button-row">
          <button
            type="button"
            className="app-button app-button-secondary"
            onClick={() => signOutMerchant(go)}
            disabled={pending}
          >
            Cerrar sesión
          </button>
        </div>
        {confirmation && (
          <div className="inline-success" role="status">
            <Icon name="check" /> Recepción confirmada.
          </div>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="two-column-layout passport-layout">
          <section className="panel">
            <div className="status-line">
              <span className={confirmation ? "status-confirmed" : "status-pending"}>
                {confirmation ? "Entrega confirmada" : statusLabels[status]}
              </span>
            </div>
            <h2 className="support-title">{support.support_type}</h2>
            <dl className="detail-list">
              <div>
                <dt>Municipio</dt>
                <dd>{municipality}</dd>
              </div>
              {amount != null && (
                <div>
                  <dt>Monto registrado</dt>
                  <dd>{moneyFormat.format(amount)}</dd>
                </div>
              )}
              {delivered && (
                <div>
                  <dt>Comprobante</dt>
                  <dd>
                    <button
                      type="button"
                      className="inline-link"
                      onClick={() => setShowAct(!showAct)}
                      aria-expanded={showAct}
                    >
                      {showAct ? "Ocultar acta" : "Ver acta de entrega"}
                    </button>
                  </dd>
                </div>
              )}
            </dl>
            {status === "delivered" &&
              !confirmation &&
              (confirming ? (
                <div aria-busy={pending}>
                  <p>¿Confirmas que recibiste el apoyo registrado arriba?</p>
                  <div className="button-row">
                    <button
                      type="button"
                      className="app-button app-button-primary"
                      onClick={() => void confirmReceipt(case_id)}
                      disabled={pending}
                    >
                      {pending ? "Confirmando…" : "Sí, lo recibí"}
                    </button>
                    <button
                      type="button"
                      className="app-button app-button-secondary"
                      onClick={() => setConfirming(false)}
                      disabled={pending}
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              ) : (
                <Button onClick={() => setConfirming(true)}>
                  <Icon name="check" /> Confirmar recepción
                </Button>
              ))}
          </section>
          <section className="panel">
            <h2>Historial del caso</h2>
            {events.length === 0 ? (
              <p>El caso todavía no tiene eventos registrados.</p>
            ) : (
              <div className="timeline">
                {events.map((event, index) => (
                  <div
                    className="timeline-complete"
                    key={`${event.type}-${event.recorded_at}-${index}`}
                  >
                    <span>
                      <Icon name="check" size={13} />
                    </span>
                    <div>
                      <strong>{eventLabels[event.type]}</strong>
                      <small>{dateFormat.format(new Date(event.occurred_at))}</small>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
        {showAct && delivered && (
          <section className="delivery-act" aria-label="Acta de entrega">
            <div className="act-stamp">
              <img src="/assets/traza/mark.svg" alt="" />
              <span>TRZ</span>
            </div>
            <div className="act-content min-w-0">
              <div className="act-heading flex-wrap">
                <div>
                  <span>Documento de soporte</span>
                  <h2>Acta de entrega</h2>
                </div>
                <strong className="break-all">{case_id}</strong>
              </div>
              <dl className="act-details">
                {details.map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="button-row">
                <Button onClick={downloadAct}>
                  Descargar acta <Icon name="arrow" />
                </Button>
                <Button variant="secondary" onClick={() => setShowAct(false)}>
                  Cerrar
                </Button>
              </div>
            </div>
          </section>
        )}
      </main>
    </>
  );
}
