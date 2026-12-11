# OEM Press-M2 Hydraulic Stamping & Sheet Feed Press — Maintenance Manual

**Equipment Family:** Hydraulic Forming & Stamping Press (`Press Line-02`, `Press Line-01`)
**Applicable SKUs:** `AL-PLATE-44`, `AL-HOUSING-12`, `ST-BRACKET-09`
**Document ID:** `OEM-PRESS-M2-REV4`

---

## Section 2.1: Mandatory Lockout / Tagout (LOTO) Pre-Service Protocol
Before opening any machine safety interlock, feed guard, or guide roller housing on Press-M2:
1. Switch main hydraulic control selector to `STOP / ISOLATE` and depressurize accumulator line to `0 bar` (verify pressure gauge reads zero).
2. Turn the main electrical disconnect breaker to `OFF` and attach personal padlock + red Lockout/Tagout tag (`LOTO-TAG`).
3. Verify zero stored mechanical energy by testing `START` jog button—confirm ram remains stationary.
4. Wear cut-resistant gloves and eye protection before touching guide rollers or stamping dies.

---

## Section 4.2: Guide Roller Alignment & Longitudinal Hairline Scratch Troubleshooting
**Symptom Pattern:** Longitudinal hairline scratches (0.1–0.4 mm width, linear streak along feed axis) on stamped aluminum or alloy plates (especially `AL-PLATE-44`). Often escalates steadily across continuous shifts as aluminum oxide or metal burrs accumulate on upper guide rollers.

**Root Causes:**
- Upper Guide Roller B misalignment causing asymmetric drag along sheet feed path.
- Trapped metal burr, sheared aluminum sliver, or hardened lubricant residue embedded on roller contact face.
- Guide clearance drift exceeding `0.15 mm +/- 0.02 mm` specification due to clamp bolt vibration.

**Standard Step-by-Step Repair Procedure (SOP-M2-04):**
1. **Engage Lockout/Tagout (LOTO)** on Press Line-02 before opening the feed guard or touching roller assemblies.
2. **Inspect & Clean Guide Roller B:** Rotate Roller B manually by hand; wipe contact track with lint-free solvent cloth and remove any trapped metal burrs or embedded aluminum shavings using a brass brush (never steel wire on aluminum-contact rollers). Check bearing radial play (< `0.05 mm`).
3. **Re-Shim Guide Clearance to 0.15 mm Spec:** Loosen Roller B mounting locknuts, insert a calibrated `0.15 mm` feeler gauge between upper guide rail and datum block, torque locknuts evenly to `32 Nm`, and confirm smooth roller rotation.
4. **Post-Repair Verification Run:** Clear LOTO, run `5` verification plates (`AL-PLATE-44`) under live `CAM-01` optical inspection, and confirm `0` hairline scratch detections before resuming normal shift production.

---

## Section 5.1: Die Edge Burrs & Edge Chipping Inspection
**Symptom Pattern:** Raised edge burrs (`Surface Burr`) along punched perimeter holes or sheared outer corners.
**Root Cause:** Punch-to-die clearance wear or dull cutting land after >40,000 stroke cycles.
**Repair Procedure (SOP-M2-09):**
1. Engage LOTO and raise upper platen to top dead center with safety blocks engaged.
2. Inspect punch cutting edge with 10x magnifier for micro-chipping.
3. Hone or replace punch insert; verify uniform `8%` sheet-thickness die clearance around all four quadrants.
4. Run 5 verification units and verify burr-free perimeter on vision console.
