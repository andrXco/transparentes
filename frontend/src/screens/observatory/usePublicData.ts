// Loads the public projection once per page view. Filters are applied to the published
// cells on the client: the API filters "only select visible cells" (API.md), so both give
// the same result, and the filter options stay built from what the API publishes.
import { useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { municipalityNames, sortIndicators, type PublicSummary, type TerritoryIndicator } from "./model";

export type PublicData = {
  summary: PublicSummary;
  /** Territorial context per municipality code, as returned by `?municipality=`. */
  territories: Map<string, TerritoryIndicator[]>;
  names: Map<string, string>;
  /** True when the summary loaded but the territorial context did not. */
  territoriesFailed: boolean;
};

export type PublicDataState =
  | { status: "loading" }
  | { status: "error"; code: string }
  | { status: "ready"; data: PublicData };

export function usePublicData(): PublicDataState & { retry: () => void } {
  const [state, setState] = useState<PublicDataState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setState({ status: "loading" });

    (async () => {
      const summary = await api.get("/v1/public/summary", { signal });
      const codes = [...new Set(summary.cells.map((cell) => cell.municipality))];
      const results = await Promise.allSettled(
        codes.map((municipality) =>
          api.get("/v1/public/territories", { query: { municipality }, signal }),
        ),
      );
      const territories = new Map<string, TerritoryIndicator[]>();
      results.forEach((result, index) => {
        if (result.status === "fulfilled") territories.set(codes[index], sortIndicators(result.value.indicators));
      });
      const data: PublicData = {
        summary,
        territories,
        names: municipalityNames([...territories.values()].flat()),
        territoriesFailed: results.some((result) => result.status === "rejected"),
      };
      if (!signal.aborted) setState({ status: "ready", data });
    })().catch((error: unknown) => {
      if (signal.aborted) return;
      setState({ status: "error", code: error instanceof ApiError ? error.code : "unexpected_response" });
    });

    return () => controller.abort();
  }, [attempt]);

  return { ...state, retry: () => setAttempt((value) => value + 1) };
}
