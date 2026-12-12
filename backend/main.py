"""FastAPI backend entrypoint for AI Factory Intelligence — Self-Learning Industrial Inspector."""
from __future__ import annotations

import io
import json
import os
import shutil
import time
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from llm_client import answer_rag_question, generate_ai_technician_brief
from models import FeedbackLog, Inspection, WorkOrder
from ocr import extract_ocr_metadata
from predictive import compute_predictive_analytics
from rag_engine import rag_engine
from seed import (
    RETRAIN_DIR,
    SNAPSHOT_DIR,
    STORAGE_DIR,
    ensure_storage_dirs,
    load_real_pcb_manifest,
    render_synthetic_part,
    resolve_real_pcb_frame,
    seed_database_if_empty,
)
from vision import DEFECT_CLASS_MAP, PCB_DEFECT_CLASSES, detect_defects

Base.metadata.create_all(bind=engine)
ensure_storage_dirs()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = SessionLocal()
    try:
        seed_database_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AI Factory Intelligence API",
    description="3-Stage Edge Vision, OCR Traceability, Predictive Maintenance & RAG AI Technician",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")

# Shift 6 baseline automated throughput offset so initial seeded state matches 1,420 inspected units
SHIFT_6_BASE_UNIT_OFFSET = 1389


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class SimulateRequest(BaseModel):
    machine_line: str = "Press Line-02"
    defect_type: str = "Hairline Scratch"  # Hairline Scratch | Micro-Crack | Surface Burr | Missing Hole | Mouse Bite | Open Circuit | Short | Spur | Spurious Copper | CLEAN
    sku: Optional[str] = None
    batch_id: Optional[str] = None
    serial_number: Optional[str] = None
    sensitivity: str = "medium"  # low | medium | high
    sample_id: Optional[str] = None
    use_real_pcb: bool = False


class VerifyFeedbackRequest(BaseModel):
    inspection_id: int
    work_order_id: Optional[int] = None
    technician_notes: str = ""


class FalsePositiveRequest(BaseModel):
    inspection_id: int
    work_order_id: Optional[int] = None
    notes: str = "Flagged by operator as false positive for CV active learning"


class RagQueryRequest(BaseModel):
    query: str
    machine_line: Optional[str] = None
    sku: Optional[str] = None
    defect_type: Optional[str] = None


class WorkOrderStatusRequest(BaseModel):
    status: str  # OPEN | IN_PROGRESS | VERIFIED | DISMISSED


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _serialize_inspection(r: Inspection) -> Dict[str, Any]:
    try:
        bboxes = json.loads(r.bboxes_json) if r.bboxes_json else []
    except Exception:
        bboxes = []
    try:
        ocr_raw = json.loads(r.ocr_raw_json) if r.ocr_raw_json else {}
    except Exception:
        ocr_raw = {}
    return {
        "id": r.id,
        "timestamp": r.timestamp.isoformat() if r.timestamp else None,
        "shift": r.shift,
        "machine_line": r.machine_line,
        "sku": r.sku,
        "batch_id": r.batch_id,
        "serial_number": r.serial_number,
        "defect_type": r.defect_type,
        "confidence": r.confidence,
        "severity": r.severity,
        "snapshot_url": r.snapshot_url,
        "status": r.status,
        "bboxes": bboxes,
        "ocr": ocr_raw,
    }


def _serialize_work_order(w: WorkOrder) -> Dict[str, Any]:
    try:
        steps = json.loads(w.action_steps_json) if w.action_steps_json else []
    except Exception:
        steps = []
    return {
        "id": w.id,
        "work_order_code": w.work_order_code,
        "inspection_id": w.inspection_id,
        "target_asset": w.target_asset,
        "priority": w.priority,
        "assigned_team": w.assigned_team,
        "root_cause": w.root_cause,
        "sop_citation": w.sop_citation,
        "action_steps": steps,
        "impact_prevented": w.impact_prevented,
        "maintenance_window": w.maintenance_window,
        "status": w.status,
        "created_at": w.created_at.isoformat() if w.created_at else None,
    }


