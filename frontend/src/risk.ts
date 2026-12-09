import type { RiskName } from "./types";

export const RISK_LEVELS: readonly RiskName[] = [
  "Low",
  "Moderate",
  "High",
  "Severe",
  "No Travel",
];

export const RISK_COLORS: Record<RiskName, string> = {
  Low: "#1f8f4e",
  Moderate: "#e6b800",
  High: "#f08a24",
  Severe: "#dc2626",
  "No Travel": "#111827",
};

export const RISK_TEXT_COLORS: Record<RiskName, string> = {
  Low: "#ffffff",
  Moderate: "#1f2937",
  High: "#1f2937",
  Severe: "#ffffff",
  "No Travel": "#ffffff",
};

// Route line colours avoid the risk palette so the two are never confused.
const ROUTE_COLORS = ["#2563eb", "#c026d3", "#334155"];

export function routeColor(index: number): string {
  return ROUTE_COLORS[index % ROUTE_COLORS.length];
}