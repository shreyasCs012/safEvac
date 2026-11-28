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

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json() as Promise<T>;
}

export const getAssamStations = (signal?: AbortSignal) => getJson<{ stations: AssamStation[]; count: number; coordinate_reference: string }>("/api/assam/stations", signal);
export const getAssamStation = (code: string, signal?: AbortSignal) => getJson<{ station: AssamStation }>(`/api/assam/stations/${encodeURIComponent(code)}`, signal);
export const getAssamHistory = (code: string, signal?: AbortSignal) => getJson<{ station: AssamStation; records: AssamObservation[]; count: number }>(`/api/assam/stations/${encodeURIComponent(code)}/history?limit=2000`, signal);
export const getAssamModelInfo = (signal?: AbortSignal) => getJson<AssamModelInfo>("/api/assam/model-info", signal);
export const getAssamStationPerformance = (target: string, signal?: AbortSignal) => getJson<StationPerformance>(`/api/assam/model-performance?target=${encodeURIComponent(target)}`, signal);
export const getAssamBacktest = (code: string, target: string, from?: string, to?: string, signal?: AbortSignal) => {
  const params = new URLSearchParams({ target });
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  return getJson<AssamBacktest>(`/api/assam/stations/${encodeURIComponent(code)}/backtest?${params.toString()}`, signal);
};
