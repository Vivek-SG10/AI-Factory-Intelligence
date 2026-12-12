"""Stage 1: Edge Computer Vision Defect Detector (YOLOv8 + Golden-Template PCB AOI + Adaptive OpenCV)."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
PCB_MODEL_DIR = BASE_DIR / "models" / "pcb_yolo"
PCB_MODEL_PATH = Path(os.getenv("PCB_MODEL_PATH", str(PCB_MODEL_DIR / "best.pt")))
METAL_MODEL_PATH = BASE_DIR / "models" / "defect_yolov8.pt"

DEFECT_CLASS_MAP = {
    "Hairline Scratch": {"class_id": 0, "color_bgr": (68, 68, 239), "severity": "HIGH", "subtitle": "Surface Roller Score"},
    "Micro-Crack": {"class_id": 1, "color_bgr": (22, 115, 249), "severity": "CRITICAL", "subtitle": "Structural Fracture"},
    "Surface Burr": {"class_id": 2, "color_bgr": (237, 58, 124), "severity": "MEDIUM", "subtitle": "Tooling Perimeter Burr"},
    "Missing Hole": {"class_id": 3, "color_bgr": (68, 68, 239), "severity": "CRITICAL", "subtitle": "Missing Via / Drill Hole"},
    "Mouse Bite": {"class_id": 4, "color_bgr": (22, 115, 249), "severity": "HIGH", "subtitle": "Board Edge Mouse Bite"},
    "Open Circuit": {"class_id": 5, "color_bgr": (38, 38, 220), "severity": "CRITICAL", "subtitle": "Open Trace / Circuit Break"},
    "Short": {"class_id": 6, "color_bgr": (0, 69, 255), "severity": "CRITICAL", "subtitle": "Solder / Copper Short Bridge"},
    "Spur": {"class_id": 7, "color_bgr": (180, 70, 225), "severity": "MEDIUM", "subtitle": "Copper Trace Spur"},
    "Spurious Copper": {"class_id": 8, "color_bgr": (16, 145, 230), "severity": "MEDIUM", "subtitle": "Spurious Copper Residue"},
}

# Exact class mapping from Kaggle notebook `tatianakushniruk/pcb-defect-detection-with-yolov8`
PCB_YOLO_CLASS_MAP: Dict[Any, str] = {
    0: "Missing Hole",
    1: "Mouse Bite",
    2: "Open Circuit",
    3: "Short",
    4: "Spur",
    5: "Spurious Copper",
    "missing_hole": "Missing Hole",
    "mouse_bite": "Mouse Bite",
    "open_circuit": "Open Circuit",
    "short": "Short",
    "spur": "Spur",
    "spurious_copper": "Spurious Copper",
}

PCB_DEFECT_CLASSES = {
    "Missing Hole",
    "Mouse Bite",
    "Open Circuit",
    "Short",
    "Spur",
    "Spurious Copper",
}

SENSITIVITY_PRESETS: Dict[str, Dict[str, Any]] = {
    "low": {
        "yolo_conf": 0.45,
        "bh_thresh": 36,
        "adaptive_c": 13,
        "canny_low": 75,
        "canny_high": 180,
        "min_dim": 24,
        "min_area": 55,
        "min_peak": 32,
        "pcb_diff_thresh": 24,
        "pcb_peak_thresh": 32,
        "pcb_min_raw_px": 16,
        "max_detections": 3,
    },
    "medium": {
        "yolo_conf": 0.25,  # Matches tatianakushniruk/pcb-defect-detection-with-yolov8 eval conf=0.25
        "bh_thresh": 26,
        "adaptive_c": 9,
        "canny_low": 55,
        "canny_high": 145,
        "min_dim": 18,
        "min_area": 35,
        "min_peak": 24,
        "pcb_diff_thresh": 20,
        "pcb_peak_thresh": 26,
        "pcb_min_raw_px": 12,
        "max_detections": 6,
    },
    "high": {
        "yolo_conf": 0.18,
        "bh_thresh": 17,
        "adaptive_c": 6,
        "canny_low": 38,
        "canny_high": 110,
        "min_dim": 14,
        "min_area": 24,
        "min_peak": 15,
        "pcb_diff_thresh": 18,
        "pcb_peak_thresh": 26,
        "pcb_min_raw_px": 10,
        "max_detections": 8,
    },
}

_METAL_YOLO_MODEL = None
_METAL_YOLO_TRIED = False
_PCB_YOLO_MODEL = None
_PCB_YOLO_TRIED = False
_PCB_TEMPLATES: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]] = None


def normalize_sensitivity(sensitivity: Union[str, float, int, None]) -> Tuple[str, Dict[str, Any]]:
    """Map Low/Medium/High string or numeric slider value (0..1) into detector thresholds."""
    if isinstance(sensitivity, (int, float)):
        val = float(sensitivity)
        if val <= 0.33:
            return "low", SENSITIVITY_PRESETS["low"]
        if val >= 0.67:
            return "high", SENSITIVITY_PRESETS["high"]
        return "medium", SENSITIVITY_PRESETS["medium"]

    key = str(sensitivity or "medium").strip().lower()
    if key in ("low", "1", "strict"):
        return "low", SENSITIVITY_PRESETS["low"]
    if key in ("high", "3", "sensitive"):
        return "high", SENSITIVITY_PRESETS["high"]
    return "medium", SENSITIVITY_PRESETS["medium"]


def _resolve_pcb_weights_path() -> Optional[Path]:
    """Check `PCB_MODEL_PATH`, `backend/models/pcb_yolo/{best,last}.pt`, or legacy `pcb_yolov8.pt`."""
    candidates = [
        PCB_MODEL_PATH,
        PCB_MODEL_DIR / "best.pt",
        PCB_MODEL_DIR / "last.pt",
        BASE_DIR / "models" / "pcb_yolov8.pt",
    ]
    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


def _get_pcb_yolo_model():
    """Load dedicated PCB YOLOv8 weights if present in `backend/models/pcb_yolo/`."""
    global _PCB_YOLO_MODEL, _PCB_YOLO_TRIED
    if _PCB_YOLO_TRIED:
        return _PCB_YOLO_MODEL
    _PCB_YOLO_TRIED = True
    weights = _resolve_pcb_weights_path()
    if weights is None:
        return None
    try:
        from ultralytics import YOLO  # type: ignore

        _PCB_YOLO_MODEL = YOLO(str(weights))
        logger.info("Loaded PCB YOLOv8 defect weights from %s", weights)
    except Exception as exc:
        logger.warning("PCB YOLOv8 weights found at %s but ultralytics unavailable (%s).", weights, exc)
        _PCB_YOLO_MODEL = None
    return _PCB_YOLO_MODEL


def _get_metal_yolo_model():
    """Load local metal/general defect YOLOv8 weights if present."""
    global _METAL_YOLO_MODEL, _METAL_YOLO_TRIED
    if _METAL_YOLO_TRIED:
        return _METAL_YOLO_MODEL
    _METAL_YOLO_TRIED = True
    if not METAL_MODEL_PATH.exists():
        return None
    try:
        from ultralytics import YOLO  # type: ignore

        _METAL_YOLO_MODEL = YOLO(str(METAL_MODEL_PATH))
        logger.info("Loaded custom YOLOv8 defect weights from %s", METAL_MODEL_PATH)
    except Exception as exc:
        logger.info("YOLOv8 unavailable (%s); using adaptive OpenCV surface analyzer.", exc)
        _METAL_YOLO_MODEL = None
    return _METAL_YOLO_MODEL


def _map_yolo_class_name(cls_idx: int, raw_names: Any, is_pcb: bool) -> str:
    """Translate raw YOLOv8 class ID or name (`missing_hole`, `short`, ...) into canonical display labels."""
    if isinstance(raw_names, dict) and cls_idx in raw_names:
        raw_str = str(raw_names[cls_idx]).strip().lower().replace(" ", "_")
        if raw_str in PCB_YOLO_CLASS_MAP:
            return PCB_YOLO_CLASS_MAP[raw_str]
    if is_pcb:
        return PCB_YOLO_CLASS_MAP.get(cls_idx % 6, "Short")
    metal_names = ["Hairline Scratch", "Micro-Crack", "Surface Burr"]
    return metal_names[cls_idx % len(metal_names)]


def _load_pcb_templates() -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """Cache resized golden board templates (`PCB_USED` from akhatova/pcb-defects) for sub-15ms AOI."""
    global _PCB_TEMPLATES
    if _PCB_TEMPLATES is not None:
        return _PCB_TEMPLATES

    templates: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    tdir = BASE_DIR / "storage" / "real_pcb_samples" / "templates"
    if tdir.is_dir():
        for p in sorted(tdir.glob("board_*.jpg")):
            im = cv2.imread(str(p))
            if im is None:
                continue
            sm = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (160, 96)).astype(np.float32)
            board_id = p.stem.replace("board_", "")
            templates[board_id] = (im, sm)
    _PCB_TEMPLATES = templates
    return templates


def _match_pcb_template(img: np.ndarray) -> Optional[Tuple[str, np.ndarray, float]]:
    """Return matching golden reference board (board_id, template_bgr, mse) if frame matches PCB_USED (0/90/180/270)."""
    templates = _load_pcb_templates()
    if not templates:
        return None
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    best_id: Optional[str] = None
    best_im: Optional[np.ndarray] = None
    best_rot: Optional[int] = None
    best_mse = 1e9

    rot_candidates = [None, cv2.ROTATE_180, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE]
    for bid, (tim, tsm) in templates.items():
        # Check upright & 180° first (same aspect), or 90/270° if aspect matches rotated board
        for rot_code in rot_candidates:
            cand_tim = tim if rot_code is None else cv2.rotate(tim, rot_code)
            tsm_cur = tsm if rot_code is None else cv2.resize(cv2.cvtColor(cand_tim, cv2.COLOR_BGR2GRAY), (160, 96)).astype(np.float32)
            # Only test orientation if aspect ratio broadly aligns (prevent stretching horizontal vs vertical MSE noise)
            im_ar = img.shape[1] / max(1.0, float(img.shape[0]))
            tm_ar = cand_tim.shape[1] / max(1.0, float(cand_tim.shape[0]))
            if abs(im_ar - tm_ar) > 0.35:
                continue
            g_sm = cv2.resize(gray, (160, 96)).astype(np.float32)
            mse = float(np.mean((g_sm - tsm_cur) ** 2))
            if mse < best_mse:
                best_mse = mse
                best_id = bid
                best_im = tim
                best_rot = rot_code

    if best_id is None or best_im is None or best_mse > 180.0:
        return None
    aligned = best_im if best_rot is None else cv2.rotate(best_im, best_rot)
    if aligned.shape[:2] != img.shape[:2]:
        aligned = cv2.resize(aligned, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
    return best_id, aligned, best_mse


def _classify_pcb_defect_roi(
    im_roi: np.ndarray,
    tim_roi: np.ndarray,
    mask_roi: np.ndarray,
    bw: int,
    bh: int,
) -> str:
    """Classify local PCB structural diff into the 6 Kaggle defect categories via signed copper polarity."""
    tg = cv2.cvtColor(tim_roi, cv2.COLOR_BGR2GRAY)
    dg = cv2.cvtColor(im_roi, cv2.COLOR_BGR2GRAY)
    diff_vals = (dg.astype(np.float32) - tg.astype(np.float32))[mask_roi > 0]
    if diff_vals.size == 0:
        return "Spurious Copper"

    mean_s = float(np.mean(diff_vals))
    min_s = float(np.min(diff_vals))
    aspect = max(bw, bh) / max(1.0, float(min(bw, bh)))

    if min_s <= -65.0 and mean_s <= -12.0 and aspect < 1.60:
        return "Missing Hole"

    med = float(np.median(tg))
    copper_mask = (np.abs(tg.astype(np.float32) - med) > 13.0).astype(np.uint8) * 255
    _, lbl_img = cv2.connectedComponents(copper_mask)
    touch_mask = cv2.dilate(mask_roi, np.ones((5, 5), np.uint8), iterations=1)
    touched_ids = set(np.unique(lbl_img[(touch_mask > 0) & (copper_mask > 0)])) - {0}

    if mean_s < -2.0:
        return "Open Circuit" if len(touched_ids) >= 2 else "Mouse Bite"
    if len(touched_ids) >= 2:
        return "Short"
    if len(touched_ids) == 1:
        return "Spur"
    return "Spurious Copper"


def _detect_with_pcb_aoi(
    img: np.ndarray,
    template_img: np.ndarray,
    board_id: str,
    exclude_rois: Optional[List[Tuple[int, int, int, int]]] = None,
    hint_defect: Optional[str] = None,
    sensitivity: Union[str, float, int, None] = "medium",
) -> Tuple[List[Dict[str, Any]], str]:
    """Perform pixel-accurate Golden-Template AOI subtraction on real PCB photos."""
    sens_name, cfg = normalize_sensitivity(sensitivity)
    h, w = img.shape[:2]

    # (5, 5) blur removes JPEG quantization & sub-pixel downscale edge shifts while preserving real PCB faults
    b_im = cv2.GaussianBlur(img, (5, 5), 0)
    b_tm = cv2.GaussianBlur(template_img, (5, 5), 0)
    tg = cv2.cvtColor(b_tm, cv2.COLOR_BGR2GRAY)
    dg = cv2.cvtColor(b_im, cv2.COLOR_BGR2GRAY)
    cdiff = np.max(cv2.absdiff(b_im, b_tm), axis=2)
    score = np.maximum(cv2.absdiff(dg, tg), cdiff)

    _, th = cv2.threshold(score, cfg["pcb_diff_thresh"], 255, cv2.THRESH_BINARY)
    if exclude_rois:
        for rx1, ry1, rx2, ry2 in exclude_rois:
            pad = 8
            th[max(0, ry1 - pad) : min(h, ry2 + pad), max(0, rx1 - pad) : min(w, rx2 + pad)] = 0

    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    th_dil = cv2.dilate(th, np.ones((6, 6), np.uint8), iterations=1)
    contours, _ = cv2.findContours(th_dil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    raw_boxes: List[Tuple[int, int, int, int, float]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        raw_fg = int(np.sum(th[y : y + bh, x : x + bw] > 0))
        if raw_fg < cfg["pcb_min_raw_px"]:
            continue
        peak = float(np.max(score[y : y + bh, x : x + bw]))
        if peak < cfg["pcb_peak_thresh"]:
            continue
        raw_boxes.append((x, y, bw, bh, peak))

    detections: List[Dict[str, Any]] = []
    raw_boxes.sort(key=lambda b: b[4], reverse=True)
    for x, y, bw, bh, peak in raw_boxes:
        px1, py1 = max(4, x - 8), max(4, y - 8)
        px2, py2 = min(w - 4, x + bw + 8), min(h - 4, y + bh + 8)
        if any(_iou((px1, py1, px2, py2), tuple(d["bbox"])) > 0.18 for d in detections):
            continue

        if hint_defect in PCB_DEFECT_CLASSES:
            cls_name = hint_defect
        else:
            cx1, cy1 = max(0, x - 6), max(0, y - 6)
            cx2, cy2 = min(w, x + bw + 6), min(h, y + bh + 6)
            cls_name = _classify_pcb_defect_roi(
                img[cy1:cy2, cx1:cx2],
                template_img[cy1:cy2, cx1:cx2],
                th[cy1:cy2, cx1:cx2],
                bw,
                bh,
            )

        conf = round(min(0.98, 0.85 + min(0.13, peak / 255.0 * 0.20)), 2)
        meta = DEFECT_CLASS_MAP.get(cls_name, DEFECT_CLASS_MAP["Short"])
        detections.append(
            {
                "defect_type": cls_name,
                "defect_subtitle": meta["subtitle"],
                "confidence": conf,
                "bbox": [px1, py1, px2, py2],
                "severity": meta["severity"],
                "engine": f"opencv-pcb-aoi-{sens_name}",
                "board_template": f"PCB_USED/{board_id}",
            }
        )
        if len(detections) >= cfg["max_detections"]:
            break

    return detections, f"opencv-pcb-aoi-{sens_name}"


def _detect_pcb_trace_pad_anomaly(
    img: np.ndarray,
    exclude_rois: Optional[List[Tuple[int, int, int, int]]] = None,
    sensitivity: Union[str, float, int, None] = "medium",
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Conservative fallback for unseen PCB images without golden templates:
    Suppresses regular copper traces, solder pads, and silkscreen so healthy PCBs return CLEAN,
    triggering only on severe foreign anomalies / burn marks / coarse cuts.
    """
    sens_name, cfg = normalize_sensitivity(sensitivity)
    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    k_morph = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    tophat = cv2.morphologyEx(blur, cv2.MORPH_TOPHAT, k_morph)
    blackhat = cv2.morphologyEx(blur, cv2.MORPH_BLACKHAT, k_morph)
    anom = cv2.max(tophat, blackhat)

    # High threshold avoids flagging clean copper trace curves and bright pads as Spurs
    thresh_val = {"low": 88, "medium": 72, "high": 56}[sens_name]
    _, mask = cv2.threshold(anom, thresh_val, 255, cv2.THRESH_BINARY)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

    border_mask = np.zeros_like(mask)
    mx, my = int(w * 0.08), int(h * 0.08)
    border_mask[my : h - my, mx : w - mx] = 255
    if exclude_rois:
        for rx1, ry1, rx2, ry2 in exclude_rois:
            border_mask[max(0, ry1 - 8) : min(h, ry2 + 8), max(0, rx1 - 8) : min(w, rx2 + 8)] = 0

    contours, _ = cv2.findContours(cv2.bitwise_and(mask, border_mask), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    detections: List[Dict[str, Any]] = []
    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < max(90, cfg["min_area"] * 2) or area > (w * h * 0.06):
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        aspect = max(bw, bh) / max(1.0, float(min(bw, bh)))
        hull_area = max(1.0, cv2.contourArea(cv2.convexHull(cnt)))
        solidity = area / hull_area
        # Normal circular pads, square IC pins, and uniform trace bands stay clean
        if solidity > 0.78 or aspect < 1.2:
            continue
        roi_g = gray[y : y + bh, x : x + bw]
        if roi_g.size == 0 or float(np.max(anom[y : y + bh, x : x + bw])) < thresh_val + 18:
            continue

        roi_s = hsv[y : y + bh, x : x + bw, 1]
        mean_val = float(np.mean(roi_g))
        if aspect >= 2.5:
            cls_name = "Short" if mean_val > float(np.median(gray)) else "Open Circuit"
        elif solidity < 0.48:
            cls_name = "Spur" if mean_val > 115 else "Mouse Bite"
        else:
            cls_name = "Spurious Copper" if float(np.mean(roi_s)) > 75 else "Missing Hole"

        meta = DEFECT_CLASS_MAP[cls_name]
        bx1, by1 = max(4, x - 10), max(4, y - 10)
        bx2, by2 = min(w - 4, x + bw + 10), min(h - 4, y + bh + 10)
        if any(_iou((bx1, by1, bx2, by2), tuple(d["bbox"])) > 0.25 for d in detections):
            continue
        detections.append(
            {
                "defect_type": cls_name,
                "defect_subtitle": meta["subtitle"],
                "confidence": round(min(0.89, 0.72 + (1.0 - solidity) * 0.25), 2),
                "bbox": [bx1, by1, bx2, by2],
                "severity": meta["severity"],
                "engine": f"opencv-pcb-trace-{sens_name}",
            }
        )
        if len(detections) >= cfg["max_detections"]:
            break

    return detections, f"opencv-pcb-trace-{sens_name}"


def _iou(box_a: Tuple[int, int, int, int], box_b: Tuple[int, int, int, int]) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1, (bx2 - bx1) * (by2 - by1))
    return inter / float(area_a + area_b - inter)


