'use client';

import { BarChart2, TrendingDown, Clock, Zap, Radio } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import type { RouteMetrics } from '@/types';

interface MetricsPanelProps {
  metrics: RouteMetrics | null;
  isRerouted: boolean;
  onSimulateSpike: () => void;
  onReset: () => void;
  onDispatch: () => void;
  isSpiking: boolean;
  simHour: number;
  onSimHourChange: (h: number) => void;
  avgCongestionFactor?: number;
  severityLabel?: string;
}

function hourLabel(h: number): string {
  if (h === 0) return '12 AM';
  if (h < 12) return `${h} AM`;
  if (h === 12) return '12 PM';
  return `${h - 12} PM`;
}

function isRushHour(h: number): boolean {
  return (h >= 7 && h <= 9) || (h >= 16 && h <= 19);
}

function MetricCard({
  label,
  value,
  unit,
  color,
  highlight,
}: {
  label: string;
  value: string | number;
  unit?: string;
  color: string;
  highlight?: boolean;
}) {
  return (
    <div className={`p-2.5 rounded border transition-all ${highlight ? 'border-success bg-success/5' : 'border-border bg-surface-2'}`}>
      <div className="text-xs text-text-muted uppercase tracking-wider mb-1">{label}</div>
      <div className={`text-xl font-bold font-mono ${color}`}>
        {value}
        {unit && <span className="text-xs ml-1 font-normal text-text-muted">{unit}</span>}
      </div>
    </div>
  );
}

function CongestionGauge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color = pct > 70 ? '#ef4444' : pct > 45 ? '#f97316' : '#22c55e';
  const label = pct > 70 ? 'SEVERE' : pct > 45 ? 'MODERATE' : pct > 20 ? 'LOW' : 'FREE FLOW';
  return (
    <div className="p-2.5 rounded border border-border bg-surface-2">
      <div className="text-xs text-text-muted uppercase tracking-wider mb-2">Congestion Score</div>
      <div className="flex items-center gap-3">
        <div className="flex-1 h-2 rounded bg-surface-3 overflow-hidden">
          <div
            className="h-full rounded transition-all duration-700"
            style={{ width: `${pct}%`, background: color }}
          />
        </div>
        <span className="text-sm font-bold font-mono" style={{ color }}>{pct}%</span>
      </div>
      <div className="text-xs mt-1" style={{ color }}>{label}</div>
    </div>
  );
}

