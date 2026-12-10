import type { HeatmapResponse } from "./types";

const HOUR_MS = 3_600_000;

export function hourToDate(data: HeatmapResponse, hour: number): Date {
  return new Date(Date.parse(data.start) + hour * HOUR_MS);
}

/** The slider position closest to the departure time, so it opens on the trip's start. */
export function defaultHour(data: HeatmapResponse, departureIso: string): number {
  const offset = (Date.parse(departureIso) - Date.parse(data.start)) / HOUR_MS;
  return Math.min(data.hours - 1, Math.max(0, Math.round(offset)));
}

/** Where on the slider the truck is on the road, as percentages, plus the arrival time. */
export function tripWindow(data: HeatmapResponse, departureIso: string, durationSeconds: number) {
  const span = data.hours - 1;
  const departure = Date.parse(departureIso);
  const start = (departure - Date.parse(data.start)) / HOUR_MS;
  const end = start + durationSeconds / 3600;
  const left = Math.max(0, Math.min(span, start));
  const right = Math.max(0, Math.min(span, end));
  return {
    left: (left / span) * 100,
    width: ((right - left) / span) * 100,
    arrival: new Date(departure + durationSeconds * 1000),
  };
}