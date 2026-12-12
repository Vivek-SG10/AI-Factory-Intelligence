"""Automated integration tests covering all 3 stages of AI Factory Intelligence backend."""
import io
from pathlib import Path
import sys
import zipfile
import cv2
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402
from ocr import extract_ocr_metadata, parse_metadata_from_text  # noqa: E402
from seed import render_synthetic_part  # noqa: E402
from vision import detect_defects  # noqa: E402


def test_stage1_sensitivity_and_typo_tolerant_ocr():
    # Typo-tolerant OCR regex check (0 vs O, 1 vs I)
    parsed, matched = parse_metadata_from_text(
        "BATCH: B-4O9 | LN O2 | SN: 884I2-AL | SKU: AL-PLATE-44",
        {"batch_id": "B-000", "serial_number": "SN-00000", "machine_line": "Line-01", "sku": "UNKNOWN"},
    )
    assert matched is True
    assert parsed["batch_id"] == "B-409"
    assert parsed["serial_number"] == "SN-88412-AL"
    assert parsed["machine_line"] == "Press Line-02"
    assert parsed["sku"] == "AL-PLATE-44"

    # Simulated indoor webcam frame (uneven lighting gradient, subtle scratch, NO label plate)
    import numpy as np

    h, w = 540, 960
    grad = np.tile(np.linspace(135, 205, w, dtype=np.uint8), (h, 1))
    webcam_img = cv2.merge([grad, grad, grad])
    cv2.line(webcam_img, (260, 190), (420, 245), (95, 95, 95), 2, cv2.LINE_AA)

    ocr_fb = extract_ocr_metadata(
        webcam_img,
        defaults={"batch_id": "B-409", "serial_number": "SN-88412-AL", "machine_line": "Press Line-02", "sku": "AL-PLATE-44"},
        draw_on_img=False,
    )
    assert ocr_fb["ocr_status"] == "Manual/Fallback"
    assert ocr_fb["plate_detected"] is False

    det_high = detect_defects(webcam_img, exclude_rois=None, sensitivity="high")
    assert det_high["defect_detected"] is True
    assert det_high["primary_defect"] == "Hairline Scratch"


