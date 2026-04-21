'use client';

import { useState } from 'react';
import { MapPin, Zap, Flame, ChevronDown } from 'lucide-react';
import type { ResponseMode, EmergencyType, PriorityLevel, DemoScenario, LatLon } from '@/types';
import NLPIncidentInput from '@/components/NLPIncidentInput';

interface IncidentPanelProps {
  incident: LatLon | null;
  responseMode: ResponseMode;
  emergencyType: EmergencyType;
  priority: PriorityLevel;
  isLoading: boolean;
  scenarios: DemoScenario[];
  llmAvailable: boolean;
  onResponseModeChange: (mode: ResponseMode) => void;
  onEmergencyTypeChange: (type: EmergencyType) => void;
  onPriorityChange: (p: PriorityLevel) => void;
  onDispatch: () => void;
  onLoadScenario: (scenario: DemoScenario) => void;
  onNlpConfirm: (parsed: {
    lat: number;
    lon: number;
    emergencyType: EmergencyType;
    priority: PriorityLevel;
    responseMode: ResponseMode;
  }) => void;
}

const EMERGENCY_TYPES: EmergencyType[] = [
  'Cardiac Arrest', 'Trauma', 'Stroke', 'Fire', 'Multi-vehicle Accident', 'Other'
];

const PRIORITY_COLORS: Record<PriorityLevel, string> = {
  CRITICAL: 'text-accent border-accent bg-accent/10',
  HIGH: 'text-warning border-warning bg-warning/10',
  MEDIUM: 'text-info border-info bg-info/10',
};

export default function IncidentPanel({
  incident,
  responseMode,
  emergencyType,
  priority,
  isLoading,
  scenarios,
  llmAvailable,
  onResponseModeChange,
  onEmergencyTypeChange,
  onPriorityChange,
  onDispatch,
  onLoadScenario,
  onNlpConfirm,
}: IncidentPanelProps) {
  const [showScenarios, setShowScenarios] = useState(false);

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden">
      {/* Header */}
      <div className="px-3 py-2 border-b border-border flex items-center gap-2">
        <div className="w-1.5 h-1.5 rounded-full bg-accent live-dot" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase">
          Incident Control
        </span>
      </div>

      <div className="p-3 space-y-3">
        {/* NLP AI Parser */}
        <NLPIncidentInput llmAvailable={llmAvailable} onConfirm={onNlpConfirm} />
        {/* Response Mode */}
        <div>
          <label className="text-xs text-text-muted uppercase tracking-wider mb-1.5 block">
            Response Mode
          </label>
          <div className="grid grid-cols-2 gap-1.5">
            {(['ambulance', 'fire'] as ResponseMode[]).map((mode) => (
              <button
                key={mode}
                onClick={() => onResponseModeChange(mode)}
                className={`flex items-center justify-center gap-2 py-2 px-3 rounded text-xs font-semibold uppercase tracking-wide border transition-all ${
                  responseMode === mode
                    ? mode === 'ambulance'
                      ? 'bg-info/20 border-info text-info'
                      : 'bg-warning/20 border-warning text-warning'
                    : 'bg-surface-2 border-border text-text-muted hover:border-border-bright'
                }`}
              >
                {mode === 'ambulance' ? <Zap size={12} /> : <Flame size={12} />}
                {mode}
              </button>
            ))}
          </div>
        </div>

        {/* Incident location */}
        <div>
          <label className="text-xs text-text-muted uppercase tracking-wider mb-1.5 block">
            Incident Location
          </label>
          <div className={`flex items-center gap-2 p-2.5 rounded border text-xs ${
            incident
              ? 'bg-surface-2 border-border-bright text-text-primary'
              : 'bg-surface-2 border-dashed border-border text-text-muted'
          }`}>
            <MapPin size={12} className={incident ? 'text-accent' : 'text-text-muted'} />
            {incident
              ? `${incident.lat.toFixed(5)}, ${incident.lon.toFixed(5)}`
              : 'Click map to place incident'}
          </div>
        </div>

        {/* Emergency Type */}
        <div>
          <label className="text-xs text-text-muted uppercase tracking-wider mb-1.5 block">
            Emergency Type
          </label>
          <select
            value={emergencyType}
            onChange={(e) => onEmergencyTypeChange(e.target.value as EmergencyType)}
            className="w-full bg-surface-2 border border-border rounded px-2.5 py-2 text-xs text-text-primary focus:outline-none focus:border-info"
          >
            {EMERGENCY_TYPES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>

        {/* Priority */}
        <div>
          <label className="text-xs text-text-muted uppercase tracking-wider mb-1.5 block">
            Priority
          </label>
          <div className="grid grid-cols-3 gap-1">
            {(['CRITICAL', 'HIGH', 'MEDIUM'] as PriorityLevel[]).map((p) => (
              <button
                key={p}
                onClick={() => onPriorityChange(p)}
                className={`py-1.5 rounded text-xs font-bold uppercase tracking-wide border transition-all ${
                  priority === p ? PRIORITY_COLORS[p] : 'bg-surface-2 border-border text-text-muted hover:border-border-bright'
                }`}
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {/* Dispatch button */}
        <button
          onClick={onDispatch}
          disabled={!incident || isLoading}
          className={`w-full py-3 rounded font-bold uppercase tracking-widest text-sm transition-all ${
            !incident || isLoading
              ? 'bg-surface-2 border border-border text-text-muted cursor-not-allowed'
              : 'bg-accent hover:bg-accent-hover text-white shadow-lg shadow-red-900/30 active:scale-95'
          }`}
        >
          {isLoading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Computing Route…
            </span>
          ) : (
            'Dispatch'
          )}
        </button>

        {/* Demo Scenarios */}
        <div>
          <button
            onClick={() => setShowScenarios((v) => !v)}
            className="w-full flex items-center justify-between text-xs text-text-muted hover:text-text-primary transition-colors py-1"
          >
            <span className="uppercase tracking-wider font-semibold">Demo Scenarios</span>
            <ChevronDown size={12} className={`transition-transform ${showScenarios ? 'rotate-180' : ''}`} />
          </button>
          {showScenarios && (
            <div className="mt-2 space-y-1">
              {scenarios.map((s) => (
                <button
                  key={s.id}
                  onClick={() => onLoadScenario(s)}
                  className="w-full text-left px-2.5 py-2 rounded bg-surface-2 border border-border hover:border-border-bright text-xs transition-all"
                >
                  <div className="text-text-primary font-medium truncate">{s.name}</div>
                  <div className="text-text-muted truncate mt-0.5">{s.expected_congestion} congestion</div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
