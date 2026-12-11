import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2 } from 'lucide-react';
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
  const [errorMsg, setErrorMsg] = useState('');
  const [toast, setToast] = useState(null);

  const showToast = useCallback((message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 5000);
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
            : `Detected ${def} on ${res.inspection.machine_line} -> AI Technician generated ${res.work_order?.work_order_code}`,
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
            : `Uploaded frame flagged ${def} -> Work Order ${res.work_order?.work_order_code} created`,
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
        showToast(res.message, 'success');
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
        showToast(res.message, 'info');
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

  const openOrdersCount = workOrders.filter((w) => w.status === 'OPEN' || w.status === 'IN_PROGRESS').length;

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      <Header
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        inputMode={inputMode}
        setInputMode={setInputMode}
        kpis={dashboard?.kpis}
        openOrdersCount={openOrdersCount}
      />

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 max-w-md animate-fade-in">
          <div
            className={`rounded-xl shadow-lg px-4 py-3 text-xs sm:text-sm font-semibold text-white flex items-center gap-2.5 border ${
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
            <span>{toast.message}</span>
          </div>
        </div>
      )}

      <main className="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 py-5 space-y-5">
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
              <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
                {/* Left Column (50%) */}
                <div className="xl:col-span-6 flex flex-col gap-5">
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
                <div className="xl:col-span-6 flex flex-col">
                  <AiTechnicianPanel
                    workOrder={dashboard?.active_work_order}
                    latestInspection={dashboard?.latest_inspection}
                    onVerifyRepair={handleVerifyRepair}
                    onFlagFalsePositive={handleFlagFalsePositive}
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

            {activeTab === 'logs' && <InspectionLogsTab inspections={inspections} />}

            {activeTab === 'rag' && <RagKnowledgeTab ragData={ragData} />}

            {activeTab === 'retrain' && <RetrainQueueTab retrainQueue={retrainQueue} />}
          </>
        )}
      </main>
    </div>
  );
}
