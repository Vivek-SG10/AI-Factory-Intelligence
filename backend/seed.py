"""Synthetic factory sample generator and SQLite baseline seeder."""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from sqlalchemy.orm import Session

from models import FeedbackLog, Inspection, WorkOrder
from ocr import extract_ocr_metadata
from vision import detect_defects

BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
SNAPSHOT_DIR = STORAGE_DIR / "snapshots"
SIM_DIR = STORAGE_DIR / "simulator_samples"
RETRAIN_DIR = STORAGE_DIR / "retrain_queue"
REAL_PCB_DIR = STORAGE_DIR / "real_pcb_samples"
REAL_PCB_TEMPLATES_DIR = REAL_PCB_DIR / "templates"
REAL_PCB_SAMPLES_DIR = REAL_PCB_DIR / "samples"
REAL_PCB_MANIFEST = REAL_PCB_DIR / "manifest.json"


def ensure_storage_dirs() -> None:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    SIM_DIR.mkdir(parents=True, exist_ok=True)
    RETRAIN_DIR.mkdir(parents=True, exist_ok=True)
    REAL_PCB_DIR.mkdir(parents=True, exist_ok=True)


def load_real_pcb_manifest() -> Dict[str, Any]:
    """Load curated real Kaggle PCB showcase catalog (`akhatova/pcb-defects`)."""
    if not REAL_PCB_MANIFEST.exists():
        return {"source": "kaggle:akhatova/pcb-defects", "count": 0, "samples": [], "templates": {}}
    try:
        return json.loads(REAL_PCB_MANIFEST.read_text(encoding="utf-8"))
    except Exception:
        return {"source": "kaggle:akhatova/pcb-defects", "count": 0, "samples": [], "templates": {}}


def resolve_real_pcb_frame(
    sample_id: Optional[str] = None,
    defect_type: Optional[str] = None,
    seed_index: int = 0,
) -> Tuple[Optional[np.ndarray], Optional[Dict[str, Any]]]:
    """Resolve and load a real-life Kaggle PCB photograph matching `sample_id` or `defect_type`."""
    manifest = load_real_pcb_manifest()
    samples = manifest.get("samples") or []
    if not samples:
        return None, None

    chosen: Optional[Dict[str, Any]] = None
    if sample_id:
        chosen = next((s for s in samples if s.get("id") == sample_id), None)

    if chosen is None and defect_type:
        low_def = defect_type.strip().lower()
        matches = [s for s in samples if (s.get("defect_type") or "").strip().lower() == low_def]
        if matches:
            chosen = matches[seed_index % len(matches)]

    if chosen is None:
        non_clean = [s for s in samples if s.get("defect_type") != "CLEAN"]
        pool = non_clean or samples
        chosen = pool[seed_index % len(pool)]

    img_path = REAL_PCB_SAMPLES_DIR / str(chosen.get("filename", ""))
    if not img_path.exists():
        return None, None
    img = cv2.imread(str(img_path))
    if img is None:
        return None, None
    return img, chosen


