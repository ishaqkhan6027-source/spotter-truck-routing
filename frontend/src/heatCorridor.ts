import * as L from "leaflet";
import { RISK_COLORS, RISK_LEVELS } from "./risk";
import type { HeatmapResponse } from "./types";

const PANE = "heat";
const MIN_RADIUS_PX = 16;
const MAX_RADIUS_PX = 64;
const RADIUS_OVERLAP = 0.9; // x the point spacing, so neighbouring points merge into a band
const METERS_PER_MILE = 1609.344;
const EARTH_CIRCUMFERENCE_M = 40_075_016.686;
// Calm weather stays faint; dangerous weather is strong.
const OPACITY_BY_SCORE = [0.3, 0.5, 0.6, 0.68, 0.75];

export class HeatCorridor {
  private readonly map: L.Map;
  private readonly data: HeatmapResponse;
  private readonly radiusMeters: number;
  private readonly renderer: L.Canvas;
  private readonly layer: L.LayerGroup;
  private readonly markers: L.CircleMarker[];

  constructor(map: L.Map, data: HeatmapResponse, spacingMiles: number) {
    this.map = map;
    this.data = data;
    this.radiusMeters = spacingMiles * METERS_PER_MILE * RADIUS_OVERLAP;

    if (!map.getPane(PANE)) {
      const pane = map.createPane(PANE);
      pane.style.zIndex = "350"; // above the tiles, below routes and markers
      pane.style.pointerEvents = "none";
    }

    this.renderer = L.canvas({ pane: PANE, padding: 0.5 });
    this.layer = L.layerGroup();
    this.markers = data.points.map((cell) =>
      L.circleMarker([cell.lat, cell.lng], {
        renderer: this.renderer,
        stroke: false,
        interactive: false,
        fillOpacity: 0,
        radius: MIN_RADIUS_PX,
      }).addTo(this.layer),
    );

    map.on("zoomend", this.updateRadius);
    this.updateRadius();
    this.layer.addTo(map);
  }

  /** Keeps the band a sensible width on screen at every zoom level. */
  private readonly updateRadius = () => {
    const latitude = this.map.getCenter().lat;
    const metersPerPixel =
      (EARTH_CIRCUMFERENCE_M * Math.cos((latitude * Math.PI) / 180)) /
      (256 * 2 ** this.map.getZoom());
    const radius = Math.min(
      MAX_RADIUS_PX,
      Math.max(MIN_RADIUS_PX, this.radiusMeters / metersPerPixel),
    );
    for (const marker of this.markers) marker.setRadius(radius);
  };

  /** Recolours the layer for one forecast hour. Highest risk is drawn on top. */
  setHour(hour: number) {
    const drawn: { marker: L.CircleMarker; score: number }[] = [];
    this.markers.forEach((marker, index) => {
      const score = this.data.points[index].scores[hour] ?? -1;
      if (score < 0 || score >= RISK_LEVELS.length) {
        marker.setStyle({ fillOpacity: 0 });
        return;
      }
      marker.setStyle({
        fillColor: RISK_COLORS[RISK_LEVELS[score]],
        fillOpacity: OPACITY_BY_SCORE[score],
      });
      drawn.push({ marker, score });
    });
    drawn.sort((a, b) => a.score - b.score).forEach(({ marker }) => marker.bringToFront());
  }

  setVisible(visible: boolean) {
    if (visible) this.layer.addTo(this.map);
    else this.layer.remove();
  }

  destroy() {
    this.map.off("zoomend", this.updateRadius);
    this.layer.remove();
    if (this.map.hasLayer(this.renderer)) this.map.removeLayer(this.renderer);
  }
}