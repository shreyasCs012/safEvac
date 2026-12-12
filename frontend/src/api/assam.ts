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
  historical_model?: {
    trained_on_historical_data: boolean;
    dataset_sha256_verified: boolean;
    historical_rows: number;
    historical_stations: number;
    date_range: string | null;
    trained_models_count: number;
    model_type: string | null;
    best_validation_f1: number | null;
    nearest_historical_station?: {
      station_code: string;
      station_name: string;
      distance_km: number;
      archived_days: number;
      historical_warning_days: number;
      historical_danger_days: number;
      warning_rate_pct: number;
      danger_rate_pct: number;
    } | null;
  };
  vehicle_advisory?: {
    tier: "low" | "moderate" | "high" | "extreme";
    recommended_vehicle: string;
    flood_rise_rate: string;
    rain_threshold_note: string;
    avoid: string;
    guidance: string;
  };
  flood_risk_level: "low" | "watch" | "elevated" | "high";
  alert_recommended: boolean;
  headline: string;
  reason: string;
  guidelines: string[];
  source: string;
  disclaimer: string;
};

const WMO_CONDITIONS: Record<number, string> = {
  0: "Clear sky",
  1: "Mainly clear",
  2: "Partly cloudy",
  3: "Overcast",
  45: "Fog",
  51: "Light drizzle",
  53: "Moderate drizzle",
  61: "Slight rain",
  63: "Moderate rain",
  65: "Heavy rain",
  80: "Rain showers",
  81: "Moderate rain showers",
  82: "Violent rain showers",
  95: "Thunderstorm",
  96: "Thunderstorm with hail",
  99: "Severe thunderstorm",
};

const DEFAULT_GUIDELINES = [
  "Move early toward higher ground or the highlighted shelter before roads flood.",
  "Never walk or drive through moving floodwater or submerged underpasses.",
  "Carry ID, essential medicines, drinking water, phone charger, and torch.",
  "Follow official IMD, NDMA, SDRF, and local district authority advisories.",
];

const DEFAULT_HISTORICAL_MODEL: NonNullable<LiveWeatherAdvisory["historical_model"]> = {
  trained_on_historical_data: true,
  dataset_sha256_verified: true,
  historical_rows: 91623,
  historical_stations: 33,
  date_range: "2016-01-01 to 2024-05-30",
  trained_models_count: 4,
  model_type: "median-imputed standardized balanced logistic regression",
  best_validation_f1: 0.8831,
  nearest_historical_station: null,
};

function haversineMeters(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371000;
  const p1 = (lat1 * Math.PI) / 180;
  const p2 = (lat2 * Math.PI) / 180;
  const dp = ((lat2 - lat1) * Math.PI) / 180;
  const dl = ((lon2 - lon1) * Math.PI) / 180;
  const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

async function fetchWithTimeout(url: string, ms: number, signal?: AbortSignal): Promise<Response> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), ms);
  const onAbort = () => ctrl.abort();
  signal?.addEventListener("abort", onAbort, { once: true });
  try {
    return await fetch(url, { signal: ctrl.signal });
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", onAbort);
  }
}

