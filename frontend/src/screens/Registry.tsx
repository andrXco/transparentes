import { useState, type FormEvent } from "react";
import { api, type Schemas } from "../api/client";
import { readCredential } from "../api/session";
import { Icon, Button, Field, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";
import { institutionalError } from "./Review";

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
        <section className="filter-panel registry-filters">
          <Field label="Ciudad"><select disabled><option>Todas</option></select></Field>
          <Field label="Estado"><select disabled><option>Todos</option></select></Field>
          <Field label="Responsable"><select disabled><option>Pendiente de decisión (#81)</option></select></Field>
        </section>
        <section className="panel cases-panel">
          <div className="panel-heading"><div><h2>Bandeja de solicitudes</h2></div></div>
          <p className="empty-table">La bandeja y sus filtros estarán disponibles cuando se integre #65.</p>
          <div className="button-row">
            <Button variant="secondary" onClick={() => go("review")}><Icon name="search" /> Revisar por ID</Button>
            <Button variant="secondary" onClick={() => go("delivery")}>Registrar entrega</Button>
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