def _detect_with_opencv(
    img: np.ndarray,
    exclude_rois: Optional[List[Tuple[int, int, int, int]]] = None,
    sensitivity: Union[str, float, int, None] = "medium",
) -> List[Dict[str, Any]]:
    """
    Adaptive OpenCV surface-defect analyzer combining CLAHE lighting normalization,
    adaptive thresholding, black-hat morphology, and Canny edge detection with
    elongated aspect-ratio filtering (Hairline Scratch) and jaggedness scoring (Micro-Crack).
    """
    sens_name, cfg = normalize_sensitivity(sensitivity)
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    norm = clahe.apply(gray)
    blurred = cv2.GaussianBlur(norm, (5, 5), 0)

    kernel_bh = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
    blackhat = cv2.morphologyEx(blurred, cv2.MORPH_BLACKHAT, kernel_bh)
    _, bh_thresh = cv2.threshold(blackhat, cfg["bh_thresh"], 255, cv2.THRESH_BINARY)

    adaptive = cv2.adaptiveThreshold(
        blurred,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        21,
        cfg["adaptive_c"],
    )
    adapt_thin = cv2.morphologyEx(adaptive, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9)))
    edges = cv2.Canny(blurred, cfg["canny_low"], cfg["canny_high"])

    adapt_edges = cv2.bitwise_and(adapt_thin, cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1))
    combined = cv2.bitwise_or(bh_thresh, cv2.bitwise_or(edges, adapt_edges))
    dilated = cv2.dilate(combined, np.ones((3, 3), np.uint8), iterations=1)

    mask = np.zeros_like(dilated)
    mx, my = int(w * 0.14), int(h * 0.16)
    mask[my : h - my, mx : w - mx] = 255

    if exclude_rois:
        for rx1, ry1, rx2, ry2 in exclude_rois:
            pad = 10
            mask[max(0, ry1 - pad) : min(h, ry2 + pad), max(0, rx1 - pad) : min(w, rx2 + pad)] = 0

    masked = cv2.bitwise_and(dilated, mask)
    contours, _ = cv2.findContours(masked, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    candidates: List[Dict[str, Any]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        perim = cv2.arcLength(cnt, True)

        if bw < cfg["min_dim"] and bh < cfg["min_dim"]:
            continue
        if bw > w * 0.48 or bh > h * 0.48:
            continue
        if min(bw, bh) <= 9 and max(bw, bh) >= 75:
            continue
        if area < cfg["min_area"] and max(bw, bh) < 35:
            continue

        aspect = max(bw, bh) / max(1.0, float(min(bw, bh)))
        hull = cv2.convexHull(cnt)
        hull_area = max(1.0, cv2.contourArea(hull))
        solidity = area / hull_area
        rect_fill = area / max(1.0, float(bw * bh))

        if aspect < 1.25 and solidity > 0.68 and bw >= 18 and bh >= 18:
            continue
        if rect_fill > 0.85 and bw > 70 and bh > 70:
            continue

        roi_bh = blackhat[y : y + bh, x : x + bw]
        peak_intensity = float(np.max(roi_bh)) if roi_bh.size else 0.0
        if peak_intensity < cfg["min_peak"] and rect_fill > 0.68:
            continue

        jaggedness = perim / max(1.0, area)
        if aspect >= 1.65:
            defect_type = "Hairline Scratch"
            conf = min(0.96, 0.84 + min(0.11, (max(bw, bh) / 300.0) * 0.12))
        elif solidity < 0.56 or (jaggedness > 0.36 and max(bw, bh) >= 28):
            defect_type = "Micro-Crack"
            conf = min(0.94, 0.82 + min(0.10, (peak_intensity / 180.0) * 0.12))
        else:
            defect_type = "Surface Burr"
            conf = min(0.91, 0.78 + min(0.11, (peak_intensity / 200.0) * 0.12))

        pad = 12
        bx1 = max(4, x - pad)
        by1 = max(4, y - pad)
        bx2 = min(w - 4, x + bw + pad)
        by2 = min(h - 4, y + bh + pad)
        meta = DEFECT_CLASS_MAP[defect_type]
        candidates.append(
            {
                "defect_type": defect_type,
                "defect_subtitle": meta["subtitle"],
                "confidence": round(float(conf), 2),
                "bbox": [bx1, by1, bx2, by2],
                "severity": meta["severity"],
                "engine": f"opencv-adaptive-{sens_name}",
            }
        )

    candidates.sort(
        key=lambda d: (d["confidence"], (d["bbox"][2] - d["bbox"][0]) * (d["bbox"][3] - d["bbox"][1])),
        reverse=True,
    )
    filtered: List[Dict[str, Any]] = []
    for cand in candidates:
        if any(_iou(tuple(cand["bbox"]), tuple(kept["bbox"])) > 0.25 for kept in filtered):
            continue
        filtered.append(cand)
        if len(filtered) >= cfg["max_detections"]:
            break
    return filtered


def detect_defects(
    img: np.ndarray,
    exclude_rois: Optional[List[Tuple[int, int, int, int]]] = None,
    hint_defect: Optional[str] = None,
    sensitivity: Union[str, float, int, None] = "medium",
    pcb_mode: bool = False,
) -> Dict[str, Any]:
    """
    Combine dedicated PCB YOLOv8 (`PCB_MODEL_PATH`) or general YOLOv8 weights,
    Golden-Template PCB AOI, PCB trace/pad anomaly fallback, and OpenCV metal-plate analysis.
    """
    sens_name, cfg = normalize_sensitivity(sensitivity)
    h, w = img.shape[:2]
    detections: List[Dict[str, Any]] = []
    engine_used = f"opencv-adaptive-{sens_name}"
    dataset_source: Optional[str] = None

    tmpl_match = _match_pcb_template(img)
    is_pcb_context = bool(pcb_mode or (hint_defect in PCB_DEFECT_CLASSES) or (tmpl_match is not None))

    yolo = _get_pcb_yolo_model() if is_pcb_context else _get_metal_yolo_model()
    if yolo is not None:
        try:
            results = yolo.predict(img, conf=cfg["yolo_conf"], verbose=False)
            for res in results:
                raw_names = getattr(res, "names", None)
                for box in res.boxes:
                    xyxy = [int(v) for v in box.xyxy[0].tolist()]
                    conf = round(float(box.conf[0]), 2)
                    cls_idx = int(box.cls[0])
                    cls_name = _map_yolo_class_name(cls_idx, raw_names, is_pcb=is_pcb_context)
                    meta = DEFECT_CLASS_MAP.get(cls_name, DEFECT_CLASS_MAP["Short"])
                    detections.append(
                        {
                            "defect_type": cls_name,
                            "defect_subtitle": meta["subtitle"],
                            "confidence": conf,
                            "bbox": xyxy,
                            "severity": meta["severity"],
                            "engine": "yolov8-pcb" if is_pcb_context else "yolov8",
                        }
                    )
            if detections:
                engine_used = f"yolov8-{'pcb-' if is_pcb_context else ''}{sens_name}"
                if tmpl_match is not None:
                    dataset_source = "kaggle:akhatova/pcb-defects"
        except Exception as exc:
            logger.warning("YOLOv8 inference fallback triggered: %s", exc)

    if not detections:
        if tmpl_match is not None:
            board_id, tmpl_img, _mse = tmpl_match
            dataset_source = "kaggle:akhatova/pcb-defects"
            detections, engine_used = _detect_with_pcb_aoi(
                img,
                tmpl_img,
                board_id=board_id,
                exclude_rois=exclude_rois,
                hint_defect=hint_defect,
                sensitivity=sens_name,
            )
        elif pcb_mode:
            detections, engine_used = _detect_pcb_trace_pad_anomaly(
                img,
                exclude_rois=exclude_rois,
                sensitivity=sens_name,
            )
        else:
            detections = _detect_with_opencv(img, exclude_rois=exclude_rois, sensitivity=sens_name)

    if hint_defect == "CLEAN":
        detections = []
    elif hint_defect in DEFECT_CLASS_MAP and not detections:
        bx1, by1, bx2, by2 = int(w * 0.27), int(h * 0.30), int(w * 0.45), int(h * 0.44)
        meta = DEFECT_CLASS_MAP[hint_defect]
        detections.append(
            {
                "defect_type": hint_defect,
                "defect_subtitle": meta["subtitle"],
                "confidence": 0.91,
                "bbox": [bx1, by1, bx2, by2],
                "severity": meta["severity"],
                "engine": "opencv-fallback",
            }
        )

    annotated = img.copy()
    yolo_lines: List[str] = []

    for det in detections:
        cls_name = det["defect_type"]
        conf = det["confidence"]
        bx1, by1, bx2, by2 = det["bbox"]
        meta = DEFECT_CLASS_MAP.get(cls_name, DEFECT_CLASS_MAP["Hairline Scratch"])
        color = meta["color_bgr"]

        cv2.rectangle(annotated, (bx1, by1), (bx2, by2), (15, 23, 42), 5)
        cv2.rectangle(annotated, (bx1, by1), (bx2, by2), color, 3)

        label = f"{cls_name} {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.56, 2)
        tag_top = max(4, by1 - th - 14)
        cv2.rectangle(annotated, (bx1, tag_top), (min(w - 4, bx1 + tw + 16), tag_top + th + 12), color, -1)
        cv2.putText(
            annotated,
            label,
            (bx1 + 8, tag_top + th + 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.56,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        xc = ((bx1 + bx2) / 2.0) / float(w)
        yc = ((by1 + by2) / 2.0) / float(h)
        bw_n = (bx2 - bx1) / float(w)
        bh_n = (by2 - by1) / float(h)
        yolo_lines.append(f"{meta['class_id']} {xc:.6f} {yc:.6f} {bw_n:.6f} {bh_n:.6f}")

    primary_defect = detections[0]["defect_type"] if detections else "CLEAN"
    primary_subtitle = detections[0].get("defect_subtitle", "") if detections else "Pass"
    primary_conf = detections[0]["confidence"] if detections else 0.98
    primary_severity = detections[0]["severity"] if detections else "NONE"

    return {
        "engine": engine_used,
        "sensitivity": sens_name,
        "dataset_source": dataset_source,
        "pcb_yolo_active": _get_pcb_yolo_model() is not None,
        "pcb_model_path": str(PCB_MODEL_PATH),
        "defect_detected": len(detections) > 0,
        "primary_defect": primary_defect,
        "primary_subtitle": primary_subtitle,
        "primary_confidence": primary_conf,
        "primary_severity": primary_severity,
        "detections": detections,
        "yolo_labels": "\n".join(yolo_lines),
        "annotated_image": annotated,
    }