def test_full_three_stage_pipeline(monkeypatch):
    # Force empty GEMINI_API_KEY to verify full offline RAG resilience with zero crashes
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with TestClient(app) as client:
        # Clean baseline first via reset endpoint
        r_init_reset = client.post("/api/demo/reset")
        assert r_init_reset.status_code == 200
        # 1. Health check
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        # 2. Seeded dashboard baseline check
        r_dash = client.get("/api/dashboard")
        assert r_dash.status_code == 200
        dash = r_dash.json()
        assert dash["kpis"]["inspected_shift_6"] >= 1420
        assert dash["kpis"]["active_defect_alerts"] >= 14
        assert dash["kpis"]["wear_risk_percent"] >= 70
        assert dash["active_work_order"]["work_order_code"].startswith("#WO-")
        assert dash["system"]["llm_mode"] in ("Gemini RAG Live", "Local Offline RAG")
        assert len(dash["predictive"]["shift_series"]) == 8  # S1..S6 + S7..S8 projected

        # 3. Simulate defect inspection (Stage 1 -> Stage 2 -> Stage 3)
        r_sim = client.post(
            "/api/inspect/simulate",
            json={"machine_line": "Press Line-02", "defect_type": "Hairline Scratch"},
        )
        assert r_sim.status_code == 200
        sim_data = r_sim.json()
        assert sim_data["inspection"]["defect_type"] == "Hairline Scratch"
        assert sim_data["inspection"]["batch_id"].startswith("B-")
        assert sim_data["work_order"]["priority"] in ("HIGH", "CRITICAL", "MEDIUM")
        assert "LOTO" in sim_data["work_order"]["action_steps"][0] or "Lockout" in sim_data["work_order"]["action_steps"][0]

        insp_id = sim_data["inspection"]["id"]
        wo_id = sim_data["work_order"]["id"]

        # 4. Upload image mode inspection with explicit sensitivity parameter
        part = render_synthetic_part("Line-03", "AL-FLANGE-20", "B-412", "SN-99001-FL", "Micro-Crack", seed_val=9)
        ok, buf = cv2.imencode(".png", part)
        assert ok
        r_up = client.post(
            "/api/inspect/upload",
            files={"image": ("part.png", buf.tobytes(), "image/png")},
            data={"machine_line": "Line-03", "sku": "AL-FLANGE-20", "batch_id": "B-412", "sensitivity": "high"},
        )
        assert r_up.status_code == 200
        up_data = r_up.json()
        assert up_data["inspection"]["machine_line"] == "Line-03"
        assert up_data["inspection"]["ocr"]["sensitivity"] == "high"
        assert up_data["inspection"]["snapshot_url"].startswith("/storage/snapshots/")
        fp_insp_id = up_data["inspection"]["id"]
        fp_wo_id = up_data["work_order"]["id"]

        # 5. Self-Learning Feedback Loop A: Verify Repair with custom note -> RAG Vector Upsert
        r_docs_before = client.get("/api/rag/documents").json()
        before_verified = r_docs_before["verified_fixes_count"]

        custom_note = "Replaced Guide Roller B pin and applied high-temp synthetic grease"
        r_ver = client.post(
            "/api/feedback/verify",
            json={
                "inspection_id": insp_id,
                "work_order_id": wo_id,
                "technician_notes": custom_note,
            },
        )
        assert r_ver.status_code == 200
        ver_data = r_ver.json()
        assert ver_data["upserted_document"]["is_verified_fix"] is True
        assert ver_data["upserted_document"]["is_new_verified_fix"] is True
        assert ver_data["upserted_document"]["priority_weight"] >= 2.0

        r_docs_after = client.get("/api/rag/documents").json()
        assert r_docs_after["verified_fixes_count"] == before_verified + 1
        assert r_docs_after["new_verified_fixes_count"] >= 1

        # 6. CRITICAL SELF-LEARNING TEST: Trigger another Hairline Scratch on Press Line-02
        #    and verify the AI Technician explicitly retrieves & cites the newly verified custom note!
        r_sim2 = client.post(
            "/api/inspect/simulate",
            json={"machine_line": "Press Line-02", "defect_type": "Hairline Scratch"},
        )
        assert r_sim2.status_code == 200
        wo2 = r_sim2.json()["work_order"]
        print("\n=== CRITICAL SELF-LEARNING OUTPUT ===")
        print("Citation:", wo2["sop_citation"])
        print("Root Cause:", wo2["root_cause"])
        print("Steps:", wo2["action_steps"])
        assert "LOTO" in wo2["action_steps"][0] or "Lockout" in wo2["action_steps"][0]
        assert "NEW VERIFIED FIX" in wo2["sop_citation"]
        assert custom_note.lower() in wo2["root_cause"].lower()
        assert any(custom_note.lower() in st.lower() for st in wo2["action_steps"])

        # 6b. Direct RAG QA Query verifies exact technical spec answer & newly boosted knowledge
        r_q = client.post(
            "/api/rag/query",
            json={"query": "What is the shim clearance for Press Line-02?", "machine_line": "Press Line-02"},
        )
        assert r_q.status_code == 200
        q_json = r_q.json()
        assert len(q_json["retrieved_chunks"]) >= 1
        assert "0.15 mm" in q_json["qa_answer"]["direct_answer"] or any(
            "0.15 mm" in pt for pt in q_json["qa_answer"]["key_points"]
        )
        assert len(q_json["qa_answer"]["citations"]) >= 1
        print("\n=== DIRECT RAG QA OUTPUT ===")
        print("Answer:", q_json["qa_answer"]["direct_answer"])
        print("Citations:", q_json["qa_answer"]["citations"])

        # 6c. Work Orders Board status persistence
        r_wo_patch = client.patch(f"/api/work-orders/{wo2['id']}/status", json={"status": "IN_PROGRESS"})
        assert r_wo_patch.status_code == 200
        assert r_wo_patch.json()["work_order"]["status"] == "IN_PROGRESS"

        # 7. Self-Learning Feedback Loop B: Flag False Positive -> Real YOLO .txt + .zip export
        r_fp = client.post(
            "/api/feedback/false-positive",
            json={"inspection_id": fp_insp_id, "work_order_id": fp_wo_id, "notes": "Lighting glare shadow"},
        )
        assert r_fp.status_code == 200
        fp_data = r_fp.json()
        assert fp_data["queued_sample"]["label_file"].endswith(".txt")
        yolo_parts = fp_data["queued_sample"]["yolo_label_preview"].splitlines()[0].split()
        assert len(yolo_parts) == 5, f"Expected 5 YOLO tokens, got {yolo_parts}"

        r_q_list = client.get("/api/retrain/queue")
        assert r_q_list.status_code == 200
        assert r_q_list.json()["count"] >= 1

        r_exp = client.post("/api/retrain/export")
        assert r_exp.status_code == 200
        assert r_exp.json()["status"] == "exported"

        r_zip = client.get("/api/retrain/export-zip")
        assert r_zip.status_code == 200
        assert "application/zip" in r_zip.headers["content-type"]
        with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
            names = zf.namelist()
            assert "data.yaml" in names
            assert any(n.startswith("images/") and n.endswith(".jpg") for n in names)
            assert any(n.startswith("labels/") and n.endswith(".txt") for n in names)
            print("ZIP contents:", names)

        # 8. Verify offline RAG reasoning engine explicitly ran grounded fallback
        assert sim_data["work_order"]["reasoning_engine"] == "rag-deterministic-grounded"
        assert len(sim_data["work_order"]["root_cause"]) > 30
        assert len(sim_data["work_order"]["sop_citation"]) > 10
        assert len(sim_data["work_order"]["action_steps"]) >= 3

        # 9. Demo Reset Safety Check: wipe mutations & restore exact baseline state
        r_reset = client.post("/api/demo/reset")
        assert r_reset.status_code == 200
        reset_json = r_reset.json()
        d_reset = reset_json["dashboard"]
        assert d_reset["kpis"]["inspected_shift_6"] == 1420
        assert d_reset["kpis"]["active_defect_alerts"] == 14
        assert d_reset["kpis"]["ocr_match_rate"] == "100% Matched"
        assert d_reset["kpis"]["wear_risk_percent"] == 78
        assert d_reset["kpis"]["wear_risk_label"] == "ELEVATED"
        assert d_reset["kpis"]["retrain_queue_count"] == 0
        assert d_reset["kpis"]["rag_verified_fixes_count"] == 3
        assert d_reset["system"]["llm_mode"] == "Local Offline RAG"
        assert d_reset["active_work_order"]["work_order_code"] == "#WO-118"
        assert d_reset["active_work_order"]["status"] == "OPEN"
        assert d_reset["latest_inspection"]["batch_id"] == "B-409"
        assert d_reset["latest_inspection"]["machine_line"] == "Press Line-02"
        assert d_reset["latest_inspection"]["defect_type"] == "Hairline Scratch"
        assert d_reset["latest_inspection"]["snapshot_url"] == "/storage/snapshots/snap_seed_wo118.jpg"
        assert reset_json["rag"]["total_chunks"] >= 10
        assert reset_json["rag"]["new_verified_fixes_count"] == 0
        assert client.get("/api/retrain/queue").json()["count"] == 0
        assert len(client.get("/api/work-orders").json()["items"]) == 3


