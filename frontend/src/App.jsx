import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, X } from 'lucide-react';
import { api } from './api';
import Header from './components/Header';
import KpiRow from './components/KpiRow';
import InspectionStream from './components/InspectionStream';
import PredictiveChart from './components/PredictiveChart';
import AiTechnicianPanel from './components/AiTechnicianPanel';
import WorkOrdersTab from './components/WorkOrdersTab';
import InspectionLogsTab from './components/InspectionLogsTab';
import RagKnowledgeTab from './components/RagKnowledgeTab';
import RetrainQueueTab from './components/RetrainQueueTab';

export default function App() {
  const [activeTab, setActiveTab] = useState('console');
  const [inputMode, setInputMode] = useState('simulator');
  const [dashboard, setDashboard] = useState(null);
  const [workOrders, setWorkOrders] = useState([]);
  const [inspections, setInspections] = useState([]);
  const [ragData, setRagData] = useState(null);
  const [retrainQueue, setRetrainQueue] = useState({ count: 0, items: [] });

  const [loading, setLoading] = useState(true);
  const [isInspecting, setIsInspecting] = useState(false);
  const [isSubmittingFeedback, setIsSubmittingFeedback] = useState(false);
  const [isResettingDemo, setIsResettingDemo] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  const showToast = useCallback((message, type = 'success') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({ message, type });
    toastTimerRef.current = setTimeout(() => setToast(null), 5000);
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      setErrorMsg('');
      const [dash, woRes, inspRes, ragRes, rqRes] = await Promise.all([
        api.getDashboard(),
        api.getWorkOrders('ALL'),
        api.getInspections({ limit: 80 }),
        api.getRagDocuments(),
        api.getRetrainQueue(),
      ]);
      setDashboard(dash);
      setWorkOrders(woRes.items || []);
      setInspections(inspRes.items || []);
      setRagData(ragRes);
      setRetrainQueue(rqRes);
    } catch (err) {
      setErrorMsg(
        `Backend unreachable at http://localhost:8000 (${err.message}). Start FastAPI with: uvicorn main:app --reload`
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, [refreshAll]);

  const handleSimulate = useCallback(
    async (payload) => {
      setIsInspecting(true);
      try {
        const res = await api.simulateInspection(payload);
        setDashboard(res.dashboard);
        await Promise.all([
          api.getWorkOrders('ALL').then((r) => setWorkOrders(r.items || [])),
          api.getInspections({ limit: 80 }).then((r) => setInspections(r.items || [])),
        ]);
        const def = res.inspection?.defect_type;
        showToast(
          def === 'CLEAN'
            ? `Clean Pass verified on ${res.inspection.serial_number}`
            : `Detected ${def} on ${res.inspection.machine_line} — ${res.work_order?.work_order_code} created`,
          def === 'CLEAN' ? 'success' : 'warning'
        );
      } catch (err) {
        showToast(`Simulation error: ${err.message}`, 'error');
      } finally {
        setIsInspecting(false);
      }
    },
    [showToast]
  );

  const handleUpload = useCallback(
    async (formData) => {
      setIsInspecting(true);
      try {
        const res = await api.uploadInspection(formData);
        setDashboard(res.dashboard);
        await Promise.all([
          api.getWorkOrders('ALL').then((r) => setWorkOrders(r.items || [])),
          api.getInspections({ limit: 80 }).then((r) => setInspections(r.items || [])),
        ]);
        const def = res.inspection?.defect_type;
        showToast(
          def === 'CLEAN'
            ? `Uploaded frame passed clean (${res.inspection.serial_number})`
            : `Uploaded frame flagged ${def} — Work Order ${res.work_order?.work_order_code} created`,
          def === 'CLEAN' ? 'success' : 'warning'
        );
      } catch (err) {
        showToast(`Upload error: ${err.message}`, 'error');
      } finally {
        setIsInspecting(false);
      }
    },
    [showToast]
  );

  const handleVerifyRepair = useCallback(
    async (payload) => {
      setIsSubmittingFeedback(true);
      try {
        const res = await api.verifyRepair(payload);
        setDashboard(res.dashboard);
        await Promise.all([
          api.getWorkOrders('ALL').then((r) => setWorkOrders(r.items || [])),
          api.getInspections({ limit: 80 }).then((r) => setInspections(r.items || [])),
          api.getRagDocuments().then((r) => setRagData(r)),
        ]);
        const sec = res.upserted_document?.section || 'Verified Fix';
        showToast(`RAG Knowledge Base updated — ${sec} indexed`, 'success');
      } catch (err) {
        showToast(`Verify failed: ${err.message}`, 'error');
      } finally {
        setIsSubmittingFeedback(false);
      }
    },
    [showToast]
  );

  const handleFlagFalsePositive = useCallback(
    async (payload) => {
      setIsSubmittingFeedback(true);
      try {
        const res = await api.flagFalsePositive(payload);
        setDashboard(res.dashboard);
        await Promise.all([
          api.getWorkOrders('ALL').then((r) => setWorkOrders(r.items || [])),
          api.getInspections({ limit: 80 }).then((r) => setInspections(r.items || [])),
          api.getRetrainQueue().then((r) => setRetrainQueue(r)),
        ]);
        showToast(
          `Frame exported to YOLO Retrain Queue (${res.queued_sample?.label_file || 'labeled'})`,
          'info'
        );
      } catch (err) {
        showToast(`Flag failed: ${err.message}`, 'error');
      } finally {
        setIsSubmittingFeedback(false);
      }
    },
    [showToast]
  );

  const handleUpdateWorkOrderStatus = useCallback(
    async (id, status) => {
      try {
        const res = await api.updateWorkOrderStatus(id, status);
        setDashboard(res.dashboard);
        const woRes = await api.getWorkOrders('ALL');
        setWorkOrders(woRes.items || []);
        showToast(`Work order updated to ${status}`, 'success');
      } catch (err) {
        showToast(`Update failed: ${err.message}`, 'error');
      }
    },
    [showToast]
  );

  const handleResetDemo = useCallback(async () => {
    setIsResettingDemo(true);
    try {
      const res = await api.resetDemo();
      setDashboard(res.dashboard);
      setRagData(res.rag);
      await Promise.all([
        api.getWorkOrders('ALL').then((r) => setWorkOrders(r.items || [])),
        api.getInspections({ limit: 80 }).then((r) => setInspections(r.items || [])),
        api.getRetrainQueue().then((r) => setRetrainQueue(r)),
      ]);
      setActiveTab('console');
      setInputMode('simulator');
      showToast('Demo reset — Pristine Shift 6 baseline restored (1,420 Units, #WO-118)', 'success');
    } catch (err) {
      showToast(`Reset failed: ${err.message}`, 'error');
    } finally {
      setIsResettingDemo(false);
    }
  }, [showToast]);

  const openOrdersCount = workOrders.filter((w) => w.status === 'OPEN' || w.status === 'IN_PROGRESS').length;

  return (
    <div className="min-h-screen flex flex-col bg-slate-100 overflow-x-hidden">
      <Header
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        inputMode={inputMode}
        setInputMode={setInputMode}
        kpis={dashboard?.kpis}
        systemStatus={dashboard?.system}
        openOrdersCount={openOrdersCount}
        onResetDemo={handleResetDemo}
        isResettingDemo={isResettingDemo}
      />

      {/* Non-Blocking Animated Toast Notification */}
      {toast && (
        <div className="fixed bottom-4 right-4 z-50 max-w-md animate-toast-in">
          <div
            className={`rounded-xl shadow-xl px-4 py-3 text-xs sm:text-sm font-semibold text-white flex items-center gap-2.5 border ${
              toast.type === 'error'
                ? 'bg-red-600 border-red-400'
                : toast.type === 'warning'
                ? 'bg-amber-600 border-amber-400'
                : toast.type === 'info'
                ? 'bg-slate-900 border-slate-700'
                : 'bg-emerald-600 border-emerald-400'
            }`}
          >
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span className="flex-1">{toast.message}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              aria-label="Dismiss notification"
              className="p-0.5 rounded hover:bg-white/20 transition shrink-0"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      <main className="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 py-4 space-y-4">
        {errorMsg && (
          <div className="bg-red-50 border border-red-300 text-red-800 rounded-xl p-4 flex items-center justify-between gap-3 text-xs sm:text-sm">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-600 shrink-0" />
              <span>{errorMsg}</span>
            </div>
            <button
              type="button"
              onClick={refreshAll}
              className="px-3 py-1.5 rounded-lg bg-red-600 text-white font-semibold text-xs shrink-0"
            >
              Retry
            </button>
          </div>
        )}

        {loading ? (
          <div className="py-24 flex flex-col items-center justify-center text-slate-600 gap-2">
            <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
            <p className="text-sm font-semibold">Connecting to AI Factory Intelligence Pipeline...</p>
          </div>
        ) : (
          <>
            <KpiRow kpis={dashboard?.kpis} />

            {activeTab === 'console' && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
                {/* Left Column (50%) */}
                <div className="lg:col-span-6 flex flex-col gap-4 min-w-0">
                  <InspectionStream
                    inputMode={inputMode}
                    latestInspection={dashboard?.latest_inspection}
                    isInspecting={isInspecting}
                    onSimulate={handleSimulate}
                    onUpload={handleUpload}
                  />
                  <PredictiveChart predictive={dashboard?.predictive} />
                </div>

                {/* Right Column (50%) */}
                <div className="lg:col-span-6 flex flex-col min-w-0">
                  <AiTechnicianPanel
                    workOrder={dashboard?.active_work_order}
                    latestInspection={dashboard?.latest_inspection}
                    systemStatus={dashboard?.system}
                    onVerifyRepair={handleVerifyRepair}
                    onFlagFalsePositive={handleFlagFalsePositive}
                    isInspecting={isInspecting}
                    isSubmittingFeedback={isSubmittingFeedback}
                  />
                </div>
              </div>
            )}

            {activeTab === 'work_orders' && (
              <WorkOrdersTab
                workOrders={workOrders}
                onUpdateStatus={handleUpdateWorkOrderStatus}
                onVerifyRepair={handleVerifyRepair}
              />
            )}

            {activeTab === 'logs' && (
              <InspectionLogsTab
                inspections={inspections}
                onFlagFalsePositive={handleFlagFalsePositive}
              />
            )}

            {activeTab === 'rag' && <RagKnowledgeTab ragData={ragData} />}

            {activeTab === 'retrain' && <RetrainQueueTab retrainQueue={retrainQueue} />}
          </>
        )}
      </main>
    </div>
  );
}