export default function MetricsPanel({ metrics, isRerouted, onSimulateSpike, onReset, onDispatch, isSpiking, simHour, onSimHourChange, avgCongestionFactor, severityLabel }: MetricsPanelProps) {
  const hasMetrics = metrics !== null;

  const improvement = metrics?.improvement_pct ?? 0;
  const rerouteImprovement = metrics?.reroute_improvement_pct;

  const etaData = hasMetrics
    ? [
        { name: 'Dijkstra', eta: Math.round(metrics!.static_dijkstra_eta * 10) / 10, fill: '#1e293b' },
        { name: 'A* AI', eta: Math.round(metrics!.ai_astar_eta * 10) / 10, fill: '#22c55e' },
        ...(metrics?.rerouted_eta ? [{ name: 'Rerouted', eta: Math.round(metrics.rerouted_eta * 10) / 10, fill: '#f97316' }] : []),
      ]
    : [];

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden flex flex-col">
      <div className="px-3 py-2 border-b border-border flex items-center gap-2">
        <BarChart2 size={12} className="text-success" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase">
          Route Metrics
        </span>
        {hasMetrics && (
          <div className="ml-auto flex items-center gap-1">
            <div className="w-1.5 h-1.5 rounded-full bg-success live-dot" />
            <span className="text-xs text-success">
              {isRerouted ? 'REROUTED' : 'OPTIMAL'}
            </span>
          </div>
        )}
      </div>

      <div className="p-3 space-y-3 overflow-y-auto flex-1">
        {/* ETA cards */}
        <div className="grid grid-cols-2 gap-2">
          <MetricCard
            label="Dijkstra (static)"
            value={hasMetrics ? metrics!.static_dijkstra_eta.toFixed(1) : '--'}
            unit="min"
            color="text-text-secondary"
          />
          <MetricCard
            label="A* AI Optimized"
            value={hasMetrics ? metrics!.ai_astar_eta.toFixed(1) : '--'}
            unit="min"
            color="text-success"
            highlight={hasMetrics}
          />
        </div>

        {isRerouted && metrics?.rerouted_eta && (
          <MetricCard
            label="Post-Reroute ETA"
            value={metrics.rerouted_eta.toFixed(1)}
            unit="min"
            color="text-warning"
          />
        )}

        {/* Improvement */}
        {hasMetrics && (
          <div className="p-2.5 rounded border border-success/30 bg-success/5">
            <div className="text-xs text-text-muted mb-1">AI vs Static Improvement</div>
            <div className="flex items-center gap-2">
              <TrendingDown size={16} className="text-success" />
              <span className="text-2xl font-bold text-success font-mono">
                {improvement > 0 ? `${improvement.toFixed(1)}%` : `${Math.abs(improvement).toFixed(1)}%`}
              </span>
              <span className="text-xs text-text-muted">faster</span>
            </div>
          </div>
        )}

        {/* Congestion gauge */}
        {hasMetrics && <CongestionGauge score={metrics!.congestion_score} />}

        {/* ETA chart */}
        {etaData.length > 1 && (
          <div>
            <div className="text-xs text-text-muted uppercase tracking-wider mb-2">ETA Comparison</div>
            <ResponsiveContainer width="100%" height={90}>
              <BarChart data={etaData} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 9 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 9 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#111827', border: '1px solid #1e293b', borderRadius: 6, fontSize: 11 }}
                  labelStyle={{ color: '#94a3b8' }}
                  formatter={(val) => [`${val} min`, 'ETA']}
                />
                <Bar dataKey="eta" radius={[3, 3, 0, 0]}>
                  {etaData.map((d, i) => <Cell key={i} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Decision latency */}
        {hasMetrics && (
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5 text-text-muted">
              <Clock size={10} />
              Decision latency
            </div>
            <span className="font-mono text-text-secondary">
              {metrics!.decision_latency_ms.toFixed(0)} ms
            </span>
          </div>
        )}

        {/* Divider */}
        <div className="border-t border-border" />

        {/* Dispatch button */}
        {hasMetrics && (
          <button
            onClick={onDispatch}
            className="w-full py-2.5 rounded text-xs font-bold uppercase tracking-wide flex items-center justify-center gap-2 transition-all bg-success/15 border border-success/40 text-success hover:bg-success/25 active:scale-95"
          >
            <Radio size={11} />
            Send Dispatch Order
          </button>
        )}

        {/* Simulation controls */}
        <div className="space-y-2.5">
          <div className="text-xs text-text-muted uppercase tracking-wider">Traffic Simulation</div>

          {/* Time-of-day slider */}
          <div className="p-2.5 rounded border border-border bg-surface-2 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-text-muted">Simulate time</span>
              <span className={`font-mono font-bold ${isRushHour(simHour) ? 'text-warning' : 'text-text-primary'}`}>
                {hourLabel(simHour)}
                {isRushHour(simHour) && <span className="ml-1 text-[9px] text-warning">RUSH</span>}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={23}
              value={simHour}
              onChange={(e) => onSimHourChange(Number(e.target.value))}
              className="w-full h-1.5 rounded appearance-none cursor-pointer accent-warning"
              style={{ background: `linear-gradient(to right, #f97316 0%, #f97316 ${(simHour / 23) * 100}%, #1e293b ${(simHour / 23) * 100}%, #1e293b 100%)` }}
            />
            <div className="flex justify-between text-[9px] text-text-muted font-mono">
              <span>12AM</span><span>6AM</span><span>12PM</span><span>6PM</span><span>11PM</span>
            </div>
          </div>

          {/* ML congestion result (shown after spike) */}
          {avgCongestionFactor !== undefined && (
            <div className={`p-2 rounded border text-xs ${
              avgCongestionFactor >= 2.2 ? 'border-error/40 bg-error/5' :
              avgCongestionFactor >= 1.6 ? 'border-warning/40 bg-warning/5' :
              'border-border bg-surface-2'
            }`}>
              <div className="flex items-center justify-between">
                <span className="text-text-muted">ML congestion</span>
                <span className={`font-mono font-bold ${
                  avgCongestionFactor >= 2.2 ? 'text-error' :
                  avgCongestionFactor >= 1.6 ? 'text-warning' : 'text-success'
                }`}>{avgCongestionFactor.toFixed(2)}×</span>
              </div>
              {severityLabel && (
                <div className={`text-[10px] mt-0.5 font-semibold ${
                  avgCongestionFactor >= 2.2 ? 'text-error' :
                  avgCongestionFactor >= 1.6 ? 'text-warning' : 'text-success'
                }`}>{severityLabel}</div>
              )}
            </div>
          )}

          <button
            onClick={onSimulateSpike}
            disabled={!hasMetrics || isSpiking}
            className={`w-full py-2 rounded text-xs font-bold uppercase tracking-wide flex items-center justify-center gap-2 transition-all ${
              !hasMetrics || isSpiking
                ? 'bg-surface-2 border border-border text-text-muted cursor-not-allowed'
                : 'bg-warning/20 border border-warning/50 text-warning hover:bg-warning/30 active:scale-95'
            }`}
          >
            <Zap size={11} className={isSpiking ? 'animate-spin' : ''} />
            {isSpiking ? 'Running ML simulation…' : 'Simulate Traffic Event'}
          </button>
          {(hasMetrics || isRerouted) && (
            <button
              onClick={onReset}
              className="w-full py-1.5 rounded text-xs text-text-muted border border-border hover:border-border-bright hover:text-text-secondary transition-all"
            >
              Reset to Baseline
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
