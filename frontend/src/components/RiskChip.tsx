import { RISK_COLORS, RISK_TEXT_COLORS } from "../risk";
import type { RiskName } from "../types";

export function RiskChip({ level }: { level: RiskName }) {
  return (
    <span className="chip" style={{ background: RISK_COLORS[level], color: RISK_TEXT_COLORS[level] }}>
      {level}
    </span>
  );
}