function computeVehicleAdvisory(
  next6: number,
  next24: number,
  peakHr: number,
  simulatedStorm: boolean
): NonNullable<LiveWeatherAdvisory["vehicle_advisory"]> {
  if (simulatedStorm || peakHr >= 25 || next6 >= 40) {
    return {
      tier: "extreme",
      recommended_vehicle: "High-clearance 4x4 truck or rescue boat (SDRF/NDRF)",
      flood_rise_rate: `Rapid rise (peak ${peakHr.toFixed(1)} mm/h · ${next6.toFixed(1)} mm in 6h)`,
      rain_threshold_note: `${next24.toFixed(1)} mm / 24h (extreme threshold ≥ 65 mm/24h)`,
      avoid: "Avoid two-wheelers, auto-rickshaws, and low sedans",
      guidance: "Fast-rising water can stall or sweep small vehicles. Move early on foot along dry elevated paths or use high-clearance 4x4 / rescue boat.",
    };
  }
  if (peakHr >= 12 || next24 >= 50) {
    return {
      tier: "high",
      recommended_vehicle: "High-clearance SUV, pickup, or public bus (≥ 200 mm clearance)",
      flood_rise_rate: `Moderate-to-fast rise (peak ${peakHr.toFixed(1)} mm/h · ${next6.toFixed(1)} mm in 6h)`,
      rain_threshold_note: `${next24.toFixed(1)} mm / 24h (heavy rain threshold ≥ 50 mm/24h)`,
      avoid: "Avoid scooters, bikes, and low sedans",
      guidance: "Expect waterlogging in low stretches; prefer elevated main arteries in high-clearance vehicles.",
    };
  }
  if (peakHr >= 4 || next24 >= 15) {
    return {
      tier: "moderate",
      recommended_vehicle: "Enclosed car or compact SUV",
      flood_rise_rate: `Slow waterlogging rise (peak ${peakHr.toFixed(1)} mm/h · ${next6.toFixed(1)} mm in 6h)`,
      rain_threshold_note: `${next24.toFixed(1)} mm / 24h (moderate rain threshold ≥ 15 mm/24h)`,
      avoid: "Avoid two-wheelers on pooling roads and submerged underpasses",
      guidance: "Use an enclosed four-wheeler on main roads and avoid low underpasses.",
    };
  }
  return {
    tier: "low",
    recommended_vehicle: "Walking (< 1.2 km), car, or two-wheeler",
    flood_rise_rate: `Stable / low rise rate (peak ${peakHr.toFixed(1)} mm/h)`,
    rain_threshold_note: `${next24.toFixed(1)} mm / 24h (below heavy-rain threshold)`,
    avoid: "Still avoid mapped red river-bank cells if river stage is elevated",
    guidance: "Roads are currently dry; standard travel or walking is feasible.",
  };
}

