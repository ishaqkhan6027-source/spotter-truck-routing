export type RiskName = "Low" | "Moderate" | "High" | "Severe" | "No Travel";
export type CheckpointKind = "start" | "checkpoint" | "end";
export type IntervalMiles = 10 | 25 | 50;

export interface Place {
  label: string;
  lng: number;
  lat: number;
}

export type LocationInput = string | Place;

export interface TripRequest {
  origin: LocationInput;
  destination: LocationInput;
  departure_time: string;
  load_weight_lb: number;
  interval_miles: IntervalMiles;
}

export interface Weather {
  wind_mph: number;
  gust_mph: number | null;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface Risk {
  overall: RiskName;
  overall_score: number;
  wind: RiskName;
  rain: RiskName;
  snow: RiskName;
  reasons: string[];
}

export interface Checkpoint {
  index: number;
  kind: CheckpointKind;
  mile: number;
  lng: number;
  lat: number;
  eta: string;
  segment_miles: number;
  weather_available: boolean;
  weather: Weather | null;
  risk: Risk;
}

export interface RouteSummary {
  miles_by_level: Record<RiskName, number>;
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  average_risk: number;
  worst_level: RiskName;
  duration_seconds: number;
  missing_weather_count: number;
}

export interface RouteOption {
  id: string;
  name: string;
  source: "mapbox" | "detour";
  distance_miles: number;
  duration_seconds: number;
  coordinates: [number, number][]; // [lng, lat]
  checkpoints: Checkpoint[];
  missing_weather_count: number;
  summary: RouteSummary;
  rank: number;
  recommended: boolean;
  vs_recommended: string | null;
}

export interface Recommendation {
  route_id: string;
  route_name: string;
  reason: string;
  extra_minutes_vs_fastest: number;
  advisories: string[];
}

export interface TripResponse {
  origin: Place;
  destination: Place;
  departure_time: string;
  load_weight_lb: number;
  interval_miles: IntervalMiles;
  recommendation: Recommendation | null;
  routes: RouteOption[];
  corridor: Corridor;   
  
}

export interface Corridor {
  spacing_miles: number;
  points: [number, number][]; // [lng, lat]
}

export interface HeatmapCell {
  lng: number;
  lat: number;
  scores: number[]; // 0-4 per hour (Low to No Travel), -1 when there is no forecast
}

export interface HeatmapResponse {
  start: string; // ISO time of hour 0
  hours: number; // 49: now through now + 48 h
  points: HeatmapCell[];
}