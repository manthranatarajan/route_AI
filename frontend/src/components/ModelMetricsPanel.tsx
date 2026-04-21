'use client';

import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { Brain } from 'lucide-react';
import type { ModelMetrics } from '@/types';

interface ModelMetricsPanelProps {
  metrics: ModelMetrics | null;
}

export default function ModelMetricsPanel({ metrics }: ModelMetricsPanelProps) {
  const fiData = metrics
    ? Object.entries(metrics.feature_importance)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 6)
        .map(([name, val]) => ({
          name: name.replace(/_/g, ' ').replace('historical avg speed', 'hist speed'),
          value: Math.round(val * 1000) / 10,
        }))
    : [];

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden">
      <div className="px-3 py-2 border-b border-border flex items-center gap-2">
        <Brain size={12} className="text-info" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase">
          ML Model
        </span>
        <span className="ml-auto text-xs text-text-muted">GBR</span>
      </div>

      <div className="p-3 space-y-3">
        {/* Model info */}
        <div className="text-xs text-text-muted">
          GradientBoostingRegressor · NYC DOT Traffic Speeds
        </div>

        {/* Metric grid */}
        {metrics ? (
          <div className="grid grid-cols-3 gap-2">
            {[
              { label: 'MAE', value: `${metrics.mae}`, unit: 'mph', color: 'text-warning' },
              { label: 'RMSE', value: `${metrics.rmse}`, unit: 'mph', color: 'text-info' },
              { label: 'R²', value: `${metrics.r2}`, unit: '', color: 'text-success' },
            ].map(({ label, value, unit, color }) => (
              <div key={label} className="p-2 rounded bg-surface-2 border border-border text-center">
                <div className="text-xs text-text-muted mb-0.5">{label}</div>
                <div className={`text-sm font-bold font-mono ${color}`}>
                  {value}
                  {unit && <span className="text-xs ml-0.5 text-text-muted">{unit}</span>}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-2">
            {['MAE', 'RMSE', 'R²'].map((l) => (
              <div key={l} className="p-2 rounded bg-surface-2 border border-border text-center">
                <div className="text-xs text-text-muted mb-0.5">{l}</div>
                <div className="h-4 bg-surface-3 rounded animate-pulse" />
              </div>
            ))}
          </div>
        )}

        {/* Training info */}
        {metrics && (
          <div className="text-xs text-text-muted flex justify-between">
            <span>{metrics.training_samples.toLocaleString()} training samples</span>
            <span className="text-success">+{metrics.improvement_over_baseline_pct}% vs baseline</span>
          </div>
        )}

        {/* Feature importance */}
        {fiData.length > 0 && (
          <div>
            <div className="text-xs text-text-muted uppercase tracking-wider mb-2">Feature Importance (%)</div>
            <ResponsiveContainer width="100%" height={100}>
              <BarChart data={fiData} layout="vertical" margin={{ top: 0, right: 10, bottom: 0, left: 0 }}>
                <XAxis type="number" tick={{ fill: '#64748b', fontSize: 8 }} axisLine={false} tickLine={false} />
                <YAxis
                  type="category"
                  dataKey="name"
                  tick={{ fill: '#64748b', fontSize: 8 }}
                  axisLine={false}
                  tickLine={false}
                  width={80}
                />
                <Tooltip
                  contentStyle={{ background: '#111827', border: '1px solid #1e293b', borderRadius: 6, fontSize: 10 }}
                  formatter={(val) => [`${val}%`, 'Importance']}
                />
                <Bar dataKey="value" radius={[0, 3, 3, 0]}>
                  {fiData.map((_, i) => (
                    <Cell key={i} fill={i === 0 ? '#3b82f6' : i === 1 ? '#2563eb' : '#1d4ed8'} opacity={1 - i * 0.08} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