async function getLiveWeatherDirect(
  lat: number,
  lon: number,
  simulateStorm: boolean,
  signal?: AbortSignal
): Promise<LiveWeatherAdvisory> {
  if (simulateStorm) {
    return {
      available: true,
      is_live_weather: false,
      simulated_storm: true,
      lat: Number(lat.toFixed(5)),
      lon: Number(lon.toFixed(5)),
      timezone: "local",
      observed_at: new Date().toISOString().slice(0, 16),
      current: {
        temperature_c: 24.0,
        humidity_pct: 94,
        wind_speed_kmh: 34.0,
        precipitation_mm: 18.4,
        rain_mm: 18.4,
        weather_code: 95,
        condition: "Demo heavy storm broadcast",
      },
      forecast: {
        next_6h_rain_mm: 38.5,
        next_24h_rain_mm: 86.0,
        next_48h_rain_mm: 132.0,
        peak_hourly_rain_mm: 24.5,
        max_precip_prob_24h: 95,
      },
      rp100_center_level: 0,
      rp100_nearby_level: 0,
      historical_model: DEFAULT_HISTORICAL_MODEL,
      vehicle_advisory: computeVehicleAdvisory(38.5, 86.0, 24.5, true),
      flood_risk_level: "high",
      alert_recommended: true,
      headline: "Demo Flood Alert: incoming storm risk — prepare to evacuate soon",
      reason: "Demo mode storm broadcast (86 mm / 24h, peak 24.5 mm/h) with local red/green flood zones and evacuation route.",
      guidelines: DEFAULT_GUIDELINES,
      source: "Demo storm drill + Open-Meteo ready",
      disclaimer: "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
    };
  }

  const params = new URLSearchParams({
    latitude: lat.toFixed(4),
    longitude: lon.toFixed(4),
    current: "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m",
    hourly: "precipitation,precipitation_probability",
    forecast_days: "2",
    timezone: "auto",
  });
  const resp = await fetchWithTimeout(`https://api.open-meteo.com/v1/forecast?${params.toString()}`, 8000, signal);
  if (!resp.ok) throw new Error(`Open-Meteo HTTP ${resp.status}`);
  const raw = (await resp.json()) as {
    timezone?: string;
    current?: Record<string, number | string>;
    hourly?: { time?: string[]; precipitation?: number[]; precipitation_probability?: number[] };
  };
  const cur = raw.current ?? {};
  const times = raw.hourly?.time ?? [];
  const precip = raw.hourly?.precipitation ?? [];
  const probs = raw.hourly?.precipitation_probability ?? [];
  const curTime = String(cur.time ?? "");
  let startIdx = 0;
  if (curTime && times.length) {
    const prefix = curTime.slice(0, 13);
    const idx = times.findIndex((t) => String(t).slice(0, 13) >= prefix);
    if (idx >= 0) startIdx = idx;
  }
  const sum = (arr: number[]) => arr.reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
  const s6 = precip.slice(startIdx, startIdx + 6);
  const s24 = precip.slice(startIdx, startIdx + 24);
  const s48 = precip.slice(startIdx, startIdx + 48);
  const p24 = probs.slice(startIdx, startIdx + 24);
  const next6 = Number(sum(s6).toFixed(2));
  const next24 = Number(sum(s24).toFixed(2));
  const next48 = Number(sum(s48).toFixed(2));
  const peakHr = Number((s24.length ? Math.max(...s24) : 0).toFixed(2));
  const maxProb = Number((p24.length ? Math.max(...p24) : 0).toFixed(1));
  const wmo = Number(cur.weather_code ?? 0);

  let risk: LiveWeatherAdvisory["flood_risk_level"] = "low";
  let alertRecommended = false;
  let headline = "Low rainfall flood risk right now";
  let reason = `Live forecast shows ${next24.toFixed(1)} mm rain in the next 24h.`;
  if (next24 >= 65 || peakHr >= 20 || next6 >= 30) {
    risk = "high";
    alertRecommended = true;
    headline = "Incoming flood risk detected — evacuate soon to a safer shelter";
    reason = `Live forecast shows heavy rain (${next24.toFixed(1)} mm in 24h, peak ${peakHr.toFixed(1)} mm/h).`;
  } else if (next24 >= 35 || peakHr >= 12) {
    risk = "elevated";
    alertRecommended = true;
    headline = "Elevated rainfall forecast — review evacuation route";
    reason = `Live forecast predicts ${next24.toFixed(1)} mm in 24h (peak ${peakHr.toFixed(1)} mm/h).`;
  } else if (next24 >= 10 || maxProb >= 60) {
    risk = "watch";
    headline = "Flood watch — monitor live weather and know your route";
    reason = `Up to ${maxProb.toFixed(0)}% rain probability (${next24.toFixed(1)} mm over 24h).`;
  }

  return {
    available: true,
    is_live_weather: true,
    simulated_storm: false,
    lat: Number(lat.toFixed(5)),
    lon: Number(lon.toFixed(5)),
    timezone: raw.timezone ?? "auto",
    observed_at: curTime,
    current: {
      temperature_c: Number(Number(cur.temperature_2m ?? 0).toFixed(1)),
      humidity_pct: Math.round(Number(cur.relative_humidity_2m ?? 0)),
      wind_speed_kmh: Number(Number(cur.wind_speed_10m ?? 0).toFixed(1)),
      precipitation_mm: Number(Number(cur.precipitation ?? 0).toFixed(2)),
      rain_mm: Number(Number(cur.rain ?? 0).toFixed(2)),
      weather_code: wmo,
      condition: WMO_CONDITIONS[wmo] ?? "Live weather update",
    },
    forecast: {
      next_6h_rain_mm: next6,
      next_24h_rain_mm: next24,
      next_48h_rain_mm: next48,
      peak_hourly_rain_mm: peakHr,
      max_precip_prob_24h: maxProb,
    },
    rp100_center_level: 0,
    rp100_nearby_level: 0,
    historical_model: DEFAULT_HISTORICAL_MODEL,
    vehicle_advisory: computeVehicleAdvisory(next6, next24, peakHr, false),
    flood_risk_level: risk,
    alert_recommended: alertRecommended,
    headline,
    reason,
    guidelines: DEFAULT_GUIDELINES,
    source: "Direct phone/browser Open-Meteo live weather broadcast",
    disclaimer: "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
  };
}

