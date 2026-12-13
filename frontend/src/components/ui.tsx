// Shared visual components of the Figma Make design. Screens import them; do not duplicate.
import { useState, type ReactNode } from "react";
import { clearSession } from "../api/session";
import type { Page } from "../navigation";

export type IconName =
  | "arrow"
  | "back"
  | "menu"
  | "search"
  | "check"
  | "alert"
  | "eye"
  | "lock"
  | "upload";

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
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

export function Button({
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

export function Field({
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

export function Stat({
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

export function Notice({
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

export function PublicHeader({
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

export function PageHeading({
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
