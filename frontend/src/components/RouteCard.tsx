import type { CSSProperties } from "react";
import { formatDuration, formatMiles } from "../format";
import { RISK_COLORS, RISK_LEVELS } from "../risk";
import type { RouteOption } from "../types";
import { RiskChip } from "./RiskChip";
import { WeatherIcon } from "./WeatherIcon";

interface Props {
  route: RouteOption;
  color: string;
  selected: boolean;
  onSelect: () => void;
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <span className="rc-stat">
      <b>{value}</b>
      <span>{label}</span>
    </span>
  );
}

export function RouteCard({ route, color, selected, onSelect }: Props) {
  const { summary } = route;
  const total = RISK_LEVELS.reduce((sum, level) => sum + summary.miles_by_level[level], 0);

  return (
    <button
      type="button"
      className={`route-card${selected ? " selected" : ""}`}
      style={{ "--route-color": color } as CSSProperties}
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span className="rc-top">
        <WeatherIcon level={summary.worst_level} />
        <span className="rc-tags">
          {route.recommended && <span className="badge">Recommended</span>}
          <span title="Worst conditions along this route">
            <RiskChip level={summary.worst_level} />
          </span>
        </span>
      </span>

      <span className="rc-name">
        <i className="swatch" />
        {route.name}
      </span>
      <span className="rc-time">{formatDuration(route.duration_seconds)}</span>
      <span className="rc-meta">
        {formatMiles(route.distance_miles)}
        {route.source === "detour" && " · generated alternative"}
      </span>

      {total > 0 && (
        <span className="risk-bar" role="img" aria-label="Share of the route at each risk level">
          {RISK_LEVELS.map((level) => {
            const miles = summary.miles_by_level[level];
            return miles > 0 ? (
              <span
                key={level}
                title={`${level}: ${formatMiles(miles, 1)}`}
                style={{ width: `${(miles / total) * 100}%`, background: RISK_COLORS[level] }}
              />
            ) : null;
          })}
        </span>
      )}

      <span className="rc-stats">
        {summary.no_travel_miles > 0 && (
          <Stat label="No Travel" value={formatMiles(summary.no_travel_miles, 1)} />
        )}
        <Stat label="Severe" value={formatMiles(summary.severe_miles, 1)} />
        <Stat label="High" value={formatMiles(summary.high_miles, 1)} />
        <Stat label="Avg risk" value={summary.average_risk.toFixed(2)} />
      </span>

      {route.vs_recommended && <span className="vs">{route.vs_recommended}</span>}
    </button>
  );
}