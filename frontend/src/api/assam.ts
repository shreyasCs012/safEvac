export type AssamStation = {
  station_code: string;
  station_name: string;
  river_name: string | null;
  latitude: number | null;
  longitude: number | null;
  coordinate_verification_status: string;
  coordinate_source: string | null;
  coordinate_precision: string | null;
  notes: string;
  mappable: boolean;
  latest_status?: "normal" | "warning" | "danger" | "unknown";
  rp100_hazard_level?: number | null;
};

export type AssamObservation = {
  date: string;
  station_code: string;
  station_name: string;
  level_mean: number | null;
  level_max: number | null;
  warning_level: number | null;
  danger_level: number | null;
  split: string;
};

export type AssamModelInfo = {
  available: boolean;
  model_type?: string;
  training_partition?: string;
  validation_partition?: string;
  test_partition?: string;
  features?: string[];
  evaluation_metrics?: Array<Record<string, unknown>>;
  limitations?: string[];
  inference_artifacts_available?: boolean;
};

export type AssamBacktest = {
  available: boolean;
  prediction_type: "retrospective_backtest";
  target: string;
  target_definition: string;
  model_id: string;
  evaluation_partition: string;
  metrics: { rows: number; tp: number; fp: number; fn: number; tn: number; precision: number; recall: number; f1: number };
  predictions: Array<{
    input_observation_date: string;
    target_observation_date: string;
    probability: number;
    observed_future_level_max: number | null;
    threshold: number | null;
    predicted_exceedance: boolean;
    observed_exceedance: boolean;
  }>;
  limitations: string[];
};

export type StationPerformance = {
  target: string;
  partition: string;
  stations: Array<{ station_code: string; rows: number; precision: number; recall: number; f1: number; false_negatives: number }>;
};

export type AssamFeatureInventory = {
  feature_order: string[];
  features: Array<{ name: string; description: string; unit: string; availability: string; position: number }>;
  model_preprocessing: string[];
  split_policy: string;
  source_semantics: string;
  inference_from_uploaded_observations: string;
  inference_unavailable_reason: string;
  feature_importance: null;
  feature_importance_note: string;
};

export type ScenarioRow = {
  row_number: number; station_code: string; observed_at: string | null; water_level: number | null;
  water_level_unit: string; source: string; quality_flag: string; status: string; reason: string;
  errors: string[]; warnings: string[]; record_type: string; model_probability: number | null;
};
export type AssamScenario = {
  scenario_only: boolean; rows: ScenarioRow[]; row_count: number; accepted_rows: number;
  model_inference: string; model_inference_reason?: string; classification_note?: string;
  label?: string; threshold_caveat?: string; threshold_reference_date?: string;
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(apiUrl(url), { signal });
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json() as Promise<T>;
}

export type FloodHazardInfo = {
  available: boolean;
  source?: string;
  license?: string;
  citation?: string;
  bounds?: [number, number, number, number];
  tile_url?: string;
  message?: string;
  classes?: Array<{ color: string; codes: number[]; label: string }>;
};

export type EvacuationShelter = {
  name: string;
  category: string;
  lat: number;
  lon: number;
  hazard_level: number | null;
  outside_mapped_flood?: boolean;
};

export type EvacuationRouteAlternative = {
  rank: number;
  shelter: EvacuationShelter;
  distance_m: number;
  estimated_time_min: number;
  avoids_all_mapped_hazard: boolean;
  hazard_edges_crossed: number;
  max_hazard_level_crossed: number;
  geojson: GeoJSON.Feature<GeoJSON.LineString>;
};

export type EvacuationRouteResult = {
  available: boolean;
  label: string;
  reason?: string;
  message?: string;
  origin?: {
    lat: number;
    lon: number;
    snapped_lat: number;
    snapped_lon: number;
    snap_distance_m: number;
    hazard_level: number | null;
  };
  shelter?: EvacuationShelter;
  distance_m?: number;
  estimated_time_min?: number;
  avoids_all_mapped_hazard?: boolean;
  hazard_edges_crossed?: number;
  max_hazard_level_crossed?: number;
  geojson?: GeoJSON.Feature<GeoJSON.LineString>;
  alternatives?: EvacuationRouteAlternative[];
  attribution?: string;
};

export type IndiaDangerZone = {
  id: string;
  name: string;
  state: string;
  basin: string;
  lat: number;
  lon: number;
  has_local_gauge_archive: boolean;
  station_code: string | null;
  rp100_hazard_level: number | null;
};

