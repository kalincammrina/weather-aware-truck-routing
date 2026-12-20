// Shapes of the Django API responses (see backend/planner/service.py).

export type LatLngTuple = [number, number];

export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface Checkpoint {
  index: number;
  miles: number;
  lat: number;
  lon: number;
  eta: string;
  covers: [number, number];
  weather: {
    wind_mph: number;
    gust_mph: number | null;
    rain_in_hr: number;
    snow_in_hr: number;
    temp_f: number | null;
  };
  risk: {
    level: number;
    label: string;
    wind: number;
    rain: number;
    snow: number;
    reasons: string[];
  };
}

export interface Stop {
  kind: "break" | "rest";
  lat: number;
  lon: number;
  miles: number;
  drive_s: number;
  duration_s: number;
  start: string;
}

export interface RiskSegment {
  level: number;
  start: number;
  end: number;
  path: LatLngTuple[];
}

export interface Track {
  path: LatLngTuple[];
  miles: number[];
  drive_s: number[];
}

export type LevelKey = "low" | "moderate" | "high" | "severe" | "no_travel";

export interface Route {
  id: string;
  name: string;
  via: string;
  recommended: boolean;
  fastest: boolean;
  distance_mi: number;
  drive_s: number;
  stop_s: number;
  total_s: number;
  departure: string;
  arrival: string;
  miles_by_level: Record<LevelKey, number>;
  avg_risk: number;
  max_level: number;
  stops: Stop[];
  track: Track;
  segments: RiskSegment[];
  checkpoints: Checkpoint[];
}

export interface Plan {
  plan_id: string;
  request: {
    origin: Place;
    destination: Place;
    departure: string;
    load_lb: number;
    interval_mi: number;
    hos: boolean;
  };
  routes: Route[];
  recommendation: {
    route_id: string;
    ranking: string[];
    reasons: string[];
    warnings: string[];
  };
}

export interface PlanInput {
  origin: Place;
  destination: Place;
  departure: string; // ISO 8601
  load_lb: number;
  interval_mi: 10 | 25 | 50;
  hos: boolean;
}

/** Corridor grid; per-cell values are stored cell-major: cell k, hour h -> k * frames + h. */
export interface Heatmap {
  bounds: { south: number; north: number; west: number; east: number };
  cols: number;
  rows: number;
  cells: number[];
  start: string;
  times: string[];
  frames: number;
  scale: { score: number; wind_mph: number; rain_in: number; snow_in: number };
  wind_score: number[];
  rain_score: number[];
  snow_score: number[];
  wind_mph: number[];
  rain_in: number[];
  snow_in: number[];
}

export type HeatMetric = "risk" | "wind" | "rain" | "snow";
