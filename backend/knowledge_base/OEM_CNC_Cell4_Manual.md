# OEM CNC-Cell4 3-Axis Precision Machining Center — Service & Diagnostics Manual

**Equipment Family:** CNC Machining & Finishing Cell (`Line-03`, `CNC-Cell-04`)
**Applicable SKUs:** `AL-FLANGE-20`, `TI-COLLAR-08`, `AL-PLATE-44`
**Document ID:** `OEM-CNC-C4-REV2`

---

## Section 3.1: Mandatory Spindle & Axis Lockout Protocol
1. Command spindle stop (`M05`), retract Z-axis to home reference, and engage `EMERGENCY STOP` + main cabinet isolator lockout (`LOTO`).
2. Wait minimum `90 seconds` for spindle drawbar pressure bleed and servo drive capacitor discharge before opening enclosure doors.

---

## Section 3.4: Micro-Crack, Tool Chatter, Spindle Vibration & Feed-Rate Calibration
**Symptom Pattern:** Jagged micro-cracks near bore edges, stepped chatter ripples on machined flanges, or sharp stress-riser hairline fractures (`Micro-Crack`) concentrated on one machining fixture.

**Root Causes:**
- High-frequency spindle bearing vibration (`> 4.5 mm/s RMS`) or unbalanced collet chuck causing cyclical impact stress.
- Aggressive feed-rate drift or worn carbide end-mill cutting edge (flank wear > `0.25 mm`) inducing localized work-hardening and micro-cracking.
- Fixture clamping over-torque or loose dowel locating pin causing harmonic chatter during pass.

**Standard Step-by-Step Repair Procedure (SOP-CNC-14):**
1. **Engage LOTO** and verify spindle rotation is completely stopped before opening cell door.
2. **Inspect Spindle Bearing Vibration & Collet Runout:** Remove toolholder, clean ER collet taper with isopropyl wipe, inspect carbide flutes for edge chipping/flank wear, and replace insert if worn. Measure runout with dial test indicator (must be `< 0.01 mm`) and verify spindle vibration `< 3.0 mm/s RMS`.
3. **Feed-Rate Recalibration & Coolant Flow:** Recalibrate roughing/finishing feed rate down by `15%` (from `1,200 mm/min` to `1,020 mm/min`), verify pneumatic fixture clamp pressure (`6.0 bar +/- 0.2 bar`), and flush flood coolant nozzles to eliminate thermal micro-cracking.
4. **Trial Cut & Vision Check:** Execute dry single-block check, machine `3` test parts, and confirm `0` micro-crack alerts on inspection console before releasing cell to auto-cycle.
