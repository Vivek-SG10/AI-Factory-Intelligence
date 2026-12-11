import React, { useState } from 'react';
import {
  CheckCircle2,
  Flag,
  Loader2,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react';

export default function AiTechnicianPanel({
  workOrder,
  latestInspection,
  onVerifyRepair,
  onFlagFalsePositive,
  isSubmittingFeedback,
}) {
  const [showVerifyModal, setShowVerifyModal] = useState(false);
  const [techNotes, setTechNotes] = useState(
    'Cleaned aluminum burr from Guide Roller B and re-shimmed clearance to 0.15 mm; 5 test plates passed clean.'
  );

  if (!workOrder) {
    return (
      <div className="bg-white rounded-xl border-2 border-amber-500 shadow-sm p-6 flex flex-col items-center justify-center text-center min-h-[420px]">
        <Sparkles className="w-8 h-8 text-amber-600 mb-2" />
        <p className="text-sm font-bold text-slate-900">AI Technician Co-Pilot Ready</p>
        <p className="text-xs text-slate-500 mt-1">
          Inspect or inject a defect frame to trigger RAG root-cause diagnosis and work-order generation.
        </p>
      </div>
    );
  }

  const steps = workOrder.action_steps || [];
  const priorityBadge =
    workOrder.priority === 'CRITICAL'
      ? 'bg-rose-700 text-white'
      : workOrder.priority === 'HIGH'
      ? 'bg-red-600 text-white'
      : 'bg-amber-600 text-white';

  const handleConfirmVerify = async (e) => {
    e.preventDefault();
    await onVerifyRepair({
      inspection_id: workOrder.inspection_id || latestInspection?.id,
      work_order_id: workOrder.id,
      technician_notes: techNotes,
    });
    setShowVerifyModal(false);
  };

  const handleFlagClick = async () => {
    await onFlagFalsePositive({
      inspection_id: latestInspection?.id || workOrder.inspection_id,
      work_order_id: workOrder.id,
      notes: 'Operator flagged false positive from Live Console -> queued for YOLOv8 hard-negative retraining',
    });
  };

  return (
    <div className="bg-white rounded-xl border-2 border-amber-500 shadow-sm overflow-hidden flex flex-col h-full">
      {/* Amber Header Banner */}
      <div className="bg-amber-50 border-b border-amber-200 px-4 sm:px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wrench className="w-4 h-4 text-amber-800" />
          <h2 className="text-base font-bold text-amber-950">
            3. AI Technician Co-Pilot (RAG Diagnosis &amp; Work Order)
          </h2>
        </div>
        <span className="px-2.5 py-1 rounded-md bg-amber-600 text-white text-[11px] font-bold tracking-wide">
          CORE INNOVATION
        </span>
      </div>

      <div className="p-4 sm:p-5 flex flex-col gap-4 flex-1">
        {/* Root Cause Explanation */}
        <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5">
          <p className="text-xs font-bold text-blue-700 uppercase tracking-wide mb-1.5">
            Plain-Language Root Cause Explanation
          </p>
          <p className="text-sm text-slate-900 leading-relaxed">{workOrder.root_cause}</p>
          <div className="mt-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span>Retrieved Source: {workOrder.sop_citation}</span>
          </div>
        </div>

        {/* Retrieved Step-by-Step Repair Procedure */}
        <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5">
          <p className="text-xs font-bold text-slate-900 uppercase tracking-wide mb-2.5">
            Retrieved Step-by-Step Repair Procedure (LOTO-First SOP)
          </p>
          <ol className="space-y-2.5">
            {steps.map((step, idx) => (
              <li key={idx} className="flex items-start gap-2.5">
                <span className="w-5 h-5 rounded-full bg-amber-600 text-white text-[11px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                  {idx + 1}
                </span>
                <span className="text-xs sm:text-sm text-slate-700 leading-snug">{step}</span>
              </li>
            ))}
          </ol>
        </div>

        {/* Auto-Generated Maintenance Work Order */}
        <div className="bg-blue-50/90 border-2 border-blue-600 rounded-xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <div className="flex items-center gap-2">
              <span className="text-sm sm:text-base font-extrabold text-blue-950 font-mono">
                AUTO-GENERATED WORK ORDER: {workOrder.work_order_code}
              </span>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  workOrder.status === 'VERIFIED'
                    ? 'bg-emerald-600 text-white'
                    : 'bg-white text-blue-800 border border-blue-300'
                }`}
              >
                {workOrder.status}
              </span>
            </div>
            <span className={`px-2.5 py-1 rounded-md text-xs font-bold ${priorityBadge}`}>
              PRIORITY: {workOrder.priority}
            </span>
          </div>

          <div className="space-y-1 text-xs sm:text-sm text-slate-900">
            <p>
              <span className="font-semibold">Target Asset:</span> {workOrder.target_asset}
            </p>
            <p>
              <span className="font-semibold">Assigned To:</span> {workOrder.assigned_team} &nbsp;|&nbsp;{' '}
              <span className="font-semibold">Window:</span> {workOrder.maintenance_window}
            </p>
            <p className="text-emerald-800 font-semibold pt-0.5">
              Impact Prevented: {workOrder.impact_prevented}
            </p>
          </div>
        </div>

        {/* Closed-Loop Self-Learning Action Buttons */}
        <div className="mt-auto grid grid-cols-1 sm:grid-cols-12 gap-2.5 pt-1">
          <button
            type="button"
            disabled={isSubmittingFeedback}
            onClick={() => setShowVerifyModal(true)}
            className="sm:col-span-7 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs sm:text-sm font-bold flex items-center justify-center gap-2 shadow-sm transition"
          >
            {isSubmittingFeedback ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <CheckCircle2 className="w-4 h-4" />
            )}
            Verify Repair &amp; Feed Back to Self-Learning Loop
          </button>

          <button
            type="button"
            disabled={isSubmittingFeedback}
            onClick={handleFlagClick}
            className="sm:col-span-5 px-3 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 border border-slate-300 disabled:opacity-60 text-slate-800 text-xs sm:text-sm font-bold flex items-center justify-center gap-2 transition"
          >
            <Flag className="w-4 h-4 text-slate-600" />
            Flag False Positive -&gt; Retrain Queue
          </button>
        </div>
      </div>

      {/* Quick Verification Note Modal */}
      {showVerifyModal && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl max-w-lg w-full p-5">
            <h3 className="text-base font-bold text-slate-900">
              Confirm Verified Repair &amp; Update RAG Vector Store
            </h3>
            <p className="text-xs text-slate-600 mt-1">
              Submitting logs operator verification for <strong>{workOrder.work_order_code}</strong> and
              upserts a high-priority Verified Fix into the local RAG knowledge base.
            </p>
            <form onSubmit={handleConfirmVerify} className="mt-3 space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Technician Resolution Notes
                </label>
                <textarea
                  rows={3}
                  value={techNotes}
                  onChange={(e) => setTechNotes(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 text-xs sm:text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowVerifyModal(false)}
                  className="px-3.5 py-2 rounded-lg text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmittingFeedback}
                  className="px-4 py-2 rounded-lg text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 flex items-center gap-1.5"
                >
                  {isSubmittingFeedback && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  Confirm &amp; Train RAG Memory
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
