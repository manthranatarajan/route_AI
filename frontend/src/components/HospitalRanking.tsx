'use client';

import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { Building2, Clock, Bed } from 'lucide-react';
import type { Hospital } from '@/types';

interface HospitalRankingProps {
  hospitals: Hospital[];
  selectedHospital: Hospital | null;
}

const RANK_COLORS = ['#f59e0b', '#94a3b8', '#cd7c54'];
const RANK_LABELS = ['#1', '#2', '#3'];

function LoadBar({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color = pct > 85 ? '#ef4444' : pct > 70 ? '#f97316' : '#22c55e';
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 rounded bg-surface-3 overflow-hidden">
        <div className="h-full rounded transition-all duration-700" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="text-xs w-8 text-right" style={{ color }}>{pct}%</span>
    </div>
  );
}

export default function HospitalRanking({ hospitals, selectedHospital }: HospitalRankingProps) {
  const top = hospitals.slice(0, 5);

  const chartData = top.slice(0, 4).map((h) => ({
    name: h.name.split(' ').slice(0, 2).join(' '),
    eta: h.eta_minutes ? Math.round(h.eta_minutes) : 0,
    load: Math.round(h.load_score * 100),
  }));

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden">
      <div className="px-3 py-2 border-b border-border flex items-center gap-2">
        <Building2 size={12} className="text-info" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase">
          Hospital Ranking
        </span>
        {hospitals.length > 0 && (
          <span className="ml-auto text-xs text-text-muted">{hospitals.length} ranked</span>
        )}
      </div>

      {top.length === 0 ? (
        <div className="p-4 text-center text-xs text-text-muted">
          Dispatch an incident to rank hospitals
        </div>
      ) : (
        <div className="p-3 space-y-2">
          {top.slice(0, 4).map((h, idx) => {
            const isSelected = selectedHospital?.id === h.id;
            return (
              <div
                key={h.id}
                className={`p-2.5 rounded border transition-all ${
                  isSelected
                    ? 'border-success bg-success/5'
                    : 'border-border bg-surface-2 hover:border-border-bright'
                }`}
              >
                <div className="flex items-start justify-between mb-1.5">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-1.5 mb-0.5">
                      <span
                        className="text-xs font-bold px-1.5 py-0.5 rounded"
                        style={{
                          background: `${RANK_COLORS[idx] || '#475569'}20`,
                          color: RANK_COLORS[idx] || '#475569',
                          border: `1px solid ${RANK_COLORS[idx] || '#475569'}40`,
                        }}
                      >
                        {RANK_LABELS[idx] || `#${idx + 1}`}
                      </span>
                      {isSelected && (
                        <span className="text-xs px-1.5 py-0.5 rounded bg-success/20 border border-success/40 text-success font-bold">
                          SELECTED
                        </span>
                      )}
                    </div>
                    <div className="text-xs font-semibold text-text-primary truncate">{h.name}</div>
                    <div className="text-xs text-text-muted">{h.level}</div>
                  </div>
                  <div className="text-right flex-shrink-0 ml-2">
                    <div className="text-sm font-bold text-info flex items-center gap-1 justify-end">
                      <Clock size={10} />
                      {h.eta_minutes ? `${Math.round(h.eta_minutes)}m` : '--'}
                    </div>
                    <div className="text-xs text-text-muted">
                      {h.distance_km ? `${h.distance_km.toFixed(1)} km` : ''}
                    </div>
                  </div>
                </div>

                {/* Load bar */}
                <div className="mb-1">
                  <div className="flex justify-between text-xs text-text-muted mb-1">
                    <span>Load</span>
                    <span className="flex items-center gap-1">
                      <Bed size={9} /> {h.beds_available} beds · {h.icu_available} ICU
                    </span>
                  </div>
                  <LoadBar score={h.load_score} />
                </div>

                {h.final_score !== undefined && (
                  <div className="text-xs text-text-muted">
                    Score: <span className="text-text-secondary font-mono">{h.final_score.toFixed(3)}</span>
                  </div>
                )}
              </div>
            );
          })}

          {/* Mini chart */}
          {chartData.length > 1 && (
            <div className="mt-3">
              <div className="text-xs text-text-muted uppercase tracking-wider mb-2">ETA Comparison (min)</div>
              <ResponsiveContainer width="100%" height={80}>
                <BarChart data={chartData} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                  <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 9 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: '#64748b', fontSize: 9 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ background: '#111827', border: '1px solid #1e293b', borderRadius: 6, fontSize: 11 }}
                    labelStyle={{ color: '#94a3b8' }}
                    itemStyle={{ color: '#3b82f6' }}
                  />
                  <Bar dataKey="eta" radius={[3, 3, 0, 0]}>
                    {chartData.map((_, i) => (
                      <Cell key={i} fill={i === 0 ? '#22c55e' : '#1e293b'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
