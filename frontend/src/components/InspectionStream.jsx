import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Cpu,
  Images,
  Loader2,
  Play,
  Radio,
  RefreshCw,
  ShieldAlert,
  Sliders,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api, resolveStorageUrl } from '../api';

const SENSITIVITY_LEVELS = [
  { key: 'low', label: 'Low', hint: 'Strict (rejects indoor glare & shadows)' },
  { key: 'medium', label: 'Medium', hint: 'Balanced (recommended default)' },
  { key: 'high', label: 'High', hint: 'Sensitive (catches faint hairline scratches)' },
];

const LINE_PRESETS = {
  'Press Line-02': { sku: 'AL-PLATE-44', batch: 'B-409' },
  'SMT Line-04': { sku: 'CTRL-BRD-V3', batch: 'PCB-712' },
  'Line-01': { sku: 'PCB-CTRL-V3', batch: 'B-506' },
  'Line-03': { sku: 'AL-FLANGE-20', batch: 'B-412' },
};

const PCB_QUICK_SAMPLES = [
  { defect: 'Short', shortLabel: 'Short', subtitle: 'Solder / Copper Bridge' },
  { defect: 'Open Circuit', shortLabel: 'Open Circuit', subtitle: 'Open Trace Break' },
  { defect: 'Missing Hole', shortLabel: 'Missing Hole', subtitle: 'Missing Via / Drill Hole' },
  { defect: 'Mouse Bite', shortLabel: 'Mouse Bite', subtitle: 'Board Edge Mouse Bite' },
  { defect: 'Spur', shortLabel: 'Spur', subtitle: 'Copper Trace Spur' },
  { defect: 'Spurious Copper', shortLabel: 'Spurious Copper', subtitle: 'Spurious Copper Residue' },
];

