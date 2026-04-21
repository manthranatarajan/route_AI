'use client';

import { useState, useCallback } from 'react';
import { X, Copy, Check, MapPin, Navigation, ExternalLink, Radio } from 'lucide-react';
import type { DispatchSummary, Hospital, RouteMetrics } from '@/types';

interface DispatchModalProps {
  isOpen: boolean;
  onClose: () => void;
  dispatch: DispatchSummary;
  hospital: Hospital;
  metrics: RouteMetrics;
  incident: { lat: number; lon: number; emergency_type: string; priority: string };
  isRerouted: boolean;
}

export default function DispatchModal({
  isOpen,
  onClose,
  dispatch,
  hospital,
  metrics,
  incident,
  isRerouted,
}: DispatchModalProps) {
  const [copied, setCopied] = useState(false);

  const now = new Date();
  const timeStr = now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const dateStr = now.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });

  const activeEta = isRerouted && metrics.rerouted_eta
    ? metrics.rerouted_eta
    : metrics.ai_astar_eta;

  const fullText = `
╔══════════════════════════════════════════════════╗
  ER ROUTE OPTIMIZER — DISPATCH ORDER
  ${dateStr}  ${timeStr}
╚══════════════════════════════════════════════════╝

PRIORITY: ${incident.priority}
TYPE:     ${incident.emergency_type.toUpperCase()}
STATUS:   ${isRerouted ? 'REROUTED (traffic spike)' : 'OPTIMAL ROUTE'}

INCIDENT LOCATION
  Coordinates: ${dispatch.incident_coords}

DESTINATION
  ${dispatch.destination}
  ${dispatch.hospital_address}

ROUTE DETAILS
  ETA:       ${activeEta.toFixed(1)} min  (AI-optimized)
  Distance:  ${metrics.route_distance_km.toFixed(1)} km
  AI Saved:  ${metrics.improvement_pct.toFixed(1)}% vs static routing

TURN-BY-TURN DIRECTIONS
${dispatch.turn_by_turn.map((t, i) => `  ${i + 1}. ${t}`).join('\n')}

LIVE MAP
  ${dispatch.google_maps_url}

— Dispatched by ER Route Optimizer v1.0 —
`.trim();

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(fullText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      // Fallback for environments without clipboard API
      const el = document.createElement('textarea');
      el.value = fullText;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    }
  }, [fullText]);

  const handleEmail = useCallback(() => {
    const subject = encodeURIComponent(`[DISPATCH] ${incident.priority} — ${incident.emergency_type} → ${dispatch.destination}`);
    const body = encodeURIComponent(fullText);
    window.open(`mailto:?subject=${subject}&body=${body}`);
  }, [fullText, incident, dispatch]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" />
      <div
        className="relative w-full max-w-lg max-h-[90vh] flex flex-col bg-surface border border-border rounded-xl shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center gap-2 px-4 py-3 border-b border-border bg-surface-2">
          <Radio size={14} className="text-error animate-pulse" />
          <span className="text-sm font-bold tracking-widest text-text-primary uppercase">
            Dispatch Order
          </span>
          <span className={`ml-2 text-xs px-2 py-0.5 rounded font-bold ${
            incident.priority === 'CRITICAL' ? 'bg-error/20 text-error' :
            incident.priority === 'HIGH' ? 'bg-warning/20 text-warning' :
            'bg-success/20 text-success'
          }`}>
            {incident.priority}
          </span>
          {isRerouted && (
            <span className="text-xs px-2 py-0.5 rounded font-bold bg-warning/20 text-warning">
              REROUTED
            </span>
          )}
          <button
            onClick={onClose}
            className="ml-auto text-text-muted hover:text-text-primary transition-colors"
          >
            <X size={16} />
          </button>
        </div>

        {/* Body */}
        <div className="overflow-y-auto flex-1 p-4 space-y-4">
          {/* Time + type */}
          <div className="flex items-center justify-between text-xs text-text-muted">
            <span>{dateStr} · {timeStr}</span>
            <span className="text-text-secondary">{incident.emergency_type}</span>
          </div>

          {/* Incident + destination */}
          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded-lg border border-border bg-surface-2">
              <div className="flex items-center gap-1.5 text-xs text-text-muted mb-1.5">
                <MapPin size={10} className="text-error" />
                Incident Location
              </div>
              <div className="text-xs font-mono text-text-secondary">{dispatch.incident_coords}</div>
            </div>
            <div className="p-3 rounded-lg border border-success/30 bg-success/5">
              <div className="flex items-center gap-1.5 text-xs text-text-muted mb-1.5">
                <Navigation size={10} className="text-success" />
                Destination
              </div>
              <div className="text-xs font-semibold text-text-primary leading-tight">{dispatch.destination}</div>
              <div className="text-xs text-text-muted mt-0.5">{dispatch.hospital_address}</div>
            </div>
          </div>

          {/* Metrics row */}
          <div className="grid grid-cols-3 gap-2">
            {[
              { label: 'ETA', value: `${activeEta.toFixed(1)} min`, color: 'text-success' },
              { label: 'Distance', value: `${metrics.route_distance_km.toFixed(1)} km`, color: 'text-text-primary' },
              { label: 'AI Saved', value: `${metrics.improvement_pct.toFixed(1)}%`, color: 'text-success' },
            ].map(({ label, value, color }) => (
              <div key={label} className="p-2.5 rounded-lg border border-border bg-surface-2 text-center">
                <div className="text-xs text-text-muted mb-1">{label}</div>
                <div className={`text-sm font-bold font-mono ${color}`}>{value}</div>
              </div>
            ))}
          </div>

          {/* Turn-by-turn */}
          <div>
            <div className="text-xs text-text-muted uppercase tracking-wider mb-2">Turn-by-Turn Directions</div>
            <div className="space-y-1">
              {dispatch.turn_by_turn.map((step, i) => (
                <div key={i} className="flex gap-2.5 text-xs">
                  <span className="w-5 h-5 flex-shrink-0 flex items-center justify-center rounded-full bg-surface-3 text-text-muted font-mono text-[10px]">
                    {i + 1}
                  </span>
                  <span className={`py-0.5 ${i === dispatch.turn_by_turn.length - 1 ? 'text-success font-semibold' : 'text-text-secondary'}`}>
                    {step}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Hospital info */}
          <div className="p-3 rounded-lg border border-border bg-surface-2 text-xs space-y-1">
            <div className="font-semibold text-text-primary mb-1">{hospital.name}</div>
            <div className="flex justify-between text-text-muted">
              <span>Level</span><span className="text-text-secondary">{hospital.level}</span>
            </div>
            <div className="flex justify-between text-text-muted">
              <span>ER Wait</span><span className="text-text-secondary">{hospital.er_wait_minutes} min</span>
            </div>
            <div className="flex justify-between text-text-muted">
              <span>Load</span>
              <span className={hospital.current_occupancy_pct > 85 ? 'text-error' : 'text-success'}>
                {hospital.current_occupancy_pct.toFixed(0)}%
              </span>
            </div>
            <div className="flex justify-between text-text-muted">
              <span>Specialties</span>
              <span className="text-text-secondary text-right max-w-[60%]">{hospital.specialties.slice(0, 3).join(', ')}</span>
            </div>
          </div>
        </div>

        {/* Action buttons */}
        <div className="p-4 border-t border-border bg-surface-2 space-y-2">
          <a
            href={dispatch.google_maps_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-center gap-2 w-full py-2.5 rounded-lg bg-blue-600/20 border border-blue-500/40 text-blue-400 hover:bg-blue-600/30 transition-all text-sm font-semibold"
          >
            <ExternalLink size={14} />
            Open Live Route in Google Maps
          </a>
          <div className="grid grid-cols-2 gap-2">
            <button
              onClick={handleCopy}
              className="flex items-center justify-center gap-2 py-2 rounded-lg border border-border hover:border-border-bright text-xs font-semibold text-text-secondary hover:text-text-primary transition-all"
            >
              {copied ? <Check size={12} className="text-success" /> : <Copy size={12} />}
              {copied ? 'Copied!' : 'Copy Order'}
            </button>
            <button
              onClick={handleEmail}
              className="flex items-center justify-center gap-2 py-2 rounded-lg border border-border hover:border-border-bright text-xs font-semibold text-text-secondary hover:text-text-primary transition-all"
            >
              <Radio size={12} />
              Send via Email
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
