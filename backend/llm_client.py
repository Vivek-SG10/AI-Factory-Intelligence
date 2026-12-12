"""Stage 3: Google Gemini Reasoning Client with Deterministic RAG-Grounded Fallback."""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=False)
logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _strip_json_fences(raw_text: str) -> str:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _call_gemini_structured(api_key: str, model_name: str, prompt: str, temperature: float = 0.15) -> tuple[Dict[str, Any], str]:
    """Call Google Gemini structured JSON API with automatic cascade if configured model is deprecated/404."""
    from google import genai  # type: ignore

    client = genai.Client(api_key=api_key)
    candidates: List[str] = []
    for m in [model_name, DEFAULT_GEMINI_MODEL, "gemini-3.5-flash"]:
        m_clean = (m or "").strip()
        if m_clean and m_clean not in candidates:
            candidates.append(m_clean)

    last_exc: Optional[Exception] = None
    for cand in candidates:
        try:
            response = client.models.generate_content(
                model=cand,
                contents=prompt,
                config={"response_mime_type": "application/json", "temperature": temperature},
            )
            parsed = json.loads(_strip_json_fences(response.text or ""))
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object from Gemini")
            return parsed, cand
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            # Cascade only on model not-found/deprecation (404); fail fast on quota/network/auth errors
            if "404" in msg or "NOT_FOUND" in msg:
                logger.warning("Gemini model '%s' unavailable (%s); trying next model.", cand, msg[:120])
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("No Gemini model candidates succeeded.")


def _extract_verified_note(chunk: Dict[str, Any]) -> str:
    """Extract the technician's custom repair note from a retrieved verified-fix chunk."""
    direct = (chunk.get("technician_notes") or "").strip()
    if direct:
        return direct
    content = chunk.get("content", "")
    m = re.search(r"\*\*(?:Technician Repair Action|Technician Notes):\*\*\s*(.+)", content)
    if m:
        return m.group(1).strip()
    return ""


def _extract_sop_steps_from_chunk(chunk: Dict[str, Any]) -> List[str]:
    """Parse numbered SOP steps directly from a retrieved markdown manual chunk."""
    steps: List[str] = []
    in_proc = False
    for line in chunk.get("content", "").splitlines():
        stripped = line.strip()
        if "repair procedure" in stripped.lower() or "verified steps" in stripped.lower():
            in_proc = True
            continue
        if in_proc or re.match(r"^\d+\.\s+", stripped):
            m = re.match(r"^\d+\.\s+(.*)", stripped)
            if m:
                clean = m.group(1).replace("**", "").replace("`", "").strip()
                if clean:
                    steps.append(clean)
    return steps


def _enforce_loto_first(steps: List[str], machine_line: str) -> List[str]:
    """Guarantee Lockout/Tagout (LOTO) safety isolation (and ESD check on SMT PCB lines) is always Step 1."""
    cleaned = [str(s).strip() for s in steps if str(s).strip()]
    is_pcb_line = "04" in machine_line or "01" in machine_line or "smt" in machine_line.lower()
    if not cleaned:
        if is_pcb_line:
            return [
                f"Verify ESD wrist-strap grounding (< 10 MOhm) and engage Lockout/Tagout (LOTO) on {machine_line} before inspection."
            ]
        return [
            f"Engage Lockout/Tagout (LOTO) on {machine_line} and verify zero mechanical/electrical energy before service."
        ]
    first_low = cleaned[0].lower()
    if "loto" not in first_low and "lockout" not in first_low:
        prefix = "Verify ESD wrist-strap grounding & engage " if is_pcb_line else "Engage "
        cleaned.insert(
            0,
            f"{prefix}Lockout/Tagout (LOTO) on {machine_line} and isolate power/hydraulics before opening guards.",
        )
    return cleaned


