import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  Clock,
  Cpu,
  Download,
  FileCode2,
  Loader2,
  Terminal,
} from 'lucide-react';
import { api, resolveStorageUrl } from '../api';

export default function RetrainQueueTab({ retrainQueue }) {
  const [exportInfo, setExportInfo] = useState(null);
  const [exportingZip, setExportingZip] = useState(false);
  const [exportError, setExportError] = useState('');
  const [expandedMap, setExpandedMap] = useState({});

  const items = retrainQueue?.items || [];

  const toggleExpand = (sampleId) => {
    setExpandedMap((prev) => ({ ...prev, [sampleId]: !prev[sampleId] }));
  };

  const handleDownloadZip = async () => {
    setExportingZip(true);
    setExportError('');
    try {
      const [manifest] = await Promise.all([
        api.exportYoloDataset(),
        api.downloadYoloDatasetZip(),
      ]);
      setExportInfo(manifest);
    } catch (err) {
      setExportError(`Export failed: ${err.message}`);
    } finally {
      setExportingZip(false);
    }
  };

  const formatTs = (iso) => {
    if (!iso) return 'Just now';
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            Active Learning / CV Retrain Queue (YOLOv8 Format)
          </h2>
          <p className="text-xs text-slate-500">
            Operator-flagged snapshots stored with normalized YOLO coordinates (
            <code>&lt;class_id&gt; &lt;x_center&gt; &lt;y_center&gt; &lt;width&gt; &lt;height&gt;</code>)
            in <code>backend/storage/retrain_queue/</code>
          </p>
        </div>

        <button
          type="button"
          disabled={exportingZip}
          onClick={handleDownloadZip}
          className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-60 text-white text-xs sm:text-sm font-bold flex items-center gap-2 shadow-sm transition"
        >
          {exportingZip ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          Export YOLO Dataset (.zip)
        </button>
      </div>

      {exportError && (
        <div className="bg-red-50 border border-red-300 text-red-800 rounded-lg px-3 py-2 text-xs font-semibold">
          {exportError}
        </div>
      )}

      {exportInfo && (
        <div className="bg-slate-900 text-slate-100 rounded-xl p-4 space-y-2 border border-slate-700">
          <div className="flex items-center gap-2 text-xs font-bold text-emerald-400">
            <Terminal className="w-4 h-4" />
            <span>
              Downloaded ai_factory_yolo_dataset.zip ({exportInfo.samples_ready} images/, labels/, and data.yaml)
            </span>
          </div>
          <p className="text-xs font-mono text-sky-300 break-all">{exportInfo.train_command}</p>
          <pre className="text-[11px] bg-slate-950 p-2.5 rounded-lg overflow-x-auto text-slate-300">
            {exportInfo.data_yaml_preview}
          </pre>
        </div>
      )}

      {items.length === 0 ? (
        <div className="border-2 border-dashed border-slate-200 rounded-xl py-12 text-center space-y-2">
          <Cpu className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="text-sm font-semibold text-slate-700">Retrain Queue is Currently Empty</p>
          <p className="text-xs text-slate-500 max-w-md mx-auto">
            Click &ldquo;Flag False Positive -&gt; Retrain Queue&rdquo; on the Live Console to stage an inspection
            snapshot with its YOLO <code>.txt</code> label file here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((item) => {
            const expanded = Boolean(expandedMap[item.sample_id]);
            return (
              <div
                key={item.sample_id}
                className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col shadow-xs"
              >
                <div className="bg-slate-900 aspect-video overflow-hidden relative">
                  <img
                    src={resolveStorageUrl(item.image_url)}
                    alt={item.sample_id}
                    className="w-full h-full object-contain"
                  />
                  <span className="absolute top-2 right-2 px-2 py-0.5 rounded bg-amber-600 text-white font-bold text-[10px]">
                    QUEUED FOR RETRAIN
                  </span>
                </div>

                <div className="p-3.5 space-y-2.5 text-xs flex-1 flex flex-col">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-slate-900">{item.sample_id}.jpg</span>
                    <span className="text-[11px] text-slate-500 flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {formatTs(item.created_at)}
                    </span>
                  </div>

                  <p className="text-slate-700">
                    Predicted:{' '}
                    <strong className="text-red-600">{item.original_prediction}</strong> (
                    {(Number(item.original_confidence || 0) * 100).toFixed(0)}%) •{' '}
                    <span className="font-semibold">{item.machine_line}</span>
                  </p>

                  {/* Expandable YOLO .txt Label Preview */}
                  <div className="mt-auto pt-1">
                    <button
                      type="button"
                      onClick={() => toggleExpand(item.sample_id)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-slate-800 font-semibold flex items-center justify-between transition"
                    >
                      <span className="flex items-center gap-1.5 font-mono text-[11px]">
                        <FileCode2 className="w-3.5 h-3.5 text-blue-600" />
                        {item.label_file}
                      </span>
                      {expanded ? (
                        <ChevronUp className="w-3.5 h-3.5 text-slate-500" />
                      ) : (
                        <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
                      )}
                    </button>

                    {expanded && (
                      <div className="mt-2 bg-slate-900 text-emerald-300 font-mono text-[11px] p-2.5 rounded-lg overflow-x-auto border border-slate-700">
                        <p className="text-[10px] text-slate-400 mb-1">
                          # class_id x_center y_center width height
                        </p>
                        <pre className="whitespace-pre-wrap">
                          {item.yolo_label_preview || '0 0.300000 0.310000 0.200000 0.160000'}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