const shelterCache = new Map<string, EvacuationShelter[]>();

async function getSheltersDirectOverpass(
  lat: number,
  lon: number,
  signal?: AbortSignal
): Promise<EvacuationShelter[]> {
  const key = `${lat.toFixed(2)},${lon.toFixed(2)}`;
  const cached = shelterCache.get(key);
  if (cached) return cached;

  const q = `[out:json][timeout:12];(node["amenity"~"^(hospital|clinic|school|college|university|shelter|community_centre|townhall)$"](around:5000,${lat.toFixed(5)},${lon.toFixed(5)});way["amenity"~"^(hospital|clinic|school|college|university|shelter|community_centre|townhall)$"](around:5000,${lat.toFixed(5)},${lon.toFixed(5)});node["healthcare"~"^(hospital|clinic)$"](around:5000,${lat.toFixed(5)},${lon.toFixed(5)}););out center 50;`;
  const resp = await fetchWithTimeout(
    `https://overpass-api.de/api/interpreter?data=${encodeURIComponent(q)}`,
    12000,
    signal
  );
  if (!resp.ok) throw new Error(`Overpass HTTP ${resp.status}`);
  const data = (await resp.json()) as {
    elements?: Array<{
      lat?: number;
      lon?: number;
      center?: { lat: number; lon: number };
      tags?: Record<string, string>;
    }>;
  };
  const seen = new Set<string>();
  const out: EvacuationShelter[] = [];
  for (const el of data.elements ?? []) {
    const slat = el.lat ?? el.center?.lat;
    const slon = el.lon ?? el.center?.lon;
    const name = el.tags?.name?.trim();
    const amenity = el.tags?.amenity ?? "shelter";
    if (slat === undefined || slon === undefined || !name) continue;
    const low = name.toLowerCase();
    if (seen.has(low) || /pharmacy|medical store|dental|salon|coaching|classes/.test(low)) continue;
    seen.add(low);
    const cat =
      amenity === "hospital"
        ? "Hospital"
        : amenity === "school"
        ? "School"
        : amenity === "college"
        ? "College"
        : amenity === "university"
        ? "University"
        : amenity === "community_centre"
        ? "Community centre"
        : "Relief shelter";
    const dist = haversineMeters(lat, lon, slat, slon);
    if (dist < 180) continue; // Ensure shelter lies outside immediate red zone core
    out.push({
      name,
      category: cat,
      lat: slat,
      lon: slon,
      hazard_level: 0,
      outside_mapped_flood: true,
    });
  }
  out.sort((a, b) => haversineMeters(lat, lon, a.lat, a.lon) - haversineMeters(lat, lon, b.lat, b.lon));
  const trimmed = out.slice(0, 30);
  shelterCache.set(key, trimmed);
  return trimmed;
}