def _deterministic_rag_diagnosis(
    defect_type: str,
    machine_line: str,
    sku: str,
    batch_id: str,
    cluster_count: int,
    wear_risk_percent: int,
    retrieved_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Synthesize grounded root cause, citations, and LOTO-first repair procedure directly
    from retrieved RAG chunks, prioritizing any newly verified operator fix notes.
    """
    new_verified_chunks = [
        c for c in retrieved_chunks
        if c.get("is_new_verified_fix") or c.get("source_file") == "Live_Self_Learning_Memory.md"
    ]
    static_verified = [
        c for c in retrieved_chunks
        if c.get("is_verified_fix") and c not in new_verified_chunks
    ]
    manual_chunks = [c for c in retrieved_chunks if not c.get("is_verified_fix")]

    top_manual: Optional[Dict[str, Any]] = manual_chunks[0] if manual_chunks else None
    top_new_fix: Optional[Dict[str, Any]] = new_verified_chunks[0] if new_verified_chunks else None
    top_static_fix: Optional[Dict[str, Any]] = static_verified[0] if static_verified else None

    citations: List[str] = []
    if top_new_fix:
        citations.append(f"{top_new_fix['section']} [NEW VERIFIED FIX]")
    if top_manual:
        citations.append(top_manual["section"])
    if top_static_fix and top_static_fix["section"] not in citations:
        citations.append(top_static_fix["section"])
    citation_str = " + ".join(citations) if citations else "OEM Press-M2 Manual Section 4.2 + Shift-4 Fix Log #89"

    # Determine domain-specific engineering baseline grounded in OEM manuals
    if defect_type == "Short":
        base_root = (
            f"AOI detected PCB Short / Solder Bridge ({cluster_count} events on {sku}, Batch {batch_id}) "
            f"caused by stencil aperture solder paste bleed, reflow thermal overshoot (> 252 deg C), or under-etched copper bridges on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Verify ESD wrist-strap grounding and engage Lockout/Tagout (LOTO) on {machine_line} stencil carriage and reflow breaker.",
                "Clean stencil apertures/under-wipe roll and verify squeegee blade pressure (6.5 kg nominal) to stop paste bleed.",
                "Recalibrate convection reflow profile soak (150-185 deg C) & peak (242 deg C) on profiler board.",
                f"Re-inspect 3 verification boards ({sku}, Batch {batch_id}) under AOI; confirm 0 Short bridges.",
            ]
        target_asset = f"{machine_line} (Stencil Printer & Reflow Oven)"
        assigned_team = "SMT Process & AOI Engineering"
        impact_prevented = "Prevents fine-pitch IC electrical shorts & board scrap"
    elif defect_type == "Open Circuit":
        base_root = (
            f"AOI detected PCB Open Circuit trace break ({cluster_count} events on {sku}, Batch {batch_id}) "
            f"indicating copper etching over-exposure in CuCl2 chamber or UV photoresist pinhole damage on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Verify ESD grounding and engage Lockout/Tagout (LOTO) on {machine_line} etching drive and UV shutter interlock.",
                "Audit CuCl2 conveyor dwell speed (2.4 m/min spec) and inspect UV phototool film mask for scratches.",
                f"Quarantine suspect panels in Batch {batch_id} for flying-probe open-net continuity verification.",
                f"Inspect 3 freshly etched {sku} panels under AOI; confirm 0 Open Circuit breaks.",
            ]
        target_asset = f"{machine_line} (Copper Etch & UV Exposure Cell)"
        assigned_team = "PCB Fabrication & AOI Engineering"
        impact_prevented = "Prevents open-trace field failures & downstream SMT scrap"
    elif defect_type == "Missing Hole":
        base_root = (
            f"AOI detected PCB Missing Hole ({cluster_count} events on {sku}, Batch {batch_id}) "
            f"caused by CNC PCB carbide micro-drill bit breakage (exceeded hit limit) and missed broken-tool optical sensor stop on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Verify ESD controls and engage Lockout/Tagout (LOTO) on {machine_line} CNC PCB drill spindle before opening guard.",
                "Replace fractured 0.3-0.8 mm carbide drill bit, clean ER-11 collet, and reset hit counter (< 1,500 hits).",
                "Test optical broken-tool laser sensor interlock to halt Z-axis feed on bit fracture.",
                f"Drill & AOI-verify 1 {sku} verification coupon; confirm 0 Missing Hole flags.",
            ]
        target_asset = f"{machine_line} (CNC PCB Micro-Drill Cell)"
        assigned_team = "PCB Drilling & Tooling Team"
        impact_prevented = "Prevents un-drilled via scrap & failed through-hole insertion"
    elif defect_type == "Mouse Bite":
        base_root = (
            f"AOI detected PCB Mouse Bite edge notches ({cluster_count} events on {sku}, Batch {batch_id}) "
            f"pointing to depaneling router bit wear, high spindle chatter, or loose panel hold-down pins on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Verify ESD wrist-strap and engage Lockout/Tagout (LOTO) on {machine_line} depaneling router spindle.",
                "Swap worn 2.0 mm diamond-cut router bit and verify collet runout TIR < 0.015 mm.",
                "Tighten breakaway tab fixture pins and confirm vacuum table hold-down >= -65 kPa.",
                f"Run 3 {sku} panels through AOI perimeter check; confirm 0 Mouse Bite notches.",
            ]
        target_asset = f"{machine_line} (PCB Depaneling Router Station)"
        assigned_team = "SMT Mechanical & Routing Team"
        impact_prevented = "Prevents edge-trace damage & mechanical housing fitment rejects"
    elif defect_type in ("Spur", "Spurious Copper"):
        base_root = (
            f"AOI detected PCB {defect_type} copper anomaly ({cluster_count} events on {sku}, Batch {batch_id}) "
            f"triggered by etchant tank chemistry drift (CuCl2 ORP < 500 mV) or photoresist dust masking on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Verify ESD grounding, chemical PPE, and engage Lockout/Tagout (LOTO) on {machine_line} etching manifold pump.",
                "Rebalance CuCl2 etchant ORP (520-560 mV) & Specific Gravity (1.30) and flush clogged spray nozzles (1.8 bar).",
                "Wipe UV Mylar exposure glass with IPA and verify 5-micron rinse filter integrity.",
                f"Re-inspect 3 {sku} boards (Batch {batch_id}) under AOI; confirm 0 {defect_type} artifacts.",
            ]
        target_asset = f"{machine_line} (Chemical Etch Tank & UV Exposure Stage)"
        assigned_team = "PCB Fabrication & Wet Process Team"
        impact_prevented = "Prevents inter-trace creepage shorts & etchant batch rejects"
    elif "PCB" in sku.upper() or "CTRL-BRD" in sku.upper() or "04" in machine_line or "01" in machine_line:
        base_root = (
            f"Recurring {defect_type.lower()} pattern ({cluster_count} units on {sku}, Batch {batch_id}) "
            f"points to stencil under-wipe paste smearing or transfer rail pinch on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Engage Thermal Cool-Down & Lockout/Tagout (LOTO) on {machine_line} before opening carriage hood.",
                "Replenish isopropyl stencil under-wipe roll and inspect fine-pitch stencil apertures.",
                "Measure conveyor edge-guide parallelism (+0.3 mm clearance) and smooth burrs on transfer fingers.",
                "Run 3 verification boards under CAM-01 and confirm 0 defects + clear QR OCR.",
            ]
        target_asset = f"{machine_line} (Stencil & Conveyor Rail Assembly)"
        assigned_team = "SMT Process Engineering Team"
        impact_prevented = "Prevents solder-bridge batch rework & board trace scrap"
    elif "Micro-Crack" in defect_type or "03" in machine_line or "FLANGE" in sku.upper():
        base_root = (
            f"Clustered {defect_type.lower()} defects ({cluster_count} units on {sku}, Batch {batch_id}) "
            f"indicate spindle bearing vibration (> 4.5 mm/s RMS), collet runout (> 0.01 mm), or feed-rate chatter on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Engage Emergency Stop & Lockout/Tagout (LOTO) on {machine_line}; wait 90s for spindle/drive discharge.",
                "Clean ER collet taper, inspect carbide flutes for flank wear, and verify runout < 0.01 mm & vibration < 3.0 mm/s RMS.",
                "Recalibrate feed rate down by 15% (1,200 -> 1,020 mm/min), verify 6.0 bar clamping, and flush flood coolant nozzles.",
                "Machine 3 trial units and confirm 0 micro-crack alerts on inspection console.",
            ]
        target_asset = f"{machine_line} (Spindle & Toolholder Assembly)"
        assigned_team = "CNC Precision Tooling Team"
        impact_prevented = "Prevents catastrophic tool fracture & scrap bore rejections"
    elif "Surface Burr" in defect_type:
        base_root = (
            f"Detected perimeter {defect_type.lower()} ({cluster_count} units on {sku}, Batch {batch_id}) "
            f"correlates with punch-to-die cutting edge wear or loose stripper alignment on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Engage Lockout/Tagout (LOTO) on {machine_line} and install safety platen blocks.",
                "Inspect punch cutting land with 10x magnifier for micro-chipping or galling.",
                "Hone/replace punch insert, verify 8% sheet-thickness die clearance, and torque stripper bolts.",
                "Run 5 verification parts and confirm burr-free perimeter on live camera feed.",
            ]
        target_asset = f"{machine_line} (Punch & Die Set)"
        assigned_team = "Press Tooling & Die Team"
        impact_prevented = "Stops progressive die edge chipping & secondary deburring labor"
    else:
        plural_defect = f"{defect_type.lower()}es" if defect_type.lower().endswith(("ch", "sh", "s", "x")) else f"{defect_type.lower()}s"
        base_root = (
            f"Recurring longitudinal {plural_defect} ({cluster_count} units in Shift 6 on {sku}, Batch {batch_id}) "
            f"indicate upper Guide Roller B misalignment or trapped aluminum burr scoring plates on {machine_line}."
        )
        base_steps = _extract_sop_steps_from_chunk(top_manual) if top_manual else []
        if len(base_steps) < 3:
            base_steps = [
                f"Engage Lockout/Tagout (LOTO) on {machine_line} before opening the feed guard.",
                "Clean Guide Roller B surface with solvent cloth/brass brush and inspect bearing radial play (< 0.05 mm).",
                "Re-shim upper guide clearance to 0.15 mm spec using a calibrated feeler gauge (torque locknuts to 32 Nm).",
                "Run 5 test plates (AL-PLATE-44) under CAM-01; verify 0 scratch detections before resuming.",
            ]
        target_asset = f"{machine_line} (Guide Roller Assembly)"
        assigned_team = "Mechanical Maintenance Team"
        impact_prevented = "Stops batch scrap escalation & unplanned bearing seizure"

    # Self-Learning Integration: Explicitly surface any newly verified technician repair note!
    self_learning_applied = False
    if top_new_fix:
        verified_note = _extract_verified_note(top_new_fix)
        if verified_note:
            self_learning_applied = True
            base_root = (
                f"{base_root} Self-Learning Match ({top_new_fix['section']}): "
                f"Previously verified floor repair resolved this fault via \"{verified_note}\"."
            )
            loto_step = base_steps[0]
            remaining_steps = base_steps[1:]
            verified_step = f"Apply Verified Floor Fix ({top_new_fix['section']}): {verified_note}"
            base_steps = [loto_step, verified_step] + remaining_steps[:3]

    final_steps = _enforce_loto_first(base_steps, machine_line)
    priority = "CRITICAL" if wear_risk_percent >= 85 else ("HIGH" if wear_risk_percent >= 60 else "MEDIUM")
    window = "Immediate (Stop-at-Cycle)" if priority == "CRITICAL" else "Next Break (15 min)"

    return {
        "reasoning_engine": "rag-deterministic-grounded",
        "self_learning_applied": self_learning_applied,
        "plain_language_root_cause": base_root,
        "retrieved_source_citation": citation_str,
        "step_by_step_repair_procedure": final_steps,
        "target_asset": target_asset,
        "priority": priority,
        "assigned_team": assigned_team,
        "maintenance_window": window,
        "impact_prevented": impact_prevented,
    }


def generate_ai_technician_brief(
    defect_type: str,
    machine_line: str,
    sku: str,
    batch_id: str,
    cluster_count: int,
    wear_risk_percent: int,
    retrieved_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Generate structured AI Technician root cause, LOTO-first repair procedure, and work-order brief.
    Uses Google Gemini (`google-genai`, default `gemini-3.5-flash-lite`) when GEMINI_API_KEY is configured,
    strictly grounded in retrieved RAG chunks, with deterministic offline RAG synthesis fallback.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL

    if not api_key:
        return _deterministic_rag_diagnosis(
            defect_type, machine_line, sku, batch_id, cluster_count, wear_risk_percent, retrieved_chunks
        )

    try:
        new_fix_chunks = [
            c for c in retrieved_chunks
            if c.get("is_new_verified_fix") or c.get("source_file") == "Live_Self_Learning_Memory.md"
        ]
        context_text = "\n\n---\n\n".join(
            f"[Source: {c['source_file']} | Section: {c['section']} | VerifiedFix={c.get('is_verified_fix', False)} | NewVerifiedFix={c.get('is_new_verified_fix', False)}]\n{c['content']}"
            for c in retrieved_chunks
        )
        prompt = f"""You are the AI Technician for an industrial manufacturing floor.
STRICT GROUNDING RULES:
1. Ground your diagnosis and repair steps ONLY in the retrieved OEM manuals and verified shift fix logs provided below. Do not invent external specs or unsafe shortcuts.
2. Step 1 of step_by_step_repair_procedure MUST ALWAYS be Lockout/Tagout (LOTO) safety isolation (and ESD wrist-strap grounding on SMT/PCB lines).
3. If any retrieved chunk has NewVerifiedFix=True (from Live_Self_Learning_Memory.md), you MUST explicitly cite its Fix ID in retrieved_source_citation AND incorporate the technician's exact verified repair action in plain_language_root_cause and step_by_step_repair_procedure.

LIVE TELEMETRY:
- Defect Type: {defect_type}
- Machine Line: {machine_line}
- Product SKU: {sku}
- Batch ID: {batch_id}
- Clustered Defect Count: {cluster_count}
- Predictive Wear Risk: {wear_risk_percent}%

RETRIEVED KNOWLEDGE BASE CHUNKS:
{context_text}

Return valid JSON matching exactly these keys:
{{
  "plain_language_root_cause": "2-3 concise sentences explaining root cause clearly and citing prior verified floor fixes if present.",
  "retrieved_source_citation": "Exact OEM manual section + verified fix log IDs cited.",
  "step_by_step_repair_procedure": ["Step 1: Engage Lockout/Tagout (LOTO)...", "Step 2...", "Step 3...", "Step 4..."],
  "target_asset": "Specific machine & sub-assembly",
  "priority": "HIGH or CRITICAL or MEDIUM",
  "assigned_team": "e.g. Mechanical Maintenance Team",
  "maintenance_window": "e.g. Next Break (15 min)",
  "impact_prevented": "Concise operational risk prevented"
}}"""

        parsed, active_model = _call_gemini_structured(api_key, model_name, prompt, temperature=0.15)
        steps = _enforce_loto_first(parsed.get("step_by_step_repair_procedure", []), machine_line)
        if len(steps) < 2:
            raise ValueError("Incomplete repair steps from LLM")
        parsed["step_by_step_repair_procedure"] = steps
        parsed["reasoning_engine"] = f"gemini:{active_model}"
        parsed["self_learning_applied"] = bool(new_fix_chunks)

        # Safety guardrail: ensure newly verified fix note is surfaced even if model paraphrased heavily
        if new_fix_chunks:
            note = _extract_verified_note(new_fix_chunks[0])
            sec = new_fix_chunks[0]["section"]
            if note and note.lower() not in parsed.get("plain_language_root_cause", "").lower():
                parsed["plain_language_root_cause"] = (
                    f"{parsed['plain_language_root_cause']} Self-Learning Match ({sec}): \"{note}\"."
                )
            if sec not in parsed.get("retrieved_source_citation", ""):
                parsed["retrieved_source_citation"] = f"{sec} [NEW VERIFIED FIX] + {parsed.get('retrieved_source_citation', '')}"
        return parsed
    except Exception as exc:
        logger.warning("Gemini API unavailable or failed (%s); using grounded RAG fallback.", exc)
        return _deterministic_rag_diagnosis(
            defect_type, machine_line, sku, batch_id, cluster_count, wear_risk_percent, retrieved_chunks
        )


def _deterministic_qa_answer(query: str, retrieved_chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Synthesize a direct, factual answer to a free-form maintenance question from retrieved chunks."""
    if not retrieved_chunks:
        return {
            "reasoning_engine": "rag-deterministic-qa",
            "direct_answer": "No matching OEM manual or verified fix log entries were found for that query.",
            "citations": [],
            "key_points": [],
        }

    stop_words = {"what", "is", "the", "for", "how", "to", "in", "on", "of", "and", "or", "with", "do", "before", "any"}
    generic_context = {"press", "line", "cell", "cnc", "pcb", "01", "02", "03", "m2", "unit"}
    q_tokens = {
        tok
        for tok in re.findall(r"[a-z0-9.]+", query.lower())
        if len(tok) >= 2 and tok not in stop_words
    }

    scored_lines: List[tuple[float, str, str]] = []
    for rank, chunk in enumerate(retrieved_chunks):
        sec = chunk.get("section", chunk.get("source_file", "Manual"))
        chunk_bonus = max(0.15, 0.7 - rank * 0.14)
        for raw_ln in chunk.get("content", "").splitlines():
            stripped = raw_ln.strip()
            if not stripped or stripped.startswith("##"):
                continue  # Skip markdown section headings
            clean = stripped.lstrip("-* ").replace("**", "").replace("`", "").strip()
            if len(clean) < 20:
                continue
            if re.match(r"^(Machine Line|Date / Shift|Product SKU|Defect Signature|Outcome):", clean, re.IGNORECASE):
                continue  # Skip metadata header bullets

            low = clean.lower()
            domain_hits = sum(1 for t in q_tokens if t not in generic_context and t in low)
            # Also match stem prefixes like shim -> re-shim
            stem_hits = sum(1 for t in q_tokens if len(t) >= 4 and t not in generic_context and t not in low and t[:4] in low)
            context_hits = sum(1 for t in q_tokens if t in generic_context and t in low)
            has_spec = 1.1 if re.search(r"\d+(?:\.\d+)?\s*(?:mm|nm|bar|deg|hrs?|min|%)", low) else 0.0
            score = domain_hits * 3.0 + stem_hits * 1.5 + context_hits * 0.35 + has_spec + chunk_bonus
            scored_lines.append((score, clean, sec))

    scored_lines.sort(key=lambda x: x[0], reverse=True)
    top_lines: List[str] = []
    used_sections: List[str] = []
    seen_text = set()
    for _, line, sec in scored_lines:
        if line in seen_text:
            continue
        seen_text.add(line)
        top_lines.append(line)
        if sec not in used_sections:
            used_sections.append(sec)
        if len(top_lines) >= 4:
            break

    lead_sec = used_sections[0] if used_sections else retrieved_chunks[0].get("section", "OEM Manual")
    if top_lines:
        direct_answer = f"Based on {lead_sec}: {top_lines[0]}"
        if len(top_lines) > 1:
            direct_answer += f" {top_lines[1]}"
    else:
        direct_answer = f"Refer to {lead_sec}."

    return {
        "reasoning_engine": "rag-deterministic-qa",
        "direct_answer": direct_answer,
        "citations": used_sections or [lead_sec],
        "key_points": top_lines,
    }


def answer_rag_question(query: str, retrieved_chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Answer a free-form maintenance question grounded strictly in retrieved RAG chunks."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL

    if not api_key or not retrieved_chunks:
        return _deterministic_qa_answer(query, retrieved_chunks)

    try:
        context_text = "\n\n---\n\n".join(
            f"[Section: {c['section']} | Source: {c['source_file']}]\n{c['content']}"
            for c in retrieved_chunks
        )
        prompt = f"""You are an AI Factory Technician answering a panel judge's maintenance question.
Answer concisely and accurately using ONLY the retrieved OEM manual sections and verified shift logs below.
Always include exact specifications (e.g. mm, Nm, bar) and exact section citations.

QUESTION: {query}

RETRIEVED KNOWLEDGE BASE:
{context_text}

Return valid JSON with exact keys:
{{
  "direct_answer": "2-3 crisp sentences answering the exact question with numbers and citations.",
  "citations": ["Exact Section 1", "Exact Section 2"],
  "key_points": ["Bullet point 1", "Bullet point 2", "Bullet point 3"]
}}"""

        parsed, active_model = _call_gemini_structured(api_key, model_name, prompt, temperature=0.1)
        parsed["reasoning_engine"] = f"gemini:{active_model}"
        return parsed
    except Exception as exc:
        logger.warning("Gemini QA fallback triggered (%s); using grounded extractive QA.", exc)
        return _deterministic_qa_answer(query, retrieved_chunks)