def render_synthetic_part(
    machine_line: str = "Press Line-02",
    sku: str = "AL-PLATE-44",
    batch_id: str = "B-409",
    serial_number: str = "SN-88412-AL",
    defect_type: str = "Hairline Scratch",
    seed_val: Optional[int] = None,
) -> np.ndarray:
    """
    Generate a high-contrast synthetic industrial part on a conveyor belt with controlled LED
    ring illumination, optional defect artifact, and crisp laser-etched batch/serial OCR plate.
    """
    rng = random.Random(seed_val)
    w, h = 960, 600
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:] = (42, 30, 22)  # Dark industrial conveyor slate

    # Conveyor belt diagonal ribs
    for x in range(-100, w + 100, 75):
        cv2.line(img, (x, 0), (x - 45, h), (55, 42, 32), 2)

    is_pcb = "PCB" in sku.upper() or "01" in machine_line
    px1, py1, px2, py2 = 155, 95, 805, 505

    # Subtle drop shadow
    cv2.rectangle(img, (px1 + 10, py1 + 12), (px2 + 10, py2 + 12), (18, 13, 10), -1)

    if is_pcb:
        # Green solder-mask PCB
        cv2.rectangle(img, (px1, py1), (px2, py2), (48, 105, 36), -1)
        cv2.rectangle(img, (px1, py1), (px2, py2), (90, 165, 80), 3)
        # Copper traces & IC package
        for ty in range(135, 360, 28):
            cv2.line(img, (205, ty), (755, ty), (65, 135, 52), 2)
        cv2.rectangle(img, (395, 200), (545, 340), (35, 35, 40), -1)
        cv2.rectangle(img, (395, 200), (545, 340), (140, 145, 150), 2)
        # Mounting pads
        for bx, by in [(195, 135), (765, 135), (195, 465), (765, 465)]:
            cv2.circle(img, (bx, by), 15, (75, 175, 210), -1)
            cv2.circle(img, (bx, by), 8, (42, 30, 22), -1)
    else:
        # Brushed aluminum plate / machined flange
        cv2.rectangle(img, (px1, py1), (px2, py2), (218, 212, 205), -1)
        cv2.rectangle(img, (px1, py1), (px2, py2), (160, 152, 145), 3)
        # Subtle brushed metal grain
        for gy in range(py1 + 8, py2 - 8, 6):
            tone = 212 + rng.randint(-4, 4)
            cv2.line(img, (px1 + 20, gy), (px2 - 20, gy), (tone + 4, tone, tone - 4), 1)
        # Inner machined pocket border
        cv2.rectangle(img, (px1 + 32, py1 + 32), (px2 - 32, py2 - 32), (125, 118, 112), 2)
        # Corner mounting bores
        for bx, by in [(215, 155), (745, 155), (215, 445), (745, 445)]:
            cv2.circle(img, (bx, by), 16, (62, 52, 44), -1)
            cv2.circle(img, (bx, by), 16, (100, 92, 85), 2)
        # Center circular flange boss
        cv2.circle(img, (480, 300), 76, (165, 156, 148), -1)
        cv2.circle(img, (480, 300), 76, (95, 88, 82), 3)
        cv2.circle(img, (480, 300), 42, (42, 30, 22), -1)
        cv2.circle(img, (480, 300), 42, (110, 102, 95), 2)

    # Laser-etched high-contrast product batch label plate
    lx1, ly1, lx2, ly2 = 462, 396, 718, 465
    cv2.rectangle(img, (lx1, ly1), (lx2, ly2), (248, 250, 252), -1)
    cv2.rectangle(img, (lx1, ly1), (lx2, ly2), (80, 90, 100), 2)
    ln_code = "LN-02" if "02" in machine_line else ("LN-03" if "03" in machine_line else "LN-01")
    clean_sn = serial_number.replace("SN-", "") if serial_number.startswith("SN-") else serial_number
    cv2.putText(img, f"BATCH: {batch_id} | {ln_code}", (lx1 + 10, ly1 + 27), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (15, 23, 42), 2, cv2.LINE_AA)
    cv2.putText(img, f"SN: {clean_sn} | {sku}", (lx1 + 10, ly1 + 54), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (15, 23, 42), 1, cv2.LINE_AA)

    # Inject physical defect geometry
    if defect_type == "Hairline Scratch":
        dx = rng.randint(-10, 10)
        dy = rng.randint(-8, 8)
        pts = np.array(
            [[225 + dx, 165 + dy], [275 + dx, 184 + dy], [328 + dx, 202 + dy], [374 + dx, 218 + dy]],
            dtype=np.int32,
        )
        cv2.polylines(img, [pts], False, (48, 44, 42), 3, cv2.LINE_AA)
        cv2.polylines(img, [pts + 2], False, (105, 102, 98), 1, cv2.LINE_AA)
    elif defect_type == "Micro-Crack":
        dx = rng.randint(-10, 10)
        dy = rng.randint(-8, 8)
        pts = np.array(
            [[592 + dx, 258 + dy], [620 + dx, 276 + dy], [634 + dx, 304 + dy], [664 + dx, 316 + dy], [680 + dx, 336 + dy]],
            dtype=np.int32,
        )
        cv2.polylines(img, [pts], False, (35, 32, 30), 3, cv2.LINE_AA)
        cv2.line(img, (620 + dx, 276 + dy), (648 + dx, 264 + dy), (45, 42, 40), 2, cv2.LINE_AA)
    elif defect_type == "Surface Burr":
        cx, cy = 315 + rng.randint(-15, 15), 375 + rng.randint(-15, 15)
        cv2.circle(img, (cx, cy), 14, (55, 50, 48), -1)
        cv2.ellipse(img, (cx + 12, cy - 6), (18, 9), 28, 0, 360, (68, 62, 58), -1)

    return img


