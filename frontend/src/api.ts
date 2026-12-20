import { DEMO, demoHeatmap, demoPlan, demoSearch } from "./demo";
import type { Heatmap, Place, Plan, PlanInput } from "./types";

// In production the React build is served by Django on the same origin.
// In development Vite proxies /api to the Django dev server.
// When hosted separately (Render static site), VITE_API_URL points at the API;
// a bare hostname gets https:// added.
const RAW_BASE = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/$/, "");
const BASE = RAW_BASE && !/^https?:\/\//.test(RAW_BASE) ? `https://${RAW_BASE}` : RAW_BASE;

export class ApiError extends Error {
  fields?: Record<string, unknown>;
  constructor(message: string, fields?: Record<string, unknown>) {
    super(message);
    this.fields = fields;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${BASE}${path}`, init);
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new ApiError("Can't reach the server. Check your connection and try again.");
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new ApiError(data.error ?? `Request failed (${resp.status}).`, data.fields);
  }
  return data as T;
}

export function searchPlaces(q: string, signal?: AbortSignal): Promise<Place[]> {
  if (DEMO) return demoSearch(q);
  return request<{ results: Place[] }>(`/api/geocode?q=${encodeURIComponent(q)}`, { signal }).then(
    (d) => d.results,
  );
}

export function planTrip(input: PlanInput, signal?: AbortSignal): Promise<Plan> {
  if (DEMO) return demoPlan(input);
  return request<Plan>("/api/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
    signal,
  });
}

export function fetchHeatmap(planId: string, signal?: AbortSignal): Promise<Heatmap> {
  if (DEMO) return demoHeatmap(planId);
  return request<Heatmap>(`/api/plan/${planId}/heatmap`, { signal });
}

/** Turns DRF's nested field errors into one readable line. */
export function describeFieldErrors(fields?: Record<string, unknown>): string | null {
  if (!fields) return null;
  const parts: string[] = [];
  const walk = (value: unknown, path: string) => {
    if (Array.isArray(value)) {
      value.forEach((v) => (typeof v === "string" ? parts.push(path ? `${path}: ${v}` : v) : walk(v, path)));
    } else if (value && typeof value === "object") {
      Object.entries(value).forEach(([k, v]) => walk(v, k === "non_field_errors" ? path : k));
    }
  };
  walk(fields, "");
  return parts.length ? parts.join(" ") : null;
}
