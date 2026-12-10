import type { Checkpoint } from "./types";

const timeFormat = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  hour: "numeric",
  minute: "2-digit",
});

const dateTimeFormat = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZoneName: "short",
});

export const formatTime = (iso: string): string => timeFormat.format(new Date(iso));
export const formatDateTime = (iso: string): string => dateTimeFormat.format(new Date(iso));

export function formatDuration(seconds: number): string {
  const totalMinutes = Math.max(0, Math.round(seconds / 60));
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return hours > 0 ? `${hours}h ${String(minutes).padStart(2, "0")}m` : `${minutes}m`;
}

export function formatMiles(miles: number, decimals = 0): string {
  return `${miles.toLocaleString("en-US", { maximumFractionDigits: decimals })} mi`;
}

/** "Dallas, Texas, United States" becomes "Dallas, Texas". */
export function shortLabel(label: string): string {
  return label.split(",").slice(0, 2).join(",").trim();
}

export function checkpointLabel(checkpoint: Checkpoint): string {
  if (checkpoint.kind === "start") return "Start";
  if (checkpoint.kind === "end") return "Destination";
  return `Mile ${Math.round(checkpoint.mile)}`;
}

/** Value for <input type="datetime-local"> in the browser's local time. */
export function toLocalInputValue(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

const hourFormat = new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "numeric" });

export const formatHour = (date: Date): string => hourFormat.format(date);