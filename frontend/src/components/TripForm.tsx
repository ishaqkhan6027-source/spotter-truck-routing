import { type FormEvent, useState } from "react";
import { toLocalInputValue } from "../format";
import type { IntervalMiles, LocationInput, TripRequest } from "../types";
import { PlaceInput, type PlaceFieldValue } from "./PlaceInput";

const INTERVALS: IntervalMiles[] = [10, 25, 50];
const LOAD_PRESETS = [10_000, 30_000, 45_000, 80_000];
const MAX_LOAD_LB = 100_000;
const DAY_MS = 24 * 60 * 60 * 1000;

interface Props {
  loading: boolean;
  onSubmit: (request: TripRequest) => void;
}

function defaultDeparture(): string {
  const date = new Date(Date.now() + 60 * 60 * 1000);
  date.setMinutes(Math.ceil(date.getMinutes() / 15) * 15, 0, 0);
  return toLocalInputValue(date);
}

function toLocation(field: PlaceFieldValue): LocationInput {
  return field.place ?? field.text.trim();
}

export function TripForm({ loading, onSubmit }: Props) {
  const [origin, setOrigin] = useState<PlaceFieldValue>({ text: "", place: null });
  const [destination, setDestination] = useState<PlaceFieldValue>({ text: "", place: null });
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState("45000");
  const [spacing, setSpacing] = useState<IntervalMiles>(25);
  const [formError, setFormError] = useState<string | null>(null);
  const [limits] = useState(() => ({
    min: toLocalInputValue(new Date()),
    max: toLocalInputValue(new Date(Date.now() + 7 * DAY_MS - 60_000)),
  }));

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!origin.text.trim() || !destination.text.trim()) {
      setFormError("Enter both an origin and a destination.");
      return;
    }
    const departureDate = new Date(departure);
    if (!departure || Number.isNaN(departureDate.getTime())) {
      setFormError("Choose a departure date and time.");
      return;
    }
    const loadValue = Number(load);
    if (!load.trim() || !Number.isFinite(loadValue) || loadValue < 0 || loadValue > MAX_LOAD_LB) {
      setFormError(`Load weight must be between 0 and ${MAX_LOAD_LB.toLocaleString("en-US")} lb.`);
      return;
    }

    setFormError(null);
    onSubmit({
      origin: toLocation(origin),
      destination: toLocation(destination),
      departure_time: departureDate.toISOString(),
      load_weight_lb: loadValue,
      interval_miles: spacing,
    });
  }

    return (
    <form className="search-card" onSubmit={handleSubmit} noValidate>
      <div className="search-grid">
        <PlaceInput
          label="Origin"
          value={origin}
          onChange={setOrigin}
          placeholder="e.g. Dallas, TX"
        />
        <PlaceInput
          label="Destination"
          value={destination}
          onChange={setDestination}
          placeholder="e.g. Denver, CO"
        />
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            value={departure}
            min={limits.min}
            max={limits.max}
            onChange={(event) => setDeparture(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input
            id="load"
            type="number"
            inputMode="numeric"
            min={0}
            max={MAX_LOAD_LB}
            step={500}
            value={load}
            onChange={(event) => setLoad(event.target.value)}
          />
        </div>
        <div className="field">
          <span className="label" id="spacing-label">
            Checkpoint every
          </span>
          <div className="segmented" role="group" aria-labelledby="spacing-label">
            {INTERVALS.map((miles) => (
              <button
                key={miles}
                type="button"
                aria-pressed={spacing === miles}
                onClick={() => setSpacing(miles)}
              >
                {miles} mi
              </button>
            ))}
          </div>
        </div>
        <button type="submit" className="primary search-button" disabled={loading}>
          {loading ? "Calculating…" : "Find the safest route"}
        </button>
      </div>

      <div className="search-extras">
        <span className="extras-label">Load presets</span>
        <div className="presets">
          {LOAD_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              className="preset"
              onClick={() => setLoad(String(preset))}
            >
              {preset.toLocaleString("en-US")}
            </button>
          ))}
        </div>
        <span className="hint">
          Heavy loads raise wind risk: over 30,000 lb at 45 - 54 mph is No Travel, over 40,000 lb at
          35 - 44 mph is Severe.
        </span>
        <button
          type="button"
          className="link-button"
          onClick={() => {
            setOrigin({ text: "Dallas, TX", place: null });
            setDestination({ text: "Denver, CO", place: null });
          }}
        >
          Use an example (Dallas to Denver)
        </button>
      </div>

      {formError && (
        <p className="error-text" role="alert">
          {formError}
        </p>
      )}
    </form>
  )}