def generate_simulator_catalog() -> None:
    """Create reusable baseline sample images in storage/simulator_samples/."""
    ensure_storage_dirs()
    samples = [
        ("line02_scratch.png", "Press Line-02", "AL-PLATE-44", "B-409", "SN-88412-AL", "Hairline Scratch"),
        ("line02_microcrack.png", "Press Line-02", "AL-PLATE-44", "B-409", "SN-88415-AL", "Micro-Crack"),
        ("line02_burr.png", "Press Line-02", "AL-PLATE-44", "B-409", "SN-88419-AL", "Surface Burr"),
        ("line02_clean.png", "Press Line-02", "AL-PLATE-44", "B-409", "SN-88425-AL", "CLEAN"),
        ("line03_microcrack.png", "Line-03", "AL-FLANGE-20", "B-412", "SN-55109-FL", "Micro-Crack"),
        ("line01_pcb_clean.png", "Line-01", "PCB-CTRL-V3", "B-501", "SN-20941-CB", "CLEAN"),
    ]
    for fname, line, sku, batch, serial, defect in samples:
        out_p = SIM_DIR / fname
        if not out_p.exists():
            frame = render_synthetic_part(line, sku, batch, serial, defect, seed_val=42)
            cv2.imwrite(str(out_p), frame)


def _ensure_baseline_snapshots() -> tuple[dict, dict]:
    """Ensure baseline seeded snapshot JPEGs exist on disk even if DB already existed."""
    hero_img = render_synthetic_part("Press Line-02", "AL-PLATE-44", "B-409", "SN-88412-AL", "Hairline Scratch", seed_val=7)
    ocr_res = extract_ocr_metadata(
        hero_img,
        defaults={"machine_line": "Press Line-02", "sku": "AL-PLATE-44", "batch_id": "B-409", "serial_number": "SN-88412-AL"},
        draw_on_img=False,
    )
    vis_res = detect_defects(hero_img, exclude_rois=[tuple(ocr_res["ocr_bbox"])], hint_defect="Hairline Scratch")
    hero_snap_path = SNAPSHOT_DIR / "snap_seed_wo118.jpg"
    if not hero_snap_path.exists():
        annotated = vis_res["annotated_image"]
        extract_ocr_metadata(
            annotated,
            defaults={"machine_line": "Press Line-02", "sku": "AL-PLATE-44", "batch_id": "B-409", "serial_number": "SN-88412-AL"},
            draw_on_img=True,
        )
        cv2.imwrite(str(hero_snap_path), annotated)

    clean_snap_path = SNAPSHOT_DIR / "snap_seed_clean.jpg"
    if not clean_snap_path.exists():
        real_clean_path = REAL_PCB_TEMPLATES_DIR / "board_01.jpg"
        if real_clean_path.exists():
            clean_img = cv2.imread(str(real_clean_path))
        else:
            clean_img = None
        if clean_img is None:
            clean_img = render_synthetic_part("Line-01", "PCB-CTRL-V3", "B-501", "SN-20941-CB", "CLEAN", seed_val=11)
        extract_ocr_metadata(clean_img, defaults={"machine_line": "Line-01", "sku": "PCB-CTRL-V3", "batch_id": "B-501", "serial_number": "SN-20941-CB"}, draw_on_img=True)
        cv2.imwrite(str(clean_snap_path), clean_img)

    l3_snap_path = SNAPSHOT_DIR / "snap_seed_line03.jpg"
    if not l3_snap_path.exists():
        mc_img = render_synthetic_part("Line-03", "AL-FLANGE-20", "B-412", "SN-55109-FL", "Micro-Crack", seed_val=13)
        mc_ocr = extract_ocr_metadata(mc_img, defaults={"machine_line": "Line-03", "sku": "AL-FLANGE-20", "batch_id": "B-412", "serial_number": "SN-55109-FL"}, draw_on_img=False)
        mc_vis = detect_defects(mc_img, exclude_rois=[tuple(mc_ocr["ocr_bbox"])], hint_defect="Micro-Crack")
        mc_annot = mc_vis["annotated_image"]
        extract_ocr_metadata(mc_annot, defaults={"machine_line": "Line-03", "sku": "AL-FLANGE-20", "batch_id": "B-412", "serial_number": "SN-55109-FL"}, draw_on_img=True)
        cv2.imwrite(str(l3_snap_path), mc_annot)

    return vis_res, ocr_res


