import { useState } from "react";
import { Icon, Button, Field, Stat, PublicHeader, PageHeading } from "../components/ui";
import type { Page } from "../navigation";

const cases = [
  {
    reference: "TRZ-8042",
    document: "•••• 5610",
    city: "Pereira",
    need: "Kit de trabajo",
    amount: "$2.500.000",
    assignee: "Laura Gómez",
    status: "Por revisar",
    date: "Hoy, 8:42",
  },
  {
    reference: "TRZ-8041",
    document: "•••• 1028",
    city: "Cali",
    need: "Herramientas",
    amount: "$1.800.000",
    assignee: "Miguel Torres",
    status: "Posible duplicidad",
    date: "Hoy, 8:31",
  },
  {
    reference: "TRZ-8040",
    document: "•••• 7844",
    city: "Manizales",
    need: "Kit de trabajo",
    amount: "$3.200.000",
    assignee: "Laura Gómez",
    status: "Asignado",
    date: "Hoy, 8:10",
  },
  {
    reference: "TRZ-8039",
    document: "•••• 3369",
    city: "Cali",
    need: "Capital de trabajo",
    amount: "$4.000.000",
    assignee: "Sin asignar",
    status: "Por revisar",
    date: "Ayer, 17:54",
  },
  {
    reference: "TRZ-8038",
    document: "•••• 9421",
    city: "Pereira",
    need: "Máquina de coser",
    amount: "$2.900.000",
    assignee: "Sofía Ramírez",
    status: "Asignado",
    date: "Ayer, 17:22",
  },
  {
    reference: "TRZ-8037",
    document: "•••• 2057",
    city: "Manizales",
    need: "Insumos",
    amount: "$1.450.000",
    assignee: "Miguel Torres",
    status: "Por revisar",
    date: "Ayer, 16:48",
  },
];

export default function Registry({ go }: { go: (page: Page) => void }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("Todos");
  const [city, setCity] = useState("Todas");
  const [assignee, setAssignee] = useState("Todos");
  const [pageNumber, setPageNumber] = useState(1);
  const filtered = cases.filter(
    (item) =>
      [item.reference, item.document, item.need].some((value) =>
        value.toLowerCase().includes(query.toLowerCase()),
      ) &&
      (city === "Todas" || item.city === city) &&
      (assignee === "Todos" || item.assignee === assignee) &&
      (status === "Todos" || item.status === status),
  );
  const exportCases = () => {
    const rows = [
      ["Referencia", "Cédula", "Ciudad", "Necesidad", "Monto", "Responsable", "Estado", "Fecha"],
      ...filtered.map((item) => [
        item.reference,
        item.document,
        item.city,
        item.need,
        item.amount,
        item.assignee,
        item.status,
        item.date,
      ]),
    ];
    const csv = rows.map((row) => row.join(",")).join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    link.download = "solicitudes-traza.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  };

  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Espacio institucional"
          title="Gestión de solicitudes"
          description="Consulta, prioriza y da seguimiento a los casos de Manizales, Pereira y Cali."
        />
        <div className="institutional-summary">
          <Stat value="8.042" label="Solicitudes registradas" />
          <Stat value="1.248" label="Pendientes de revisión" />
          <Stat value="96" label="Alertas de duplicidad" tone="navy" />
        </div>
        <section className="filter-panel registry-filters">
          <Field label="Ciudad">
            <select value={city} onChange={(event) => setCity(event.target.value)}>
              <option>Todas</option>
              <option>Pereira</option>
              <option>Cali</option>
              <option>Manizales</option>
            </select>
          </Field>
          <Field label="Estado">
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option>Todos</option>
              <option>Por revisar</option>
              <option>Posible duplicidad</option>
              <option>Asignado</option>
            </select>
          </Field>
          <Field label="Responsable">
            <select value={assignee} onChange={(event) => setAssignee(event.target.value)}>
              <option>Todos</option>
              <option>Laura Gómez</option>
              <option>Miguel Torres</option>
              <option>Sofía Ramírez</option>
              <option>Sin asignar</option>
            </select>
          </Field>
          <Field label="Buscar caso">
            <div className="input-with-icon">
              <Icon name="search" size={17} />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="TRZ-0042"
              />
            </div>
          </Field>
          <Button
            variant="secondary"
            onClick={() => {
              setCity("Todas");
              setStatus("Todos");
              setAssignee("Todos");
              setQuery("");
            }}
          >
            Limpiar
          </Button>
        </section>
        <section className="panel cases-panel">
          <div className="panel-heading">
            <div>
              <span>8.042 casos consolidados</span>
              <h2>Bandeja de solicitudes</h2>
            </div>
            <button className="export-button" onClick={exportCases}>
              <Icon name="upload" size={16} /> Exportar vista
            </button>
          </div>
          <div className="cases-table">
            <div className="table-row table-head">
              <span>Referencia</span>
              <span>Cédula</span>
              <span>Ciudad</span>
              <span>Necesidad</span>
              <span>Monto</span>
              <span>Responsable</span>
              <span>Estado</span>
              <span>Registro</span>
              <span />
            </div>
            {filtered.map((item) => (
              <div className="table-row" key={item.reference}>
                <strong>{item.reference}</strong>
                <span>{item.document}</span>
                <span>{item.city}</span>
                <span>{item.need}</span>
                <strong>{item.amount}</strong>
                <span>{item.assignee}</span>
                <span className={`case-status status-${item.status.toLowerCase().replaceAll(" ", "-")}`}>
                  {item.status}
                </span>
                <span>{item.date}</span>
                <button className="inline-link" onClick={() => go("review")}>
                  Abrir caso <Icon name="arrow" size={15} />
                </button>
              </div>
            ))}
          </div>
          {filtered.length === 0 && (
            <div className="empty-table">No hay solicitudes que coincidan con estos filtros.</div>
          )}
          <div className="table-pagination">
            <span>Mostrando {filtered.length} de 8.042 solicitudes</span>
            <div>
              <button
                disabled={pageNumber === 1}
                onClick={() => setPageNumber((current) => Math.max(1, current - 1))}
              >
                Anterior
              </button>
              <strong>Página {pageNumber} de 1.341</strong>
              <button onClick={() => setPageNumber((current) => Math.min(1341, current + 1))}>
                Siguiente
              </button>
            </div>
          </div>
        </section>
      </main>
    </>
  );
}
