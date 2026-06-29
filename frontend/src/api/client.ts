import axios from 'axios';

// In dev mode (no VITE_API_URL), use relative URLs so Vite proxy handles routing.
// In production (docker nginx), VITE_API_URL is set to http://backend:8000 equivalent.
const BASE = (import.meta.env.VITE_API_URL as string) || 'http://localhost:8000';
const API = `${BASE}/api/v1`;

export const apiClient = axios.create({
  baseURL: API,
  headers: { 'Content-Type': 'application/json' },
  timeout: 12000,
});

// Separate client for health endpoints (no /api/v1 prefix)
const healthClient = axios.create({
  baseURL: BASE,
  headers: { 'Content-Type': 'application/json' },
  timeout: 5000,
});

/* ── Predictions ─────────────────────────────────────────────── */
export interface PredictionAlert {
  id: string;
  node: string;
  fault_type: string;
  risk_score: number;
  confidence: number;
  time_to_impact_seconds?: number;
  created_at: string;
  top_features?: Array<{
    feature: string;
    label?: string;
    direction: string;
    value?: number;
  }>;
}

export const getActivePredictions = async (): Promise<PredictionAlert[]> => {
  const res = await apiClient.get<PredictionAlert[]>('/predictions/active');
  return res.data;
};

export const getPredictionHistory = async (limit = 50): Promise<PredictionAlert[]> => {
  const res = await apiClient.get<PredictionAlert[]>('/predictions/history', { params: { limit } });
  return res.data;
};

/* ── Topology ────────────────────────────────────────────────── */
export interface TopologyNode {
  id: string;
  label: string;
  role: 'core' | 'edge' | 'ce';
}

export interface TopologyLink {
  source: string;
  target: string;
  label: string;
}

export interface TopologyData {
  nodes: TopologyNode[];
  links: TopologyLink[];
}

export const getTopology = async (): Promise<TopologyData> => {
  const res = await apiClient.get<TopologyData>('/topology');
  return res.data;
};

export interface NodeHealthInfo {
  node: string;
  cpu_pct: number;
  memory_bytes: number;
  latency_ms: number;
  packet_loss_pct: number;
  tx_bytes_rate: number;
  rx_bytes_rate: number;
  bgp_established: boolean;
  ospf_established: boolean;
}

export const getNodesHealth = async (): Promise<{ nodes: NodeHealthInfo[] }> => {
  const res = await apiClient.get<{ nodes: NodeHealthInfo[] }>('/telemetry/nodes');
  return res.data;
};

/* ── Telemetry ───────────────────────────────────────────────── */
export interface TelemetryPoint {
  timestamp: string;
  value: number;
}

export interface TelemetrySnapshot {
  node_id: string;
  metrics: {
    cpu_pct?: TelemetryPoint[];
    memory_bytes?: TelemetryPoint[];
    latency_ms?: TelemetryPoint[];
    packet_loss_pct?: TelemetryPoint[];
    tx_bytes_rate?: TelemetryPoint[];
    rx_bytes_rate?: TelemetryPoint[];
  };
}

export const getTelemetrySnapshot = async (nodeId: string, lookbackMinutes = 60): Promise<TelemetrySnapshot> => {
  const res = await apiClient.get<TelemetrySnapshot>(`/telemetry/snapshot/${nodeId}`, {
    params: { lookback_minutes: lookbackMinutes },
  });
  return res.data;
};

/* ── Copilot (non-streaming) ─────────────────────────────────── */
export interface CopilotResponse {
  response: string;
  sources: string[];
  prediction_id?: string | null;
}

export const queryCopilot = async (query: string, predictionId: string | null = null): Promise<CopilotResponse> => {
  const res = await apiClient.post<CopilotResponse>('/copilot/query', {
    query,
    context_prediction_id: predictionId,
  }, { timeout: 90000 });
  return res.data;
};

/* ── Copilot (SSE streaming) ─────────────────────────────────── */
export interface StreamChunk {
  type: 'sources' | 'token' | 'error';
  data: any;
}

export async function* openCopilotStream(query: string, predictionId: string | null = null): AsyncGenerator<StreamChunk> {
  const url = `${API}/copilot/query/stream`;
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, context_prediction_id: predictionId }),
    signal: AbortSignal.timeout(90000),
  });

  if (!response.ok) {
    throw new Error(`Copilot stream HTTP ${response.status}: ${response.statusText}`);
  }

  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? ''; // keep partial last line

      for (const line of lines) {
        // Skip SSE keep-alive comments and blank lines
        if (!line || line.startsWith(':')) continue;

        if (line.startsWith('data: ')) {
          const raw = line.slice(6).trim();
          if (!raw || raw === '[DONE]') continue;
          try {
            yield JSON.parse(raw);
          } catch {
            // Treat non-JSON data lines as raw tokens
            yield { type: 'token', data: raw };
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/* ── Health ──────────────────────────────────────────────────── */
export interface HealthStatus {
  status: string;
  checks: {
    postgres: string;
    [key: string]: string;
  };
}

export const getBackendHealth = async (): Promise<HealthStatus> => {
  const res = await healthClient.get<HealthStatus>('/health/ready');
  return res.data;
};
