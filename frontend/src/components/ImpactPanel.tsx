'use client';

import { Activity, Heart, RefreshCw, TrendingDown, Bot, Clock } from 'lucide-react';
import type { SessionStats, AgentStatus } from '@/types';

interface ImpactPanelProps {
  stats: SessionStats | null;
  agentStatus: AgentStatus | null;
  isMonitoring: boolean;
}

// Lives saved estimate:
// avg_time_saved × 7% survival gain per minute for cardiac arrest
// weighted by ~35% cardiac rate among critical emergencies
function estimateLivesSaved(timeSavedMinutes: number, incidents: number): number {
  if (incidents === 0) return 0;
  const avgTimeSaved = timeSavedMinutes / incidents;
  const cardiacRate = 0.35;
  const survivalGainPerMin = 0.07; // 7% per minute
  return incidents * cardiacRate * avgTimeSaved * survivalGainPerMin;
}

const PRIORITY_DOT: Record<string, string> = {
  CRITICAL: 'bg-error',
  HIGH: 'bg-warning',
  MEDIUM: 'bg-info',
};

function StatCard({ label, value, sub, icon, color }: {
  label: string; value: string; sub?: string; icon: React.ReactNode; color: string;
}) {
  return (
    <div className="p-2.5 rounded border border-border bg-surface-2 flex flex-col gap-1">
      <div className="flex items-center gap-1.5 text-text-muted">
        {icon}
        <span className="text-[10px] uppercase tracking-wider">{label}</span>
      </div>
      <div className={`text-xl font-bold font-mono ${color}`}>{value}</div>
      {sub && <div className="text-[9px] text-text-muted leading-tight">{sub}</div>}
    </div>
  );
}

export default function ImpactPanel({ stats, agentStatus, isMonitoring }: ImpactPanelProps) {
  const hasStats = stats !== null && stats.total_incidents > 0;
  const livesSaved = stats ? estimateLivesSaved(stats.total_time_saved_minutes, stats.total_incidents) : 0;

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden flex flex-col">
      {/* Header */}
      <div className="px-3 py-2 border-b border-border flex items-center gap-2">
        <Activity size={12} className="text-info" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase">
          Session Impact
        </span>
        {/* Agent status badge */}
        <div className="ml-auto flex items-center gap-1.5">
          <div className={`w-1.5 h-1.5 rounded-full ${isMonitoring ? 'bg-success live-dot' : 'bg-surface-3'}`} />
          <span className={`text-[10px] font-semibold ${isMonitoring ? 'text-success' : 'text-text-muted'}`}>
            {isMonitoring ? 'AGENT ON' : 'AGENT IDLE'}
          </span>
        </div>
      </div>

      <div className="p-3 space-y-3 overflow-y-auto flex-1">
        {/* Stat cards */}
        <div className="grid grid-cols-3 gap-1.5">
          <StatCard
            label="Incidents"
            value={String(stats?.total_incidents ?? 0)}
            icon={<Activity size={9} />}
            color="text-text-primary"
          />
          <StatCard
            label="Time Saved"
            value={hasStats ? `${stats!.total_time_saved_minutes.toFixed(1)}m` : '0m'}
            sub="total minutes"
            icon={<Clock size={9} />}
            color="text-success"
          />
          <StatCard
            label="Auto Reroutes"
            value={String(stats?.total_autonomous_reroutes ?? 0)}
            sub="by agent"
            icon={<Bot size={9} />}
            color="text-info"
          />
        </div>

        {/* Lives saved */}
        <div className={`p-2.5 rounded border transition-all ${
          livesSaved > 0
            ? 'border-error/30 bg-error/5'
            : 'border-border bg-surface-2'
        }`}>
          <div className="flex items-center gap-1.5 mb-1">
            <Heart size={11} className={livesSaved > 0 ? 'text-error' : 'text-text-muted'} />
            <span className="text-[10px] text-text-muted uppercase tracking-wider">
              Est. Lives Saved
            </span>
          </div>
          <div className={`text-2xl font-bold font-mono ${livesSaved > 0 ? 'text-error' : 'text-text-muted'}`}>
            ~{livesSaved.toFixed(1)}
          </div>
          <div className="text-[9px] text-text-muted mt-0.5 leading-tight">
            Cardiac emergencies · 7% survival gain/min · 35% cardiac rate
          </div>
        </div>

        {/* Avg improvement */}
        {hasStats && (
          <div className="flex items-center justify-between text-xs p-2 rounded border border-border bg-surface-2">
            <div className="flex items-center gap-1.5 text-text-muted">
              <TrendingDown size={10} />
              Avg AI improvement
            </div>
            <span className="font-mono font-bold text-success">
              {stats!.avg_improvement_pct.toFixed(1)}%
            </span>
          </div>
        )}

        {/* Agent status detail */}
        {agentStatus && agentStatus.status !== 'idle' && (
          <div className={`p-2.5 rounded border text-xs space-y-1 ${
            agentStatus.reroute_needed
              ? 'border-warning/40 bg-warning/5'
              : 'border-border bg-surface-2'
          }`}>
            <div className="flex items-center gap-1.5 font-semibold">
              <Bot size={10} className={agentStatus.reroute_needed ? 'text-warning' : 'text-info'} />
              <span className={agentStatus.reroute_needed ? 'text-warning' : 'text-info'}>
                {agentStatus.reroute_needed ? 'Autonomous Reroute' : 'Route Monitoring'}
              </span>
            </div>
            {agentStatus.current_eta !== undefined && agentStatus.original_eta !== undefined && (
              <div className="text-text-muted">
                ETA: {agentStatus.original_eta.toFixed(1)} → {agentStatus.current_eta.toFixed(1)} min
                {agentStatus.degradation_pct !== undefined && agentStatus.degradation_pct > 0 && (
                  <span className="text-warning ml-1">(+{agentStatus.degradation_pct.toFixed(0)}%)</span>
                )}
              </div>
            )}
            {agentStatus.reason && (
              <div className="text-text-muted leading-tight">{agentStatus.reason}</div>
            )}
          </div>
        )}

        {/* Dispatch log */}
        {stats && stats.dispatch_log.length > 0 && (
          <div>
            <div className="text-[10px] text-text-muted uppercase tracking-wider mb-2">
              Recent Dispatches
            </div>
            <div className="space-y-1.5">
              {stats.dispatch_log.slice(0, 5).map((entry) => (
                <div
                  key={entry.id}
                  className="flex items-start gap-2 p-2 rounded bg-surface-2 border border-border text-[10px]"
                >
                  <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0 mt-1 ${
                    PRIORITY_DOT[entry.priority] ?? 'bg-text-muted'
                  }`} />
                  <div className="flex-1 min-w-0">
                    <div className="text-text-primary font-semibold truncate">{entry.emergency_type}</div>
                    <div className="text-text-muted truncate">{entry.hospital_name}</div>
                  </div>
                  <div className="flex-shrink-0 text-right">
                    <div className="text-text-secondary font-mono">{entry.eta_minutes}m</div>
                    {entry.improvement_pct > 0 && (
                      <div className="text-success">↓{entry.improvement_pct}%</div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {!hasStats && (
          <div className="text-center py-4 text-text-muted text-xs">
            <Activity size={20} className="mx-auto mb-2 opacity-30" />
            Dispatch an incident to start tracking impact
          </div>
        )}
      </div>
    </div>
  );
}
