const API_BASE = typeof window !== 'undefined' ? "http://localhost:8000" : "http://host.docker.internal:8000";

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 90000); // 90 second timeout
  
  const url = `${API_BASE}${path}`;
  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...options?.headers,
      },
      cache: "no-store",
    });
    clearTimeout(timeoutId);
    if (!res.ok) {
      throw new Error(`API error: ${res.status}`);
    }
    return res.json();
  } catch (error) {
    clearTimeout(timeoutId);
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error(`API timeout: ${path}`);
    }
    throw error;
  }
}

export const api = {
  water: {
    wards: () => fetchApi<Ward[]>("/api/water/wards"),
    schedule: () => fetchApi<WaterSchedule[]>("/api/water/schedule"),
    latestSchedule: () => fetchApi<WaterSchedule[]>("/api/water/schedule/latest"),
    generateSchedule: () => fetchApi<WaterSchedule[]>("/api/water/schedule/generate", { method: "POST" }),
    demand: (wardId: number) => fetchApi<DemandPrediction[]>(`/api/water/demand/${wardId}`),
    complaints: (wardId?: number, status?: string) => {
      const params = new URLSearchParams();
      if (wardId) params.set("ward_id", String(wardId));
      if (status) params.set("status", status);
      const query = params.toString();
      return fetchApi<Complaint[]>(`/api/water/complaints${query ? `?${query}` : ""}`);
    },
    createComplaint: (data: { ward_id: number; type: string; description: string }) =>
      fetchApi<Complaint>("/api/water/complaints", { method: "POST", body: JSON.stringify(data) }),
    detectLeakage: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${API_BASE}/api/water/leakage/detect`, { method: "POST", body: form });
      return res.json();
    },
  },
  complaints: {
    all: (wardId?: number, status?: string) => {
      const params = new URLSearchParams();
      if (wardId) params.set("ward_id", String(wardId));
      if (status) params.set("status", status);
      const query = params.toString();
      return fetchApi<Complaint[]>(`/api/complaints${query ? `?${query}` : ""}`);
    },
  },
  trustScore: {
    routes: (slot?: string) =>
      fetchApi<BusRoute[]>(`/api/trust-score/routes${slot ? `?time_slot=${slot}` : ""}`),
    recommend: (data: { origin: string; destination: string; time_slot?: string }) =>
      fetchApi<RouteRecommendation>("/api/trust-score/recommend", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    report: (routeId: number, onTime: boolean) =>
      fetchApi<BusRoute>("/api/trust-score/report", {
        method: "POST",
        body: JSON.stringify({ route_id: routeId, on_time: onTime }),
      }),
  },
  riskZones: {
    segments: (week?: number) =>
      fetchApi<RoadSegment[]>(`/api/risk-zones/segments${week !== undefined ? `?week=${week}` : ""}`),
    timeline: () => fetchApi<TimelineWeek[]>("/api/risk-zones/timeline"),
    blackSpots: () => fetchApi<BlackSpot[]>("/api/risk-zones/black-spots"),
    explain: (id: number) => fetchApi<ZoneExplanation>(`/api/risk-zones/explain/${id}`),
  },
  trafficMood: {
    events: () => fetchApi<TrafficEvent[]>("/api/traffic-mood/events"),
    predict: () => fetchApi<TrafficPrediction[]>("/api/traffic-mood/predict"),
    trigger: (id: number) =>
      fetchApi<TriggerResult>(`/api/traffic-mood/trigger/${id}`, { method: "POST" }),
  },
  traffic: {
    signals: () => fetchApi<TrafficSignal[]>("/api/traffic/signals"),
    feed: () => fetchApi<TrafficFeedItem[]>("/api/traffic/feed"),
    recommendations: () => fetchApi<SignalRecommendation[]>("/api/traffic/signals/recommend"),
    ambulance: (data: CorridorRequest) =>
      fetchApi<AmbulanceCorridor>("/api/traffic/ambulance-corridor", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    altRoutes: (from: string, to: string) =>
      fetchApi<AltRoute[]>("/api/traffic/alternative-routes", {
        method: "POST",
        body: JSON.stringify({ from_road: from, to_road: to }),
      }),
  },
  healthWatch: {
    wards: () => fetchApi<HealthWatchWard[]>("/api/health-watch/wards"),
    wardDetail: (wardId: number) => fetchApi<HealthWatchWardDetail>(`/api/health-watch/wards/${wardId}`),
    refresh: () => fetchApi<HealthWatchRefreshResult>("/api/health-watch/refresh", { method: "POST" }),
  },
  metabolism: {
    vitals: () => fetchApi<CityVitals>("/api/metabolism/vitals"),
    resilienceScore: (weights?: Record<string, number>) =>
      fetchApi<ResilienceScoreResult>("/api/metabolism/resilience-score", {
        method: "POST",
        body: JSON.stringify({ weights }),
      }),
    stressTest: (event: string, compare = false) =>
      fetchApi<any>(`/api/metabolism/stress-test/${event}?compare=${compare}`, { method: "POST" }),
    causalGraph: (scenario: string) =>
      fetchApi<{ nodes: any[]; edges: any[] }>(`/api/metabolism/causal-graph?scenario=${scenario}`),
    causalGraphTrace: (scenario: string, nodeId: string, deltaPct: number) =>
      fetchApi<{ steps: any[]; final_resilience_delta: number }>("/api/metabolism/causal-graph/trace", {
        method: "POST",
        body: JSON.stringify({ scenario, node_id: nodeId, delta_pct: deltaPct }),
      }),
  },
  integrations: {
    weather: (lat: number, lng: number) => fetchApi<WeatherPayload>(`/api/integrations/weather?lat=${lat}&lng=${lng}`),
    locations: (city?: string) =>
      fetchApi<LocationPayload>(`/api/integrations/locations${city ? `?city=${encodeURIComponent(city)}` : ""}`),
    traffic: (lat: number, lng: number) => fetchApi<LiveTrafficPayload>(`/api/integrations/traffic?lat=${lat}&lng=${lng}`),
    events: (city?: string) =>
      fetchApi<ScrapedEvent[]>(`/api/integrations/events${city ? `?city=${encodeURIComponent(city)}` : ""}`),
  },
  chat: (message: string, module: string) =>
    fetchApi<ChatResponse>("/api/chat/", {
      method: "POST",
      body: JSON.stringify({ message, module }),
    }),
  health: () => fetchApi<{ status: string; ai_mode: string }>("/api/health"),
};

export interface SourceTagged {
  source_type?: "live" | "reported" | "estimated";
  source_label?: "Live" | "Reported" | "Estimated";
  source_detail?: string;
}

export interface Ward extends SourceTagged {
  id: number;
  name: string;
  population: number;
  houses: number;
  tank_capacity_litres: number;
  available_water_litres: number;
  last_supply_date: string;
  days_since_supply: number;
  avg_daily_consumption: number;
  complaints: number;
  leakage_reports: number;
  temperature_c: number;
  growth_rate_pct: number;
  lat: number;
  lng: number;
  polygon?: number[][];
}

export interface WaterSchedule extends SourceTagged {
  ward_id: number;
  ward_name: string;
  supply_today: boolean;
  allocation_litres: number;
  duration_hours: number;
  supply_start_time: string;
  supply_end_time: string;
  priority: string;
  reasoning: string;
  sub_localities: SubLocality[];
}

export interface SubLocality {
  name: string;
  priority_rank: number;
  allocation_litres: number;
}

export interface DemandPrediction extends SourceTagged {
  day: string;
  predicted_litres: number;
  confidence: number;
}

export interface Complaint extends SourceTagged {
  id: number;
  ward_id: number;
  ward_name: string;
  type: string;
  description: string;
  status: string;
  created_at: string;
}

export interface BusRoute extends SourceTagged {
  id: number;
  route_number: string;
  name: string;
  stops: number;
  avg_delay_minutes: number;
  trust_score: number;
  time_slot: string;
  citizen_reports_on_time: number;
  citizen_reports_late: number;
}

export interface RouteRecommendation {
  recommended_route: string;
  trust_score: number;
  reasoning: string;
  alternatives: string[];
}

export interface RoadSegment extends SourceTagged {
  id: number;
  name: string;
  coordinates: number[][];
  hard_braking_events: number;
  swerving_events: number;
  speed_variance: number;
  risk_score: number;
  accident_count: number;
  week_index: number;
  zone_type?: "reported_black_spot" | "ai_predicted";
}

export interface TimelineWeek {
  week: number;
  label: string;
  avg_risk: number;
  high_risk_count: number;
  accidents: number;
  segments: RoadSegment[];
}

export interface ZoneExplanation {
  explanation: string;
  risk_level: string;
  recommendation: string;
  segment: RoadSegment;
}

export interface TrafficEvent extends SourceTagged {
  id: number;
  title: string;
  event_type: string;
  location: string;
  lat: number;
  lng: number;
  event_time: string;
  crowd_size: number;
  affected_roads: string[];
  predicted_severity: string;
  hours_before_surge: number;
  reasoning?: string;
}

export interface TrafficPrediction extends SourceTagged {
  road: string;
  severity: string;
  hours_before_surge: number;
  reasoning: string;
  event_id?: number;
  lat?: number;
  lng?: number;
}

export interface TriggerResult {
  event: TrafficEvent;
  predictions: TrafficPrediction[];
  simulation: { status: string; cars_building: boolean; affected_roads: string[]; severity: string };
}

export interface TrafficSignal {
  id: number;
  name: string;
  lat: number;
  lng: number;
  green_time_sec: number;
  queue_length: number;
  congestion_pct: number;
}

export interface TrafficFeedItem {
  signal_id: number;
  name: string;
  lat: number;
  lng: number;
  congestion_pct: number;
  queue_length: number;
  status: string;
  source_type?: "live" | "reported" | "estimated";
  source_label?: "Live" | "Reported" | "Estimated";
  source_detail?: string;
}

export interface SignalRecommendation {
  signal_id: number;
  signal_name: string;
  current_green_sec: number;
  recommended_green_sec: number;
  reasoning: string;
  congestion_change_pct: number;
  lat: number;
  lng: number;
  source_type?: "live" | "reported" | "estimated";
  source_label?: "Live" | "Reported" | "Estimated";
  source_detail?: string;
}

export interface CorridorRequest {
  start_lat: number;
  start_lng: number;
  end_lat: number;
  end_lng: number;
}

export interface AmbulanceCorridor {
  route: { start: { lat: number; lng: number }; end: { lat: number; lng: number } };
  corridor: { signal_id: number; name: string; lat: number; lng: number; status: string; order: number }[];
  reasoning: string;
}

export interface AltRoute {
  route: string;
  eta_minutes: number;
  congestion: string;
  reasoning: string;
}

export interface CityVitals {
  water_pressure: number;
  traffic_flow: number;
  energy_load: number;
  air_quality_index: number;
  sources?: Record<string, string>;
  source_details?: Record<string, string>;
  timestamp: string;
  source_type?: "live" | "reported" | "estimated";
  source_label?: "Live" | "Reported" | "Estimated";
  source_detail?: string;
}

export interface ResilienceScoreResult {
  total_score: number;
  sub_scores: Record<string, number>;
  weights_used: Record<string, number>;
  sub_score_sources?: Record<string, string>;
  formula: string;
}

export interface HistoricalValidation {
  title: string;
  date: string;
  description: string;
  source_url: string;
  model_comparison: string;
}

export interface StressTestResult {
  event_type: string;
  nodes: { id: string; label: string; effect: number; description: string; status: string }[];
  edges: { from: string; to: string; weight: number }[];
  vitals_before: CityVitals;
  vitals_after: CityVitals;
  resilience_index: number;
  narrative: string;
  cascade_steps: { step: number; node: string; action: string; coeff_used?: string; coeff_value?: number; source_note?: string }[];
  historical_validation?: HistoricalValidation;
  source_type?: "live" | "reported" | "estimated";
  source_label?: "Live" | "Reported" | "Estimated";
  source_detail?: string;
}

export interface ChatResponse {
  role: string;
  content: string;
  module: string;
}

export interface BlackSpot extends SourceTagged {
  name: string;
  lat: number;
  lng: number;
  zone_type: "reported_black_spot";
}

export interface WeatherPayload extends SourceTagged {
  lat: number;
  lng: number;
  cached: boolean;
  current: {
    temperature_c: number | null;
    humidity_pct: number | null;
    rain_probability: number | null;
    summary: string | null;
    timestamp: string | null;
  } | null;
  forecast_48h: Array<{
    timestamp: string;
    temperature_c: number | null;
    humidity_pct: number | null;
    rain_probability: number | null;
  }>;
}

export interface LocationPayload extends SourceTagged {
  city: string;
  wards: Array<{ name: string; coordinates: number[][] }>;
  roads: Array<{ name: string; coordinates: number[][] }>;
}

export interface LiveTrafficPayload extends SourceTagged {
  lat: number;
  lng: number;
  current_speed_kmh: number | null;
  free_flow_speed_kmh: number | null;
  congestion_pct: number | null;
}

export interface ScrapedEvent extends SourceTagged {
  title: string;
  date?: string | null;
  event_type?: string;
  location?: string;
  lat?: number;
  lng?: number;
  event_time?: string;
  crowd_size?: number;
  affected_roads?: string[];
  predicted_severity?: string;
  hours_before_surge?: number;
  published?: string;
  link?: string;
}

// ---------------------------------------------------------------------------
// Health Watch
// ---------------------------------------------------------------------------

export type HealthWatchTrend = "up" | "down" | "flat";
export type HealthWatchSourceType = "live" | "reported" | "estimated" | "simulated";

export interface HealthWatchSourceBadge {
  source_type: HealthWatchSourceType;
  source_label: string;
  source_detail: string;
}

export interface HealthWatchScoreComponent {
  raw_value: number | null;
  normalised: number;
  weighted: number;
  weight: number;
  ceiling?: number;
  // heat_index only
  anomaly_c?: number;
  ceiling_anomaly?: number;
  // metabolism only
  stress_input?: number;
}

export interface HealthWatchScoring {
  score: number;
  score_raw: number;
  components: {
    stagnant_reports:  HealthWatchScoreComponent;
    heat_index:        HealthWatchScoreComponent;
    complaint_density: HealthWatchScoreComponent;
    metabolism_stress: HealthWatchScoreComponent;
  };
  weights: Record<string, number>;
  formula: string;
}

export interface HealthWatchFeatures {
  stagnant_reports_7d: number;
  temp_c: number;
  temp_anomaly_c: number;
  humidity_pct: number | null;
  rainfall_7d_mm: number;
  complaint_count_7d: number;
  complaint_categories: Record<string, number>;
  metabolism_water_delta_pct: number;
  metabolism_water_pressure_pct: number;
}

export interface HealthWatchMetabolismLink {
  active_stress_test: string | null;
  water_supply_delta: number;
  water_pressure_pct: number;
  detail: string;
  source_type: HealthWatchSourceType;
  source_label: string;
  source_detail: string;
}

export interface HealthWatchTrendPoint {
  date: string;
  score: number;
}

export interface HealthWatchGemma {
  explanation: string;
  intervention: string;
  generated_at: string;        // ISO timestamp — shown as "Generated Xm ago" in UI
  gemma_elapsed_ms?: number;   // wall time for the two parallel Gemma calls
  prompts_debug: {
    causal_system: string;
    causal_user: string;
    intervention_system: string;
    intervention_user: string;
  };
}

/** Shape returned by GET /api/health-watch/wards (list — no Gemma) */
export interface HealthWatchWard {
  ward_id: number;
  ward_name: string;
  lat: number;
  lng: number;
  risk_score: number;
  trend: HealthWatchTrend;
  trend_series: HealthWatchTrendPoint[];
  scoring: HealthWatchScoring;
  features: HealthWatchFeatures;
  metabolism_link: HealthWatchMetabolismLink;
  source_badges: {
    weather:          HealthWatchSourceBadge;
    stagnant_reports: HealthWatchSourceBadge;
    complaints:       HealthWatchSourceBadge;
    metabolism:       HealthWatchSourceBadge;
  };
  gemma: null;
}

/** Shape returned by GET /api/health-watch/wards/{id} (full detail + Gemma) */
export interface HealthWatchWardDetail extends Omit<HealthWatchWard, "gemma"> {
  gemma: HealthWatchGemma | null;
  gemma_error: string | null;
}

export interface HealthWatchRefreshResult {
  refreshed_at: string;
  wards_computed: number;
  trending_up: number;
  high_risk_wards: number;
}
