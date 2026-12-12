const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

export function resolveStorageUrl(path) {
  if (!path) return '';
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  return `${API_BASE}${path}`;
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let msg = `API Error ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore parse failure
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getHealth: () => request('/api/health'),
  getDashboard: () => request('/api/dashboard'),
  getPcbSamples: () => request('/api/pcb-samples'),
  simulateInspection: (payload) =>
    request('/api/inspect/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  uploadInspection: (formData) =>
    request('/api/inspect/upload', {
      method: 'POST',
      body: formData,
    }),
  getInspections: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/inspections${qs ? `?${qs}` : ''}`);
  },
  getWorkOrders: (status = 'ALL') =>
    request(`/api/work-orders${status !== 'ALL' ? `?status=${encodeURIComponent(status)}` : ''}`),
  updateWorkOrderStatus: (id, status) =>
    request(`/api/work-orders/${id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    }),
  verifyRepair: (payload) =>
    request('/api/feedback/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  flagFalsePositive: (payload) =>
    request('/api/feedback/false-positive', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getRagDocuments: () => request('/api/rag/documents'),
  queryRag: (payload) =>
    request('/api/rag/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getRetrainQueue: () => request('/api/retrain/queue'),
  exportYoloDataset: () =>
    request('/api/retrain/export', { method: 'POST' }),
  downloadYoloDatasetZip: async () => {
    const res = await fetch(`${API_BASE}/api/retrain/export-zip`);
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'ai_factory_yolo_dataset.zip';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
  resetDemo: () => request('/api/demo/reset', { method: 'POST' }),
};
