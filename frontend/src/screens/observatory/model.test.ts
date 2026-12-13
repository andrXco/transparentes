// Run with `pnpm test` (Node's built-in runner; no test framework is bundled).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ALL, applyFilters, barWidth, filterOptions, formatIndicator, groupBy, municipalityLabel,
  municipalityNames, periodLabel, supportTypeLabel, sortIndicators, totals,
  type SummaryCell, type TerritoryIndicator,
} from "./model.ts";

const cells: SummaryCell[] = [
  { municipality: "17001", period: "2026-11", support_type: "bono", count: 5, amount_cop: 750000 },
  { municipality: "66001", period: "2026-11", support_type: "bono", count: 6, amount_cop: 980000 },
  { municipality: "66001", period: "2026-12", support_type: "kit_reactivacion", count: 7, amount_cop: 1400000 },
  { municipality: "76001", period: "2026-11", support_type: "bono", count: 5, amount_cop: 750000 },
];

const indicator = (overrides: Partial<TerritoryIndicator>): TerritoryIndicator => ({
  geography_code: "66001", geography_name: "Pereira", geography_level: "municipality",
  provider: "DANE vía Croma", dataset: "IPM", dataset_url: "https://www.dane.gov.co/",
  indicator: "IPM", period: "2018", period_type: "census_year", unit: "percent", value: 15.1,
  source_as_of: "2026-12-04T12:16:18Z", fetched_at: "2026-12-13T04:37:40Z", simulated: false,
  ...overrides,
});

const indicators = [
  indicator({}),
  indicator({ geography_name: "Pereira A.M.", geography_level: "metropolitan_area", indicator: "TD" }),
  indicator({ geography_code: "camara-27", geography_name: "Cámara de Pereira", geography_level: "chamber_jurisdiction" }),
  indicator({ geography_code: "76001", geography_name: "Cali" }),
];

test("city names come from municipality-level indicators, never from areas or chambers", () => {
  const names = municipalityNames(indicators);
  assert.equal(names.get("66001"), "Pereira");
  assert.equal(names.get("76001"), "Cali");
  assert.equal(names.has("camara-27"), false);
  assert.equal(municipalityLabel("17001", names), "Municipio 17001");
});

test("filter options only offer values present in the published cells", () => {
  const options = filterOptions(cells, municipalityNames(indicators));
  assert.deepEqual(options.municipalities.map((option) => option.value), ["76001", "17001", "66001"]);
  assert.deepEqual(options.periods.map((option) => option.label), ["Diciembre 2026", "Noviembre 2026"]);
  assert.deepEqual(options.supportTypes.map((option) => option.label), ["Bono", "Kit reactivacion"]);
});

test("filters select cells and totals add up only the visible cells", () => {
  const pereira = applyFilters(cells, { municipality: "66001", period: ALL, supportType: ALL });
  assert.deepEqual(totals(pereira), { count: 13, amount: 2380000, municipalities: 1, cells: 2 });
  assert.equal(applyFilters(cells, { municipality: "66001", period: "2026-11", supportType: "kit_reactivacion" }).length, 0);
  assert.equal(totals(cells).municipalities, 3);
});

test("groups are ordered by deliveries and bars are relative to the largest group", () => {
  const byCity = groupBy(cells, (cell) => cell.municipality, (code) => code);
  assert.deepEqual(byCity.map((group) => [group.key, group.count]), [["66001", 13], ["17001", 5], ["76001", 5]]);
  assert.equal(barWidth(13, 13), 100);
  assert.equal(barWidth(5, 13), 38);
  assert.equal(barWidth(0, 0), 0);
});

test("period labels follow the period type published by each source", () => {
  assert.equal(periodLabel("2026-11"), "Noviembre 2026");
  assert.equal(periodLabel("2018", "census_year"), "Censo 2018");
  assert.equal(periodLabel("2026-10", "rolling_quarter"), "Agosto–octubre 2026");
  assert.equal(periodLabel("2026-01", "rolling_quarter"), "Noviembre–enero 2026");
  assert.equal(periodLabel("2026-Q3", "quarter"), "Trimestre 3 de 2026");
  assert.equal(periodLabel("2025", "year"), "2025");
});

test("indicator values keep their unit", () => {
  assert.equal(formatIndicator({ unit: "percent", value: 9.6277 }), "9,6 %");
  assert.equal(formatIndicator({ unit: "registrations", value: 29118 }), "29.118 matrículas");
  assert.equal(formatIndicator({ unit: "hectares", value: 2.5 }), "2,5 hectares");
  assert.equal(supportTypeLabel(""), "Sin tipo");
});

test("territorial context lists the municipality first and keeps areas and chambers with their own level", () => {
  const pereira = sortIndicators(indicators.filter((item) => item.geography_name.includes("Pereira")));
  assert.deepEqual(pereira.map((item) => item.geography_level), ["municipality", "metropolitan_area", "chamber_jurisdiction"]);
});
