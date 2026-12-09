import { formatDuration, formatMiles } from "../format";
import { RISK_COLORS, RISK_LEVELS } from "../risk";
import type { RouteOption } from "../types";
import { RiskChip } from "./RiskChip";

interface Props {
  route: RouteOption;
  color: string;
  selected: boolean;
  onSelect: () => void;
}

export function RouteCard({ route, color, selected, onSelect }: Props) {
  const { summary } = route;
  const total = RISK_LEVELS.reduce((sum, level) => sum + summary.miles_by_level[level], 0);

  return (
    <button
      type="button"
      className={`route-card${selected ? " selected" : ""}`}
      style={{ borderLeftColor: color }}
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span className="route-head">
        <span className="route-name">{route.name}</span>
        {route.recommended && <span className="badge">Recommended</span>}
        <span className="worst" title="Worst conditions along this route">
          <RiskChip level={summary.worst_level} />
        </span>
      </span>
      <span className="route-meta">
        {formatMiles(route.distance_miles)} · {formatDuration(route.duration_seconds)}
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
      <span className="stats">
        {summary.no_travel_miles > 0 && (
          <span>No Travel {formatMiles(summary.no_travel_miles, 1)}</span>
        )}
        <span>Severe {formatMiles(summary.severe_miles, 1)}</span>
        <span>High {formatMiles(summary.high_miles, 1)}</span>
        <span>Avg risk {summary.average_risk.toFixed(2)}</span>
      </span>
      {route.vs_recommended && <span className="vs">{route.vs_recommended}</span>}
    </button>
  );
}