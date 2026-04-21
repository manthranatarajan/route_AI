'use client';

import { useState, useRef } from 'react';
import { Bot, Loader2, CheckCircle, AlertCircle, X, ChevronDown, ChevronUp } from 'lucide-react';
import type { ParseIncidentResponse, EmergencyType, PriorityLevel, ResponseMode } from '@/types';
import { parseIncident } from '@/lib/api';

interface NLPIncidentInputProps {
  llmAvailable: boolean;
  onConfirm: (parsed: {
    lat: number;
    lon: number;
    emergencyType: EmergencyType;
    priority: PriorityLevel;
    responseMode: ResponseMode;
  }) => void;
}

const CONFIDENCE_LABEL = (c: number) =>
  c >= 0.85 ? 'High' : c >= 0.55 ? 'Medium' : 'Low';

const CONFIDENCE_COLOR = (c: number) =>
  c >= 0.85 ? 'text-success' : c >= 0.55 ? 'text-warning' : 'text-error';

const PRIORITY_COLOR: Record<string, string> = {
  CRITICAL: 'text-error',
  HIGH: 'text-warning',
  MEDIUM: 'text-info',
};

const EXAMPLE_PROMPTS = [
  '57yo male cardiac arrest at Times Square, unconscious',
  'Stroke victim at Grand Central, difficulty speaking',
  'Multi-vehicle collision on Brooklyn Bridge approach',
  'Structure fire at Chelsea warehouse, persons inside',
];

export default function NLPIncidentInput({ llmAvailable, onConfirm }: NLPIncidentInputProps) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ParseIncidentResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleParse = async () => {
    if (!text.trim()) return;
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const parsed = await parseIncident(text.trim());
      setResult(parsed);
    } catch {
      setError('Could not parse incident. Check backend connection.');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = () => {
    if (!result) return;
    const validTypes: EmergencyType[] = ['Cardiac Arrest', 'Trauma', 'Stroke', 'Fire', 'Multi-vehicle Accident', 'Other'];
    const emergencyType: EmergencyType = validTypes.includes(result.emergency_type as EmergencyType)
      ? (result.emergency_type as EmergencyType)
      : 'Other';
    const priority: PriorityLevel = ['CRITICAL', 'HIGH', 'MEDIUM'].includes(result.priority)
      ? (result.priority as PriorityLevel)
      : 'HIGH';
    const responseMode: ResponseMode = result.response_type === 'fire' ? 'fire' : 'ambulance';
    onConfirm({ lat: result.lat, lon: result.lon, emergencyType, priority, responseMode });
    setText('');
    setResult(null);
    setOpen(false);
  };

  const handleExample = (ex: string) => {
    setText(ex);
    setResult(null);
    setError(null);
    textareaRef.current?.focus();
  };

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden">
      {/* Header toggle */}
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-surface-2 transition-colors"
      >
        <Bot size={12} className="text-info flex-shrink-0" />
        <span className="text-xs font-bold tracking-widest text-text-primary uppercase flex-1 text-left">
          AI Dispatch Parser
        </span>
        <span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold ${
          llmAvailable ? 'bg-success/15 text-success' : 'bg-surface-3 text-text-muted'
        }`}>
          {llmAvailable ? 'LLM' : 'Keyword'}
        </span>
        {open ? <ChevronUp size={12} className="text-text-muted" /> : <ChevronDown size={12} className="text-text-muted" />}
      </button>

      {open && (
        <div className="p-3 space-y-3 border-t border-border">
          {/* Text input */}
          <div>
            <textarea
              ref={textareaRef}
              value={text}
              onChange={e => { setText(e.target.value); setResult(null); setError(null); }}
              onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleParse(); }}
              placeholder="Describe the incident in plain language…"
              rows={3}
              className="w-full bg-surface-2 border border-border rounded px-2.5 py-2 text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:border-info resize-none"
            />
            <div className="text-[9px] text-text-muted mt-1">Ctrl+Enter to parse</div>
          </div>

          {/* Example prompts */}
          <div>
            <div className="text-[9px] text-text-muted uppercase tracking-wider mb-1.5">Examples</div>
            <div className="space-y-1">
              {EXAMPLE_PROMPTS.map((ex) => (
                <button
                  key={ex}
                  onClick={() => handleExample(ex)}
                  className="w-full text-left text-[10px] text-text-muted hover:text-text-secondary px-2 py-1 rounded hover:bg-surface-2 transition-colors truncate"
                >
                  "{ex}"
                </button>
              ))}
            </div>
          </div>

          {/* Parse button */}
          <button
            onClick={handleParse}
            disabled={!text.trim() || loading}
            className={`w-full py-2 rounded text-xs font-bold uppercase tracking-wide flex items-center justify-center gap-2 transition-all ${
              !text.trim() || loading
                ? 'bg-surface-2 border border-border text-text-muted cursor-not-allowed'
                : 'bg-info/20 border border-info/50 text-info hover:bg-info/30 active:scale-95'
            }`}
          >
            {loading
              ? <><Loader2 size={11} className="animate-spin" /> Parsing…</>
              : <><Bot size={11} /> Parse with {llmAvailable ? 'Claude' : 'AI'}</>
            }
          </button>

          {/* Error */}
          {error && (
            <div className="flex items-center gap-2 text-xs text-error p-2 rounded bg-error/5 border border-error/20">
              <AlertCircle size={11} />
              {error}
            </div>
          )}

          {/* Parsed result */}
          {result && (
            <div className="rounded border border-success/30 bg-success/5 p-2.5 space-y-2">
              {/* Header */}
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-xs text-success font-semibold">
                  <CheckCircle size={11} />
                  Parsed {result.parsed_by === 'llm' ? '(Claude)' : '(Keyword)'}
                </div>
                <span className={`text-[10px] font-semibold ${CONFIDENCE_COLOR(result.confidence)}`}>
                  {CONFIDENCE_LABEL(result.confidence)} confidence
                </span>
              </div>

              {/* Fields */}
              <div className="space-y-1 text-xs">
                <Row label="Type" value={result.emergency_type} className="text-text-primary font-semibold" />
                <Row label="Priority" value={result.priority} className={PRIORITY_COLOR[result.priority] ?? 'text-text-primary'} />
                <Row label="Mode" value={result.response_type} />
                <Row label="Location" value={result.location_description} />
                <Row label="Coords" value={`${result.lat.toFixed(4)}, ${result.lon.toFixed(4)}`} mono />
                {result.patient_info && <Row label="Patient" value={result.patient_info} />}
              </div>

              {/* Actions */}
              <div className="grid grid-cols-2 gap-1.5 pt-1">
                <button
                  onClick={handleConfirm}
                  className="py-1.5 rounded text-xs font-bold bg-success/20 border border-success/40 text-success hover:bg-success/30 transition-all"
                >
                  Confirm & Fill
                </button>
                <button
                  onClick={() => { setResult(null); setText(''); }}
                  className="py-1.5 rounded text-xs text-text-muted border border-border hover:text-text-secondary transition-all flex items-center justify-center gap-1"
                >
                  <X size={10} /> Clear
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Row({ label, value, className = 'text-text-secondary', mono = false }: {
  label: string; value: string; className?: string; mono?: boolean;
}) {
  return (
    <div className="flex items-start gap-1.5">
      <span className="text-text-muted w-14 flex-shrink-0">{label}</span>
      <span className={`${className} ${mono ? 'font-mono' : ''} break-all`}>{value}</span>
    </div>
  );
}