export type LiveWeatherAdvisory = {
  available: boolean;
  is_live_weather: boolean;
  simulated_storm: boolean;
  lat: number;
  lon: number;
  timezone?: string;
  observed_at?: string;
  current?: {
    temperature_c: number;
    humidity_pct: number;
    wind_speed_kmh: number;
    precipitation_mm: number;
    rain_mm: number;
    weather_code: number;
    condition: string;
  };
  forecast?: {
    next_6h_rain_mm: number;
    next_24h_rain_mm: number;
    next_48h_rain_mm: number;
    peak_hourly_rain_mm: number;
    max_precip_prob_24h: number;
  };
  rp100_center_level: number;
  rp100_nearby_level: number;
  flood_risk_level: "low" | "watch" | "elevated" | "high";
  alert_recommended: boolean;
  headline: string;
  reason: string;
  guidelines: string[];
  source: string;
  disclaimer: string;
};

export const getAssamStations = (signal?: AbortSignal) => getJson<{ stations: AssamStation[]; count: number; coordinate_reference: string }>("/api/assam/stations", signal);
export const getIndiaDangerZones = (signal?: AbortSignal) => getJson<{ zones: IndiaDangerZone[]; count: number; note: string }>("/api/assam/danger-zones", signal);
export const getLiveWeather = (lat: number, lon: number, simulateStorm = false, signal?: AbortSignal) =>
  getJson<LiveWeatherAdvisory>(`/api/assam/weather?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}&simulate_storm=${simulateStorm ? "true" : "false"}`, signal);
export const getAssamFloodHazard = (signal?: AbortSignal) => getJson<FloodHazardInfo>("/api/assam/flood-hazard", signal);
export const getAssamEvacShelters = (lat: number, lon: number, signal?: AbortSignal) => getJson<{ shelters: EvacuationShelter[]; count: number; label: string; attribution: string }>(`/api/assam/evacuation/shelters?lat=${lat}&lon=${lon}&limit=80`, signal);
export const getAssamEvacRoute = (lat: number, lon: number, signal?: AbortSignal) => getJson<EvacuationRouteResult>(`/api/assam/evacuation/route?lat=${lat}&lon=${lon}&max_routes=3`, signal);
export const getAssamStation = (code: string, signal?: AbortSignal) => getJson<{ station: AssamStation }>(`/api/assam/stations/${encodeURIComponent(code)}`, signal);
export const getAssamHistory = (code: string, signal?: AbortSignal) => getJson<{ station: AssamStation; records: AssamObservation[]; count: number }>(`/api/assam/stations/${encodeURIComponent(code)}/history?limit=2000`, signal);
export const getAssamModelInfo = (signal?: AbortSignal) => getJson<AssamModelInfo>("/api/assam/model-info", signal);
export const getAssamFeatureInventory = (signal?: AbortSignal) => getJson<AssamFeatureInventory>("/api/assam/models/features", signal);
export const getAssamScenarioExample = (name: "normal" | "emergency", signal?: AbortSignal) => getJson<AssamScenario>(`/api/assam/scenarios/examples/${name}`, signal);
export async function validateAssamScenario(content: string): Promise<AssamScenario> {
  const response = await fetch(apiUrl("/api/assam/scenarios/validate"), { method: "POST", headers: { "Content-Type": "text/csv" }, body: content });
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json() as Promise<AssamScenario>;
}
export async function downloadAssamScenarioTemplate() {
  const response = await fetch(apiUrl("/api/assam/scenarios/template"));
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = "assam_scenario_template.csv"; anchor.click();
  URL.revokeObjectURL(url);
}
export async function downloadAssamScenarioExample(name: "normal" | "emergency") {
  const response = await fetch(apiUrl(`/api/assam/scenarios/examples/${name}.csv`));
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = `assam_${name}_synthetic_demo.csv`; anchor.click();
  URL.revokeObjectURL(url);
}
export const getAssamStationPerformance = (target: string, signal?: AbortSignal) => getJson<StationPerformance>(`/api/assam/model-performance?target=${encodeURIComponent(target)}`, signal);
export const getAssamBacktest = (code: string, target: string, from?: string, to?: string, signal?: AbortSignal) => {
  const params = new URLSearchParams({ target });
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  return getJson<AssamBacktest>(`/api/assam/stations/${encodeURIComponent(code)}/backtest?${params.toString()}`, signal);
};
