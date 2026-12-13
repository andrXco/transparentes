import { useEffect, useState, type FormEvent } from "react";
import { api, type Schemas } from "../api/client";
import { readCredential } from "../api/session";
import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";
import { institutionalError, selectInstitutionalSupport, supportStatus } from "./Review";

const rowStatus: Record<Schemas["ImportResult"]["status"], string> = {
  created: "Creado",
  unchanged: "Sin cambios",
  rejected: "Rechazado",
  retryable: "Se puede reintentar",
};

export default function Registry({ go }: { go: (page: Page) => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [rows, setRows] = useState<Schemas["ImportResult"][]>();
  const credential = readCredential("institution");
  const [municipality, setMunicipality] = useState<string>();
  const [status, setStatus] = useState<Schemas["Support"]["status"]>();
  const [alert, setAlert] = useState<boolean>();
  const [offset, setOffset] = useState(0);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [supports, setSupports] = useState<Schemas["SupportSummary"][]>([]);
  const [listPending, setListPending] = useState(Boolean(credential));
  const [listError, setListError] = useState("");
  const [revision, setRevision] = useState(0);
  const limit = 20;

  useEffect(() => {
    if (!credential) return;
    const controller = new AbortController();
    setListPending(true);
    setListError("");
    api.get("/v1/supports", {
      auth: "institution",
      query: { municipality, status, has_open_alert: alert, limit, offset },
      signal: controller.signal,
    }).then((page) => {
      if (controller.signal.aborted) return;
      setSupports(page.items);
      setNextOffset(page.next_offset);
    }).catch((failure) => {
      if (!controller.signal.aborted) setListError(institutionalError(failure));
    }).finally(() => {
      if (!controller.signal.aborted) setListPending(false);
    });
    return () => controller.abort();
  }, [credential, municipality, status, alert, offset, revision]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const file = new FormData(event.currentTarget).get("records");
    setError("");
    setRows(undefined);
    if (!(file instanceof File) || !file.size) {
      setError("Selecciona un archivo JSON con registros.");
      return;
    }
    setPending(true);
    try {
      let payload: { rows?: unknown } | null;
      try {
        payload = JSON.parse(await file.text());
      } catch {
        setError("El archivo no contiene JSON válido.");
        return;
      }
      if (!Array.isArray(payload?.rows) || !payload.rows.length) {
        setError("El archivo debe contener un objeto con un arreglo «rows» de registros.");
        return;
      }
      if (!window.confirm("¿Confirmas la importación de " + payload.rows.length + " filas?")) return;
      const result = await api.post("/v1/imports", { body: { rows: payload.rows }, auth: "institution" });
      setRows(result.rows);
      setOffset(0);
      setRevision((current) => current + 1);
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
        <PageHeading eyebrow="Espacio institucional" title="Gestión de solicitudes"
          description="Consulta, prioriza y da seguimiento a los casos." />
        <form className="filter-panel registry-filters" onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          setMunicipality(String(form.get("municipality")).trim() || undefined);
          setStatus((form.get("status") || undefined) as Schemas["Support"]["status"] | undefined);
          const alertFilter = form.get("alert");
          setAlert(alertFilter ? alertFilter === "open" : undefined);
          setOffset(0);
          setRevision((current) => current + 1);
        }}>
          <Field label="Ciudad (código DANE)">
            <input name="municipality" inputMode="numeric" pattern="[0-9]{5}" maxLength={5} placeholder="Todas" />
          </Field>
          <Field label="Estado">
            <select name="status"><option value="">Todos</option>
              {Object.entries(supportStatus).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </Field>
          <Field label="Alertas"><select name="alert">
            <option value="">Todas</option><option value="open">Con alertas abiertas</option>
            <option value="none">Sin alertas abiertas</option>
          </select></Field>
          <Field label="Responsable"><select disabled><option>Pendiente de decisión (#81)</option></select></Field>
          <fieldset disabled={!credential || listPending}>
            <Button type="submit">Aplicar filtros</Button>
          </fieldset>
        </form>
        <section className="panel cases-panel">
          <div className="panel-heading"><div><h2>Bandeja de solicitudes</h2></div></div>
          {!credential && <p>Ingresa con la credencial de tu entidad para consultar los apoyos.</p>}
          {listPending && <p role="status">Cargando apoyos…</p>}
          {listError && <div role="alert"><p>{listError}</p>
            <Button variant="secondary" onClick={() => setRevision((current) => current + 1)}>Reintentar</Button>
          </div>}
          {credential && !listPending && !listError && <>
            {supports.length === 0 && <p className="empty-table">No hay apoyos para estos filtros.</p>}
            <ul className="space-y-3">
              {supports.map((support) => <li key={support.id} className="rounded-lg border border-slate-200 p-3">
                <strong className="break-all">{support.support_type}</strong>
                <p className="break-all">Caso {support.case_id}</p>
                <p>Ciudad {support.municipality} · {supportStatus[support.status]} · Alertas abiertas: {support.open_alerts}</p>
                <Button variant="secondary" onClick={() => {
                  selectInstitutionalSupport(support.id);
                  go("review");
                }}>Revisar caso</Button>
              </li>)}
            </ul>
            <div className="button-row">
              {offset > 0 && <Button variant="secondary" onClick={() => setOffset(Math.max(0, offset - limit))}>Anterior</Button>}
              {nextOffset !== null && <Button variant="secondary" onClick={() => setOffset(nextOffset)}>Siguiente</Button>}
            </div>
          </>}
          <div className="button-row">
            <Button variant="secondary" onClick={() => { selectInstitutionalSupport(""); go("review"); }}><Icon name="search" /> Revisar por ID</Button>
            <Button variant="secondary" onClick={() => { selectInstitutionalSupport(""); go("delivery"); }}>Registrar entrega</Button>
          </div>
        </section>
        <form className="panel form-panel mt-4" onSubmit={submit}>
          <h2>Carga de registros</h2>
          <fieldset disabled={!credential || pending}>
            <Field label="Archivo JSON"><input type="file" name="records" accept=".json,application/json" required /></Field>
            <div className="button-row"><Button type="submit">{pending ? "Importando…" : "Importar registros"}</Button></div>
          </fieldset>
          {!credential && <Button onClick={() => go("login")}>Ingresar credencial institucional</Button>}
          {error && <p role="alert">{error}</p>}
          {rows && <div role="status">
            <p>Importación procesada. Filas devueltas: {rows.length}.</p>
            <ul>{rows.map((row) => <li className="break-all" key={row.row}>
              Fila {row.row}: {rowStatus[row.status]}. {row.support_id && <>ID del apoyo: {row.support_id}.</>}
              {row.error_code && <> Motivo: {row.error_code}.</>}
            </li>)}</ul>
          </div>}
        </form>
      </main>
    </>
  );
}
