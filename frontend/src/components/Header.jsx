import React from 'react';
import {
  Activity,
  BookOpen,
  Camera,
  ClipboardList,
  Cpu,
  DatabaseZap,
  MonitorPlay,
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
  openOrdersCount,
}) {
  return (
    <header className="bg-[#0F172A] text-white shadow-md border-b border-slate-800 sticky top-0 z-30">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6">
        {/* Top Row: Brand, Status Pills & Mode Switch */}
        <div className="py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-sky-500 flex items-center justify-center font-bold text-white text-sm tracking-tight shadow-sm">
              AI
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-bold tracking-tight leading-tight">
                AI Factory Intelligence — Shop-Floor Control Console
              </h1>
              <p className="text-xs text-slate-400">
                Self-Learning Industrial Inspector • Edge CV + OCR + Predictive + RAG Co-Pilot
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200">
              Plant: MSME Unit-A
            </span>
            <span className="px-3 py-1.5 rounded-lg bg-emerald-950/80 border border-emerald-700/70 text-xs font-semibold text-emerald-300 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              Line-02 Active
            </span>

            {/* Input Mode Segmented Control */}
            <div className="flex items-center bg-slate-800/90 p-1 rounded-lg border border-slate-700">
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
                    <span className="hidden sm:inline">{m.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Navigation Tabs Row */}
        <nav className="flex items-center gap-1 overflow-x-auto pb-0 border-t border-slate-800/80 pt-1">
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
                className={`flex items-center gap-2 px-3.5 py-2.5 text-xs sm:text-sm font-medium border-b-2 transition whitespace-nowrap ${
                  active
                    ? 'border-sky-400 text-white bg-slate-800/60 rounded-t-md'
                    : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/30 rounded-t-md'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{t.label}</span>
                {badge !== null && (
                  <span
                    className={`px-1.5 py-0.5 text-[10px] font-bold rounded-full ${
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