def test_real_kaggle_pcb_aoi_and_rag(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with TestClient(app) as client:
        r_samples = client.get("/api/pcb-samples")
        assert r_samples.status_code == 200
        samples_json = r_samples.json()
        assert samples_json["source"] == "kaggle:akhatova/pcb-defects"
        assert samples_json["count"] >= 20

        # 1. Inspect curated real Kaggle PCB (`Short` on SMT Line-04 / CTRL-BRD-V3 / PCB-712)
        r_short = client.post(
            "/api/inspect/simulate",
            json={
                "machine_line": "SMT Line-04",
                "sample_id": "short_board04",
                "defect_type": "Short",
                "use_real_pcb": True,
                "sensitivity": "medium",
            },
        )
        assert r_short.status_code == 200
        d_short = r_short.json()
        assert d_short["inspection"]["defect_type"] == "Short"
        assert d_short["inspection"]["machine_line"] == "SMT Line-04"
        assert d_short["inspection"]["sku"] == "CTRL-BRD-V3"
        assert d_short["inspection"]["batch_id"] == "PCB-712"
        assert d_short["inspection"]["ocr"]["dataset_source"] == "kaggle:akhatova/pcb-defects"
        assert "opencv-pcb-aoi" in d_short["inspection"]["ocr"]["vision_engine"]
        assert len(d_short["inspection"]["bboxes"]) == 3
        assert "Section 3.1" in d_short["work_order"]["sop_citation"]
        assert "ESD" in d_short["work_order"]["action_steps"][0]
        assert "LOTO" in d_short["work_order"]["action_steps"][0] or "Lockout" in d_short["work_order"]["action_steps"][0]
        assert d_short["dashboard"]["predictive"]["smt_line4_drift"]["defect_count"] >= 1

        # 2. Upload real Kaggle Missing Hole board directly onto SMT Line-04 without hint_defect
        real_missing_path = BACKEND_DIR / "storage" / "real_pcb_samples" / "samples" / "real_pcb_missing_hole_board07.jpg"
        r_up = client.post(
            "/api/inspect/upload",
            files={"image": (real_missing_path.name, real_missing_path.read_bytes(), "image/jpeg")},
            data={"machine_line": "SMT Line-04", "sku": "CTRL-BRD-V3", "batch_id": "PCB-712", "sensitivity": "medium"},
        )
        assert r_up.status_code == 200
        d_up = r_up.json()
        assert d_up["inspection"]["defect_type"] == "Missing Hole"
        assert d_up["inspection"]["machine_line"] == "SMT Line-04"
        assert d_up["inspection"]["ocr"]["dataset_source"] == "kaggle:akhatova/pcb-defects"
        assert "Section 3.3" in d_up["work_order"]["sop_citation"]
        assert len(d_up["inspection"]["bboxes"]) == 5

        # 3. Inspect clean golden PCB board (including rotated 180 deg) -> 0 defects
        clean_path = BACKEND_DIR / "storage" / "real_pcb_samples" / "templates" / "board_01.jpg"
        r_clean = client.post(
            "/api/inspect/upload",
            files={"image": (clean_path.name, clean_path.read_bytes(), "image/jpeg")},
            data={"machine_line": "SMT Line-04", "sku": "CTRL-BRD-V3", "batch_id": "PCB-712", "sensitivity": "high"},
        )
        assert r_clean.status_code == 200
        assert r_clean.json()["inspection"]["defect_type"] == "CLEAN"

        clean_rot = cv2.rotate(cv2.imread(str(clean_path)), cv2.ROTATE_180)
        ok_rot, rot_buf = cv2.imencode(".jpg", clean_rot)
        assert ok_rot
        r_rot = client.post(
            "/api/inspect/upload",
            files={"image": ("clean_rot180.jpg", rot_buf.tobytes(), "image/jpeg")},
            data={"machine_line": "SMT Line-04", "sku": "CTRL-BRD-V3", "batch_id": "PCB-712", "sensitivity": "medium"},
        )
        assert r_rot.status_code == 200
        assert r_rot.json()["inspection"]["defect_type"] == "CLEAN"

        # Restore baseline state after PCB integration checks & confirm Press Line-02 baseline
        r_reset = client.post("/api/demo/reset")
        assert r_reset.status_code == 200
        assert r_reset.json()["dashboard"]["kpis"]["inspected_shift_6"] == 1420
        assert r_reset.json()["dashboard"]["active_work_order"]["work_order_code"] == "#WO-118"
