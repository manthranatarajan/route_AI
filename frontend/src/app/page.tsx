'use client';

import { useState, useEffect, useCallback } from 'react';
import dynamic from 'next/dynamic';
import Header from '@/components/Header';
import AlertBanner from '@/components/AlertBanner';
import IncidentPanel from '@/components/IncidentPanel';
import HospitalRanking from '@/components/HospitalRanking';
import MetricsPanel from '@/components/MetricsPanel';
import ModelMetricsPanel from '@/components/ModelMetricsPanel';
import ImpactPanel from '@/components/ImpactPanel';
import type {
  LatLon,
  Hospital,
  RouteSegment,
  RouteMetrics,
  ResponseMode,
  EmergencyType,
  PriorityLevel,
  ModelMetrics,
  DemoScenario,
  AlertState,
  DispatchSummary,
  AgentStatus,
  SessionStats,
} from '@/types';
import DispatchModal from '@/components/DispatchModal';
import {
  routeIncident,
  simulateTrafficEvent,
  resetSimulation,
  getModelMetrics,
  getDemoScenarios,
  healthCheck,
  getNlpStatus,
  getAgentStatus,
  getSessionStats,
} from '@/lib/api';

// Dynamic import to avoid SSR issues with Leaflet
const MapComponent = dynamic(() => import('@/components/MapComponent'), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full flex items-center justify-center bg-background">
      <div className="text-text-muted text-sm">Loading map…</div>
    </div>
  ),
});

const DEFAULT_ALERT: AlertState = { visible: false, type: null, title: '', message: '' };

