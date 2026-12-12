# AI Factory Intelligence — Self-Learning Industrial Inspector

Affordable, camera-based **Edge Computer Vision**, **Parallel OCR Traceability**, **Predictive Maintenance**, and a **RAG-Powered AI Technician** built for small and medium-scale manufacturing lines (MSMEs).

---

## 3-Stage Closed-Loop Architecture

```
[ Webcam / Upload / Conveyor Sim ]
               │
               ▼
Stage 1: Edge Vision & Parallel OCR (backend/vision.py, backend/ocr.py)
  ├─ YOLOv8 (PCB_MODEL_PATH / defect_yolov8.pt) + Golden-Template PCB AOI + OpenCV analyzer
  │   ├─ Press Line-02 (Metal Plates): Hairline Scratch, Micro-Crack, Surface Burr
  │   └─ SMT Line-04 (PCB Assembly): Missing Hole, Mouse Bite, Open Circuit, Short, Spur, Spurious Copper
  └─ EasyOCR + structured regex extractor (Batch ID, Serial, Machine Line, SKU)
      └─ Annotated snapshots saved to backend/storage/snapshots/
               │
               ▼
Stage 2: Telemetry DB & Predictive Engine (backend/database.py, backend/predictive.py)
  ├─ SQLite via SQLAlchemy (inspections, work_orders, feedback_logs)
  ├─ Auto-seeded 6-shift plant history + baseline #WO-118 (backend/seed.py)
  └─ pandas + numpy + scikit-learn (IsolationForest + slope wear forecast)
               │
               ▼
Stage 3: RAG AI Technician & Self-Learning Loop (backend/rag_engine.py, backend/llm_client.py)
  ├─ Local vector store (ChromaDB + persistent TF-IDF cosine hybrid) over 4 OEM/fix docs
  ├─ Google Gemini (gemini-2.5-flash) structured JSON + deterministic offline RAG fallback
  ├─ Verify Repair ──► Upserts NEW VERIFIED FIX (2.2x priority weight) into live RAG store
  └─ Flag False Positive ──► Exports image + YOLO .txt bbox to CV Retrain Queue (.zip)
```

---

## Repository Layout

- `backend/`
  - `main.py` — FastAPI REST API, CORS, static `/storage` mount, demo reset & ZIP export endpoints
  - `database.py`, `models.py`, `seed.py` — SQLAlchemy models + auto-seeding + synthetic metal-plate generator + real Kaggle PCB manifest loader
  - `sync_kaggle_pcb.py` — Curates real-life PCB images (`akhatova/pcb-defects`) into `storage/real_pcb_samples/` and exports 6-class YOLOv8 datasets matching `tatianakushniruk/pcb-defect-detection-with-yolov8`
  - `vision.py`, `ocr.py` — YOLOv8 / Golden-Template PCB AOI / Adaptive OpenCV detector & EasyOCR/regex metadata extractor
  - `predictive.py` — Wear-risk scoring, cluster matching, and `S1`–`S8` defect forecast
  - `rag_engine.py`, `llm_client.py`, `knowledge_base/` — OEM manuals (`OEM_Press_M2_Manual.md`, `OEM_CNC_Cell4_Manual.md`, `OEM_Reflow_Oven_Manual.md`, `Verified_Shift_Fix_Logs.md`), Gemini + offline RAG synthesis
- `frontend/`
  - React + Vite + Tailwind CSS + Recharts + Lucide icons (`InspectionStream.jsx`, `PredictiveChart.jsx`, `AiTechnicianPanel.jsx`, `WorkOrdersTab.jsx`, `InspectionLogsTab.jsx`, `RagKnowledgeTab.jsx`, `RetrainQueueTab.jsx`)
- `start_demo.bat` / `start_demo.sh` — One-click Windows and Mac/Linux launchers

---

## Setup & Startup Commands

### Option A: One-Click Demo Launcher (Recommended)

- **Windows:** Double-click `start_demo.bat` or run from terminal:
  ```bat
  start_demo.bat
  ```
- **Mac / Linux:**
  ```bash
  chmod +x start_demo.sh
  ./start_demo.sh
  ```

Both launchers verify/create `backend/.venv`, install dependencies if missing, launch FastAPI on `http://localhost:8000` and Vite on `http://localhost:5173`.

### Option B: Manual 2-Command Startup

1. **Start Backend (FastAPI + Auto-Seed SQLite):**
   ```bash
   cd backend
   # Windows PowerShell:
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
   # Mac/Linux:
   .venv/bin/python -m uvicorn main:app --reload --port 8000
   ```
   *(First-time setup on a fresh machine: `python -m venv .venv`, activate it, `pip install -r requirements.txt`. Optionally copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY`; without a key or internet, the deterministic offline RAG fallback automatically takes over.)*

2. **Start Frontend (React + Vite):**
   ```bash
   cd frontend
   npm install
   npm run dev -- --port 5173
   ```

Open **`http://localhost:5173`** (API docs at **`http://localhost:8000/docs`**).

---

## 4-Step Judge Demo Walkthrough

1. **Inspect & Observe Predictive Spike (`Live Console`)**
   - Point out the seeded plant baseline in the top KPI row (`1,420 Units`, `14 Flagged`, `100% Matched`, `78% ELEVATED`, active `#WO-118`).
   - Click **`Inject Scratch Defect`** on **`Press Line-02 (Metal Plates)`**, or switch to **`SMT Line-04 (PCB Assembly)`** and click any **`Load Real PCB Sample`** button (`Short`, `Open Circuit`, `Missing Hole`, `Mouse Bite`, `Spur`, `Spurious Copper`) or open **`Photo Picker (21)`** (sourced from Kaggle **`akhatova/pcb-defects`**).
   - Highlight the live annotated defect snapshot, 4 extracted OCR metadata cards (`Batch ID`, `Serial`, `Machine`, `SKU`), and the **Failure Trend & Predictive Risk Engine** crossing the Anomaly Threshold with `S7`/`S8` risk projection.
2. **Inspect the Grounded AI Technician & Work Order (`CORE INNOVATION`)**
   - Show the **Plain-Language Root Cause** citing **`OEM_Press_M2_Manual.md` §4.2 + Shift-4 Fix Log #89** (0.15 mm feeler gauge guide roller check).
   - Point out the numbered **Step-by-Step Repair Procedure** always beginning with mandatory **Lockout/Tagout (LOTO)** safety, plus the auto-generated **Work Order** (`#WO-XXX`, `PRIORITY: HIGH`).
3. **Close the Self-Learning Loop (`Verify Repair`)**
   - Click **`Verify Repair & Feed Back to Self-Learning Loop`**, type a custom technician note (e.g., *"Replaced Guide Roller B pin and applied high-temp synthetic grease"*), and submit.
   - Check the **`RAG Manuals & Feedback`** tab to see the **`NEW VERIFIED FIX`** entry indexed live (and optionally ask a judge question in **`Ask AI Technician`**).
   - Return to **`Live Console`** and click **`Inject Scratch Defect`** once more — the AI Technician now retrieves and cites that exact custom technician note!
4. **Curate Edge Training Data & Reset Demo (`CV Retrain Queue` + `Reset Demo`)**
   - Click **`Flag False Positive -> Retrain Queue`**, open **`CV Retrain Queue`** to preview the exported YOLO `.txt` annotation, and click **`Export YOLO Dataset (.zip)`** (`images/`, `labels/`, `data.yaml`).
   - Click **`Reset Demo`** in the top-right header bar before the next judge arrives to restore the pristine `1,420 Units` / `14 Flagged` / `#WO-118` baseline in ~2 seconds.
