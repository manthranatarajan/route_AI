'use client';

import { useState, useEffect } from 'react';
import { Activity, GitBranch } from 'lucide-react';

interface HeaderProps {
  isConnected: boolean;
}

export default function Header({ isConnected }: HeaderProps) {
  const [time, setTime] = useState('');

  useEffect(() => {
    const update = () =>
      setTime(new Date().toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    update();
    const id = setInterval(update, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <header className="h-14 bg-surface border-b border-border flex items-center justify-between px-4 flex-shrink-0 z-10">
      {/* Logo + title */}
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded bg-accent flex items-center justify-center flex-shrink-0">
          <svg viewBox="0 0 24 24" fill="none" className="w-5 h-5 text-white" stroke="currentColor" strokeWidth={2}>
            <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
          </svg>
        </div>
        <div>
          <h1 className="text-sm font-bold text-text-primary tracking-widest uppercase">
            ER Route Optimizer
          </h1>
          <p className="text-xs text-text-muted">AI-Powered Emergency Routing · NYC</p>
        </div>
      </div>

      {/* Center badges */}
      <div className="hidden md:flex items-center gap-2 text-xs">
        <span className="px-2 py-1 rounded bg-surface-2 border border-border text-text-secondary">
          A* Routing
        </span>
        <span className="px-2 py-1 rounded bg-surface-2 border border-border text-text-secondary">
          GBR Prediction
        </span>
        <span className="px-2 py-1 rounded bg-surface-2 border border-border text-text-secondary">
          Hospital Scoring
        </span>
      </div>

      {/* Right — status */}
      <div className="flex items-center gap-4">
        <div className="hidden sm:flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full live-dot ${isConnected ? 'bg-success' : 'bg-accent'}`} />
          <span className="text-xs text-text-secondary">
            {isConnected ? 'LIVE · NYC OPS' : 'CONNECTING…'}
          </span>
        </div>
        <div className="font-mono text-xs text-text-muted">{time}</div>
        <a
          href="https://github.com"
          target="_blank"
          rel="noopener noreferrer"
          className="hidden sm:flex items-center gap-1 text-xs text-text-muted hover:text-text-primary transition-colors"
        >
          <GitBranch size={12} />
          GitHub
        </a>
      </div>
    </header>
  );
}
