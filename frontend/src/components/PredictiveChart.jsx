import React from 'react';
import {
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertCircle, CheckCircle2 } from 'lucide-react';

export default function PredictiveChart({ predictive }) {
  if (!predictive) return null;

  const series = predictive.shift_series || [];
  const threshold = predictive.anomaly_threshold ?? 5.5;
  const topCluster = predictive.top_cluster || {};
  const riskPercent = predictive.wear_risk_percent ?? 78;
  const riskScore = predictive.wear_risk_score ?? 0.78;
  const isElevated = riskPercent >= 65;

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 sm:p-5 flex flex-col gap-3">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            2. Failure Trend &amp; Predictive Risk Engine
          </h2>
          <p className="text-xs text-slate-500">
            Multi-Shift Defects / 1,000 Units • IsolationForest + Slope Forecast
          </p>
        </div>
        <span
          className={`px-3 py-1 rounded-md text-xs font-bold border flex items-center gap-1.5 ${
            isElevated
              ? 'bg-amber-50 text-amber-800 border-amber-400'
              : 'bg-emerald-50 text-emerald-700 border-emerald-300'
          }`}
        >
          {isElevated ? (
            <>
              <AlertCircle className="w-3.5 h-3.5" />
              ALERT: EARLY ROLLER WEAR
            </>
          ) : (
            <>
              <CheckCircle2 className="w-3.5 h-3.5" />
              NOMINAL WEAR PROFILE
            </>
          )}
        </span>
      </div>

      {/* Chart + Cluster Summary Grid */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-3.5 items-center">
        <div className="md:col-span-7 h-48 w-full min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={series} margin={{ top: 14, right: 12, left: -16, bottom: 2 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="shift"
                tick={{ fontSize: 11, fill: '#475569', fontWeight: 600 }}
                axisLine={{ stroke: '#cbd5e1' }}
                tickLine={false}
              />
              <YAxis
                domain={[0, 12]}
                tick={{ fontSize: 11, fill: '#64748b' }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '8px',
                  color: '#f8fafc',
                  fontSize: '12px',
                }}
              />
              <ReferenceLine
                y={threshold}
                stroke="#d97706"
                strokeDasharray="4 4"
                strokeWidth={2}
                label={{
                  value: 'Anomaly Threshold',
                  position: 'insideTopLeft',
                  fill: '#b45309',
                  fontSize: 10,
                  fontWeight: 700,
                }}
              />
              <Bar dataKey="line_02" name="Line-02 Rate" radius={[5, 5, 0, 0]} barSize={26}>
                {series.map((entry, idx) => {
                  const val = entry.line_02 ?? 0;
                  let fill = '#3b82f6';
                  if (val >= threshold) fill = '#dc2626';
                  else if (val >= 4.0) fill = '#f59e0b';
                  return <Cell key={`cell-${idx}`} fill={fill} />;
                })}
              </Bar>
              <Line
                type="monotone"
                dataKey="line_01"
                name="Line-01 (Normal)"
                stroke="#64748b"
                strokeWidth={2}
                dot={{ r: 3 }}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="line_04"
                name="SMT Line-04 (PCB)"
                stroke="#059669"
                strokeWidth={2}
                dot={{ r: 3, fill: '#10b981' }}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="projected_line_02"
                name="Line-02 Projected"
                stroke="#dc2626"
                strokeDasharray="5 4"
                strokeWidth={2.5}
                dot={{ r: 4, fill: '#ef4444' }}
                connectNulls
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        <div className="md:col-span-5 bg-slate-50 border border-slate-200 rounded-xl p-3 flex flex-col gap-1.5 min-w-0">
          <p className="text-xs font-bold text-slate-900 uppercase tracking-wide">
            Cluster Match
          </p>
          <ul className="text-xs text-slate-700 space-y-1.5">
            <li>
              • <span className="font-semibold text-slate-900">{topCluster.count ?? 14}</span>{' '}
              {(topCluster.defect_type || 'Hairline Scratch').toLowerCase()}s
            </li>
            <li>
              • {topCluster.machine_line || 'Press Line-02'} / Batch{' '}
              <span className="font-mono font-semibold">{topCluster.batch_id || 'B-409'}</span>
            </li>
            <li>
              • SKU:{' '}
              <span className="font-mono font-semibold">{topCluster.sku || 'AL-PLATE-44'}</span>
            </li>
            <li className="text-amber-800 font-semibold">
              • Anomaly Score: {Number(riskScore).toFixed(2)} / 1.0
            </li>
          </ul>
          <div className="mt-1 pt-2 border-t border-slate-200 space-y-1">
            <p className="text-xs font-bold text-red-600 leading-snug">
              Forecast: {predictive.forecast_message}
            </p>
            {predictive.smt_line4_drift && predictive.smt_line4_drift.defect_count > 0 && (
              <p className="text-[11px] font-semibold text-emerald-800 bg-emerald-50 border border-emerald-200 rounded px-2 py-1">
                SMT Line-04 Drift ({predictive.smt_line4_drift.status}):{' '}
                {predictive.smt_line4_drift.defect_count} PCB alert(s) •{' '}
                {predictive.smt_line4_drift.rate_per_1k}/1k ({predictive.smt_line4_drift.sku})
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
