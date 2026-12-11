# AI Factory Intelligence — Self-Learning Industrial Inspector

Affordable, camera-based **Edge Computer Vision**, **Parallel OCR Traceability**, **Predictive Maintenance**, and a **RAG-Powered AI Technician** for MSME manufacturing floors (**HACK – Z 2026**, Team **AI Hurricanes**, SIT Tumkur).

---

## 3-Stage Closed-Loop Architecture

1. **Stage 1 — Edge Vision & Parallel OCR Capture (`backend/vision.py`, `backend/ocr.py`)**
   - Supports **Live Conveyor Simulator**, **Upload Image Mode**, and **Live Webcam Stream**.
   - **YOLOv8 (`ultralytics`) + OpenCV Morphological Anomaly Fallback** detects `Hairline Scratch`, `Micro-Crack`, and `Surface Burr` with bounding boxes and YOLO annotation coordinates.
   - **EasyOCR + Structured Regex Parser** extracts `Batch ID`, `Serial Number`, `Machine Line`, and `SKU` from every frame and stores annotated snapshots under `backend/storage/snapshots/`.

2. **Stage 2 — Inspection History DB & Predictive Maintenance (`backend/database.py`, `backend/predictive.py`, `backend/seed.py`)**
   - SQLAlchemy + SQLite database (`factory_intelligence.db`, drop-in compatible with PostgreSQL/TimescaleDB) auto-seeded on first boot with **6 shifts** of multi-line history (`Line-01`, `Press Line-02`, `Line-03`) and `#WO-118`.
   - `pandas` + `numpy` + `scikit-learn` (`IsolationForest` + linear slope forecast) compute live Wear Risk (`78% ELEVATED`) and projected `S7`/`S8` escalation curves.

3. **Stage 3 — RAG AI Technician & Self-Learning Feedback Loop (`backend/rag_engine.py`, `backend/llm_client.py`)**
   - Indexes 4 OEM repair manuals & verified shift logs (`backend/knowledge_base/`) into a local vector store (**ChromaDB** + persistent TF-IDF cosine hybrid).
   - **Google Gemini (`google-genai`, `gemini-2.5-flash`)** or deterministic RAG-grounded offline fallback generates plain-language root causes, cited SOP steps (starting with LOTO safety), and automated maintenance work orders (`#WO-XXX`).
   - **Verify Repair** dynamically upserts newly verified fixes into the RAG vector store with `1.65x` priority boost; **Flag False Positive** queues hard-negative snapshots + YOLO `.txt` labels into `backend/storage/retrain_queue/`.

---

## 2-Command Quick Start

### 1. Start the Backend (FastAPI + SQLite Auto-Seed)
```bash
cd backend
# Windows PowerShell:
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```
*(First-time setup on a fresh machine: `python -m venv .venv`, activate it, run `pip install -r requirements.txt`, and optionally copy `.env.example` to `.env` to add your `GEMINI_API_KEY`.)*

### 2. Start the Frontend (React + Vite + Tailwind)
```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser. Backend API docs are available at **`http://localhost:8000/docs`**.
