import { useEffect, useState } from "react";
import { fetchHeatmap, isAbortError } from "../api";
import type { HeatmapResponse, TripResponse } from "../types";

export type HeatmapState =
  | { status: "idle"; data: null; error: null }
  | { status: "loading"; data: null; error: null }
  | { status: "error"; data: null; error: string }
  | { status: "ready"; data: HeatmapResponse; error: null };
interface Outcome {
  trip: TripResponse;
  data: HeatmapResponse | null;
  error: string | null;
}

/** Loads the 48-hour heatmap in the background once a trip's routes are on screen. */
export function useHeatmap(trip: TripResponse | null): HeatmapState {
  const [outcome, setOutcome] = useState<Outcome | null>(null);

  useEffect(() => {
    if (!trip) return;
    const controller = new AbortController();
    fetchHeatmap(trip.corridor.points, trip.load_weight_lb, controller.signal)
      .then((data) => setOutcome({ trip, data, error: null }))
      .catch((error: unknown) => {
        if (isAbortError(error)) return;
        const message = error instanceof Error ? error.message : "Could not load the heatmap.";
        setOutcome({ trip, data: null, error: message });
      });
    return () => controller.abort();
  }, [trip]);

  if (!trip) return { status: "idle", data: null, error: null };
  if (!outcome || outcome.trip !== trip) return { status: "loading", data: null, error: null };
  if (outcome.data) return { status: "ready", data: outcome.data, error: null };
  return { status: "error", data: null, error: outcome.error ?? "Could not load the heatmap." };
}