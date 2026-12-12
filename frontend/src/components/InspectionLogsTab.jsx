import React, { useState } from 'react';
import { Flag } from 'lucide-react';
import { resolveStorageUrl } from '../api';

export default function InspectionLogsTab({ inspections, onFlagFalsePositive }) {
  const [lineFilter, setLineFilter] = useState('ALL');
  const [selectedSnap, setSelectedSnap] = useState(null);

  const filtered =
    lineFilter === 'ALL'
      ? inspections
      : inspections.filter((i) => i.machine_line === lineFilter);

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            Inspection History Database (Time-Series Logs)
          </h2>
          <p className="text-xs text-slate-500">
            Complete audit trail linking annotated snapshots, defect confidence, OCR serials &amp; operator feedback
          </p>
        </div>

        <select
          value={lineFilter}
          onChange={(e) => setLineFilter(e.target.value)}
          className="text-xs font-semibold bg-white border border-slate-300 rounded-lg px-3 py-2"
        >
          <option value="ALL">All Machine Lines</option>
          <option value="Press Line-02">Press Line-02</option>
          <option value="SMT Line-04">SMT Line-04 (PCB)</option>
          <option value="Line-01">Line-01</option>
          <option value="Line-03">Line-03</option>
        </select>
      </div>

      <div className="overflow-x-auto border border-slate-200 rounded-xl">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-slate-900 text-white">
              <th className="py-2.5 px-3 font-semibold">ID</th>
              <th className="py-2.5 px-3 font-semibold">Shift</th>
              <th className="py-2.5 px-3 font-semibold">Machine Line</th>
              <th className="py-2.5 px-3 font-semibold">Batch / SKU</th>
              <th className="py-2.5 px-3 font-semibold">Serial OCR</th>
              <th className="py-2.5 px-3 font-semibold">Defect Class</th>
              <th className="py-2.5 px-3 font-semibold">Conf</th>
              <th className="py-2.5 px-3 font-semibold">Status</th>
              <th className="py-2.5 px-3 font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {filtered.map((row) => (
              <tr key={row.id} className="hover:bg-slate-50">
                <td className="py-2 px-3 font-mono font-semibold text-slate-700">#{row.id}</td>
                <td className="py-2 px-3">Shift {row.shift}</td>
                <td className="py-2 px-3 font-semibold text-slate-900">{row.machine_line}</td>
                <td className="py-2 px-3 font-mono">
                  {row.batch_id} / {row.sku}
                </td>
                <td className="py-2 px-3 font-mono text-sky-700">{row.serial_number}</td>
                <td className="py-2 px-3 font-semibold">
                  <span
                    className={
                      row.defect_type === 'CLEAN' ? 'text-emerald-700' : 'text-red-600'
                    }
                  >
                    {row.defect_type}
                  </span>
                </td>
                <td className="py-2 px-3 font-mono">{(row.confidence * 100).toFixed(0)}%</td>
                <td className="py-2 px-3">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      row.status === 'PASSED' || row.status === 'VERIFIED_FIX'
                        ? 'bg-emerald-100 text-emerald-800'
                        : row.status === 'FALSE_POSITIVE'
                        ? 'bg-slate-200 text-slate-700'
                        : 'bg-red-100 text-red-700'
                    }`}
                  >
                    {row.status}
                  </span>
                </td>
                <td className="py-2 px-3">
                  <div className="flex items-center gap-2.5">
                    {row.snapshot_url && (
                      <button
                        type="button"
                        onClick={() => setSelectedSnap(resolveStorageUrl(row.snapshot_url))}
                        className="text-blue-600 hover:underline font-semibold"
                      >
                        View Frame
                      </button>
                    )}
                    {onFlagFalsePositive && row.status !== 'FALSE_POSITIVE' && (
                      <button
                        type="button"
                        onClick={() =>
                          onFlagFalsePositive({
                            inspection_id: row.id,
                            notes: `Flagged from Inspection Logs (#${row.id})`,
                          })
                        }
                        className="px-2 py-0.5 rounded bg-slate-100 hover:bg-amber-100 border border-slate-300 text-slate-700 text-[10px] font-semibold flex items-center gap-1"
                      >
                        <Flag className="w-2.5 h-2.5" />
                        Flag FP
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedSnap && (
        <div
          className="fixed inset-0 bg-slate-950/75 z-50 flex items-center justify-center p-4"
          onClick={() => setSelectedSnap(null)}
        >
          <div className="bg-white rounded-xl p-3 max-w-3xl w-full shadow-2xl">
            <img src={selectedSnap} alt="Snapshot preview" className="w-full rounded-lg" />
          </div>
        </div>
      )}
    </div>
  );
}
