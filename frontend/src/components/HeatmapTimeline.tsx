import { formatHour, formatTime } from "../format";
import type { HeatmapState } from "../hooks/useHeatmap";
import { hourToDate, tripWindow } from "../timeline";

interface Props {
  state: HeatmapState;
  hour: number;
  playing: boolean;
  showHeat: boolean;
  departureIso: string;
  durationSeconds: number;
  routeName: string;
  loadWeightLb: number;
  onHourChange: (hour: number) => void;
  onTogglePlaying: () => void;
  onToggleHeat: (show: boolean) => void;
}

export function HeatmapTimeline({
  state,
  hour,
  playing,
  showHeat,
  departureIso,
  durationSeconds,
  routeName,
  loadWeightLb,
  onHourChange,
  onTogglePlaying,
  onToggleHeat,
}: Props) {
  if (state.status === "loading" || state.status === "idle") {
    return (
      <section className="timeline" aria-label="Weather forecast timeline">
        <p className="muted" role="status">
          Loading the 48-hour forecast…
        </p>
      </section>
    );
  }

  if (state.status === "error") {
    return (
      <section className="timeline" aria-label="Weather forecast timeline">
        <p className="error-text" role="alert">
          Heatmap unavailable: {state.error} The routes above are not affected.
        </p>
      </section>
    );
  }

  const { data } = state;
  const last = data.hours - 1;
  const label = `${formatHour(hourToDate(data, hour))} (${hour === 0 ? "now" : `+${hour} h`})`;
  const onRoad = tripWindow(data, departureIso, durationSeconds);

  return (
    <section className="timeline" aria-label="Weather forecast timeline">
      <div className="timeline-head">
        <strong>{label}</strong>
        <span className="timeline-actions">
          <button type="button" className="preset" onClick={onTogglePlaying}>
            {playing ? "Pause" : "Play"}
          </button>
          <label className="check">
            <input
              type="checkbox"
              checked={showHeat}
              onChange={(event) => onToggleHeat(event.target.checked)}
            />
            Heatmap
          </label>
        </span>
      </div>

      <input
        className="slider"
        type="range"
        min={0}
        max={last}
        step={1}
        value={hour}
        aria-label="Forecast hour"
        aria-valuetext={label}
        onChange={(event) => onHourChange(Number(event.target.value))}
      />
      <div className="window-track" aria-hidden="true">
        {onRoad.width > 0 && (
          <div className="window-band" style={{ left: `${onRoad.left}%`, width: `${onRoad.width}%` }} />
        )}
      </div>
      <div className="timeline-scale" aria-hidden="true">
        <span>Now</span>
        <span>+{Math.round(last / 2)} h</span>
        <span>+{last} h</span>
      </div>
      <p className="hint">
        Colour is the worst of wind, rain and snow for a {loadWeightLb.toLocaleString("en-US")} lb load.
        The blue band is when {routeName} has the truck on the road ({formatTime(departureIso)} to{" "}
        {formatTime(onRoad.arrival.toISOString())}).
      </p>
    </section>
  );
}