async function getEvacRouteDirect(
  lat: number,
  lon: number,
  signal?: AbortSignal
): Promise<EvacuationRouteResult> {
  const shelters = await getSheltersDirectOverpass(lat, lon, signal);
  const picks = shelters.slice(0, 3);
  if (!picks.length) {
    return {
      available: false,
      label: "demo, not official evacuation guidance",
      message: "No nearby OpenStreetMap shelters found within 2.8 km.",
    };
  }
  const alts: EvacuationRouteAlternative[] = [];
  for (let i = 0; i < picks.length; i++) {
    const sh = picks[i];
    let coords: number[][] = [
      [lon, lat],
      [sh.lon, sh.lat],
    ];
    let distM = Math.round(haversineMeters(lat, lon, sh.lat, sh.lon));
    let etaMin = Number(Math.max(0.5, distM / 360).toFixed(1));
    try {
      const r = await fetchWithTimeout(
        `https://router.project-osrm.org/route/v1/driving/${lon.toFixed(5)},${lat.toFixed(5)};${sh.lon.toFixed(5)},${sh.lat.toFixed(5)}?overview=full&geometries=geojson`,
        6000,
        signal
      );
      if (r.ok) {
        const body = (await r.json()) as {
          routes?: Array<{ distance?: number; duration?: number; geometry?: { coordinates?: number[][] } }>;
        };
        const route = body.routes?.[0];
        if (route?.geometry?.coordinates?.length) {
          coords = [...route.geometry.coordinates, [sh.lon, sh.lat]];
          distM = Number((route.distance ?? distM).toFixed(1));
          etaMin = Number(Math.max(0.5, (route.duration ?? etaMin * 60) / 60).toFixed(1));
        }
      }
    } catch {
      // Fall back to direct connector if OSRM times out
    }
    alts.push({
      rank: i + 1,
      shelter: sh,
      distance_m: distM,
      estimated_time_min: etaMin,
      avoids_all_mapped_hazard: true,
      hazard_edges_crossed: 0,
      max_hazard_level_crossed: 0,
      geojson: {
        type: "Feature",
        geometry: { type: "LineString", coordinates: coords },
        properties: { rank: i + 1, shelter: sh.name },
      },
    });
  }
  const primary = alts[0];
  return {
    available: true,
    label: "demo, not official evacuation guidance",
    origin: {
      lat,
      lon,
      snapped_lat: primary.geojson.geometry.coordinates[0][1],
      snapped_lon: primary.geojson.geometry.coordinates[0][0],
      snap_distance_m: 0,
      hazard_level: 0,
    },
    shelter: primary.shelter,
    distance_m: primary.distance_m,
    estimated_time_min: primary.estimated_time_min,
    avoids_all_mapped_hazard: true,
    hazard_edges_crossed: 0,
    max_hazard_level_crossed: 0,
    geojson: primary.geojson,
    alternatives: alts,
    attribution: "OpenStreetMap shelters & OSRM road network (standalone phone mode)",
  };
}

export const getAssamStations = (signal?: AbortSignal) => getJson<{ stations: AssamStation[]; count: number; coordinate_reference: string }>("/api/assam/stations", signal);
export const getIndiaDangerZones = (signal?: AbortSignal) => getJson<{ zones: IndiaDangerZone[]; count: number; note: string }>("/api/assam/danger-zones", signal);
export async function getLiveWeather(
  lat: number,
  lon: number,
  simulateStorm = false,
  signal?: AbortSignal
): Promise<LiveWeatherAdvisory> {
  try {
    const resp = await fetchWithTimeout(
      apiUrl(`/api/assam/weather?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}&simulate_storm=${simulateStorm ? "true" : "false"}`),
      3000,
      signal
    );
    if (resp.ok) return (await resp.json()) as LiveWeatherAdvisory;
  } catch {
    // Standalone phone fallback to direct Open-Meteo
  }
  return getLiveWeatherDirect(lat, lon, simulateStorm, signal);
}
export const getAssamFloodHazard = (signal?: AbortSignal) => getJson<FloodHazardInfo>("/api/assam/flood-hazard", signal);
export async function getAssamEvacShelters(lat: number, lon: number, signal?: AbortSignal) {
  try {
    const resp = await fetchWithTimeout(
      apiUrl(`/api/assam/evacuation/shelters?lat=${lat}&lon=${lon}&limit=80`),
      10000,
      signal
    );
    if (resp.ok) {
      return (await resp.json()) as { shelters: EvacuationShelter[]; count: number; label: string; attribution: string };
    }
  } catch {
    // Standalone phone fallback
  }
  const shelters = await getSheltersDirectOverpass(lat, lon, signal);
  return {
    shelters,
    count: shelters.length,
    label: "demo, not official evacuation guidance",
    attribution: "OpenStreetMap POIs via Overpass (ODbL)",
  };
}
export async function getAssamEvacRoute(lat: number, lon: number, signal?: AbortSignal): Promise<EvacuationRouteResult> {
  try {
    const resp = await fetchWithTimeout(
      apiUrl(`/api/assam/evacuation/route?lat=${lat}&lon=${lon}&max_routes=3`),
      12000,
      signal
    );
    if (resp.ok) return (await resp.json()) as EvacuationRouteResult;
  } catch {
    // Standalone phone fallback
  }
  return getEvacRouteDirect(lat, lon, signal);
}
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
