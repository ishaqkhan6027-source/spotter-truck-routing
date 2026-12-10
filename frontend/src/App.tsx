import { useEffect, useRef, useState } from "react";
import { fetchRoutes, isAbortError } from "./api";
import { CheckpointPanel } from "./components/CheckpointPanel";
import { MapPane } from "./components/MapPane";
import { RecommendationBanner } from "./components/RecommendationBanner";
import { RouteCard } from "./components/RouteCard";
import { TripForm } from "./components/TripForm";
import { WeatherIcon } from "./components/WeatherIcon";
import { formatDateTime, shortLabel } from "./format";
import { routeColor } from "./risk";
import type { TripRequest, TripResponse } from "./types";

type Status = "idle" | "loading" | "success" | "error";

export default function App() {
  const [status, setStatus] = useState<Status>("idle");
  const [trip, setTrip] = useState<TripResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [selectedCheckpoint, setSelectedCheckpoint] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  async function handleSubmit(request: TripRequest) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setStatus("loading");
    setError(null);
    try {
      const result = await fetchRoutes(request, controller.signal);
      setTrip(result);
      setSelectedRouteId(result.recommendation?.route_id ?? result.routes[0]?.id ?? null);
      setSelectedCheckpoint(null);
      setStatus("success");
    } catch (caught) {
      if (isAbortError(caught)) return; // superseded by a newer request
      setError(caught instanceof Error ? caught.message : "Something went wrong.");
      setStatus("error");
    }
  }

  function selectRoute(routeId: string) {
    setSelectedRouteId(routeId);
    setSelectedCheckpoint(null);
  }

  function selectCheckpoint(routeId: string, index: number) {
    setSelectedRouteId(routeId);
    setSelectedCheckpoint(index);
  }

  const selectedRoute = trip?.routes.find((route) => route.id === selectedRouteId);
  const rankedRoutes = trip ? [...trip.routes].sort((a, b) => a.rank - b.rank) : [];

  return (
    <div className="page">
      <header className="topbar">
        <WeatherIcon level="Low" size={52} />
        <div>
          <h1>Weather-Aware Truck Routing</h1>
          <p>Choose the safest route by weather, load weight and travel time.</p>
        </div>
      </header>

      <main className="page-main">
        <TripForm loading={status === "loading"} onSubmit={handleSubmit} />

        {error && (
          <div className="alert" role="alert">
            {error}
          </div>
        )}

        {trip && (
          <section className="results" aria-label="Route options">
            <div className="results-top">
              <div className="trip-summary">
                <h2>
                  {shortLabel(trip.origin.label)} → {shortLabel(trip.destination.label)}
                </h2>
                <p>
                  Departs {formatDateTime(trip.departure_time)} ·{" "}
                  {trip.load_weight_lb.toLocaleString("en-US")} lb · checkpoint every{" "}
                  {trip.interval_miles} mi
                </p>
              </div>
              {trip.recommendation && <RecommendationBanner recommendation={trip.recommendation} />}
            </div>

            <ul className="route-grid">
              {rankedRoutes.map((route) => (
                <li key={route.id}>
                  <RouteCard
                    route={route}
                    color={routeColor(trip.routes.findIndex((candidate) => candidate.id === route.id))}
                    selected={route.id === selectedRouteId}
                    onSelect={() => selectRoute(route.id)}
                  />
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="workspace">
          <aside className="details" aria-label="Checkpoint details">
            {selectedRoute ? (
              <CheckpointPanel
                route={selectedRoute}
                selectedIndex={selectedCheckpoint}
                onSelect={(index) => selectCheckpoint(selectedRoute.id, index)}
              />
            ) : (
              <div className="empty-state">
                <WeatherIcon level="Moderate" size={72} />
                <strong>No trip yet</strong>
                <span>
                  Enter a trip above. You will see three routes compared here, with weather and ETA
                  for every checkpoint.
                </span>
              </div>
            )}
          </aside>

          <MapPane
            trip={trip}
            loading={status === "loading"}
            selectedRouteId={selectedRouteId}
            selectedCheckpoint={selectedCheckpoint}
            onSelectRoute={selectRoute}
            onSelectCheckpoint={selectCheckpoint}
          />
        </section>
      </main>
    </div>
  );
}