// Pure helpers for the public observatory (screens 01 and 05). They only read the
// published projection: cells suppressed by D6 never reach the client, and nothing
// here tries to infer them. Type-only imports keep this file runnable by `node --test`.
import type { Schemas } from "../../api/client";

export type SummaryCell = Schemas["SummaryCell"];
export type TerritoryIndicator = Schemas["TerritoryIndicator"];
export type PublicSummary = {
  cutoff_at: string;
  simulated: boolean;
  source: string;
  cells: SummaryCell[];
};

export const ALL = "";

export type Filters = { municipality: string; period: string; supportType: string };
export const NO_FILTERS: Filters = { municipality: ALL, period: ALL, supportType: ALL };

export type Option = { value: string; label: string };
export type Group = { key: string; label: string; count: number; amount: number };
export type Totals = { count: number; amount: number; municipalities: number; cells: number };

const MONTHS = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
];

const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** City names come from the territorial snapshots (municipality level), never from a fixed list. */
export function municipalityNames(indicators: readonly TerritoryIndicator[]): Map<string, string> {
  const names = new Map<string, string>();
  for (const indicator of indicators) {
    if (indicator.geography_level === "municipality" && !names.has(indicator.geography_code)) {
      names.set(indicator.geography_code, indicator.geography_name);
    }
  }
  return names;
}

export const municipalityLabel = (code: string, names: ReadonlyMap<string, string>) =>
  names.get(code) ?? `Municipio ${code}`;

export function periodLabel(period: string, periodType: TerritoryIndicator["period_type"] = "month"): string {
  const [year, part] = period.split("-");
  switch (periodType) {
    case "year":
      return year;
    case "census_year":
      return `Censo ${year}`;
    case "quarter":
      return `${part?.replace("Q", "Trimestre ")} de ${year}`;
    case "rolling_quarter": {
      const end = Number(part) - 1;
      const start = (end + 10) % 12;
      return `${capitalize(MONTHS[start])}–${MONTHS[end]} ${year}`;
    }
    default:
      return part ? `${capitalize(MONTHS[Number(part) - 1])} ${year}` : period;
  }
}

export function supportTypeLabel(type: string): string {
  const text = type.replace(/[_-]+/g, " ").trim();
  return text ? capitalize(text) : "Sin tipo";
}

const unique = (values: Iterable<string>) => [...new Set(values)];

/** Filter options are built from the published cells, so they only offer what exists. */
export function filterOptions(cells: readonly SummaryCell[], names: ReadonlyMap<string, string>) {
  const byLabel = (a: Option, b: Option) => a.label.localeCompare(b.label, "es");
  return {
    municipalities: unique(cells.map((cell) => cell.municipality))
      .map((value) => ({ value, label: municipalityLabel(value, names) }))
      .sort(byLabel),
    periods: unique(cells.map((cell) => cell.period))
      .sort()
      .reverse()
      .map((value) => ({ value, label: periodLabel(value) })),
    supportTypes: unique(cells.map((cell) => cell.support_type))
      .map((value) => ({ value, label: supportTypeLabel(value) }))
      .sort(byLabel),
  };
}

export function applyFilters(cells: readonly SummaryCell[], filters: Filters): SummaryCell[] {
  return cells.filter(
    (cell) =>
      (filters.municipality === ALL || cell.municipality === filters.municipality) &&
      (filters.period === ALL || cell.period === filters.period) &&
      (filters.supportType === ALL || cell.support_type === filters.supportType),
  );
}

/** Totals of the visible cells only. They are labelled as such and never presented as the full universe. */
export function totals(cells: readonly SummaryCell[]): Totals {
  return {
    count: cells.reduce((sum, cell) => sum + cell.count, 0),
    amount: cells.reduce((sum, cell) => sum + cell.amount_cop, 0),
    municipalities: new Set(cells.map((cell) => cell.municipality)).size,
    cells: cells.length,
  };
}

export function groupBy(
  cells: readonly SummaryCell[],
  key: (cell: SummaryCell) => string,
  label: (key: string) => string,
): Group[] {
  const groups = new Map<string, Group>();
  for (const cell of cells) {
    const id = key(cell);
    const group = groups.get(id) ?? { key: id, label: label(id), count: 0, amount: 0 };
    group.count += cell.count;
    group.amount += cell.amount_cop;
    groups.set(id, group);
  }
  return [...groups.values()].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label, "es"));
}

/** Width of a bar relative to the largest group, in whole percent. */
export const barWidth = (value: number, max: number) => (max > 0 ? Math.max(2, Math.round((value / max) * 100)) : 0);

const LEVELS: Record<TerritoryIndicator["geography_level"], string> = {
  municipality: "Municipio",
  metropolitan_area: "Área metropolitana",
  chamber_jurisdiction: "Jurisdicción de cámara de comercio",
  department: "Departamento",
  country: "País",
};
export const levelLabel = (level: TerritoryIndicator["geography_level"]) => LEVELS[level];

/**
 * Orders the territorial context of one city, as returned by
 * `GET /v1/public/territories?municipality=`. Metropolitan areas and chamber jurisdictions keep
 * their own name and level: they are never presented as the municipality.
 */
export function sortIndicators(indicators: readonly TerritoryIndicator[]): TerritoryIndicator[] {
  const order = Object.keys(LEVELS);
  return [...indicators].sort(
    (a, b) =>
      order.indexOf(a.geography_level) - order.indexOf(b.geography_level) ||
      a.indicator.localeCompare(b.indicator, "es") ||
      b.period.localeCompare(a.period),
  );
}


const integer = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
const cop = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 });
const date = new Intl.DateTimeFormat("es-CO", { dateStyle: "long", timeStyle: "short", timeZone: "America/Bogota" });
const day = new Intl.DateTimeFormat("es-CO", { dateStyle: "long", timeZone: "America/Bogota" });

export const formatCount = (value: number) => integer.format(value);
export const formatCop = (value: number) => cop.format(value);
export const formatCutoff = (value: string) => date.format(new Date(value));
export const formatDay = (value: string) => day.format(new Date(value));

const UNITS: Record<string, string> = { registrations: "matrículas", people: "personas", count: "" };

export function formatIndicator(indicator: Pick<TerritoryIndicator, "unit" | "value">): string {
  if (indicator.unit === "percent") return `${decimal.format(indicator.value)} %`;
  if (indicator.unit.toUpperCase() === "COP") return cop.format(indicator.value);
  const unit = UNITS[indicator.unit] ?? indicator.unit;
  const value = Number.isInteger(indicator.value) ? integer.format(indicator.value) : decimal.format(indicator.value);
  return unit ? `${value} ${unit}` : value;
}
