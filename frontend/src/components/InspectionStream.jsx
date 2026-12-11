import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Loader2,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import { resolveStorageUrl } from '../api';

export default function InspectionStream({
  inputMode,
  latestInspection,
  isInspecting,
  onSimulate,
  onUpload,
}) {
  const [selectedLine, setSelectedLine] = useState('Press Line-02');
  const [autoCycle, setAutoCycle] = useState(false);
  const [webcamActive, setWebcamActive] = useState(false);
  const [webcamError, setWebcamError] = useState('');
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadPreview, setUploadPreview] = useState('');
  const [uploadSku, setUploadSku] = useState('AL-PLATE-44');
  const [uploadBatch, setUploadBatch] = useState('B-409');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const canvasRef = useRef(null);

  // Manage live webcam stream lifecycle
  useEffect(() => {
    if (inputMode !== 'webcam') {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      setWebcamActive(false);
      setWebcamError('');
      return;
    }

    let cancelled = false;
    async function startCam() {
      try {
        setWebcamError('');
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
        setWebcamActive(true);
      } catch (err) {
        setWebcamError(
          'Camera permission denied or no USB/webcam detected. Switch to Simulator or Upload Image mode.'
        );
        setWebcamActive(false);
      }
    }
    startCam();

    return () => {
      cancelled = true;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [inputMode]);

  // Live conveyor auto-cycle in Simulator Mode
  useEffect(() => {
    if (!autoCycle || inputMode !== 'simulator') return;
    const cyclePool = [
      { machine_line: 'Press Line-02', defect_type: 'Hairline Scratch' },
      { machine_line: 'Press Line-02', defect_type: 'CLEAN' },
      { machine_line: 'Line-03', defect_type: 'Micro-Crack' },
      { machine_line: 'Line-01', defect_type: 'CLEAN' },
      { machine_line: 'Press Line-02', defect_type: 'Surface Burr' },
    ];
    let idx = 0;
    const timer = setInterval(() => {
      if (!isInspecting) {
        onSimulate(cyclePool[idx % cyclePool.length]);
        idx += 1;
      }
    }, 3800);
    return () => clearInterval(timer);
  }, [autoCycle, inputMode, isInspecting, onSimulate]);

  const handleCaptureWebcam = () => {
    if (!videoRef.current || !canvasRef.current) return;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 960;
    canvas.height = video.videoHeight || 600;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const fd = new FormData();
        fd.append('image', blob, 'webcam_capture.jpg');
        fd.append('machine_line', selectedLine);
        fd.append('sku', uploadSku);
        fd.append('batch_id', uploadBatch);
        onUpload(fd);
      },
      'image/jpeg',
      0.92
    );
  };

  const handleFileChange = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploadFile(f);
    setUploadPreview(URL.createObjectURL(f));
  };

  const handleUploadSubmit = () => {
    if (!uploadFile) return;
    const fd = new FormData();
    fd.append('image', uploadFile);
    fd.append('machine_line', selectedLine);
    fd.append('sku', uploadSku);
    fd.append('batch_id', uploadBatch);
    onUpload(fd);
  };

  const isDefect = latestInspection && latestInspection.defect_type !== 'CLEAN';
  const snapshotUrl = latestInspection?.snapshot_url
    ? resolveStorageUrl(latestInspection.snapshot_url)
    : '';

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 sm:p-5 flex flex-col gap-4">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            1. Live Inspection Stream &amp; OCR Extraction (CAM-01)
          </h2>
          <p className="text-xs text-slate-500">
            Engine: {latestInspection?.ocr?.vision_engine || 'YOLOv8 / OpenCV Morphology'} +{' '}
            {latestInspection?.ocr?.engine || 'EasyOCR Traceability'}
          </p>
        </div>

        <span
          className={`px-3 py-1 rounded-md text-xs font-bold border flex items-center gap-1.5 ${
            isDefect
              ? 'bg-red-50 text-red-700 border-red-300'
              : 'bg-emerald-50 text-emerald-700 border-emerald-300'
          }`}
        >
          {isDefect ? (
            <>
              <ShieldAlert className="w-3.5 h-3.5" />
              DEFECT DETECTED ({latestInspection?.defect_type})
            </>
          ) : (
            <>
              <CheckCircle2 className="w-3.5 h-3.5" />
              CLEAN PASS
            </>
          )}
        </span>
      </div>

      {/* Mode-Specific Controls */}
      {inputMode === 'simulator' && (
        <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 border border-slate-200 rounded-lg p-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedLine}
              onChange={(e) => setSelectedLine(e.target.value)}
              className="text-xs font-semibold bg-white border border-slate-300 rounded-md px-2.5 py-1.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="Press Line-02">Press Line-02 (AL-PLATE-44)</option>
              <option value="Line-01">Line-01 (PCB-CTRL-V3)</option>
              <option value="Line-03">Line-03 (AL-FLANGE-20)</option>
            </select>

            <button
              type="button"
              disabled={isInspecting}
              onClick={() =>
                onSimulate({ machine_line: selectedLine, defect_type: 'Hairline Scratch' })
              }
              className="px-2.5 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1.5 transition"
            >
              {isInspecting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              Inspect Frame
            </button>

            <button
              type="button"
              disabled={isInspecting}
              onClick={() =>
                onSimulate({ machine_line: 'Press Line-02', defect_type: 'Hairline Scratch' })
              }
              className="px-2.5 py-1.5 rounded-md bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white text-xs font-semibold transition"
            >
              Inject Scratch Defect (Demo)
            </button>

            <button
              type="button"
              disabled={isInspecting}
              onClick={() =>
                onSimulate({ machine_line: 'Line-03', defect_type: 'Micro-Crack' })
              }
              className="px-2.5 py-1.5 rounded-md bg-amber-600 hover:bg-amber-700 disabled:opacity-60 text-white text-xs font-semibold transition"
            >
              Inject Micro-Crack (Demo)
            </button>

            <button
              type="button"
              disabled={isInspecting}
              onClick={() =>
                onSimulate({ machine_line: selectedLine, defect_type: 'CLEAN' })
              }
              className="px-2.5 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs font-semibold transition"
            >
              Run Clean Part
            </button>
          </div>

          <button
            type="button"
            onClick={() => setAutoCycle((prev) => !prev)}
            className={`px-2.5 py-1.5 rounded-md text-xs font-semibold border flex items-center gap-1.5 transition ${
              autoCycle
                ? 'bg-slate-900 text-emerald-300 border-slate-700'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'
            }`}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${autoCycle ? 'animate-spin' : ''}`} />
            {autoCycle ? 'Stop Conveyor' : 'Auto Conveyor'}
          </button>
        </div>
      )}

      {inputMode === 'webcam' && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex flex-col gap-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
              <Camera className="w-4 h-4 text-blue-600" />
              <span>Live USB / Laptop Camera Inspection</span>
            </div>
            <button
              type="button"
              disabled={!webcamActive || isInspecting}
              onClick={handleCaptureWebcam}
              className="px-3 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              {isInspecting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
              Capture &amp; Inspect Frame
            </button>
          </div>
          {webcamError ? (
            <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-2.5 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{webcamError}</span>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              <div className="bg-slate-900 rounded-lg overflow-hidden relative aspect-video border border-slate-700">
                <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
                <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-emerald-600 text-white text-[10px] font-bold">
                  LIVE FEED
                </span>
              </div>
              <div className="bg-slate-900 rounded-lg overflow-hidden relative aspect-video border border-slate-700 flex items-center justify-center">
                {snapshotUrl ? (
                  <img src={snapshotUrl} alt="Latest inspected capture" className="w-full h-full object-contain" />
                ) : (
                  <span className="text-xs text-slate-400">Capture a frame to view annotated defects</span>
                )}
              </div>
            </div>
          )}
          <canvas ref={canvasRef} className="hidden" />
        </div>
      )}

      {inputMode === 'upload' && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex flex-col gap-2.5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <select
              value={selectedLine}
              onChange={(e) => setSelectedLine(e.target.value)}
              className="text-xs font-semibold bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            >
              <option value="Press Line-02">Press Line-02</option>
              <option value="Line-01">Line-01</option>
              <option value="Line-03">Line-03</option>
            </select>
            <input
              type="text"
              value={uploadSku}
              onChange={(e) => setUploadSku(e.target.value)}
              placeholder="SKU (e.g. AL-PLATE-44)"
              className="text-xs bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            />
            <input
              type="text"
              value={uploadBatch}
              onChange={(e) => setUploadBatch(e.target.value)}
              placeholder="Batch ID (e.g. B-409)"
              className="text-xs bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="flex items-center gap-2 px-3 py-1.5 bg-white border border-dashed border-slate-400 rounded-md text-xs font-medium text-slate-700 cursor-pointer hover:bg-slate-100">
              <Upload className="w-3.5 h-3.5 text-blue-600" />
              <span>{uploadFile ? uploadFile.name : 'Choose part / PCB image (.png, .jpg)'}</span>
              <input type="file" accept="image/*" onChange={handleFileChange} className="hidden" />
            </label>
            <button
              type="button"
              disabled={!uploadFile || isInspecting}
              onClick={handleUploadSubmit}
              className="px-3.5 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              {isInspecting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
              Run CV + OCR Inspection
            </button>
          </div>
          {uploadPreview && !snapshotUrl && (
            <img src={uploadPreview} alt="Upload preview" className="max-h-40 rounded border border-slate-300 object-contain" />
          )}
        </div>
      )}

      {/* Main Annotated Frame Canvas */}
      {inputMode !== 'webcam' && (
        <div className="relative bg-slate-900 rounded-xl overflow-hidden border border-slate-700 aspect-[16/10] flex items-center justify-center">
          {snapshotUrl ? (
            <img
              src={snapshotUrl}
              alt="Annotated industrial inspection frame"
              className="w-full h-full object-contain"
            />
          ) : (
            <div className="text-xs text-slate-400">Loading inspection feed...</div>
          )}

          {isInspecting && (
            <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-[1px] flex items-center justify-center">
              <div className="px-4 py-2 rounded-lg bg-slate-900 border border-blue-500 text-white text-xs font-semibold flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-sky-400" />
                Running Stage 1 CV + OCR &amp; Stage 3 RAG Diagnosis...
              </div>
            </div>
          )}

          {latestInspection && (
            <div className="absolute top-2.5 left-2.5 flex items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-slate-950/80 border border-slate-700 text-[11px] font-mono text-slate-200">
                ID #{latestInspection.id} • Conf {(latestInspection.confidence * 100).toFixed(0)}%
              </span>
            </div>
          )}
        </div>
      )}

      {/* 4 OCR Metadata Boxes */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        {[
          { k: 'Batch ID:', v: latestInspection?.batch_id || 'B-409' },
          { k: 'Serial:', v: latestInspection?.serial_number || 'SN-88412-AL' },
          { k: 'Machine:', v: latestInspection?.machine_line || 'Press Line-02' },
          { k: 'SKU:', v: latestInspection?.sku || 'AL-PLATE-44' },
        ].map((item) => (
          <div
            key={item.k}
            className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-2"
          >
            <p className="text-[11px] text-slate-500 font-medium">{item.k}</p>
            <p className="text-xs sm:text-sm font-bold text-slate-900 font-mono truncate mt-0.5">
              {item.v}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
