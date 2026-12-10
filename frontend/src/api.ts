import type { HeatmapResponse, Place, TripRequest, TripResponse } from "./types";

const API_BASE: string = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

const FIELD_LABELS: Record<string, string> = {
  origin: "Origin",
  destination: "Destination",
  departure_time: "Departure time",
  load_weight_lb: "Load weight",
  interval_miles: "Checkpoint spacing",
  points: "Corridor points",
};

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** Turns the backend's error bodies ({error} or DRF field errors) into one sentence. */
function messageFrom(body: unknown, status: number): string {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.error === "string") return record.error;
    if (typeof record.detail === "string") return record.detail;
    const parts = Object.entries(record).map(([field, value]) => {
      const text = Array.isArray(value) ? value.join(" ") : String(value);
      return `${FIELD_LABELS[field] ?? field}: ${text}`;
    });
    if (parts.length > 0) return parts.join(" ");
  }
  return `Request failed (${status}).`;
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch (error) {
    if (isAbortError(error)) throw error;
    throw new Error("Could not reach the server. Is the backend running?");
  }

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // non-JSON body: fall through to the generic message
  }
  if (!response.ok) throw new Error(messageFrom(body, response.status));
  return body as T;
}

export async function geocode(query: string, signal?: AbortSignal): Promise<Place[]> {
  const data = await request<{ results: Place[] }>(
    `/api/geocode/?q=${encodeURIComponent(query)}`,
    { signal },
  );
  return data.results;
}

export function fetchRoutes(payload: TripRequest, signal?: AbortSignal): Promise<TripResponse> {
  return request<TripResponse>("/api/routes/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function fetchHeatmap(
  points: [number, number][],
  loadWeightLb: number,
  signal?: AbortSignal,
): Promise<HeatmapResponse> {
  return request<HeatmapResponse>("/api/heatmap/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ points, load_weight_lb: loadWeightLb }),
    signal,
  });
}