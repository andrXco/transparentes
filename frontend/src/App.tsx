import { FormEvent, ReactNode, useEffect, useState } from "react";
import { clearSession, saveCredential } from "./api/session";

type Page =
  | "home"
  | "request"
  | "received"
  | "passport"
  | "observatory"
  | "report"
  | "login"
  | "registry"
  | "review"
  | "delivery";

type IconName =
  | "arrow"
  | "back"
  | "menu"
  | "search"
  | "check"
  | "alert"
  | "eye"
  | "lock"
  | "upload";

const validPages: Page[] = [
  "home",
  "request",
  "received",
  "passport",
  "observatory",
  "report",
  "login",
  "registry",
  "review",
  "delivery",
];

const pageFromHash = (): Page => {
  const hash = window.location.hash.replace("#/", "") as Page;
  return validPages.includes(hash) ? hash : "home";
};

function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    arrow: <path d="M5 12h14m-5-5 5 5-5 5" />,
    back: <path d="m15 18-6-6 6-6" />,
    menu: <path d="M4 7h16M4 12h16M4 17h16" />,
    search: (
      <>
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-4-4" />
      </>
    ),
    check: <path d="m5 12 4 4L19 6" />,
    alert: (
      <>
        <path d="M12 4 3 20h18L12 4Z" />
        <path d="M12 9v5m0 3h.01" />
      </>
    ),
    eye: (
      <>
        <path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z" />
        <circle cx="12" cy="12" r="2.5" />
      </>
    ),
    lock: (
      <>
        <rect x="5" y="10" width="14" height="11" rx="2" />
        <path d="M8 10V7a4 4 0 0 1 8 0v3" />
      </>
    ),
    upload: (
      <>
        <path d="M12 16V4m-4 4 4-4 4 4" />
        <path d="M4 20h16" />
      </>
    ),
  };

  return (
    <svg
      aria-hidden="true"
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.9"
    >
      {paths[name]}
    </svg>
  );
}

function Button({
  children,
  onClick,
  variant = "primary",
  type = "button",
  className = "",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "ghost";
  type?: "button" | "submit";
  className?: string;
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      className={`app-button app-button-${variant} ${className}`}
    >
      {children}
    </button>
  );
}

