'use client';

import { useEffect } from 'react';
import { AlertTriangle, CheckCircle, X, Zap } from 'lucide-react';
import type { AlertState } from '@/types';

interface AlertBannerProps {
  alert: AlertState;
  onDismiss: () => void;
}

export default function AlertBanner({ alert, onDismiss }: AlertBannerProps) {
  useEffect(() => {
    if (!alert.visible) return;
    const timer = setTimeout(onDismiss, 8000);
    return () => clearTimeout(timer);
  }, [alert.visible, onDismiss]);

  if (!alert.visible) return null;

  const isSuccess = alert.type === 'success';
  const isSpike = alert.type === 'spike';

  return (
    <div className={`alert-slide-in flex items-center gap-3 px-4 py-2.5 text-sm font-medium border-b ${
      isSuccess
        ? 'bg-emerald-950 border-success text-emerald-300'
        : 'bg-red-950 border-accent text-red-300'
    }`}>
      {isSuccess ? (
        <CheckCircle size={16} className="text-success flex-shrink-0" />
      ) : (
        <Zap size={16} className="text-accent flex-shrink-0 animate-pulse" />
      )}

      <div className="flex-1 min-w-0">
        <span className="font-bold uppercase tracking-wide mr-2">{alert.title}</span>
        <span className="text-text-secondary">{alert.message}</span>
        {alert.timeSaved !== undefined && (
          <span className={`ml-2 font-bold ${alert.timeSaved > 0 ? 'text-success' : 'text-warning'}`}>
            {alert.timeSaved > 0
              ? `Saved ${Math.abs(alert.timeSaved).toFixed(1)} min`
              : `+${Math.abs(alert.timeSaved).toFixed(1)} min delay avoided via reroute`}
          </span>
        )}
      </div>

      <button
        onClick={onDismiss}
        className="flex-shrink-0 p-1 rounded hover:bg-white/10 transition-colors"
      >
        <X size={14} />
      </button>
    </div>
  );
}
