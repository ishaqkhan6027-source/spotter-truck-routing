import * as L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import { checkpointLabel, formatTime } from "../format";
import { HeatCorridor } from "../heatCorridor";
import { RISK_COLORS, routeColor } from "../risk";
import type { Checkpoint, HeatmapResponse, Place, TripResponse } from "../types";

interface Props {
  trip: TripResponse | null;
  selectedRouteId: string | null;
  selectedCheckpoint: number | null;
  heatmap: HeatmapResponse | null;
  hourIndex: number;
  showHeat: boolean;
  spacingMiles: number;
  onSelectRoute: (routeId: string) => void;
  onSelectCheckpoint: (routeId: string, index: number) => void;
}

interface RouteLayers {
  line: L.Polyline;
  dots: L.CircleMarker[];
  radius: number;
}

const US_CENTER: L.LatLngTuple = [39.5, -98.35];

function tooltipFor(checkpoint: Checkpoint): HTMLElement {
  const element = document.createElement("div");
  element.textContent =
    `${checkpointLabel(checkpoint)} · ${checkpoint.risk.overall} · ${formatTime(checkpoint.eta)}`;
  return element;
}

function addPin(group: L.LayerGroup, place: Place, label: string) {
  L.marker([place.lat, place.lng], {
    icon: L.divIcon({
      className: "pin-anchor",
      html: `<span class="pin">${label}</span>`,
      iconSize: [0, 0],
    }),
    interactive: false,
    keyboard: false,
    zIndexOffset: 1000,
  }).addTo(group);
}

/** Restyles existing layers in place: no rebuild when the selection changes. */
function applySelection(layers: Map<string, RouteLayers>, selectedId: string | null) {
  layers.forEach(({ line, dots, radius }, id) => {
    const selected = id === selectedId;
    line.setStyle({ weight: selected ? 7 : 4, opacity: selected ? 0.95 : 0.5 });
    for (const dot of dots) {
      dot.setStyle({
        weight: selected ? 2 : 1,
        opacity: selected ? 1 : 0.6,
        fillOpacity: selected ? 1 : 0.6,
      });
      dot.setRadius(selected ? radius : 3);
    }
  });
  const selectedLayers = selectedId ? layers.get(selectedId) : undefined;
  if (selectedLayers) {
    selectedLayers.line.bringToFront();
    selectedLayers.dots.forEach((dot) => dot.bringToFront());
  }
}

export function MapView({
  trip,
  selectedRouteId,
  selectedCheckpoint,
  heatmap,
  hourIndex,
  showHeat,
  spacingMiles,
  onSelectRoute,
  onSelectCheckpoint,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tripLayerRef = useRef<L.LayerGroup | null>(null);
  const routeLayersRef = useRef<Map<string, RouteLayers>>(new Map());
  const ringRef = useRef<L.CircleMarker | null>(null);
  const heatRef = useRef<HeatCorridor | null>(null);
  const handlersRef = useRef({ onSelectRoute, onSelectCheckpoint });

  useEffect(() => {
    handlersRef.current = { onSelectRoute, onSelectCheckpoint };
  });

  // 1. Create the map once.
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const map = L.map(container, {
      renderer: L.canvas({ tolerance: 6 }), // canvas keeps hundreds of markers smooth
    }).setView(US_CENTER, 4);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);

    tripLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(container);

    return () => {
      observer.disconnect();
      map.remove();
      mapRef.current = null;
      tripLayerRef.current = null;
      ringRef.current = null;
      routeLayersRef.current.clear();
    };
  }, []);

  // 2. Draw routes and checkpoints whenever a new trip arrives.
  useEffect(() => {
    const map = mapRef.current;
    const group = tripLayerRef.current;
    if (!map || !group) return;

    group.clearLayers();
    routeLayersRef.current.clear();
    if (!trip) return;

    const bounds = L.latLngBounds([]);
    trip.routes.forEach((route, index) => {
      const color = routeColor(index);
      const latLngs = route.coordinates.map(([lng, lat]): L.LatLngTuple => [lat, lng]);

      const line = L.polyline(latLngs, {
        color,
        weight: 4,
        opacity: 0.5,
        smoothFactor: 1.5,
        lineJoin: "round",
      }).addTo(group);
      line.on("click", () => handlersRef.current.onSelectRoute(route.id));
      bounds.extend(line.getBounds());

      const dots = route.checkpoints.map((checkpoint) => {
        const dot = L.circleMarker([checkpoint.lat, checkpoint.lng], {
          radius: 3.5,
          color: "#ffffff",
          weight: 1,
          opacity: 0.6,
          fillColor: RISK_COLORS[checkpoint.risk.overall],
          fillOpacity: 0.6,
        }).addTo(group);
        dot.bindTooltip(() => tooltipFor(checkpoint), { direction: "top", offset: [0, -6] });
        dot.on("click", () => handlersRef.current.onSelectCheckpoint(route.id, checkpoint.index));
        return dot;
      });

      const radius = route.checkpoints.length > 60 ? 4 : route.checkpoints.length > 30 ? 5.5 : 7;
      routeLayersRef.current.set(route.id, { line, dots, radius });
    });

    addPin(group, trip.origin, "Start");
    addPin(group, trip.destination, "End");
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [48, 48] });
  }, [trip]);

  // 3. Highlight the selected route.
  useEffect(() => {
    applySelection(routeLayersRef.current, selectedRouteId);
  }, [trip, selectedRouteId]);

  // 4. Ring around the selected checkpoint.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    ringRef.current?.remove();
    ringRef.current = null;
    if (!trip || selectedCheckpoint === null) return;

    const route = trip.routes.find((candidate) => candidate.id === selectedRouteId);
    const checkpoint = route?.checkpoints[selectedCheckpoint];
    if (!checkpoint) return;

    const position = L.latLng(checkpoint.lat, checkpoint.lng);
    ringRef.current = L.circleMarker(position, {
      radius: 13,
      color: "#111827",
      weight: 3,
      fill: false,
      interactive: false,
    }).addTo(map);
    if (!map.getBounds().contains(position)) map.panTo(position);
  }, [trip, selectedRouteId, selectedCheckpoint]);

  // 5. Build the heat layer when new forecast data arrives.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !heatmap) return;
    const heat = new HeatCorridor(map, heatmap, spacingMiles);
    heatRef.current = heat;
    return () => {
      heat.destroy();
      heatRef.current = null;
    };
  }, [heatmap, spacingMiles]);

  // 6. Moving the slider only recolours the existing layer.
  useEffect(() => {
    heatRef.current?.setHour(hourIndex);
  }, [heatmap, hourIndex]);

  // 7. Show or hide the heat layer.
  useEffect(() => {
    heatRef.current?.setVisible(showHeat);
  }, [heatmap, showHeat]);

  return <div ref={containerRef} className="map" role="region" aria-label="Route map" />;
}