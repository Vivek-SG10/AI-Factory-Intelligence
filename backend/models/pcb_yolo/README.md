# PCB Defect Detection YOLOv8 Weights (`tatianakushniruk/pcb-defect-detection-with-yolov8`)

Drop trained PyTorch YOLOv8 weights (`best.pt` or `last.pt`) from `tatianakushniruk/pcb-defect-detection-with-yolov8` into this folder (`backend/models/pcb_yolo/best.pt`).

## Inspected Kaggle Notebook Spec
- **Model Architecture:** `YOLOv8s` (`ultralytics.YOLO('yolov8s.pt')`, `imgsz=640`, `epochs=180`, `conf=0.25`)
- **Dataset:** `akhatova/pcb-defects` (6 defect classes)
- **Class Mapping (`data.yaml`):**
  - `0: missing_hole` → `Missing Hole` (`Missing Via / Drill Hole`)
  - `1: mouse_bite` → `Mouse Bite` (`Board Edge Mouse Bite`)
  - `2: open_circuit` → `Open Circuit` (`Open Trace / Circuit Break`)
  - `3: short` → `Short` (`Solder / Copper Short Bridge`)
  - `4: spur` → `Spur` (`Copper Trace Spur`)
  - `5: spurious_copper` → `Spurious Copper` (`Spurious Copper Residue`)

When `best.pt` / `last.pt` is absent, `backend/vision.py` automatically runs Golden-Template PCB AOI + OpenCV PCB trace/pad anomaly detection on uploaded and curated PCB images without slow CPU training.