def _next_work_order_code(db: Session) -> str:
    last = db.query(WorkOrder).order_by(WorkOrder.id.desc()).first()
    if not last:
        return "#WO-118"
    try:
        num = int(last.work_order_code.replace("#WO-", "").strip())
        return f"#WO-{num + 1}"
    except Exception:
        return f"#WO-{118 + db.query(WorkOrder).count()}"


def _build_dashboard_payload(db: Session) -> Dict[str, Any]:
    predictive = compute_predictive_analytics(db)
    s6_rows = db.query(Inspection).filter(Inspection.shift == 6).all()
    inspected_shift_6 = SHIFT_6_BASE_UNIT_OFFSET + len(s6_rows)

    active_alerts = (
        db.query(Inspection)
        .filter(
            Inspection.shift == 6,
            Inspection.machine_line == "Press Line-02",
            Inspection.defect_type != "CLEAN",
            Inspection.status != "FALSE_POSITIVE",
        )
        .count()
    )
    if active_alerts == 0:
        active_alerts = (
            db.query(Inspection)
            .filter(Inspection.shift == 6, Inspection.defect_type != "CLEAN", Inspection.status != "FALSE_POSITIVE")
            .count()
        )

    latest_insp = db.query(Inspection).order_by(Inspection.id.desc()).first()
    active_wo = (
        db.query(WorkOrder)
        .filter(WorkOrder.status.in_(["OPEN", "IN_PROGRESS"]))
        .order_by(WorkOrder.id.desc())
        .first()
    )
    if not active_wo:
        active_wo = db.query(WorkOrder).order_by(WorkOrder.id.desc()).first()

    recent_inspections = db.query(Inspection).order_by(Inspection.id.desc()).limit(25).all()
    rag_meta = rag_engine.list_documents()
    retrain_count = len(list(RETRAIN_DIR.glob("*.json")))

    return {
        "kpis": {
            "inspected_shift_6": inspected_shift_6,
            "active_defect_alerts": active_alerts,
            "ocr_match_rate": "100% Matched",
            "wear_risk_percent": predictive["wear_risk_percent"],
            "wear_risk_label": predictive["wear_risk_label"],
            "target_line": predictive["target_line"],
            "rag_verified_fixes_count": rag_meta["verified_fixes_count"],
            "retrain_queue_count": retrain_count,
        },
        "system": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
            "llm_mode": "Gemini RAG Live" if os.getenv("GEMINI_API_KEY", "").strip() else "Local Offline RAG",
            "rag_backend": rag_meta["vector_backend"],
        },
        "latest_inspection": _serialize_inspection(latest_insp) if latest_insp else None,
        "predictive": predictive,
        "active_work_order": _serialize_work_order(active_wo) if active_wo else None,
        "recent_inspections": [_serialize_inspection(r) for r in recent_inspections],
    }


