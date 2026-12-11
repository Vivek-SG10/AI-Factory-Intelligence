"""Automated integration tests covering all 3 stages of AI Factory Intelligence backend."""
from pathlib import Path
import sys
import cv2
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402
from seed import render_synthetic_part  # noqa: E402


def test_full_three_stage_pipeline():
    with TestClient(app) as client:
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

        # 4. Upload image mode inspection
        part = render_synthetic_part("Line-03", "AL-FLANGE-20", "B-412", "SN-99001-FL", "Micro-Crack", seed_val=9)
        ok, buf = cv2.imencode(".png", part)
        assert ok
        r_up = client.post(
            "/api/inspect/upload",
            files={"image": ("part.png", buf.tobytes(), "image/png")},
            data={"machine_line": "Line-03", "sku": "AL-FLANGE-20", "batch_id": "B-412"},
        )
        assert r_up.status_code == 200
        up_data = r_up.json()
        assert up_data["inspection"]["machine_line"] == "Line-03"
        assert up_data["inspection"]["snapshot_url"].startswith("/storage/snapshots/")
        fp_insp_id = up_data["inspection"]["id"]
        fp_wo_id = up_data["work_order"]["id"]

        # 5. Self-Learning Feedback Loop A: Verify Repair -> RAG Vector Upsert
        r_docs_before = client.get("/api/rag/documents").json()
        before_verified = r_docs_before["verified_fixes_count"]

        r_ver = client.post(
            "/api/feedback/verify",
            json={
                "inspection_id": insp_id,
                "work_order_id": wo_id,
                "technician_notes": "Cleared aluminum sliver from Guide Roller B and shimmed to 0.15 mm.",
            },
        )
        assert r_ver.status_code == 200
        ver_data = r_ver.json()
        assert ver_data["upserted_document"]["is_verified_fix"] is True
        assert ver_data["upserted_document"]["priority_weight"] >= 1.5

        r_docs_after = client.get("/api/rag/documents").json()
        assert r_docs_after["verified_fixes_count"] == before_verified + 1

        # 6. RAG Query verifies newly boosted knowledge is searchable
        r_q = client.post(
            "/api/rag/query",
            json={"query": "Hairline Scratch on Press Line-02 AL-PLATE-44", "machine_line": "Press Line-02"},
        )
        assert r_q.status_code == 200
        assert len(r_q.json()["retrieved_chunks"]) >= 1

        # 7. Self-Learning Feedback Loop B: Flag False Positive -> CV Retrain Queue
        r_fp = client.post(
            "/api/feedback/false-positive",
            json={"inspection_id": fp_insp_id, "work_order_id": fp_wo_id, "notes": "Lighting glare shadow"},
        )
        assert r_fp.status_code == 200
        fp_data = r_fp.json()
        assert fp_data["queued_sample"]["label_file"].endswith(".txt")

        r_q_list = client.get("/api/retrain/queue")
        assert r_q_list.status_code == 200
        assert r_q_list.json()["count"] >= 1

        r_exp = client.post("/api/retrain/export")
        assert r_exp.status_code == 200
        assert r_exp.json()["status"] == "exported"