export default function Home() {
  // ── Connection state ──────────────────────────────────────────────────────
  const [isConnected, setIsConnected] = useState(false);

  // ── Incident state ────────────────────────────────────────────────────────
  const [incident, setIncident] = useState<LatLon | null>(null);
  const [responseMode, setResponseMode] = useState<ResponseMode>('ambulance');
  const [emergencyType, setEmergencyType] = useState<EmergencyType>('Cardiac Arrest');
  const [priority, setPriority] = useState<PriorityLevel>('CRITICAL');

  // ── Route state ───────────────────────────────────────────────────────────
  const [originalRoute, setOriginalRoute] = useState<RouteSegment | null>(null);
  const [optimizedRoute, setOptimizedRoute] = useState<RouteSegment | null>(null);
  const [reroutedRoute, setReroutedRoute] = useState<RouteSegment | null>(null);
  const [hospitals, setHospitals] = useState<Hospital[]>([]);
  const [selectedHospital, setSelectedHospital] = useState<Hospital | null>(null);
  const [routeMetrics, setRouteMetrics] = useState<RouteMetrics | null>(null);

  // ── Dispatch state ────────────────────────────────────────────────────────
  const [dispatchOpen, setDispatchOpen] = useState(false);
  const [dispatchSummary, setDispatchSummary] = useState<DispatchSummary | null>(null);

  // ── Traffic spike state ───────────────────────────────────────────────────
  const [trafficSpike, setTrafficSpike] = useState<{ lat: number; lon: number; radius_km: number } | null>(null);
  const [isRerouted, setIsRerouted] = useState(false);
  const [simHour, setSimHour] = useState<number>(() => new Date().getHours());
  const [avgCongestionFactor, setAvgCongestionFactor] = useState<number | undefined>(undefined);
  const [severityLabel, setSeverityLabel] = useState<string | undefined>(undefined);

  // ── UI state ──────────────────────────────────────────────────────────────
  const [isLoading, setIsLoading] = useState(false);
  const [isSpiking, setIsSpiking] = useState(false);
  const [alert, setAlert] = useState<AlertState>(DEFAULT_ALERT);
  const [modelMetrics, setModelMetrics] = useState<ModelMetrics | null>(null);
  const [scenarios, setScenarios] = useState<DemoScenario[]>([]);

  // ── NLP + Agent + Session ─────────────────────────────────────────────────
  const [llmAvailable, setLlmAvailable] = useState(false);
  const [agentStatus, setAgentStatus] = useState<AgentStatus | null>(null);
  const [sessionStats, setSessionStats] = useState<SessionStats | null>(null);

  // ── Init: health check + model metrics + scenarios + NLP status ──────────
  useEffect(() => {
    (async () => {
      const ok = await healthCheck();
      setIsConnected(ok);

      try {
        const [metrics, scenarioList, nlpStatus, stats] = await Promise.all([
          getModelMetrics(),
          getDemoScenarios(),
          getNlpStatus(),
          getSessionStats(),
        ]);
        setModelMetrics(metrics);
        setScenarios(scenarioList);
        setLlmAvailable(nlpStatus.llm_available);
        setSessionStats(stats);
      } catch (err) {
        console.warn('Could not load initial data:', err);
      }
    })();
  }, []);

  // ── Agent polling: check every 20s when a route is active ─────────────────
  useEffect(() => {
    if (!optimizedRoute) return;
    const poll = async () => {
      try {
        const status = await getAgentStatus();
        setAgentStatus(status);
        if (status.reroute_needed && status.new_route) {
          setReroutedRoute(status.new_route);
          setIsRerouted(true);
          if (routeMetrics && status.current_eta !== undefined && status.original_eta !== undefined) {
            const saved = status.original_eta - status.current_eta;
            setRouteMetrics({
              ...routeMetrics,
              rerouted_eta: status.current_eta,
              reroute_improvement_pct: saved > 0 ? (saved / status.original_eta) * 100 : 0,
            });
          }
          setAlert({
            visible: true,
            type: 'reroute',
            title: 'Autonomous Reroute Triggered',
            message: status.reason ?? 'Agent detected route degradation and rerouted automatically.',
            timeSaved: status.original_eta !== undefined && status.current_eta !== undefined
              ? status.original_eta - status.current_eta
              : undefined,
          });
          // Refresh stats to capture the autonomous reroute count
          try {
            setSessionStats(await getSessionStats());
          } catch { /* non-critical */ }
        }
      } catch {
        // Agent endpoint unavailable — silently skip
      }
    };
    poll(); // immediate first check
    const id = setInterval(poll, 20_000);
    return () => clearInterval(id);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [optimizedRoute]);

  // ── NLP confirm → fill incident form ─────────────────────────────────────
  const handleNlpConfirm = useCallback((parsed: {
    lat: number; lon: number;
    emergencyType: EmergencyType;
    priority: PriorityLevel;
    responseMode: ResponseMode;
  }) => {
    setIncident({ lat: parsed.lat, lon: parsed.lon });
    setEmergencyType(parsed.emergencyType);
    setPriority(parsed.priority);
    setResponseMode(parsed.responseMode);
    setOriginalRoute(null);
    setOptimizedRoute(null);
    setReroutedRoute(null);
    setHospitals([]);
    setSelectedHospital(null);
    setRouteMetrics(null);
    setIsRerouted(false);
    setTrafficSpike(null);
    setAgentStatus(null);
  }, []);

  // ── Refresh session stats ─────────────────────────────────────────────────
  const refreshStats = useCallback(async () => {
    try {
      setSessionStats(await getSessionStats());
    } catch { /* non-critical */ }
  }, []);

  // ── Map click → place incident ───────────────────────────────────────────
  const handleMapClick = useCallback((lat: number, lon: number) => {
    setIncident({ lat, lon });
    // Clear old route when incident changes
    setOriginalRoute(null);
    setOptimizedRoute(null);
    setReroutedRoute(null);
    setHospitals([]);
    setSelectedHospital(null);
    setRouteMetrics(null);
    setIsRerouted(false);
    setTrafficSpike(null);
  }, []);

  // ── Dispatch ──────────────────────────────────────────────────────────────
  const handleDispatch = useCallback(async () => {
    if (!incident) return;
    setIsLoading(true);
    setAlert(DEFAULT_ALERT);
    setReroutedRoute(null);
    setIsRerouted(false);
    setTrafficSpike(null);

    try {
      const result = await routeIncident({
        lat: incident.lat,
        lon: incident.lon,
        type: responseMode,
        emergency_type: emergencyType,
        priority,
        timestamp_hour: new Date().getHours(),
        timestamp_day: new Date().getDay() === 0 ? 6 : new Date().getDay() - 1,
      });

      setOriginalRoute(result.original_route);
      setOptimizedRoute(result.optimized_route);
      setHospitals(result.ranked_hospitals || []);
      setSelectedHospital(result.hospital);
      setRouteMetrics(result.metrics);
      setDispatchSummary(result.dispatch_summary ?? null);
      setAgentStatus(null); // reset agent for fresh monitoring cycle
      await refreshStats();
    } catch (err) {
      console.error('Dispatch error:', err);
      setAlert({
        visible: true,
        type: 'spike',
        title: 'Error',
        message: 'Could not connect to routing API. Is the backend running?',
      });
    } finally {
      setIsLoading(false);
    }
  }, [incident, responseMode, emergencyType, priority, refreshStats]);

  // ── Simulate traffic event (ML-driven) ───────────────────────────────────
  const handleSimulateSpike = useCallback(async () => {
    if (!incident || !optimizedRoute) return;
    setIsSpiking(true);
    setAvgCongestionFactor(undefined);
    setSeverityLabel(undefined);

    // Randomly pick a point along the route (not always midpoint)
    const coords = optimizedRoute.coordinates;
    const idx = Math.max(1, Math.floor(coords.length * (0.3 + Math.random() * 0.4)));
    const spikeCoord = coords[Math.min(idx, coords.length - 1)] || [incident.lat, incident.lon];
    const spikeLat = spikeCoord[0];
    const spikeLon = spikeCoord[1];

    setAlert({
      visible: true,
      type: 'spike',
      title: 'ML Traffic Simulation Running',
      message: `Predicting congestion at ${simHour < 12 ? simHour || 12 : simHour === 12 ? 12 : simHour - 12}${simHour < 12 ? ' AM' : ' PM'}…`,
    });
    setTrafficSpike({ lat: spikeLat, lon: spikeLon, radius_km: 0.6 });

    try {
      const result = await simulateTrafficEvent({
        lat: spikeLat,
        lon: spikeLon,
        time_of_day: simHour,
        day_of_week: new Date().getDay() === 0 ? 6 : new Date().getDay() - 1,
        radius_km: 0.6,
        incident_lat: incident.lat,
        incident_lon: incident.lon,
        destination_lat: selectedHospital?.lat,
        destination_lon: selectedHospital?.lon,
      });

      setAvgCongestionFactor(result.avg_congestion_factor);
      setSeverityLabel(result.severity_label);

      if (result.new_route) {
        setReroutedRoute(result.new_route);
        setIsRerouted(true);
        if (routeMetrics) {
          setRouteMetrics({
            ...routeMetrics,
            rerouted_eta: result.new_eta_minutes,
            reroute_improvement_pct: result.time_saved_minutes > 0
              ? (result.time_saved_minutes / result.original_eta_minutes) * 100
              : 0,
          });
        }
      }

      const saved = result.time_saved_minutes;
      setAlert({
        visible: true,
        type: result.avg_congestion_factor >= 1.6 ? 'spike' : 'success',
        title: result.reroute_triggered ? 'Reroute Complete' : 'Route Unchanged',
        message: result.alert_message,
        timeSaved: saved,
      });
    } catch (err) {
      console.error('Traffic event simulation error:', err);
      setAlert({
        visible: true,
        type: 'spike',
        title: 'Simulation Error',
        message: 'Could not simulate traffic event.',
      });
    } finally {
      setIsSpiking(false);
    }
  }, [incident, optimizedRoute, routeMetrics, simHour, selectedHospital]);

  // ── Reset ─────────────────────────────────────────────────────────────────
  const handleReset = useCallback(async () => {
    setReroutedRoute(null);
    setIsRerouted(false);
    setTrafficSpike(null);
    setAlert(DEFAULT_ALERT);
    setAvgCongestionFactor(undefined);
    setSeverityLabel(undefined);
    setAgentStatus(null);
    if (routeMetrics) {
      setRouteMetrics({ ...routeMetrics, rerouted_eta: undefined });
    }
    try {
      await resetSimulation();
    } catch (err) {
      console.warn('Reset error:', err);
    }
  }, [routeMetrics]);

  // ── Load demo scenario ────────────────────────────────────────────────────
  const handleLoadScenario = useCallback(async (scenario: DemoScenario) => {
    setIncident({ lat: scenario.incident_lat, lon: scenario.incident_lon });
    setEmergencyType(scenario.emergency_type as EmergencyType);
    setPriority(scenario.priority as PriorityLevel);
    setResponseMode(scenario.incident_type);
    setReroutedRoute(null);
    setIsRerouted(false);
    setTrafficSpike(null);
    setAlert(DEFAULT_ALERT);

    // Auto-dispatch after a short delay
    setTimeout(async () => {
      setIsLoading(true);
      try {
        const result = await routeIncident({
          lat: scenario.incident_lat,
          lon: scenario.incident_lon,
          type: scenario.incident_type,
          emergency_type: scenario.emergency_type as EmergencyType,
          priority: scenario.priority as PriorityLevel,
          timestamp_hour: scenario.timestamp_hour,
          timestamp_day: scenario.timestamp_day,
        });
        setOriginalRoute(result.original_route);
        setOptimizedRoute(result.optimized_route);
        setHospitals(result.ranked_hospitals || []);
        setSelectedHospital(result.hospital);
        setRouteMetrics(result.metrics);
        setDispatchSummary(result.dispatch_summary ?? null);
        setAgentStatus(null);
        await refreshStats();
      } catch (err) {
        console.error('Scenario load error:', err);
      } finally {
        setIsLoading(false);
      }
    }, 100);
  }, [refreshStats]);

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-background">
      <Header isConnected={isConnected} />

      <AlertBanner alert={alert} onDismiss={() => setAlert(DEFAULT_ALERT)} />

      {/* Main layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left sidebar */}
        <div className="w-64 xl:w-72 flex-shrink-0 flex flex-col gap-2 p-2 overflow-y-auto border-r border-border bg-background">
          <IncidentPanel
            incident={incident}
            responseMode={responseMode}
            emergencyType={emergencyType}
            priority={priority}
            isLoading={isLoading}
            scenarios={scenarios}
            llmAvailable={llmAvailable}
            onResponseModeChange={setResponseMode}
            onEmergencyTypeChange={setEmergencyType}
            onPriorityChange={setPriority}
            onDispatch={handleDispatch}
            onLoadScenario={handleLoadScenario}
            onNlpConfirm={handleNlpConfirm}
          />
          <HospitalRanking hospitals={hospitals} selectedHospital={selectedHospital} />
        </div>

        {/* Center — map */}
        <div className="flex-1 relative">
          <MapComponent
            incident={incident}
            hospitals={hospitals}
            selectedHospital={selectedHospital}
            originalRoute={originalRoute}
            optimizedRoute={optimizedRoute}
            reroutedRoute={reroutedRoute}
            trafficSpike={trafficSpike}
            onMapClick={handleMapClick}
          />
        </div>

        {/* Right sidebar */}
        <div className="w-64 xl:w-72 flex-shrink-0 flex flex-col gap-2 p-2 overflow-y-auto border-l border-border bg-background">
          <MetricsPanel
            metrics={routeMetrics}
            isRerouted={isRerouted}
            onSimulateSpike={handleSimulateSpike}
            onReset={handleReset}
            onDispatch={() => setDispatchOpen(true)}
            isSpiking={isSpiking}
            simHour={simHour}
            onSimHourChange={setSimHour}
            avgCongestionFactor={avgCongestionFactor}
            severityLabel={severityLabel}
          />
          <ImpactPanel
            stats={sessionStats}
            agentStatus={agentStatus}
            isMonitoring={optimizedRoute !== null}
          />
          <ModelMetricsPanel metrics={modelMetrics} />
        </div>
      </div>

      {/* Dispatch modal */}
      {dispatchOpen && dispatchSummary && selectedHospital && routeMetrics && incident && (
        <DispatchModal
          isOpen={dispatchOpen}
          onClose={() => setDispatchOpen(false)}
          dispatch={dispatchSummary}
          hospital={selectedHospital}
          metrics={routeMetrics}
          incident={{
            lat: incident.lat,
            lon: incident.lon,
            emergency_type: emergencyType,
            priority,
          }}
          isRerouted={isRerouted}
        />
      )}
    </div>
  );
}