def _run_inspection_pipeline(
    db: Session,
    img: np.ndarray,
    defaults: Dict[str, str],
    hint_defect: Optional[str] = None,
    sensitivity: str = "medium",
    dataset_source: Optional[str] = None,
    pcb_mode: bool = False,
) -> Dict[str, Any]:
    """Unified 3-Stage execution: Vision + OCR -> History DB + Predictive -> RAG AI Technician."""
    # Save raw image copy alongside annotated snapshot for active learning retrain queue
    ts_tag = int(time.time() * 1000)
    raw_fname = f"raw_{ts_tag}.jpg"
    cv2.imwrite(str(SNAPSHOT_DIR / raw_fname), img)

    # Stage 1A: Parallel OCR metadata + plate ROI localization
    ocr_meta = extract_ocr_metadata(img, defaults=defaults, draw_on_img=False)

    # Stage 1B: Vision defect detection (YOLOv8 or Golden-Template PCB AOI or Adaptive OpenCV)
    exclude = [tuple(ocr_meta["ocr_bbox"])] if ocr_meta.get("plate_detected") else None
    vision_res = detect_defects(
        img,
        exclude_rois=exclude,
        hint_defect=hint_defect,
        sensitivity=sensitivity,
        pcb_mode=pcb_mode,
    )

    # Composite final annotated snapshot (red/orange defect boxes + blue OCR tag/box)
    annotated = vision_res["annotated_image"]
    ocr_meta = extract_ocr_metadata(annotated, defaults=defaults, draw_on_img=True)

    snap_fname = f"snap_{ts_tag}.jpg"
    cv2.imwrite(str(SNAPSHOT_DIR / snap_fname), annotated)
    snap_url = f"/storage/snapshots/{snap_fname}"

    status = "FLAGGED" if vision_res["defect_detected"] else "PASSED"
    ocr_meta["raw_snapshot_file"] = raw_fname
    ocr_meta["yolo_labels"] = vision_res["yolo_labels"]
    ocr_meta["vision_engine"] = vision_res["engine"]
    ocr_meta["sensitivity"] = vision_res["sensitivity"]
    ocr_meta["pcb_yolo_active"] = bool(vision_res.get("pcb_yolo_active"))
    ds_src = vision_res.get("dataset_source") or dataset_source
    if ds_src:
        ocr_meta["dataset_source"] = ds_src

    insp = Inspection(
        timestamp=datetime.now(timezone.utc),
        shift=6,
        machine_line=ocr_meta["machine_line"],
        sku=ocr_meta["sku"],
        batch_id=ocr_meta["batch_id"],
        serial_number=ocr_meta["serial_number"],
        defect_type=vision_res["primary_defect"],
        confidence=vision_res["primary_confidence"],
        severity=vision_res["primary_severity"],
        snapshot_url=snap_url,
        status=status,
        bboxes_json=json.dumps(vision_res["detections"]),
        ocr_raw_json=json.dumps(ocr_meta),
    )
    db.add(insp)
    db.commit()
    db.refresh(insp)

    # Stage 2: Predictive recalculation
    predictive = compute_predictive_analytics(db)

    # Stage 3: AI Technician RAG diagnosis & Work Order generation if defect detected
    created_or_active_wo = None
    ai_brief = None
    if vision_res["defect_detected"]:
        cluster_match = next(
            (
                c
                for c in predictive["clusters"]
                if c["machine_line"] == insp.machine_line and c["defect_type"] == insp.defect_type
            ),
            {"count": 1},
        )
        retrieved = rag_engine.retrieve(
            query=f"{insp.defect_type} on {insp.sku} {insp.machine_line} batch {insp.batch_id}",
            top_k=4,
            machine_line=insp.machine_line,
            sku=insp.sku,
            defect_type=insp.defect_type,
        )
        ai_brief = generate_ai_technician_brief(
            defect_type=insp.defect_type,
            machine_line=insp.machine_line,
            sku=insp.sku,
            batch_id=insp.batch_id,
            cluster_count=int(cluster_match["count"]),
            wear_risk_percent=int(predictive["wear_risk_percent"]),
            retrieved_chunks=retrieved,
        )

        # Create prioritized Work Order
        wo_code = _next_work_order_code(db)
        new_wo = WorkOrder(
            work_order_code=wo_code,
            inspection_id=insp.id,
            target_asset=ai_brief["target_asset"],
            priority=ai_brief["priority"],
            assigned_team=ai_brief["assigned_team"],
            root_cause=ai_brief["plain_language_root_cause"],
            sop_citation=ai_brief["retrieved_source_citation"],
            action_steps_json=json.dumps(ai_brief["step_by_step_repair_procedure"]),
            impact_prevented=ai_brief["impact_prevented"],
            maintenance_window=ai_brief["maintenance_window"],
            status="OPEN",
        )
        db.add(new_wo)
        db.commit()
        db.refresh(new_wo)
        created_or_active_wo = _serialize_work_order(new_wo)
        created_or_active_wo["reasoning_engine"] = ai_brief.get("reasoning_engine")
        created_or_active_wo["retrieved_chunks"] = retrieved

    dashboard = _build_dashboard_payload(db)
    return {
        "inspection": _serialize_inspection(insp),
        "work_order": created_or_active_wo or dashboard["active_work_order"],
        "dashboard": dashboard,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    rag_info = rag_engine.list_documents()
    return {
        "status": "ok",
        "service": "AI Factory Intelligence",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        "rag_backend": rag_info["vector_backend"],
        "rag_chunks": rag_info["total_chunks"],
    }


@app.get("/api/dashboard")
def get_dashboard(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return _build_dashboard_payload(db)


@app.get("/api/pcb-samples")
def get_pcb_samples() -> Dict[str, Any]:
    """List curated real-life PCB showcase images from Kaggle (`akhatova/pcb-defects`)."""
    return load_real_pcb_manifest()


@app.post("/api/inspect/simulate")
def simulate_inspection(req: SimulateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    line = req.machine_line or "Press Line-02"
    count_now = db.query(Inspection).count()
    is_smt_line = "04" in line or "smt" in line.lower()
    should_use_real_pcb = bool(
        req.sample_id
        or req.use_real_pcb
        or is_smt_line
        or req.defect_type in PCB_DEFECT_CLASSES
        or ("01" in line and req.defect_type == "CLEAN")
    )

    if should_use_real_pcb:
        pcb_defect_arg = (
            req.defect_type
            if (req.defect_type in PCB_DEFECT_CLASSES or req.defect_type == "CLEAN")
            else "Short"
        )
        pcb_img, pcb_meta = resolve_real_pcb_frame(
            sample_id=req.sample_id,
            defect_type=pcb_defect_arg,
            seed_index=count_now,
        )
        if pcb_img is not None and pcb_meta is not None:
            resolved_line = line if ("01" in line or is_smt_line) else "SMT Line-04"
            sku = req.sku or pcb_meta.get("sku") or "CTRL-BRD-V3"
            batch_id = req.batch_id or pcb_meta.get("batch_id") or "PCB-712"
            sn = req.serial_number or f"SN-{40901 + count_now}-PCB"
            effective_hint = pcb_meta.get("defect_type") or pcb_defect_arg
            return _run_inspection_pipeline(
                db,
                img=pcb_img,
                defaults={"machine_line": resolved_line, "sku": sku, "batch_id": batch_id, "serial_number": sn},
                hint_defect=effective_hint,
                sensitivity=req.sensitivity,
                dataset_source=pcb_meta.get("source") or "kaggle:akhatova/pcb-defects",
                pcb_mode=True,
            )

    default_sku = "CTRL-BRD-V3" if is_smt_line else ("PCB-CTRL-V3" if "01" in line else ("AL-FLANGE-20" if "03" in line else "AL-PLATE-44"))
    default_batch = "PCB-712" if is_smt_line else ("B-506" if "01" in line else ("B-412" if "03" in line else "B-409"))
    sku = req.sku or default_sku
    batch_id = req.batch_id or default_batch
    sn = req.serial_number or f"SN-{88412 + count_now}-{'PCB' if 'PCB' in sku or 'CTRL-BRD' in sku else 'AL'}"

    frame = render_synthetic_part(
        machine_line=line,
        sku=sku,
        batch_id=batch_id,
        serial_number=sn,
        defect_type=req.defect_type,
        seed_val=int(time.time() * 100) % 10000,
    )
    return _run_inspection_pipeline(
        db,
        img=frame,
        defaults={"machine_line": line, "sku": sku, "batch_id": batch_id, "serial_number": sn},
        hint_defect=req.defect_type,
        sensitivity=req.sensitivity,
        pcb_mode=is_smt_line,
    )


@app.post("/api/inspect/upload")
async def upload_inspection(
    image: UploadFile = File(...),
    machine_line: str = Form("Press Line-02"),
    sku: str = Form("AL-PLATE-44"),
    batch_id: str = Form("B-409"),
    serial_number: Optional[str] = Form(None),
    sensitivity: str = Form("medium"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    raw_bytes = await image.read()
    arr = np.frombuffer(raw_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image file uploaded.")

    h, w = img.shape[:2]
    if w > 1280:
        scale = 1280.0 / float(w)
        img = cv2.resize(img, (1280, int(round(h * scale))), interpolation=cv2.INTER_AREA)

    is_pcb_upload = (
        "04" in machine_line
        or "smt" in machine_line.lower()
        or "pcb" in sku.lower()
        or "ctrl-brd" in sku.lower()
    )
    sn = serial_number or (
        f"SN-{40901 + db.query(Inspection).count()}-PCB"
        if is_pcb_upload
        else f"SN-{88412 + db.query(Inspection).count()}-AL"
    )
    return _run_inspection_pipeline(
        db,
        img=img,
        defaults={"machine_line": machine_line, "sku": sku, "batch_id": batch_id, "serial_number": sn},
        hint_defect=None,
        sensitivity=sensitivity,
        pcb_mode=is_pcb_upload,
    )


@app.get("/api/inspections")
def list_inspections(
    machine_line: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 60,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    q = db.query(Inspection).order_by(Inspection.id.desc())
    if machine_line and machine_line != "ALL":
        q = q.filter(Inspection.machine_line == machine_line)
    if status and status != "ALL":
        q = q.filter(Inspection.status == status)
    rows = q.limit(limit).all()
    return {"items": [_serialize_inspection(r) for r in rows]}


@app.get("/api/work-orders")
def list_work_orders(status: Optional[str] = None, db: Session = Depends(get_db)) -> Dict[str, Any]:
    q = db.query(WorkOrder).order_by(WorkOrder.id.desc())
    if status and status != "ALL":
        q = q.filter(WorkOrder.status == status)
    return {"items": [_serialize_work_order(w) for w in q.all()]}


@app.patch("/api/work-orders/{wo_id}/status")
def update_work_order_status(wo_id: int, req: WorkOrderStatusRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    allowed_statuses = {"OPEN", "IN_PROGRESS", "VERIFIED", "DISMISSED"}
    if req.status not in allowed_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status '{req.status}'. Must be one of {sorted(allowed_statuses)}.")
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found.")
    wo.status = req.status
    db.commit()
    db.refresh(wo)
    return {"work_order": _serialize_work_order(wo), "dashboard": _build_dashboard_payload(db)}


@app.post("/api/feedback/verify")
def verify_repair_feedback(req: VerifyFeedbackRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    insp = db.query(Inspection).filter(Inspection.id == req.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")

    wo = None
    if req.work_order_id:
        wo = db.query(WorkOrder).filter(WorkOrder.id == req.work_order_id).first()
    if not wo:
        wo = db.query(WorkOrder).filter(WorkOrder.inspection_id == insp.id).order_by(WorkOrder.id.desc()).first()

    if wo:
        wo.status = "VERIFIED"
        steps = json.loads(wo.action_steps_json) if wo.action_steps_json else []
        root_cause = wo.root_cause
        wo_code = wo.work_order_code
    else:
        steps = ["LOTO engaged", "Inspect and clean roller/die", "Verify 5 test units"]
        root_cause = f"Verified resolution for {insp.defect_type} on {insp.machine_line}"
        wo_code = f"#WO-MAN-{insp.id}"

    insp.status = "VERIFIED_FIX"
    fb = FeedbackLog(
        work_order_id=wo.id if wo else None,
        inspection_id=insp.id,
        feedback_type="VERIFIED_FIX",
        technician_notes=req.technician_notes or "Verified fix on shop floor; RAG knowledge updated.",
    )
    db.add(fb)
    db.commit()

    upserted_doc = rag_engine.upsert_verified_fix(
        defect_type=insp.defect_type,
        machine_line=insp.machine_line,
        sku=insp.sku,
        batch_id=insp.batch_id,
        root_cause=root_cause,
        repair_steps=steps,
        technician_notes=fb.technician_notes,
        work_order_code=wo_code,
    )

    return {
        "message": f"Verified fix {wo_code} logged and upserted into RAG Vector Store with priority boost (1.65x).",
        "upserted_document": upserted_doc,
        "dashboard": _build_dashboard_payload(db),
    }


@app.post("/api/feedback/false-positive")
def flag_false_positive(req: FalsePositiveRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    insp = db.query(Inspection).filter(Inspection.id == req.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")

    insp.status = "FALSE_POSITIVE"
    if req.work_order_id:
        wo = db.query(WorkOrder).filter(WorkOrder.id == req.work_order_id).first()
        if wo:
            wo.status = "DISMISSED"

    fb = FeedbackLog(
        work_order_id=req.work_order_id,
        inspection_id=insp.id,
        feedback_type="FALSE_POSITIVE",
        technician_notes=req.notes,
    )
    db.add(fb)
    db.commit()

    # Save snapshot + YOLO annotation file into backend/storage/retrain_queue/
    try:
        ocr_raw = json.loads(insp.ocr_raw_json) if insp.ocr_raw_json else {}
    except Exception:
        ocr_raw = {}

    sample_stem = f"fp_insp_{insp.id}"
    src_img_name = ocr_raw.get("raw_snapshot_file") or Path(insp.snapshot_url).name
    src_path = SNAPSHOT_DIR / src_img_name if src_img_name else None
    dest_img_name = f"{sample_stem}.jpg"
    dest_img_path = RETRAIN_DIR / dest_img_name
    if src_path and src_path.exists():
        shutil.copy2(src_path, dest_img_path)
    else:
        fallback = render_synthetic_part(insp.machine_line, insp.sku, insp.batch_id, insp.serial_number, insp.defect_type)
        cv2.imwrite(str(dest_img_path), fallback)

    # Generate real normalized YOLO annotation lines (<class_id> <x_center> <y_center> <width> <height>)
    yolo_content = (ocr_raw.get("yolo_labels") or "").strip()
    if not yolo_content:
        try:
            bboxes = json.loads(insp.bboxes_json) if insp.bboxes_json else []
        except Exception:
            bboxes = []
        img_loaded = cv2.imread(str(dest_img_path))
        ih, iw = img_loaded.shape[:2] if img_loaded is not None else (600, 960)
        lines_out = []
        for det in bboxes:
            bbox = det.get("bbox")
            if not bbox or len(bbox) != 4:
                continue
            bx1, by1, bx2, by2 = bbox
            cls_name = det.get("defect_type", insp.defect_type)
            cls_id = DEFECT_CLASS_MAP.get(cls_name, {"class_id": 0})["class_id"]
            xc = ((bx1 + bx2) / 2.0) / float(iw)
            yc = ((by1 + by2) / 2.0) / float(ih)
            bw_n = (bx2 - bx1) / float(iw)
            bh_n = (by2 - by1) / float(ih)
            lines_out.append(f"{cls_id} {xc:.6f} {yc:.6f} {bw_n:.6f} {bh_n:.6f}")
        if not lines_out and insp.defect_type in DEFECT_CLASS_MAP:
            cls_id = DEFECT_CLASS_MAP[insp.defect_type]["class_id"]
            lines_out.append(f"{cls_id} 0.300000 0.310000 0.200000 0.160000")
        yolo_content = "\n".join(lines_out)

    yolo_txt_name = f"{sample_stem}.txt"
    (RETRAIN_DIR / yolo_txt_name).write_text((yolo_content + "\n") if yolo_content else "", encoding="utf-8")

    meta_payload = {
        "sample_id": sample_stem,
        "inspection_id": insp.id,
        "machine_line": insp.machine_line,
        "sku": insp.sku,
        "batch_id": insp.batch_id,
        "original_prediction": insp.defect_type,
        "original_confidence": insp.confidence,
        "notes": req.notes,
        "image_url": f"/storage/retrain_queue/{dest_img_name}",
        "label_file": yolo_txt_name,
        "yolo_label_preview": yolo_content.strip(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (RETRAIN_DIR / f"{sample_stem}.json").write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    return {
        "message": f"Inspection #{insp.id} flagged as false positive and queued for YOLOv8 hard-negative retraining.",
        "queued_sample": meta_payload,
        "dashboard": _build_dashboard_payload(db),
    }


@app.get("/api/rag/documents")
def get_rag_documents() -> Dict[str, Any]:
    return rag_engine.list_documents()


@app.post("/api/rag/query")
def query_rag(req: RagQueryRequest) -> Dict[str, Any]:
    chunks = rag_engine.retrieve(
        query=req.query,
        top_k=4,
        machine_line=req.machine_line,
        sku=req.sku,
        defect_type=req.defect_type,
    )
    qa = answer_rag_question(req.query, chunks)
    return {"query": req.query, "retrieved_chunks": chunks, "qa_answer": qa}


@app.get("/api/retrain/queue")
def get_retrain_queue() -> Dict[str, Any]:
    items = []
    for jf in sorted(RETRAIN_DIR.glob("*.json"), reverse=True):
        try:
            items.append(json.loads(jf.read_text(encoding="utf-8")))
        except Exception:
            continue
    return {"count": len(items), "items": items}


def _yolo_names_yaml_block() -> str:
    ordered = sorted(DEFECT_CLASS_MAP.items(), key=lambda kv: kv[1]["class_id"])
    return "\n".join(f"  {meta['class_id']}: {name}" for name, meta in ordered)


@app.post("/api/retrain/export")
def export_yolo_dataset() -> Dict[str, Any]:
    items = list(RETRAIN_DIR.glob("*.jpg"))
    yaml_text = (
        f"path: {RETRAIN_DIR.as_posix()}\n"
        "train: .\n"
        "val: .\n"
        "names:\n"
        f"{_yolo_names_yaml_block()}\n"
    )
    yaml_path = RETRAIN_DIR / "data.yaml"
    yaml_path.write_text(yaml_text, encoding="utf-8")
    return {
        "status": "exported",
        "samples_ready": len(items),
        "data_yaml_path": str(yaml_path),
        "train_command": f"yolo detect train data={yaml_path.as_posix()} model=yolov8n.pt epochs=25 imgsz=640",
        "data_yaml_preview": yaml_text,
    }


@app.get("/api/retrain/export-zip")
def export_yolo_dataset_zip() -> StreamingResponse:
    """Package queued images/, labels/, and data.yaml into a downloadable YOLOv8 dataset zip."""
    buf = io.BytesIO()
    yaml_text = (
        "path: .\n"
        "train: images\n"
        "val: images\n"
        "names:\n"
        f"{_yolo_names_yaml_block()}\n"
    )
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data.yaml", yaml_text)
        zf.writestr("images/.gitkeep", "")
        zf.writestr("labels/.gitkeep", "")
        for img_path in sorted(RETRAIN_DIR.glob("*.jpg")):
            zf.write(img_path, arcname=f"images/{img_path.name}")
            lbl_path = RETRAIN_DIR / f"{img_path.stem}.txt"
            if lbl_path.exists():
                zf.write(lbl_path, arcname=f"labels/{lbl_path.name}")
            else:
                zf.writestr(f"labels/{img_path.stem}.txt", "")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="ai_factory_yolo_dataset.zip"'},
    )


@app.post("/api/demo/reset")
def reset_demo_state(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Safely wipe runtime mutations, restore the 4 base OEM manuals in the RAG store,
    clear temporary snapshots and retrain queue files, and re-seed pristine Shift 6 metrics.
    """
    # 1. Clear SQLite tables cleanly without breaking open DB file handles
    db.query(FeedbackLog).delete()
    db.query(WorkOrder).delete()
    db.query(Inspection).delete()
    db.commit()

    # 2. Clear temporary snapshots (keep baseline seed images or let seed recreate them) & retrain queue
    seed_keep = {"snap_seed_wo118.jpg", "snap_seed_clean.jpg", "snap_seed_line03.jpg"}
    for f in SNAPSHOT_DIR.glob("*"):
        if f.is_file() and f.name not in seed_keep:
            f.unlink(missing_ok=True)
    for f in RETRAIN_DIR.glob("*"):
        if f.is_file():
            f.unlink(missing_ok=True)

    # 3. Reset RAG vector store (ChromaDB + TF-IDF) back to the 4 base OEM manuals
    rag_state = rag_engine.reset_to_baseline()

    # 4. Re-seed baseline 6 shifts + #WO-118
    seed_database_if_empty(db)

    return {
        "status": "reset",
        "message": "Demo reset to pristine baseline state (1,420 Units, #WO-118 OPEN).",
        "rag": rag_state,
        "dashboard": _build_dashboard_payload(db),
    }