export default function InspectionStream({
  inputMode,
  latestInspection,
  isInspecting,
  onSimulate,
  onUpload,
}) {
  const [selectedLine, setSelectedLine] = useState('Press Line-02');
  const [sensitivityIdx, setSensitivityIdx] = useState(1); // 0=low, 1=medium, 2=high
  const [autoCycle, setAutoCycle] = useState(false);
  const [autoScanWebcam, setAutoScanWebcam] = useState(false);
  const [webcamActive, setWebcamActive] = useState(false);
  const [webcamError, setWebcamError] = useState('');
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadPreview, setUploadPreview] = useState('');
  const [uploadSku, setUploadSku] = useState('AL-PLATE-44');
  const [uploadBatch, setUploadBatch] = useState('B-409');
  const [pcbSamples, setPcbSamples] = useState([]);
  const [showPcbGallery, setShowPcbGallery] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const canvasRef = useRef(null);

  useEffect(() => {
    let active = true;
    api
      .getPcbSamples()
      .then((res) => {
        if (active && Array.isArray(res?.samples)) {
          setPcbSamples(res.samples);
        }
      })
      .catch(() => {
        // Non-fatal if offline or backend initializing
      });
    return () => {
      active = false;
    };
  }, []);

  const sensitivityObj = SENSITIVITY_LEVELS[sensitivityIdx] || SENSITIVITY_LEVELS[1];
  const sensitivity = sensitivityObj.key;

  const handleLineChange = (newLine) => {
    setSelectedLine(newLine);
    const preset = LINE_PRESETS[newLine];
    if (preset) {
      setUploadSku(preset.sku);
      setUploadBatch(preset.batch);
    }
  };

  // Manage live webcam stream lifecycle
  useEffect(() => {
    if (inputMode !== 'webcam') {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      setWebcamActive(false);
      setAutoScanWebcam(false);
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
          'Camera permission denied or no webcam found. Use Simulator quick buttons below or Upload Image mode.'
        );
        setWebcamActive(false);
        setAutoScanWebcam(false);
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

  const handleCaptureWebcam = useCallback(() => {
    if (!videoRef.current || !canvasRef.current || !webcamActive) return;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 960;
    canvas.height = video.videoHeight || 600;
    if (canvas.width === 0 || canvas.height === 0) return;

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
        fd.append('sensitivity', sensitivity);
        onUpload(fd);
      },
      'image/jpeg',
      0.92
    );
  }, [webcamActive, selectedLine, uploadSku, uploadBatch, sensitivity, onUpload]);

  // Continuous Auto-Scan (every 3s) for Live Webcam Mode
  useEffect(() => {
    if (!autoScanWebcam || !webcamActive || inputMode !== 'webcam') return;
    const timer = setInterval(() => {
      if (!isInspecting) {
        handleCaptureWebcam();
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [autoScanWebcam, webcamActive, inputMode, isInspecting, handleCaptureWebcam]);

  // Live conveyor auto-cycle in Simulator Mode
  useEffect(() => {
    if (!autoCycle || inputMode !== 'simulator') return;
    const cyclePool = [
      { machine_line: 'Press Line-02', defect_type: 'Hairline Scratch' },
      { machine_line: 'SMT Line-04', defect_type: 'Short', use_real_pcb: true },
      { machine_line: 'Press Line-02', defect_type: 'CLEAN' },
      { machine_line: 'Line-03', defect_type: 'Micro-Crack' },
      { machine_line: 'SMT Line-04', defect_type: 'CLEAN', use_real_pcb: true },
      { machine_line: 'Press Line-02', defect_type: 'Surface Burr' },
    ];
    let idx = 0;
    const timer = setInterval(() => {
      if (!isInspecting) {
        onSimulate({ ...cyclePool[idx % cyclePool.length], sensitivity });
        idx += 1;
      }
    }, 3800);
    return () => clearInterval(timer);
  }, [autoCycle, inputMode, isInspecting, sensitivity, onSimulate]);

  const handleFileChange = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploadFile(f);
    setUploadPreview(URL.createObjectURL(f));
  };

  useEffect(() => {
    return () => {
      if (uploadPreview) URL.revokeObjectURL(uploadPreview);
    };
  }, [uploadPreview]);

  const handleUploadSubmit = () => {
    if (!uploadFile) return;
    const fd = new FormData();
    fd.append('image', uploadFile);
    fd.append('machine_line', selectedLine);
    fd.append('sku', uploadSku);
    fd.append('batch_id', uploadBatch);
    fd.append('sensitivity', sensitivity);
    onUpload(fd);
  };

  const triggerSimulate = (defectType, lineOverride = null, extra = {}) => {
    const targetLine = lineOverride || selectedLine;
    const isPcb =
      targetLine === 'SMT Line-04' ||
      targetLine === 'Line-01' ||
      Boolean(extra.sample_id) ||
      Boolean(extra.use_real_pcb);
    onSimulate({
      machine_line: targetLine,
      defect_type: defectType,
      sensitivity,
      use_real_pcb: isPcb,
      ...extra,
    });
  };

  const isPcbMode = selectedLine === 'SMT Line-04';

  const isDefect = latestInspection && latestInspection.defect_type !== 'CLEAN';
  const snapshotUrl = latestInspection?.snapshot_url
    ? resolveStorageUrl(latestInspection.snapshot_url)
    : '';
  const ocrStatus = latestInspection?.ocr?.ocr_status || 'OCR Matched';
  const isFallbackOcr = ocrStatus === 'Manual/Fallback';

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 sm:p-5 flex flex-col gap-3.5">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            1. Live Inspection Stream &amp; OCR Extraction (CAM-01)
          </h2>
          <p className="text-xs text-slate-500">
            Engine: {latestInspection?.ocr?.vision_engine || 'YOLOv8 + Adaptive OpenCV'} • OCR:{' '}
            {latestInspection?.ocr?.engine || 'EasyOCR / Regex'}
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

      {/* Line / Mode Selector Bar */}
      <div className="bg-slate-900 text-white rounded-lg px-3 py-2 flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
          Inspection Line / Mode:
        </span>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => handleLineChange('Press Line-02')}
            className={`px-3 py-1 rounded-md text-xs font-bold transition ${
              selectedLine !== 'SMT Line-04'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            Press Line-02 (Metal Plates)
          </button>
          <button
            type="button"
            onClick={() => handleLineChange('SMT Line-04')}
            className={`px-3 py-1 rounded-md text-xs font-bold flex items-center gap-1.5 transition ${
              isPcbMode
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            SMT Line-04 (PCB Assembly)
          </button>
        </div>
      </div>

      {/* Venue Lighting Sensitivity Slider Bar (Active Across All Modes) */}
      <div className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Sliders className="w-4 h-4 text-blue-600 shrink-0" />
          <span className="text-xs font-bold text-slate-800">Detection Sensitivity:</span>
          <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-800 text-[11px] font-bold uppercase">
            {sensitivityObj.label}
          </span>
        </div>

        <div className="flex items-center gap-2.5 flex-1 min-w-[200px] max-w-sm">
          {SENSITIVITY_LEVELS.map((lvl, idx) => (
            <button
              key={lvl.key}
              type="button"
              onClick={() => setSensitivityIdx(idx)}
              className={`text-[11px] font-semibold px-1.5 py-0.5 rounded transition ${
                sensitivityIdx === idx ? 'text-blue-700 bg-blue-50' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              {lvl.label}
            </button>
          ))}
          <input
            type="range"
            min={0}
            max={2}
            step={1}
            value={sensitivityIdx}
            onChange={(e) => setSensitivityIdx(Number(e.target.value))}
            aria-label="Detection Sensitivity"
            className="flex-1 h-1.5 bg-slate-300 rounded-lg appearance-none cursor-pointer accent-blue-600"
          />
        </div>

        <span className="text-[11px] text-slate-500 hidden sm:inline">
          {sensitivityObj.hint}
        </span>
      </div>

      {/* Mode-Specific Controls */}
      {inputMode === 'simulator' && (
        <div className="flex flex-col gap-2 bg-slate-50 border border-slate-200 rounded-lg p-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={selectedLine}
                onChange={(e) => handleLineChange(e.target.value)}
                className="text-xs font-semibold bg-white border border-slate-300 rounded-md px-2.5 py-1.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="Press Line-02">Press Line-02 (AL-PLATE-44)</option>
                <option value="SMT Line-04">SMT Line-04 (Real Kaggle PCB • CTRL-BRD-V3)</option>
                <option value="Line-03">Line-03 (AL-FLANGE-20)</option>
                <option value="Line-01">Line-01 (Legacy PCB)</option>
              </select>

              <button
                type="button"
                disabled={isInspecting}
                onClick={() =>
                  triggerSimulate(isPcbMode || selectedLine === 'Line-01' ? 'Short' : 'Hairline Scratch')
                }
                className="px-2.5 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1.5 transition"
              >
                {isInspecting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                Inspect Frame
              </button>

              {!isPcbMode && (
                <>
                  <button
                    type="button"
                    disabled={isInspecting}
                    onClick={() => triggerSimulate('Hairline Scratch', 'Press Line-02')}
                    className="px-2.5 py-1.5 rounded-md bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white text-xs font-semibold transition"
                  >
                    Inject Scratch Defect
                  </button>

                  <button
                    type="button"
                    disabled={isInspecting}
                    onClick={() => triggerSimulate('Micro-Crack', 'Line-03')}
                    className="px-2.5 py-1.5 rounded-md bg-amber-600 hover:bg-amber-700 disabled:opacity-60 text-white text-xs font-semibold transition"
                  >
                    Inject Micro-Crack
                  </button>
                </>
              )}

              <button
                type="button"
                disabled={isInspecting}
                onClick={() => triggerSimulate('CLEAN')}
                className="px-2.5 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs font-semibold transition"
              >
                {isPcbMode ? 'Run Clean PCB' : 'Run Clean Part'}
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

          {/* Real Kaggle PCB Quick Strip (akhatova/pcb-defects) */}
          <div className="flex flex-wrap items-center justify-between gap-1.5 pt-2 border-t border-slate-200">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 mr-0.5">
                <Cpu className="w-3.5 h-3.5 text-emerald-600" />
                Load Real PCB Sample:
              </span>
              {PCB_QUICK_SAMPLES.map((item) => (
                <button
                  key={`pcb-chip-${item.defect}`}
                  type="button"
                  title={item.subtitle}
                  disabled={isInspecting}
                  onClick={() => {
                    handleLineChange('SMT Line-04');
                    triggerSimulate(item.defect, 'SMT Line-04', {
                      sku: 'CTRL-BRD-V3',
                      batch_id: 'PCB-712',
                      use_real_pcb: true,
                    });
                  }}
                  className="px-2 py-0.5 rounded text-[11px] font-semibold border bg-white hover:bg-emerald-50 text-slate-700 hover:text-emerald-800 border-slate-300 hover:border-emerald-400 transition disabled:opacity-50"
                >
                  {item.shortLabel}
                </button>
              ))}
              <button
                key="pcb-chip-CLEAN"
                type="button"
                disabled={isInspecting}
                onClick={() => {
                  handleLineChange('SMT Line-04');
                  triggerSimulate('CLEAN', 'SMT Line-04', {
                    sku: 'CTRL-BRD-V3',
                    batch_id: 'PCB-712',
                    use_real_pcb: true,
                  });
                }}
                className="px-2 py-0.5 rounded text-[11px] font-semibold border bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border-emerald-200 transition disabled:opacity-50"
              >
                Clean PCB
              </button>
            </div>

            {pcbSamples.length > 0 && (
              <button
                type="button"
                onClick={() => setShowPcbGallery((prev) => !prev)}
                className="px-2 py-0.5 rounded bg-slate-200/80 hover:bg-slate-300/80 text-slate-800 text-[11px] font-semibold inline-flex items-center gap-1 transition"
              >
                <Images className="w-3 h-3" />
                {showPcbGallery ? 'Hide Gallery' : `Photo Picker (${pcbSamples.length})`}
              </button>
            )}
          </div>

          {showPcbGallery && pcbSamples.length > 0 && (
            <div className="flex gap-2 overflow-x-auto pb-1 pt-1 border-t border-slate-200">
              {pcbSamples.map((sample) => (
                <button
                  key={sample.id}
                  type="button"
                  disabled={isInspecting}
                  onClick={() => {
                    handleLineChange('SMT Line-04');
                    triggerSimulate(sample.defect_type, 'SMT Line-04', {
                      sample_id: sample.id,
                      sku: sample.sku,
                      batch_id: sample.batch_id,
                      use_real_pcb: true,
                    });
                  }}
                  className="shrink-0 w-36 bg-white border border-slate-200 hover:border-emerald-500 rounded-md overflow-hidden text-left transition shadow-xs disabled:opacity-50"
                >
                  <img
                    src={resolveStorageUrl(sample.image_url)}
                    alt={sample.label}
                    className="w-full h-20 object-cover bg-slate-900"
                  />
                  <div className="px-2 py-1">
                    <p className="text-[10px] font-bold text-slate-800 truncate">{sample.defect_type}</p>
                    <p className="text-[9px] text-slate-500 font-mono truncate">
                      Board-{sample.board_id} • {sample.batch_id}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {inputMode === 'webcam' && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex flex-col gap-2.5">
          {/* Active Line Preset + Webcam Capture & Auto-Scan Controls */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Camera className="w-4 h-4 text-blue-600 shrink-0" />
              <select
                value={selectedLine}
                onChange={(e) => handleLineChange(e.target.value)}
                className="text-xs font-semibold bg-white border border-slate-300 rounded-md px-2 py-1 text-slate-800"
              >
                <option value="Press Line-02">Preset: Press Line-02 ({LINE_PRESETS['Press Line-02'].sku})</option>
                <option value="SMT Line-04">Preset: SMT Line-04 ({LINE_PRESETS['SMT Line-04'].sku})</option>
                <option value="Line-03">Preset: Line-03 ({LINE_PRESETS['Line-03'].sku})</option>
                <option value="Line-01">Preset: Line-01 ({LINE_PRESETS['Line-01'].sku})</option>
              </select>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={!webcamActive || isInspecting}
                onClick={handleCaptureWebcam}
                className="px-3 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm"
              >
                {isInspecting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                Capture &amp; Inspect Now
              </button>

              <button
                type="button"
                disabled={!webcamActive}
                onClick={() => setAutoScanWebcam((prev) => !prev)}
                className={`px-3 py-1.5 rounded-md text-xs font-bold border flex items-center gap-1.5 transition ${
                  autoScanWebcam
                    ? 'bg-emerald-600 text-white border-emerald-700'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100 disabled:opacity-50'
                }`}
              >
                <Radio className={`w-3.5 h-3.5 ${autoScanWebcam ? 'animate-pulse' : ''}`} />
                {autoScanWebcam ? 'Auto-Scan ON (3s)' : 'Continuous Auto-Scan (every 3s)'}
              </button>
            </div>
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
                <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-emerald-600 text-white text-[10px] font-bold flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                  LIVE WEBCAM
                </span>
                {autoScanWebcam && (
                  <span className="absolute top-2 right-2 px-2 py-0.5 rounded bg-blue-600/90 text-white text-[10px] font-bold">
                    AUTO-SCAN 3s
                  </span>
                )}
              </div>
              <div className="bg-slate-900 rounded-lg overflow-hidden relative aspect-video border border-slate-700 flex items-center justify-center">
                {snapshotUrl ? (
                  <img src={snapshotUrl} alt="Latest annotated capture" className="w-full h-full object-contain" />
                ) : (
                  <span className="text-xs text-slate-400">Capture a frame to view annotated defects</span>
                )}
                {isInspecting && (
                  <div className="absolute inset-0 bg-slate-950/60 flex items-center justify-center">
                    <Loader2 className="w-6 h-6 animate-spin text-sky-400" />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Quick Fallback Demo Buttons During Live Pitch */}
          <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-200">
            <span className="text-[11px] font-semibold text-slate-500 mr-1">Quick Demo Fallback:</span>
            <button
              type="button"
              disabled={isInspecting}
              onClick={() => triggerSimulate('Hairline Scratch', 'Press Line-02')}
              className="px-2 py-1 rounded bg-red-50 hover:bg-red-100 border border-red-200 text-red-700 text-[11px] font-semibold"
            >
              Inject Scratch Defect
            </button>
            <button
              type="button"
              disabled={isInspecting}
              onClick={() => triggerSimulate('Micro-Crack', 'Line-03')}
              className="px-2 py-1 rounded bg-amber-50 hover:bg-amber-100 border border-amber-200 text-amber-800 text-[11px] font-semibold"
            >
              Inject Micro-Crack
            </button>
            <button
              type="button"
              disabled={isInspecting}
              onClick={() => triggerSimulate('CLEAN')}
              className="px-2 py-1 rounded bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-700 text-[11px] font-semibold"
            >
              Run Clean Part
            </button>
          </div>
          <canvas ref={canvasRef} className="hidden" />
        </div>
      )}

      {inputMode === 'upload' && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex flex-col gap-2.5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <select
              value={selectedLine}
              onChange={(e) => handleLineChange(e.target.value)}
              className="text-xs font-semibold bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            >
              <option value="Press Line-02">Press Line-02 (Metal Plates)</option>
              <option value="SMT Line-04">SMT Line-04 (PCB Assembly)</option>
              <option value="Line-03">Line-03</option>
              <option value="Line-01">Line-01</option>
            </select>
            <input
              type="text"
              value={uploadSku}
              onChange={(e) => setUploadSku(e.target.value)}
              placeholder="SKU (e.g. CTRL-BRD-V3)"
              className="text-xs bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            />
            <input
              type="text"
              value={uploadBatch}
              onChange={(e) => setUploadBatch(e.target.value)}
              placeholder="Batch ID (e.g. PCB-712)"
              className="text-xs bg-white border border-slate-300 rounded-md px-2.5 py-1.5"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="flex items-center gap-2 px-3 py-1.5 bg-white border border-dashed border-slate-400 rounded-md text-xs font-medium text-slate-700 cursor-pointer hover:bg-slate-100">
              <Upload className="w-3.5 h-3.5 text-blue-600" />
              <span>{uploadFile ? uploadFile.name : 'Choose part / real PCB image (.png, .jpg)'}</span>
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
          {/* One-Click Real Kaggle PCB Samples in Upload Panel */}
          <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-slate-200">
            <span className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 mr-0.5">
              <Cpu className="w-3.5 h-3.5 text-emerald-600" />
              Load Real PCB Sample:
            </span>
            {PCB_QUICK_SAMPLES.map((item) => (
              <button
                key={`upload-pcb-${item.defect}`}
                type="button"
                disabled={isInspecting}
                onClick={() => {
                  handleLineChange('SMT Line-04');
                  triggerSimulate(item.defect, 'SMT Line-04', {
                    sku: 'CTRL-BRD-V3',
                    batch_id: 'PCB-712',
                    use_real_pcb: true,
                  });
                }}
                className="px-2 py-0.5 rounded text-[11px] font-semibold border bg-white hover:bg-emerald-50 text-slate-700 hover:text-emerald-800 border-slate-300 transition disabled:opacity-50"
              >
                {item.shortLabel}
              </button>
            ))}
          </div>
          {uploadPreview && !snapshotUrl && (
            <img src={uploadPreview} alt="Upload preview" className="max-h-40 rounded border border-slate-300 object-contain" />
          )}
        </div>
      )}

      {/* Main Annotated Frame Canvas (for Simulator & Upload modes) */}
      {inputMode !== 'webcam' && (
        <div className="relative bg-slate-900 rounded-xl overflow-hidden border border-slate-700 h-[255px] xl:h-[285px] flex items-center justify-center">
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
            <div className="absolute top-2.5 left-2.5 flex flex-wrap items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-slate-950/80 border border-slate-700 text-[11px] font-mono text-slate-200">
                ID #{latestInspection.id} • Conf {(latestInspection.confidence * 100).toFixed(0)}% • Sens: {(latestInspection.ocr?.sensitivity || sensitivity).toUpperCase()}
              </span>
              {latestInspection.ocr?.dataset_source && (
                <span className="px-2 py-0.5 rounded bg-emerald-950/90 border border-emerald-500/70 text-[10px] font-bold text-emerald-300">
                  Real Photo: {latestInspection.ocr.dataset_source}
                </span>
              )}
            </div>
          )}
        </div>
      )}

      {/* 4 OCR Metadata Boxes + OCR Status Pill */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Parallel OCR Traceability Output
          </span>
          <span
            className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
              isFallbackOcr
                ? 'bg-amber-50 text-amber-800 border-amber-300'
                : 'bg-sky-50 text-sky-800 border-sky-300'
            }`}
          >
            {ocrStatus}
          </span>
        </div>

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
    </div>
  );
}
