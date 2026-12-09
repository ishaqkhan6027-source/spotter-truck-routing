import { RISK_COLORS, RISK_LEVELS } from "../risk";

export function Legend() {
  return (
    <div className="legend" aria-label="Risk legend">
      {RISK_LEVELS.map((level) => (
        <span key={level} className="legend-item">
          <i style={{ background: RISK_COLORS[level] }} />
          {level}
        </span>
      ))}
    </div>
  );
}