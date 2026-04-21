import axios from 'axios';
import type {
  IncidentRequest,
  RouteResponse,
  TrafficSpikeRequest,
  SimulateResponse,
  TrafficEventRequest,
  TrafficEventResponse,
  Hospital,
  ModelMetrics,
  DemoScenario,
  ParseIncidentResponse,
  AgentStatus,
  SessionStats,
} from '@/types';

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 15_000,
  headers: { 'Content-Type': 'application/json' },
});

export async function routeIncident(request: IncidentRequest): Promise<RouteResponse> {
  const { data } = await client.post<RouteResponse>('/api/incident/route', request);
  return data;
}

export async function simulateTrafficSpike(params: TrafficSpikeRequest): Promise<SimulateResponse> {
  const { data } = await client.post<SimulateResponse>('/api/simulate/traffic-spike', params);
  return data;
}

export async function simulateTrafficEvent(params: TrafficEventRequest): Promise<TrafficEventResponse> {
  const { data } = await client.post<TrafficEventResponse>('/api/simulate/traffic', params);
  return data;
}

export async function resetSimulation(): Promise<void> {
  await client.post('/api/simulate/reset');
}

export async function getRankedHospitals(lat: number, lon: number): Promise<Hospital[]> {
  const { data } = await client.get('/api/hospitals/rank', { params: { incident_lat: lat, incident_lon: lon } });
  return data.hospitals;
}

export async function getAllHospitals(): Promise<Hospital[]> {
  const { data } = await client.get('/api/hospitals/');
  return data.hospitals;
}

export async function getModelMetrics(): Promise<ModelMetrics> {
  const { data } = await client.get<ModelMetrics>('/api/model/metrics');
  return data;
}

export async function getDemoScenarios(): Promise<DemoScenario[]> {
  const { data } = await client.get('/api/demo/scenarios');
  return data.scenarios;
}

export async function runDemoScenario(id: string): Promise<{ scenario: DemoScenario; result: RouteResponse }> {
  const { data } = await client.get(`/api/demo/scenarios/${id}`);
  return data;
}

export async function healthCheck(): Promise<boolean> {
  try {
    const { data } = await client.get('/health');
    return data.status === 'healthy';
  } catch {
    return false;
  }
}

export async function parseIncident(text: string): Promise<ParseIncidentResponse> {
  const { data } = await client.post<ParseIncidentResponse>('/api/nlp/parse', { text });
  return data;
}

export async function getNlpStatus(): Promise<{ llm_available: boolean; parser: string }> {
  const { data } = await client.get('/api/nlp/status');
  return data;
}

export async function getAgentStatus(): Promise<AgentStatus> {
  const { data } = await client.get<AgentStatus>('/api/agent/status');
  return data;
}

export async function getSessionStats(): Promise<SessionStats> {
  const { data } = await client.get<SessionStats>('/api/agent/stats');
  return data;
}

export async function resetSession(): Promise<void> {
  await client.post('/api/agent/reset');
}
