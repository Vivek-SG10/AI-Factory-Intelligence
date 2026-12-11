import React, { useState } from 'react';
import { Cpu, Download, Loader2, Terminal } from 'lucide-react';
import { api, resolveStorageUrl } from '../api';

export default function RetrainQueueTab({ retrainQueue }) {
  const [exportInfo, setExportInfo] = useState(null);
  const [exporting, setExporting] = useState(false);

  const items = retrainQueue?.items || [];

  const handleExport = async () => {
    setExporting(true);
    try {
      const res = await api.exportYoloDataset();
      setExportInfo(res);
    } finally {
      setExporting(false);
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
            Operator-flagged false positives and borderline frames staged with YOLO <code>.txt</code> labels for periodic fine-tuning
          </p>
        </div>

        <button
          type="button"
          disabled={exporting}
          onClick={handleExport}
          className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs sm:text-sm font-bold flex items-center gap-2"
        >
          {exporting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          Trigger YOLOv8 Fine-Tune Export
        </button>
      </div>

      {exportInfo && (
        <div className="bg-slate-900 text-slate-100 rounded-xl p-4 space-y-2 border border-slate-700">
          <div className="flex items-center gap-2 text-xs font-bold text-emerald-400">
            <Terminal className="w-4 h-4" />
            <span>YOLOv8 Dataset Manifest Exported ({exportInfo.samples_ready} samples staged)</span>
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
            Click &ldquo;Flag False Positive -&gt; Retrain Queue&rdquo; on the Live Console to stage a borderline frame
            with its YOLO annotation file here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((item) => (
            <div
              key={item.sample_id}
              className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col"
            >
              <div className="bg-slate-900 aspect-video overflow-hidden">
                <img
                  src={resolveStorageUrl(item.image_url)}
                  alt={item.sample_id}
                  className="w-full h-full object-contain"
                />
              </div>
              <div className="p-3.5 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-slate-900">{item.sample_id}.jpg</span>
                  <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold text-[10px]">
                    HARD-NEGATIVE
                  </span>
                </div>
                <p className="text-slate-600">
                  Original: <strong className="text-red-600">{item.original_prediction}</strong> (
                  {(item.original_confidence * 100).toFixed(0)}%) • {item.machine_line}
                </p>
                <div className="bg-slate-900 text-emerald-300 font-mono text-[11px] p-2 rounded">
                  <p className="text-slate-400 text-[10px] mb-0.5">{item.label_file}</p>
                  <code>{item.yolo_label_preview}</code>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