def seed_database_if_empty(db: Session) -> None:
    """Populate 6 shifts of realistic factory history + #WO-118 if inspections table is empty."""
    ensure_storage_dirs()
    generate_simulator_catalog()
    vis_res, ocr_res = _ensure_baseline_snapshots()

    if db.query(Inspection).count() > 0:
        return

    now = datetime.now(timezone.utc)
    hero_snap_url = "/storage/snapshots/snap_seed_wo118.jpg"

    # Seed Shifts 1..5 defect history + healthy baseline records
    # Line-01: ~2 defects/shift (normal ~1.2/1k)
    # Line-03: ~3 defects/shift (normal ~1.8/1k)
    # Press Line-02: escalating hairline scratches across shifts (2, 3, 4, 6, 9 -> 14 in Shift 6!)
    l2_counts = {1: 2, 2: 3, 3: 4, 4: 6, 5: 9, 6: 14}
    l1_counts = {1: 2, 2: 2, 3: 1, 4: 2, 5: 2, 6: 2}
    l3_counts = {1: 2, 2: 2, 3: 3, 4: 3, 5: 3, 6: 3}

    inspections_to_add = []
    serial_counter = 88300

    # Add representative Shift 6 PASSED baseline items BEFORE the hero Press Line-02 defect
    # so the initial dashboard view lands directly on SN-88412-AL / Batch B-409 (#WO-118)
    for i in range(12):
        inspections_to_add.append(
            Inspection(
                timestamp=now - timedelta(minutes=30 + i * 3),
                shift=6,
                machine_line="Line-01" if i % 2 == 0 else "Press Line-02",
                sku="PCB-CTRL-V3" if i % 2 == 0 else "AL-PLATE-44",
                batch_id="B-506" if i % 2 == 0 else "B-409",
                serial_number=f"SN-{88200 + i}-OK",
                defect_type="CLEAN",
                confidence=0.99,
                severity="NONE",
                snapshot_url="/storage/snapshots/snap_seed_clean.jpg",
                status="PASSED",
            )
        )

    for s in range(1, 7):
        shift_base_time = now - timedelta(hours=(6 - s) * 8)

        # Line-01 records
        for i in range(l1_counts[s]):
            serial_counter += 1
            inspections_to_add.append(
                Inspection(
                    timestamp=shift_base_time + timedelta(minutes=25 * i),
                    shift=s,
                    machine_line="Line-01",
                    sku="PCB-CTRL-V3",
                    batch_id=f"B-50{s}",
                    serial_number=f"SN-{serial_counter}-CB",
                    defect_type="Surface Burr",
                    confidence=0.84,
                    severity="MEDIUM",
                    snapshot_url="/storage/snapshots/snap_seed_clean.jpg",
                    status="FLAGGED",
                )
            )

        # Line-03 records
        for i in range(l3_counts[s]):
            serial_counter += 1
            inspections_to_add.append(
                Inspection(
                    timestamp=shift_base_time + timedelta(minutes=20 * i),
                    shift=s,
                    machine_line="Line-03",
                    sku="AL-FLANGE-20",
                    batch_id=f"B-41{s}",
                    serial_number=f"SN-{serial_counter}-FL",
                    defect_type="Micro-Crack",
                    confidence=0.87,
                    severity="CRITICAL",
                    snapshot_url="/storage/snapshots/snap_seed_line03.jpg",
                    status="FLAGGED",
                )
            )

        # Press Line-02 escalating hairline scratches (hero item sits last)
        for i in range(l2_counts[s]):
            is_hero = s == 6 and i == l2_counts[s] - 1
            sn = "SN-88412-AL" if is_hero else f"SN-{88390 + s * 10 + i}-AL"
            batch = "B-409" if s == 6 else f"B-40{3 + s}"
            inspections_to_add.append(
                Inspection(
                    timestamp=(now - timedelta(minutes=4)) if is_hero else (shift_base_time + timedelta(minutes=12 * i)),
                    shift=s,
                    machine_line="Press Line-02",
                    sku="AL-PLATE-44",
                    batch_id=batch,
                    serial_number=sn,
                    defect_type="Hairline Scratch",
                    confidence=0.94 if is_hero else round(0.86 + (i % 7) * 0.01, 2),
                    severity="HIGH",
                    snapshot_url=hero_snap_url,
                    status="FLAGGED",
                    bboxes_json=json.dumps(vis_res["detections"]) if is_hero else "[]",
                    ocr_raw_json=json.dumps(ocr_res) if is_hero else "{}",
                )
            )

    db.add_all(inspections_to_add)
    db.commit()

    # Locate the hero Shift 6 Press Line-02 inspection
    hero_insp = (
        db.query(Inspection)
        .filter(Inspection.serial_number == "SN-88412-AL", Inspection.shift == 6)
        .order_by(Inspection.id.desc())
        .first()
    )

    # Seed Work Orders (#WO-118 active high priority + historical resolved #WO-116, #WO-117)
    wo_steps = [
        "Engage Lockout/Tagout (LOTO) on Press Line-02 before opening feed guard.",
        "Clean Guide Roller B surface with solvent cloth/brass brush and inspect bearing radial play (< 0.05 mm).",
        "Re-shim upper guide clearance to 0.15 mm spec using calibrated feeler gauge.",
        "Run 5 test plates (AL-PLATE-44); verify 0 scratch detections on CAM-01 before resuming.",
    ]
    wos = [
        WorkOrder(
            work_order_code="#WO-116",
            inspection_id=None,
            target_asset="Line-01 (Stencil & Conveyor Rail)",
            priority="LOW",
            assigned_team="SMT Process Engineering Team",
            root_cause="Minor stencil under-wipe residue detected on Shift 2 PCB run.",
            sop_citation="OEM Reflow-Oven Manual Section 6.3",
            action_steps_json=json.dumps(["Cool down & LOTO", "Replenish IPA wipe roll", "Verify 3 boards"]),
            impact_prevented="Prevented solder bridge rework",
            maintenance_window="Shift 2 Break",
            status="VERIFIED",
            created_at=now - timedelta(hours=30),
        ),
        WorkOrder(
            work_order_code="#WO-117",
            inspection_id=None,
            target_asset="Line-03 (CNC-Cell-04 Spindle Collet)",
            priority="MEDIUM",
            assigned_team="CNC Precision Tooling Team",
            root_cause="ER-32 collet taper chip buildup causing 0.04 mm runout.",
            sop_citation="OEM CNC-Cell4 Manual Section 3.4 + Shift-5 Fix Log #92",
            action_steps_json=json.dumps(["Engage E-Stop & LOTO", "Clean collet & swap end-mill", "Verify < 0.01 mm runout"]),
            impact_prevented="Avoided bore tolerance rejection",
            maintenance_window="Shift 5 Handover",
            status="VERIFIED",
            created_at=now - timedelta(hours=10),
        ),
        WorkOrder(
            work_order_code="#WO-118",
            inspection_id=hero_insp.id if hero_insp else None,
            target_asset="Press Line-02 (Guide Roller Assembly)",
            priority="HIGH",
            assigned_team="Mechanical Maintenance Team",
            root_cause=(
                "Recurring longitudinal hairline scratches (14 units in Shift 6 on AL-PLATE-44, Batch B-409) "
                "indicate upper guide roller misalignment or trapped aluminum burr on Press Line-02."
            ),
            sop_citation="OEM Press-M2 Manual Section 4.2 + Shift-4 Fix Log #89",
            action_steps_json=json.dumps(wo_steps),
            impact_prevented="Stops batch scrap escalation & unplanned bearing seizure",
            maintenance_window="Next Break (15 min)",
            status="OPEN",
            created_at=now - timedelta(minutes=3),
        ),
    ]
    db.add_all(wos)
    db.commit()