function Field({
  label,
  children,
  className = "",
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={`field ${className}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}

function Stat({
  value,
  label,
  tone = "teal",
}: {
  value: string;
  label: string;
  tone?: "teal" | "navy" | "lime";
}) {
  return (
    <div className="stat-card">
      <strong className={`stat-${tone}`}>{value}</strong>
      <span>{label}</span>
    </div>
  );
}

function Notice({
  title,
  children,
  icon,
}: {
  title: string;
  children: ReactNode;
  icon?: IconName;
}) {
  return (
    <aside className="notice">
      {icon && (
        <div className="notice-icon">
          <Icon name={icon} />
        </div>
      )}
      <div>
        <h3>{title}</h3>
        <p>{children}</p>
      </div>
    </aside>
  );
}

function PublicHeader({
  go,
  institutional = false,
}: {
  go: (page: Page) => void;
  institutional?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <button onClick={() => go(institutional ? "registry" : "home")} aria-label="Ir al inicio">
          <img src="/assets/traza/logo.svg" alt="traza." className="header-logo" />
        </button>
        <button className="mobile-menu-button" onClick={() => setOpen(!open)} aria-label="Abrir menú">
          <Icon name="menu" />
          <span>Menú</span>
        </button>
        <nav className={`site-nav ${open ? "site-nav-open" : ""}`} aria-label="Navegación principal">
          {institutional ? (
            <>
              <button onClick={() => go("registry")}>Espacio institucional</button>
              <button onClick={() => go("registry")}>Solicitudes</button>
              <button
                className="nav-accent"
                onClick={() => {
                  clearSession();
                  go("home");
                }}
              >
                Cerrar sesión
              </button>
            </>
          ) : (
            <>
              <button onClick={() => go("home")}>Inicio</button>
              <button onClick={() => go("request")}>Solicitar apoyo</button>
              <button onClick={() => go("passport")}>Mi solicitud</button>
              <button onClick={() => go("observatory")}>Observatorio</button>
              <button className="nav-accent" onClick={() => go("login")}>
                Acceso institucional
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}

function PageHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow?: string;
  title: string;
  description: string;
}) {
  return (
    <div className="page-heading">
      {eyebrow && <span>{eyebrow}</span>}
      <h1>{title}</h1>
      <p>{description}</p>
    </div>
  );
}

function Home({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} />
      <main>
        <section className="home-query">
          <div className="query-shell">
            <h1>¿Cómo va tu solicitud?</h1>
            <p>Ingresa la referencia que recibiste al completar el registro.</p>
            <form
              className="query-form"
              onSubmit={(event) => {
                event.preventDefault();
                sessionStorage.setItem("traza-identity-verified", "true");
                go("passport");
              }}
            >
              <div className="query-fields">
                <label>
                  <span>Número de solicitud</span>
                  <input defaultValue="TRZ-0042" required />
                </label>
                <label>
                  <span>Número de cédula</span>
                  <input inputMode="numeric" placeholder="Ingresa tu cédula" required />
                </label>
              </div>
              <button type="submit">
                Consultar estado <Icon name="arrow" />
              </button>
            </form>
          </div>
        </section>

        <section className="impact-section page-shell">
          <div className="section-heading-row">
            <div>
              <span className="section-eyebrow">Resultados públicos</span>
              <h2>Tres ciudades, un avance visible</h2>
              <p>Datos de demostración de los apoyos registrados en Colombia.</p>
            </div>
            <Button variant="secondary" onClick={() => go("observatory")}>
              Ver observatorio <Icon name="arrow" />
            </Button>
          </div>
          <div className="impact-layout">
            <div className="impact-stats">
              <Stat value="420" label="Solicitudes registradas" />
              <Stat value="184" label="Apoyos asignados" />
              <Stat value="126" label="Entregas confirmadas" />
              <div className="impact-progress">
                <div>
                  <span>Entregas confirmadas</span>
                  <strong>68%</strong>
                </div>
                <div className="progress-track">
                  <span />
                </div>
                <p>126 de 184 apoyos asignados ya cuentan con confirmación.</p>
              </div>
            </div>
            <figure className="colombia-map">
              <figcaption>
                <div>
                  <span>Presencia territorial</span>
                  <strong>Colombia</strong>
                </div>
                <small>3 ciudades activas</small>
              </figcaption>
              <svg
                aria-label="Mapa ilustrado de Colombia con Cali, Pereira y Manizales destacadas"
                role="img"
                viewBox="0 0 430 520"
              >
                <path
                  className="map-shape"
                  d="M176 22 229 39 254 69 289 85 310 122 343 138 337 180 363 215 341 245 349 281 320 304 314 345 286 363 275 404 246 427 229 484 194 499 174 465 146 444 145 404 122 381 128 344 99 319 111 282 89 246 102 213 86 180 114 154 109 119 142 98 148 61Z"
                />
                <path className="map-river" d="M235 81c-31 61-20 103-51 151-24 37-25 81-18 129" />
                <g className="map-location map-manizales">
                  <circle cx="145" cy="235" r="15" />
                  <circle cx="145" cy="235" r="5" />
                  <path d="M159 229h77" />
                  <text x="168" y="221">Manizales</text>
                  <text className="map-value" x="168" y="243">30 entregas</text>
                </g>
                <g className="map-location map-pereira">
                  <circle cx="137" cy="258" r="15" />
                  <circle cx="137" cy="258" r="5" />
                  <path d="M151 263h98" />
                  <text x="163" y="279">Pereira · 42 entregas</text>
                </g>
                <g className="map-location map-cali">
                  <circle cx="124" cy="299" r="15" />
                  <circle cx="124" cy="299" r="5" />
                  <path d="M138 304h91" />
                  <text x="150" y="320">Cali · 54 entregas</text>
                </g>
              </svg>
              <p>Información agregada. Sin datos personales.</p>
            </figure>
          </div>
          <div className="request-banner">
            <img src="/assets/traza/hero-artesana.png" alt="" />
            <div>
              <span>¿Aún no tienes una referencia?</span>
              <h3>Cuéntanos qué necesitas.</h3>
            </div>
            <Button onClick={() => go("request")}>
              Solicitar apoyo <Icon name="arrow" />
            </Button>
          </div>
        </section>
      </main>
    </>
  );
}

function Request({ go }: { go: (page: Page) => void }) {
  const submit = (event: FormEvent) => {
    event.preventDefault();
    go("received");
  };

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Paso 1 de 2"
          title="Solicitar apoyo"
          description="Cuéntanos qué necesitas para volver a trabajar."
        />
        <div className="two-column-layout">
          <form className="panel form-panel" onSubmit={submit}>
            <div className="panel-title">
              <span>01</span>
              <div>
                <h2>Tu actividad y necesidad</h2>
                <p>Completa los datos principales de tu solicitud.</p>
              </div>
            </div>
            <div className="form-grid">
              <Field label="Número de cédula">
                <input defaultValue="1.088.245.610" inputMode="numeric" required />
              </Field>
              <Field label="Teléfono de contacto">
                <input defaultValue="310 555 0184" inputMode="tel" type="tel" required />
              </Field>
              <Field label="Ciudad">
                <select defaultValue="Pereira">
                  <option>Pereira</option>
                  <option>Manizales</option>
                  <option>Cali</option>
                </select>
              </Field>
              <Field label="Actividad económica">
                <select defaultValue="Venta ambulante">
                  <option>Venta ambulante</option>
                  <option>Servicios personales</option>
                  <option>Producción artesanal</option>
                </select>
              </Field>
              <Field label="Dirección de residencia" className="full-field">
                <input defaultValue="Carrera 8 # 24-16, barrio Cuba" required />
              </Field>
              <Field label="Punto habitual de trabajo" className="full-field">
                <input
                  defaultValue="Sector Plaza de Bolívar, costado de la carrera 7"
                  required
                />
              </Field>
              <Field label="¿Qué necesitas para retomar tu actividad?">
                <input defaultValue="Reponer herramientas de trabajo" required />
              </Field>
              <Field label="Monto solicitado (COP)">
                <input
                  aria-label="Monto solicitado en pesos colombianos"
                  defaultValue="2.500.000"
                  inputMode="numeric"
                  required
                />
              </Field>
              <Field label="Apoyos que ya recibiste">
                <input defaultValue="Ayuda alimentaria" />
              </Field>
            </div>
            <label className="check-field">
              <input type="checkbox" defaultChecked required />
              <span>
                Acepto el tratamiento de mis datos para gestionar esta solicitud. Mi información
                personal no será publicada.
              </span>
            </label>
            <div className="button-row">
              <Button type="submit">
                Enviar solicitud <Icon name="arrow" />
              </Button>
              <Button variant="secondary" onClick={() => go("home")}>
                Volver al inicio
              </Button>
            </div>
          </form>
          <div className="side-stack">
            <Notice title="¿Necesitas ayuda?" icon="eye">
              Puedes registrar tu solicitud con atención asistida. Este formulario muestra un
              ejemplo del proceso completo.
            </Notice>
            <div className="privacy-card">
              <Icon name="lock" />
              <div>
                <strong>Tu caso es privado</strong>
                <p>El observatorio solo presenta cifras agregadas y nunca datos personales.</p>
              </div>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}

function Received({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page narrow-page">
        <div className="success-mark">
          <Icon name="check" size={34} />
        </div>
        <PageHeading
          eyebrow="Solicitud registrada"
          title="Recibimos tu solicitud"
          description="Guarda esta referencia para consultar el avance de tu caso."
        />
        <div className="reference-card">
          <span>Tu referencia privada</span>
          <strong>TRZ-0042</strong>
          <p>Pereira · Venta ambulante · Kit de trabajo</p>
        </div>
        <div className="steps-panel">
          <h2>¿Qué sigue ahora?</h2>
          <div className="mini-steps">
            <div className="is-complete">
              <span>
                <Icon name="check" size={15} />
              </span>
              <div>
                <strong>Solicitud registrada</strong>
                <p>Tu información fue recibida correctamente.</p>
              </div>
            </div>
            <div>
              <span>2</span>
              <div>
                <strong>Revisión institucional</strong>
                <p>El equipo validará la necesidad y apoyos previos.</p>
              </div>
            </div>
            <div>
              <span>3</span>
              <div>
                <strong>Asignación y entrega</strong>
                <p>Podrás revisar la evidencia y confirmar la recepción.</p>
              </div>
            </div>
          </div>
        </div>
        <div className="button-row centered-buttons">
          <Button onClick={() => go("passport")}>
            Ver mi pasaporte <Icon name="arrow" />
          </Button>
          <Button variant="secondary" onClick={() => go("home")}>
            Volver al inicio
          </Button>
        </div>
      </main>
    </>
  );
}

function Passport({ go }: { go: (page: Page) => void }) {
  const [verified, setVerified] = useState(
    () => sessionStorage.getItem("traza-identity-verified") === "true",
  );
  const [confirmed, setConfirmed] = useState(false);
  const [showAct, setShowAct] = useState(false);
  const downloadAct = () => {
    const content = [
      "ACTA DE ENTREGA · TRAZA",
      "Referencia: TRZ-0042",
      "Documento de la persona receptora: C.C. •••• 5610",
      "Apoyo entregado: Kit de reactivación",
      "Cantidad: 1 kit",
      "Lugar y fecha: Pereira · 12 dic. 2026",
      `Estado: ${confirmed ? "Recepción confirmada" : "Pendiente de confirmación"}`,
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([content], { type: "text/plain;charset=utf-8" }));
    link.download = "acta-entrega-TRZ-0042.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  };

  if (!verified) {
    return (
      <>
        <PublicHeader go={go} />
        <main className="page-shell content-page identity-page">
          <div className="identity-icon">
            <Icon name="lock" size={26} />
          </div>
          <PageHeading
            eyebrow="Verificación de identidad"
            title="Antes de consultar"
            description="Ingresa la referencia de la solicitud y la cédula registrada para acceder al caso."
          />
          <form
            className="panel identity-form"
            onSubmit={(event) => {
              event.preventDefault();
              sessionStorage.setItem("traza-identity-verified", "true");
              setVerified(true);
            }}
          >
            <Field label="Número de solicitud">
              <input defaultValue="TRZ-0042" required />
            </Field>
            <Field label="Número de cédula">
              <input inputMode="numeric" placeholder="Ingresa tu cédula" required />
            </Field>
            <Button type="submit" className="full-button">
              Verificar y consultar <Icon name="arrow" />
            </Button>
          </form>
        </main>
      </>
    );
  }

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Referencia verificada · TRZ-0042"
          title="Mi pasaporte de apoyo"
          description="Consulta el avance, revisa la evidencia y confirma la recepción."
        />
        {confirmed && (
          <div className="inline-success">
            <Icon name="check" /> Recepción confirmada. El observatorio ya refleja esta actualización.
          </div>
        )}
        <div className="two-column-layout passport-layout">
          <section className="panel">
            <div className="status-line">
              <span className={confirmed ? "status-confirmed" : "status-pending"}>
                {confirmed ? "Entrega confirmada" : "Entrega reportada"}
              </span>
              <span>1 kit</span>
            </div>
            <h2 className="support-title">Kit de reactivación</h2>
            <dl className="detail-list">
              <div>
                <dt>Cantidad</dt>
                <dd>1 kit</dd>
              </div>
              <div>
                <dt>Lugar y fecha</dt>
                <dd>Pereira · 12 dic. 2026</dd>
              </div>
              <div>
                <dt>Comprobante</dt>
                <dd>
                  <button className="inline-link" onClick={() => setShowAct(!showAct)}>
                    {showAct ? "Ocultar acta" : "Ver acta de entrega"}
                  </button>
                </dd>
              </div>
            </dl>
            <div className="button-row">
              <Button onClick={() => setConfirmed(true)} className={confirmed ? "button-disabled" : ""}>
                <Icon name="check" /> {confirmed ? "Recepción confirmada" : "Confirmar recepción"}
              </Button>
              <Button variant="secondary" onClick={() => go("report")}>
                Reportar diferencia
              </Button>
            </div>
          </section>
          <section className="panel">
            <h2>Historial del caso</h2>
            <div className="timeline">
              {[
                ["Solicitud registrada", "10 dic. · 8:42 a. m."],
                ["Apoyo asignado", "11 dic. · 3:15 p. m."],
                ["Entrega reportada", "12 dic. · 11:20 a. m."],
                [confirmed ? "Recepción confirmada" : "Pendiente de tu confirmación", "Estado actual"],
              ].map(([title, date], index) => (
                <div className={index < 3 || confirmed ? "timeline-complete" : ""} key={title}>
                  <span>{index < 3 || confirmed ? <Icon name="check" size={13} /> : index + 1}</span>
                  <div>
                    <strong>{title}</strong>
                    <small>{date}</small>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
        {showAct && (
          <section className="delivery-act" aria-label="Acta de entrega">
            <div className="act-stamp">
              <img src="/assets/traza/mark.svg" alt="" />
              <span>TRZ</span>
            </div>
            <div className="act-content">
              <div className="act-heading">
                <div>
                  <span>Documento de soporte</span>
                  <h2>Acta de entrega</h2>
                </div>
                <strong>TRZ-0042</strong>
              </div>
              <dl className="act-details">
                <div>
                  <dt>Persona receptora</dt>
                  <dd>C.C. •••• 5610</dd>
                </div>
                <div>
                  <dt>Apoyo entregado</dt>
                  <dd>Kit de reactivación · 1 unidad</dd>
                </div>
                <div>
                  <dt>Lugar y fecha</dt>
                  <dd>Pereira · 12 de diciembre de 2026</dd>
                </div>
                <div>
                  <dt>Responsable institucional</dt>
                  <dd>Laura Gómez · Secretaría de Desarrollo</dd>
                </div>
              </dl>
              <div className="act-signatures">
                <div>
                  <span>LG</span>
                  <strong>Firma institucional</strong>
                  <small>Registrada digitalmente</small>
                </div>
                <div className={confirmed ? "is-signed" : ""}>
                  <span>{confirmed ? "MR" : "—"}</span>
                  <strong>Confirmación de recepción</strong>
                  <small>{confirmed ? "Confirmada por la beneficiaria" : "Pendiente"}</small>
                </div>
              </div>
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

function Observatory({ go }: { go: (page: Page) => void }) {
  const [city, setCity] = useState("Todas");
  const totals =
    city === "Todas"
      ? ["420", "126", "3"]
      : city === "Cali"
        ? ["168", "54", "1"]
        : city === "Pereira"
          ? ["142", "42", "1"]
          : ["110", "30", "1"];

  return (
    <>
      <PublicHeader go={go} />
      <main className="page-shell content-page">
        <PageHeading
          eyebrow="Información pública agregada"
          title="Observatorio público"
          description="Consulta qué apoyos se entregaron, cuánto, cuándo y dónde."
        />
        <section className="filter-panel">
          <Field label="Ciudad">
            <select value={city} onChange={(event) => setCity(event.target.value)}>
              <option>Todas</option>
              <option>Cali</option>
              <option>Pereira</option>
              <option>Manizales</option>
            </select>
          </Field>
          <Field label="Tipo de apoyo">
            <select>
              <option>Todos</option>
              <option>Kits de reactivación</option>
              <option>Herramientas</option>
            </select>
          </Field>
          <Field label="Periodo">
            <select>
              <option>Diciembre 2026</option>
              <option>Noviembre 2026</option>
            </select>
          </Field>
          <Button>Aplicar filtros</Button>
        </section>
        <div className="stats-grid">
          <Stat value={totals[0]} label="Solicitudes registradas" />
          <Stat value={totals[1]} label="Entregas confirmadas" />
          <Stat value={totals[2]} label="Ciudades visibles" />
        </div>
        <div className="dashboard-grid">
          <section className="panel chart-panel">
            <div className="panel-heading">
              <div>
                <span>Distribución territorial</span>
                <h2>Entregas confirmadas por ciudad</h2>
              </div>
              <small>126 en total</small>
            </div>
            {[
              ["Cali", 54, 100],
              ["Pereira", 42, 78],
              ["Manizales", 30, 56],
            ].map(([name, value, width]) => (
              <div className="bar-row" key={name}>
                <span>{name}</span>
                <div>
                  <i style={{ width: `${width}%` }} />
                </div>
                <strong>{value}</strong>
              </div>
            ))}
          </section>
          <section className="panel support-types">
            <div className="panel-heading">
              <div>
                <span>Detalle</span>
                <h2>Tipos de apoyo</h2>
              </div>
            </div>
            <div>
              <span>Kits de reactivación</span>
              <strong>84 entregas</strong>
            </div>
            <div>
              <span>Herramientas</span>
              <strong>42 entregas</strong>
            </div>
            <Button variant="secondary" onClick={() => go("report")}>
              Reportar irregularidad <Icon name="arrow" />
            </Button>
          </section>
        </div>
      </main>
    </>
  );
}

function Report({ go }: { go: (page: Page) => void }) {
  const [sent, setSent] = useState(false);
  if (sent) {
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
            description="Tu reporte fue enviado para revisión institucional con la referencia REP-0186."
          />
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
          <form
            className="panel form-panel"
            onSubmit={(event) => {
              event.preventDefault();
              setSent(true);
            }}
          >
            <div className="form-grid">
              <Field label="Ciudad">
                <select>
                  <option>Pereira</option>
                  <option>Cali</option>
                  <option>Manizales</option>
                </select>
              </Field>
              <Field label="Tipo de diferencia">
                <select>
                  <option>Entrega no realizada</option>
                  <option>Cantidad diferente</option>
                  <option>Información incorrecta</option>
                </select>
              </Field>
              <Field label="Referencia del caso (opcional)" className="full-field">
                <input placeholder="Ej. TRZ-0042" />
              </Field>
              <Field label="Describe lo ocurrido" className="full-field">
                <textarea rows={5} placeholder="Incluye únicamente la información necesaria..." required />
              </Field>
            </div>
            <div className="button-row">
              <Button type="submit">
                Enviar reporte <Icon name="arrow" />
              </Button>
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

function Login({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} />
      <main className="login-page">
        <section className="login-panel">
          <div className="login-icon">
            <Icon name="lock" size={25} />
          </div>
          <PageHeading
            eyebrow="Equipo autorizado"
            title="Acceso institucional"
            description="Ingresa al tablero para revisar y gestionar las solicitudes."
          />
          <form
            onSubmit={(event) => {
              event.preventDefault();
              // The credential stays in this tab only; the API validates it once #65 lands.
              saveCredential("institution", String(new FormData(event.currentTarget).get("credential") ?? ""));
              go("registry");
            }}
          >
            <Field label="Correo institucional">
              <input type="email" defaultValue="equipo@alcaldia.gov.co" required />
            </Field>
            <Field label="Contraseña">
              <input type="password" name="credential" autoComplete="current-password" required />
            </Field>
            <Button type="submit" className="full-button">
              Ingresar al tablero <Icon name="arrow" />
            </Button>
          </form>
          <a className="inline-link login-help" href="mailto:soporte@traza.gov.co">
            ¿Problemas para ingresar?
          </a>
        </section>
        <aside className="login-aside">
          <img src="/assets/traza/logo-dark.svg" alt="traza." />
          <h2>Decisiones con respaldo, entregas con evidencia.</h2>
          <p>Un espacio para conciliar apoyos y mantener la información conectada.</p>
        </aside>
      </main>
    </>
  );
}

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

function Registry({ go }: { go: (page: Page) => void }) {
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

function Review({ go }: { go: (page: Page) => void }) {
  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <button className="back-link" onClick={() => go("registry")}>
          <Icon name="back" /> Volver al registro
        </button>
        <PageHeading
          eyebrow="Pereira · Registro asistido · Venta ambulante"
          title="Revisar solicitud TRZ-0042"
          description="Compara la necesidad actual con los apoyos previos antes de decidir."
        />
        <div className="two-column-layout review-layout">
          <section className="panel">
            <div className="status-line">
              <span className="status-review">
                <Icon name="alert" size={15} /> Revisión humana
              </span>
            </div>
            <h2 className="support-title">Conciliar apoyos previos</h2>
            <dl className="detail-list">
              <div>
                <dt>Necesidad actual</dt>
                <dd>Herramientas de trabajo</dd>
              </div>
              <div>
                <dt>Monto solicitado</dt>
                <dd>$2.500.000 COP</dd>
              </div>
              <div>
                <dt>Apoyo previo</dt>
                <dd>Ayuda alimentaria</dd>
              </div>
              <div>
                <dt>Resultado</dt>
                <dd>Apoyo complementario</dd>
              </div>
            </dl>
            <Field label="Justificación">
              <textarea
                rows={3}
                defaultValue="El kit permite retomar la actividad comercial y no duplica el apoyo anterior."
              />
            </Field>
            <div className="button-row">
              <Button onClick={() => go("delivery")}>
                Asignar y registrar entrega <Icon name="arrow" />
              </Button>
              <Button variant="secondary" onClick={() => go("registry")}>
                Enviar a revisión adicional
              </Button>
            </div>
          </section>
          <Notice title="Revisar antes de decidir" icon="alert">
            Compara el tipo, el periodo y el origen del apoyo. Una coincidencia requiere revisión y
            puede corresponder a una necesidad complementaria.
          </Notice>
        </div>
      </main>
    </>
  );
}

function Delivery({ go }: { go: (page: Page) => void }) {
  const [saved, setSaved] = useState(false);
  return (
    <>
      <PublicHeader go={go} institutional />
      <main className="page-shell content-page">
        <button className="back-link" onClick={() => go("registry")}>
          <Icon name="back" /> Volver al registro
        </button>
        <PageHeading
          eyebrow="Caso TRZ-0042 · Kit de reactivación asignado"
          title="Registrar entrega"
          description="Deja evidencia de qué se entregó, cuándo y dónde."
        />
        {saved && (
          <div className="inline-success">
            <Icon name="check" /> Entrega guardada. El comerciante ya puede verla en su pasaporte.
          </div>
        )}
        <div className="two-column-layout">
          <form
            className="panel form-panel"
            onSubmit={(event) => {
              event.preventDefault();
              setSaved(true);
            }}
          >
            <div className="panel-title">
              <span>04</span>
              <div>
                <h2>Evidencia de entrega</h2>
                <p>Este registro actualizará el pasaporte privado.</p>
              </div>
            </div>
            <div className="form-grid">
              <Field label="Qué se entregó">
                <input defaultValue="Kit de reactivación" required />
              </Field>
              <Field label="Cantidad">
                <input defaultValue="1 kit" required />
              </Field>
              <Field label="Fecha">
                <input type="date" defaultValue="2026-12-12" required />
              </Field>
              <Field label="Lugar">
                <input defaultValue="Pereira" required />
              </Field>
              <Field label="Comprobante" className="full-field">
                <label className="upload-field">
                  <Icon name="upload" />
                  <span>Adjuntar acta o evidencia</span>
                  <input type="file" />
                </label>
              </Field>
            </div>
            <div className="button-row">
              <Button type="submit">
                <Icon name="check" /> {saved ? "Entrega guardada" : "Guardar entrega"}
              </Button>
              <Button variant="secondary" onClick={() => go("registry")}>
                Volver al registro
              </Button>
            </div>
          </form>
          <div className="side-stack">
            <Notice title="Confirmación del comerciante" icon="check">
              El registro aparecerá en la consulta privada del caso. La confirmación de recepción
              alimentará el tablero público agregado.
            </Notice>
            <div className="flow-preview">
              <span>Actualización conectada</span>
              <div>
                <strong>Gobierno</strong>
                <Icon name="arrow" />
                <strong>Pasaporte</strong>
                <Icon name="arrow" />
                <strong>Observatorio</strong>
              </div>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash);

  useEffect(() => {
    const updatePage = () => setPage(pageFromHash());
    window.addEventListener("hashchange", updatePage);
    return () => window.removeEventListener("hashchange", updatePage);
  }, []);

  const go = (nextPage: Page) => {
    if (nextPage === page) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    window.location.hash = `/${nextPage}`;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const pages: Record<Page, ReactNode> = {
    home: <Home go={go} />,
    request: <Request go={go} />,
    received: <Received go={go} />,
    passport: <Passport go={go} />,
    observatory: <Observatory go={go} />,
    report: <Report go={go} />,
    login: <Login go={go} />,
    registry: <Registry go={go} />,
    review: <Review go={go} />,
    delivery: <Delivery go={go} />,
  };

  return (
    <div className="app-root">
      {pages[page]}
      <footer className="site-footer">
        <img src="/assets/traza/logo-dark.svg" alt="traza." />
        <p>Prototipo navegable · Datos de demostración · Manizales, Pereira y Cali</p>
      </footer>
    </div>
  );
}
