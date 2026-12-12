import React from 'react';

export default function KpiRow({ kpis }) {
  if (!kpis) return null;

  const riskPercent = kpis.wear_risk_percent ?? 78;
  const riskLabel = kpis.wear_risk_label ?? 'ELEVATED';
  const riskColors =
    riskPercent >= 85
      ? { bar: 'bg-rose-600', text: 'text-rose-600' }
      : riskPercent >= 65
      ? { bar: 'bg-amber-600', text: 'text-amber-700' }
      : { bar: 'bg-emerald-600', text: 'text-emerald-700' };

  const cards = [
    {
      label: 'INSPECTED (SHIFT 6)',
      value: `${Number(kpis.inspected_shift_6 || 1420).toLocaleString()} Units`,
      bar: 'bg-slate-900',
      text: 'text-slate-900',
    },
    {
      label: 'ACTIVE DEFECT ALERTS',
      value: `${kpis.active_defect_alerts ?? 14} Flagged`,
      bar: 'bg-red-600',
      text: 'text-red-600',
    },
    {
      label: 'OCR TRACEABILITY',
      value: kpis.ocr_match_rate || '100% Matched',
      bar: 'bg-sky-600',
      text: 'text-sky-600',
    },
    {
      label: `${(kpis.target_line || 'LINE-02').toUpperCase()} WEAR RISK`,
      value: `${riskPercent}% ${riskLabel}`,
      bar: riskColors.bar,
      text: riskColors.text,
    },
  ];

  return (
    <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
      {cards.map((c) => (
        <div
          key={c.label}
          className="bg-white rounded-xl border border-slate-200 px-4 py-3 shadow-sm hover:shadow transition-shadow flex items-center gap-3.5 min-w-0"
        >
          <div className={`w-1.5 h-10 rounded-full ${c.bar} shrink-0`} />
          <div className="min-w-0">
            <p className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase truncate">
              {c.label}
            </p>
            <p className={`text-lg sm:text-xl font-bold tracking-tight mt-0.5 ${c.text} truncate`}>
              {c.value}
            </p>
          </div>
        </div>
      ))}
    </section>
  );
}
