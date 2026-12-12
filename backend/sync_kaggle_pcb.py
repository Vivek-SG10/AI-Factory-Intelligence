"""Curate real-life PCB images from Kaggle (`akhatova/pcb-defects`) for offline + live factory demos.

Also supports exporting the full Kaggle dataset into YOLOv8 format (`images/`, `labels/`, `data.yaml`)
matching the 6-class taxonomy (`missing_hole`, `mouse_bite`, `open_circuit`, `short`, `spur`, `spurious_copper`).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2

BACKEND_DIR = Path(__file__).resolve().parent
REAL_PCB_DIR = BACKEND_DIR / "storage" / "real_pcb_samples"
TEMPLATES_DIR = REAL_PCB_DIR / "templates"
SAMPLES_DIR = REAL_PCB_DIR / "samples"
MANIFEST_PATH = REAL_PCB_DIR / "manifest.json"

TARGET_WIDTH = 1280
JPEG_QUALITY = 92
TEMPLATE_JPEG_QUALITY = 96

# Boards with clearest copper contrast & distinct layouts across Missing_hole..Spurious_copper
SHOWCASE_BOARDS = ["01", "04", "07"]

KAGGLE_CLASS_META: Dict[str, Dict[str, Any]] = {
    "Missing_hole": {
        "display_name": "Missing Hole",
        "subtitle": "Missing Via / Drill Hole",
        "yolo_id": 3,
        "yolo_raw_id": 0,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
    "Mouse_bite": {
        "display_name": "Mouse Bite",
        "subtitle": "Board Edge Mouse Bite",
        "yolo_id": 4,
        "yolo_raw_id": 1,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
    "Open_circuit": {
        "display_name": "Open Circuit",
        "subtitle": "Open Trace / Circuit Break",
        "yolo_id": 5,
        "yolo_raw_id": 2,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
    "Short": {
        "display_name": "Short",
        "subtitle": "Solder / Copper Short Bridge",
        "yolo_id": 6,
        "yolo_raw_id": 3,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
    "Spur": {
        "display_name": "Spur",
        "subtitle": "Copper Trace Spur",
        "yolo_id": 7,
        "yolo_raw_id": 4,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
    "Spurious_copper": {
        "display_name": "Spurious Copper",
        "subtitle": "Spurious Copper Residue",
        "yolo_id": 8,
        "yolo_raw_id": 5,
        "sku": "CTRL-BRD-V3",
        "batch": "PCB-712",
    },
}


def find_kaggle_pcb_root(explicit_path: Optional[str] = None, allow_download: bool = False) -> Optional[Path]:
    """Locate `PCB_DATASET` directory from explicit path, local Kaggle cache, or optional download."""
    candidates: List[Path] = []
    if explicit_path:
        candidates.append(Path(explicit_path))

    env_path = os.getenv("KAGGLE_PCB_DATASET_DIR", "").strip()
    if env_path:
        candidates.append(Path(env_path))

    cache_base = Path.home() / ".cache" / "kagglehub" / "datasets" / "akhatova" / "pcb-defects"
    if cache_base.exists():
        for ver_dir in sorted(cache_base.glob("versions/*"), reverse=True):
            candidates.append(ver_dir)

    for cand in candidates:
        if (cand / "PCB_DATASET").is_dir():
            return cand / "PCB_DATASET"
        if (cand / "images").is_dir() and (cand / "PCB_USED").is_dir():
            return cand

    if allow_download:
        import kagglehub  # type: ignore

        dl_path = Path(kagglehub.dataset_download("akhatova/pcb-defects"))
        if (dl_path / "PCB_DATASET").is_dir():
            return dl_path / "PCB_DATASET"
        return dl_path

    return None


def _resize_to_width(img, target_w: int = TARGET_WIDTH) -> Tuple[Any, float, float]:
    h, w = img.shape[:2]
    if w == target_w:
        return img, 1.0, 1.0
    scale = target_w / float(w)
    new_h = int(round(h * scale))
    resized = cv2.resize(img, (target_w, new_h), interpolation=cv2.INTER_AREA)
    return resized, target_w / float(w), new_h / float(h)


def _parse_voc_boxes(xml_path: Path, sx: float, sy: float) -> List[List[int]]:
    if not xml_path.exists():
        return []
    tree = ET.parse(xml_path)
    boxes: List[List[int]] = []
    for obj in tree.findall(".//object"):
        bb = obj.find("bndbox")
        if bb is None:
            continue
        x1 = int(round(float(bb.findtext("xmin", "0")) * sx))
        y1 = int(round(float(bb.findtext("ymin", "0")) * sy))
        x2 = int(round(float(bb.findtext("xmax", "0")) * sx))
        y2 = int(round(float(bb.findtext("ymax", "0")) * sy))
        boxes.append([x1, y1, x2, y2])
    return boxes


def build_curated_pcb_pack(dataset_root: Path) -> Dict[str, Any]:
    """Copy and resize golden board templates + 21 real PCB showcase images into storage/real_pcb_samples/."""
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # Clear previous curated files to stay deterministic
    for existing in list(TEMPLATES_DIR.glob("*.jpg")) + list(SAMPLES_DIR.glob("*.jpg")):
        existing.unlink(missing_ok=True)

    # 1. All 10 golden reference templates (`PCB_USED/01..12.JPG`) for fast local AOI template diffing
    template_files: Dict[str, str] = {}
    for tmpl_path in sorted((dataset_root / "PCB_USED").glob("*")):
        if tmpl_path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        img = cv2.imread(str(tmpl_path))
        if img is None:
            continue
        resized, _, _ = _resize_to_width(img)
        board_id = tmpl_path.stem.zfill(2)
        out_name = f"board_{board_id}.jpg"
        cv2.imwrite(str(TEMPLATES_DIR / out_name), resized, [cv2.IMWRITE_JPEG_QUALITY, TEMPLATE_JPEG_QUALITY])
        template_files[board_id] = f"/storage/real_pcb_samples/templates/{out_name}"

    manifest_items: List[Dict[str, Any]] = []
    serial_seq = 20901

    # 2. Clean golden PCB showcase samples (boards 01, 04, 07)
    for board_id in SHOWCASE_BOARDS:
        src_tmpl = TEMPLATES_DIR / f"board_{board_id}.jpg"
        if not src_tmpl.exists():
            continue
        fname = f"real_pcb_clean_board{board_id}.jpg"
        shutil.copy2(src_tmpl, SAMPLES_DIR / fname)
        manifest_items.append(
            {
                "id": f"clean_board{board_id}",
                "label": f"Clean PCB (Board-{board_id})",
                "defect_type": "CLEAN",
                "defect_subtitle": "Golden Board Verification Pass",
                "kaggle_class": "PCB_USED",
                "board_id": board_id,
                "sku": "CTRL-BRD-V3",
                "machine_line": "SMT Line-04",
                "batch_id": "PCB-712",
                "serial_number": f"SN-{serial_seq}-CB",
                "filename": fname,
                "image_url": f"/storage/real_pcb_samples/samples/{fname}",
                "template_url": template_files.get(board_id, ""),
                "gt_boxes": [],
                "source": "kaggle:akhatova/pcb-defects",
            }
        )
        serial_seq += 1

    # 3. Real defective PCBs across all 6 classes (3 real boards per defect class = 18 samples)
    for kaggle_cls, meta in KAGGLE_CLASS_META.items():
        cls_dir = dataset_root / "images" / kaggle_cls
        ann_dir = dataset_root / "Annotations" / kaggle_cls
        if not cls_dir.is_dir():
            continue
        for board_id in SHOWCASE_BOARDS:
            matches = sorted(cls_dir.glob(f"{board_id}_*.jpg"))
            if not matches:
                continue
            src_img = matches[0]
            raw = cv2.imread(str(src_img))
            if raw is None:
                continue
            resized, sx, sy = _resize_to_width(raw)
            out_name = f"real_pcb_{kaggle_cls.lower()}_board{board_id}.jpg"
            cv2.imwrite(str(SAMPLES_DIR / out_name), resized, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            xml_path = ann_dir / f"{src_img.stem}.xml"
            gt_boxes = _parse_voc_boxes(xml_path, sx, sy)

            manifest_items.append(
                {
                    "id": f"{kaggle_cls.lower()}_board{board_id}",
                    "label": f"{meta['display_name']} (Board-{board_id})",
                    "defect_type": meta["display_name"],
                    "defect_subtitle": meta["subtitle"],
                    "kaggle_class": kaggle_cls,
                    "board_id": board_id,
                    "sku": meta["sku"],
                    "machine_line": "SMT Line-04",
                    "batch_id": meta["batch"],
                    "serial_number": f"SN-{serial_seq}-CB",
                    "filename": out_name,
                    "image_url": f"/storage/real_pcb_samples/samples/{out_name}",
                    "template_url": template_files.get(board_id, ""),
                    "gt_boxes": gt_boxes,
                    "source": "kaggle:akhatova/pcb-defects",
                }
            )
            serial_seq += 1

    payload = {
        "source": "kaggle:akhatova/pcb-defects",
        "yolo_kernel_reference": "tatianakushniruk/pcb-defect-detection-with-yolov8",
        "templates": template_files,
        "count": len(manifest_items),
        "samples": manifest_items,
    }
    MANIFEST_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def export_full_kaggle_yolo_dataset(dataset_root: Path, out_dir: Path) -> Dict[str, Any]:
    """Convert all upright Kaggle `akhatova/pcb-defects` XML annotations into YOLOv8 train/val layout."""
    images_out = out_dir / "images"
    labels_out = out_dir / "labels"
    images_out.mkdir(parents=True, exist_ok=True)
    labels_out.mkdir(parents=True, exist_ok=True)

    exported = 0
    for kaggle_cls, meta in KAGGLE_CLASS_META.items():
        cls_dir = dataset_root / "images" / kaggle_cls
        ann_dir = dataset_root / "Annotations" / kaggle_cls
        if not cls_dir.is_dir():
            continue
        cls_id = meta["yolo_raw_id"]
        for img_path in sorted(cls_dir.glob("*.jpg")):
            xml_path = ann_dir / f"{img_path.stem}.xml"
            if not xml_path.exists():
                continue
            tree = ET.parse(xml_path)
            w = float(tree.findtext(".//size/width", "0"))
            h = float(tree.findtext(".//size/height", "0"))
            if w <= 0 or h <= 0:
                continue
            lines = []
            for obj in tree.findall(".//object"):
                bb = obj.find("bndbox")
                if bb is None:
                    continue
                x1 = float(bb.findtext("xmin", "0"))
                y1 = float(bb.findtext("ymin", "0"))
                x2 = float(bb.findtext("xmax", "0"))
                y2 = float(bb.findtext("ymax", "0"))
                xc = ((x1 + x2) / 2.0) / w
                yc = ((y1 + y2) / 2.0) / h
                bw = (x2 - x1) / w
                bh = (y2 - y1) / h
                lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")

            shutil.copy2(img_path, images_out / img_path.name)
            (labels_out / f"{img_path.stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            exported += 1

    yaml_text = (
        f"path: {out_dir.as_posix()}\n"
        "train: images\n"
        "val: images\n"
        "names:\n"
        "  0: missing_hole\n"
        "  1: mouse_bite\n"
        "  2: open_circuit\n"
        "  3: short\n"
        "  4: spur\n"
        "  5: spurious_copper\n"
    )
    (out_dir / "data.yaml").write_text(yaml_text, encoding="utf-8")
    return {"exported_images": exported, "data_yaml": str(out_dir / "data.yaml")}


def main() -> None:
    parser = argparse.ArgumentParser(description="Curate Kaggle PCB defect samples into backend/storage.")
    parser.add_argument("--source-dir", type=str, default=None, help="Optional local path to akhatova/pcb-defects.")
    parser.add_argument("--download", action="store_true", help="Download via kagglehub if not cached.")
    parser.add_argument(
        "--export-full-yolo",
        action="store_true",
        help="Also convert all 693 annotated Kaggle PCB images into storage/kaggle_pcb_yolo/.",
    )
    args = parser.parse_args()

    root = find_kaggle_pcb_root(args.source_dir, allow_download=args.download)
    if root is None:
        raise SystemExit(
            "Kaggle PCB dataset not found in local cache. Run with --download (uses kagglehub) or --source-dir."
        )

    pack = build_curated_pcb_pack(root)
    print(
        f"Curated {pack['count']} real PCB showcase images + {len(pack['templates'])} golden templates "
        f"in {REAL_PCB_DIR}"
    )

    if args.export_full_yolo:
        yolo_res = export_full_kaggle_yolo_dataset(root, BACKEND_DIR / "storage" / "kaggle_pcb_yolo")
        print(f"Exported full YOLO dataset: {yolo_res}")


if __name__ == "__main__":
    main()
