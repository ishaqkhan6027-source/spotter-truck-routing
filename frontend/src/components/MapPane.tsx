import { useEffect, useState } from "react";
import { useHeatmap } from "../hooks/useHeatmap";
import { defaultHour } from "../timeline";
import type { TripResponse } from "../types";
import { HeatmapTimeline } from "./HeatmapTimeline";
import { Legend } from "./Legend";
import { MapView } from "./MapView";

const PLAY_INTERVAL_MS = 500;

interface Props {
  trip: TripResponse | null;
  loading: boolean;
  selectedRouteId: string | null;
  selectedCheckpoint: number | null;
  onSelectRoute: (routeId: string) => void;
  onSelectCheckpoint: (routeId: string, index: number) => void;
}

// Slider state belongs to one trip: a new search starts again from the default hour.
interface Playback {
  trip: TripResponse;
  hour: number | null;
  playing: boolean;
}

export function MapPane({
  trip,
  loading,
  selectedRouteId,
  selectedCheckpoint,
  onSelectRoute,
  onSelectCheckpoint,
}: Props) {
  const heatmap = useHeatmap(trip);
  const [showHeat, setShowHeat] = useState(true);
  const [playback, setPlayback] = useState<Playback | null>(null);

  const data = heatmap.data;
  const fallbackHour = trip && data ? defaultHour(data, trip.departure_time) : 0;
  const current = trip && playback && playback.trip === trip ? playback : null;
  const hour = current?.hour ?? fallbackHour;
  const playing = current?.playing ?? false;
  const route = trip?.routes.find((candidate) => candidate.id === selectedRouteId) ?? trip?.routes[0];

  useEffect(() => {
    if (!playing || !trip || !data) return;
    const last = data.hours - 1;
    const timer = window.setInterval(() => {
      setPlayback((previous) => {
        const base =
          previous && previous.trip === trip && previous.hour !== null ? previous.hour : fallbackHour;
        return { trip, hour: base >= last ? 0 : base + 1, playing: true };
      });
    }, PLAY_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [playing, trip, data, fallbackHour]);

  function changeHour(next: number) {
    if (trip) setPlayback({ trip, hour: next, playing: false });
  }

  function togglePlaying() {
    if (trip) setPlayback({ trip, hour, playing: !playing });
  }

  return (
    <section className="map-card" aria-label="Map and forecast timeline">
      <div className="map-stage">
        <MapView
          trip={trip}
          selectedRouteId={selectedRouteId}
          selectedCheckpoint={selectedCheckpoint}
          heatmap={data}
          hourIndex={hour}
          showHeat={showHeat}
          spacingMiles={trip?.corridor.spacing_miles ?? 10}
          onSelectRoute={onSelectRoute}
          onSelectCheckpoint={onSelectCheckpoint}
        />
        <Legend />
        {loading && (
          <div className="map-overlay" role="status">
            <span>Calculating routes and weather…</span>
          </div>
        )}
      </div>

      {trip && route && (
        <HeatmapTimeline
          state={heatmap}
          hour={hour}
          playing={playing}
          showHeat={showHeat}
          departureIso={trip.departure_time}
          durationSeconds={route.duration_seconds}
          routeName={route.name}
          loadWeightLb={trip.load_weight_lb}
          onHourChange={changeHour}
          onTogglePlaying={togglePlaying}
          onToggleHeat={setShowHeat}
        />
      )}
    </section>
  );
}