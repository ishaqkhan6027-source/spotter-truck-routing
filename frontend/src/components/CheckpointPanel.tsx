import { useEffect, useRef } from "react";
import { checkpointLabel, formatDateTime, formatTime } from "../format";
import type { RouteOption } from "../types";
import { RiskChip } from "./RiskChip";

interface Props {
  route: RouteOption;
  selectedIndex: number | null;
  onSelect: (index: number) => void;
}

export function CheckpointPanel({ route, selectedIndex, onSelect }: Props) {
  const listRef = useRef<HTMLDivElement>(null);
  const selected = selectedIndex !== null ? route.checkpoints[selectedIndex] : undefined;

  useEffect(() => {
    listRef.current
      ?.querySelector('[aria-current="true"]')
      ?.scrollIntoView({ block: "nearest" });
  }, [selectedIndex]);

  return (
    <section className="panel cp-panel">
      <h3>Checkpoints for {route.name}</h3>

      {selected && (
        <div className="cp-detail">
          <div className="cp-detail-head">
            <strong>{checkpointLabel(selected)}</strong>
            <RiskChip level={selected.risk.overall} />
          </div>
          <div className="muted">ETA {formatDateTime(selected.eta)}</div>
          {selected.weather ? (
            <ul className="cp-weather">
              <li>
                <span>
                  Wind {selected.weather.wind_mph} mph
                  {selected.weather.gust_mph !== null && ` (gusts ${selected.weather.gust_mph})`}
                </span>
                <RiskChip level={selected.risk.wind} />
              </li>
              <li>
                <span>Rain {selected.weather.rain_in_hr} in/hr</span>
                <RiskChip level={selected.risk.rain} />
              </li>
              <li>
                <span>Snow {selected.weather.snow_in_hr} in/hr</span>
                <RiskChip level={selected.risk.snow} />
              </li>
            </ul>
          ) : (
            <p className="muted">Forecast unavailable for this time; assumed Low.</p>
          )}
          {selected.risk.reasons.length > 0 && (
            <ul className="reasons">
              {selected.risk.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="cp-list" ref={listRef}>
        {route.checkpoints.map((checkpoint) => (
          <button
            key={checkpoint.index}
            type="button"
            className="cp-row"
            aria-current={checkpoint.index === selectedIndex}
            onClick={() => onSelect(checkpoint.index)}
          >
            <span>{checkpointLabel(checkpoint)}</span>
            <span className="muted">{formatTime(checkpoint.eta)}</span>
            <RiskChip level={checkpoint.risk.overall} />
            <span className="muted">
              {checkpoint.weather ? `${Math.round(checkpoint.weather.wind_mph)} mph` : "n/a"}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}