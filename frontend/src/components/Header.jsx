import React, { useEffect, useState } from 'react';
import {
  Activity,
  BookOpen,
  Camera,
  ClipboardList,
  Cpu,
  DatabaseZap,
  Loader2,
  MonitorPlay,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Upload,
} from 'lucide-react';

const TABS = [
  { id: 'console', label: 'Live Console', icon: Activity },
  { id: 'work_orders', label: 'Work Orders', icon: ClipboardList },
  { id: 'logs', label: 'Inspection Logs', icon: DatabaseZap },
  { id: 'rag', label: 'RAG Manuals & Feedback', icon: BookOpen },
  { id: 'retrain', label: 'CV Retrain Queue', icon: Cpu },
];

const MODES = [
  { id: 'simulator', label: 'Simulator', icon: MonitorPlay },
  { id: 'webcam', label: 'Live Camera', icon: Camera },
  { id: 'upload', label: 'Upload Image', icon: Upload },
];

export default function Header({
  activeTab,
  setActiveTab,
  inputMode,
  setInputMode,
  kpis,
  systemStatus,
  openOrdersCount,
  onResetDemo,
  isResettingDemo,
}) {
  const [confirmingReset, setConfirmingReset] = useState(false);

  useEffect(() => {
    if (!confirmingReset) return;
    const t = setTimeout(() => setConfirmingReset(false), 5000);
    return () => clearTimeout(t);
  }, [confirmingReset]);

  const geminiLive = Boolean(systemStatus?.gemini_configured);
  const llmLabel = systemStatus?.llm_mode || (geminiLive ? 'Gemini RAG Live' : 'Local Offline RAG');

  const handleConfirmReset = async () => {
    setConfirmingReset(false);
    if (onResetDemo) await onResetDemo();
  };

  return (
    <header className="bg-[#0F172A] text-white shadow-md border-b border-slate-800 sticky top-0 z-30">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6">
        {/* Top Row: Brand, Status Pills, Mode Switch & Subtle Reset Demo */}
        <div className="py-2.5 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-sky-500 flex items-center justify-center font-extrabold text-white text-sm tracking-tight shadow-sm shrink-0">
              AI
            </div>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base lg:text-lg font-bold tracking-tight leading-tight truncate">
                AI Factory Intelligence — Shop-Floor Control Console
              </h1>
              <p className="text-[11px] text-slate-400 truncate">
                Self-Learning Industrial Inspector • Edge CV + OCR + Predictive + RAG Co-Pilot
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200 whitespace-nowrap">
              Plant: MSME Unit-A
            </span>

            <span className="px-2.5 py-1 rounded-lg bg-emerald-950/80 border border-emerald-700/70 text-xs font-semibold text-emerald-300 flex items-center gap-1.5 whitespace-nowrap">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              Line-02 Active
            </span>

            <span
              title={
                geminiLive
                  ? `Connected to Google Gemini RAG synthesis (${systemStatus?.gemini_model || 'gemini-3.5-flash-lite'})`
                  : 'Running deterministic offline RAG synthesis (add GEMINI_API_KEY in .env for live Gemini)'
              }
              className={`px-2.5 py-1 rounded-lg border text-xs font-semibold flex items-center gap-1.5 whitespace-nowrap ${
                geminiLive
                  ? 'bg-indigo-950/90 border-indigo-500/70 text-indigo-200'
                  : 'bg-slate-800/90 border-sky-700/60 text-sky-300'
              }`}
            >
              {geminiLive ? (
                <Sparkles className="w-3.5 h-3.5 text-indigo-300" />
              ) : (
                <ShieldCheck className="w-3.5 h-3.5 text-sky-400" />
              )}
              {llmLabel}
            </span>

            {/* Input Mode Segmented Control */}
            <div className="flex items-center bg-slate-800/90 p-0.5 rounded-lg border border-slate-700">
              {MODES.map((m) => {
                const Icon = m.icon;
                const active = inputMode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      setInputMode(m.id);
                      setActiveTab('console');
                    }}
                    className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold transition ${
                      active
                        ? 'bg-blue-600 text-white shadow-sm'
                        : 'text-slate-300 hover:text-white hover:bg-slate-700/60'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span className="hidden md:inline">{m.label}</span>
                  </button>
                );
              })}
            </div>

            {/* Subtle Reset Demo Button with Safe Two-Step Confirmation */}
            {!confirmingReset ? (
              <button
                type="button"
                disabled={isResettingDemo}
                onClick={() => setConfirmingReset(true)}
                title="Reset database, snapshots & RAG memory to pristine Shift 6 baseline"
                className="px-2.5 py-1 rounded-lg bg-slate-800/70 hover:bg-slate-700 border border-slate-700 text-slate-300 hover:text-white text-xs font-medium flex items-center gap-1.5 transition whitespace-nowrap"
              >
                {isResettingDemo ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <RotateCcw className="w-3.5 h-3.5" />
                )}
                <span>Reset Demo</span>
              </button>
            ) : (
              <div className="flex items-center gap-1 bg-rose-950/90 border border-rose-500/70 rounded-lg px-2 py-0.5 animate-toast-in">
                <button
                  type="button"
                  disabled={isResettingDemo}
                  onClick={handleConfirmReset}
                  className="text-[11px] font-bold text-rose-200 hover:text-white px-1.5 py-0.5 rounded bg-rose-600 hover:bg-rose-500 transition"
                >
                  Confirm Reset
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmingReset(false)}
                  className="text-[11px] font-medium text-slate-300 hover:text-white px-1 py-0.5"
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Navigation Tabs Row */}
        <nav className="flex items-center gap-1 overflow-x-auto border-t border-slate-800/80 pt-0.5">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            let badge = null;
            if (t.id === 'work_orders' && openOrdersCount > 0) badge = openOrdersCount;
            if (t.id === 'rag' && kpis?.rag_verified_fixes_count > 0) badge = kpis.rag_verified_fixes_count;
            if (t.id === 'retrain' && kpis?.retrain_queue_count > 0) badge = kpis.retrain_queue_count;

            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveTab(t.id)}
                className={`flex items-center gap-2 px-3 py-2 text-xs sm:text-sm font-medium border-b-2 transition whitespace-nowrap ${
                  active
                    ? 'border-sky-400 text-white bg-slate-800/60 rounded-t-md'
                    : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/30 rounded-t-md'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{t.label}</span>
                {badge !== null && (
                  <span
                    className={`px-1.5 py-0.5 text-[10px] font-bold rounded-full leading-none ${
                      t.id === 'work_orders'
                        ? 'bg-rose-600 text-white'
                        : t.id === 'rag'
                        ? 'bg-emerald-600 text-white'
                        : 'bg-amber-600 text-white'
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
