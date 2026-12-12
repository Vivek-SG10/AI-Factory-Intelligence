# OEM Reflow-Oven & SMT Line-04 — Quality & PCB AOI Maintenance Manual

**Equipment Family:** SMT Stencil Printer, Reflow Oven, PCB Fabrication & AOI Line (`SMT Line-04`, `Line-01`)
**Applicable SKUs:** `CTRL-BRD-V3`, `PCB-CTRL-V3`, `PCB-IOT-M1` (`Batch PCB-712`)
**Document ID:** `OEM-SMT-RO-REV4`

---

## Section 2.0: Thermal, ESD & Electrical Lockout Safety
1. Don calibrated ESD wrist strap (`< 10 MOhm`) and initiate oven cool-down mode until all heating zones drop below `45 deg C`.
2. Engage Lockout/Tagout (LOTO) on the main 3-phase breaker before opening stencil hood latches, drill heads, router guards, or etching manifolds.

---

## Section 3.1: Short / Solder Bridge — Stencil Aperture Paste Bleed & Reflow Profile
**Defect Class:** `Short` (`short` / `Solder / Copper Short Bridge`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Unwanted solder or conductive copper bridges spanning adjacent 0.5 mm pitch IC pads or parallel traces causing inter-net short circuits under AOI.

**Root Causes:**
- Stencil aperture solder paste bleed or depleted isopropyl under-wipe solvent smearing excess paste across fine-pitch pads.
- Convection reflow zone 3/4 thermal soak overshoot (`> 252 deg C` peak or steep ramp `> 3 deg C/sec`) triggering solder slump before flux outgassing.
- Under-etched residual copper bridge left between adjacent PCB traces during inner-layer copper development.

**Standard Step-by-Step Repair Procedure (SOP-SMT-31):**
1. **Verify ESD Wrist-Strap Grounding & Engage Lockout/Tagout (LOTO)** on `SMT Line-04` stencil carriage and reflow heater main breaker (wait for `< 45 deg C` cool-down).
2. **Inspect & Clean Stencil Apertures:** Replace dry under-wipe roll, flush ultrasonic stencil foil, and inspect squeegee blade pressure (`6.5 kg` nominal) to eliminate paste bleed.
3. **Recalibrate Reflow Thermal Profile:** Re-verify thermocouple soak zone (`150–185 deg C` for 90s) and peak zone (`242 deg C` +/- 3 deg C) on golden profiler board.
4. **AOI Verification Run:** Pass 3 `CTRL-BRD-V3` boards (`Batch PCB-712`) under AOI camera; confirm 0 `Short` / solder bridge detections.

---

## Section 3.2: Open Circuit — Copper Etching Over-Exposure & Trace Break
**Defect Class:** `Open Circuit` (`open_circuit` / `Open Trace / Circuit Break`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Discontinuous copper conductive trace or hairline etching break interrupting electrical signal continuity across a board net.

**Root Causes:**
- Copper etching over-exposure or excessive conveyer dwell time inside cupric chloride (`CuCl2`) chamber over-eating thin signal traces (`<= 6 mil`).
- Micro-scratch or dust pinhole in UV dry-film photoresist mask prior to chemical etching bath.
- Mechanical flex/handling stress cracking unsupported surface traces prior to reflow.

**Standard Step-by-Step Repair Procedure (SOP-SMT-32):**
1. **Verify ESD Grounding & Engage Lockout/Tagout (LOTO)** on `SMT Line-04` chemical etching conveyor drive and UV exposure shutter interlock.
2. **Audit Etch Conveyor Speed & Exposure Timer:** Restore conveyor dwell speed (`2.4 m/min` spec) and inspect UV phototool film mask for scratches causing open trace breaks.
3. **Quarantine Over-Etched Lots:** Pull current panels from `Batch PCB-712` for flying-probe open-net continuity verification.
4. **AOI & Continuity Confirmation:** Inspect 3 freshly etched `CTRL-BRD-V3` boards under AOI; confirm 0 `Open Circuit` breaks.

---

## Section 3.3: Missing Hole — CNC PCB Drill Bit Breakage & Optical Sensor Fault
**Defect Class:** `Missing Hole` (`missing_hole` / `Missing Via / Drill Hole`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Un-drilled via or through-hole component pad on FR4 board laminate detected during golden-template AOI comparison.

**Root Causes:**
- Fractured `0.3 mm–0.8 mm` carbide CNC PCB micro-drill bit while optical broken-tool laser sensor failed to trigger machine pause.
- Exceeded carbide drill hit-count limit (`> 1,500 hits`) causing flutes to snap mid-cycle in fiberglass weave.
- ER-11 high-speed spindle collet slippage preventing drill plunge to full PCB stack depth.

**Standard Step-by-Step Repair Procedure (SOP-SMT-33):**
1. **Verify ESD Controls & Engage Lockout/Tagout (LOTO)** on the CNC PCB drilling spindle servo drive and air bearing supply before opening the spindle guard.
2. **Replace Broken Micro-Drill & Clean Collet:** Extract snapped bit fragments, clean ER-11 taper collet, and load fresh carbide drill bit within 1,500-hit life window.
3. **Calibrate Broken-Tool Optical Sensor:** Test laser interruption sensor interlock so any snapped bit halts Z-axis feed before indexing next panel.
4. **AOI Golden-Template Verification:** Drill 1 verification coupon of `CTRL-BRD-V3` and inspect under `SMT Line-04` AOI; confirm 100% hole completeness (`0 Missing Hole`).

---

## Section 3.4: Mouse Bite — Depaneling Router Bit Wear & Chatter
**Defect Class:** `Mouse Bite` (`mouse_bite` / `Board Edge Mouse Bite`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Jagged scalloped notches along trace edges or rough irregular nibbles left on PCB perimeter after V-score/tab routing.

**Root Causes:**
- Dull diamond-cut depaneling router bit creating radial chatter and tearing trace edges near breakout tabs.
- Misaligned breakaway tab offset or vacuum hold-down pressure loss allowing PCB panel vibration during routing.
- Aggressive developer spray impinging unevenly along trace copper edges.

**Standard Step-by-Step Repair Procedure (SOP-SMT-34):**
1. **Verify ESD Wrist-Strap & Engage Lockout/Tagout (LOTO)** on PCB depaneling router spindle and dust-extraction interlock.
2. **Swap Worn Router Bit & Check Spindle Runout:** Install fresh 2.0 mm diamond-cut router bit and verify collet TIR `< 0.015 mm`.
3. **Inspect Hold-Down Fixture Pins:** Tighten panel alignment dowel pins and check vacuum table seal (`-65 kPa` minimum) to stop routing chatter.
4. **Inspect Board Perimeter Under AOI:** Run 3 `CTRL-BRD-V3` panels; confirm crisp trace edges and 0 `Mouse Bite` flags.

---

## Section 3.5: Copper Trace Spur — Etchant Tank Chemistry Drift
**Defect Class:** `Spur` (`spur` / `Copper Trace Spur`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Fine unwanted jagged copper whisker or protrusion extending radially from a circuit trace edge, risking inter-trace arc or creepage failure.

**Root Causes:**
- Etchant tank chemistry drift (`CuCl2` Specific Gravity outside `1.28–1.32` or ORP dropping below `500 mV`) causing sluggish uneven copper dissolution.
- Exhausted photoresist developer leaving microscopic ragged film fingers shielding edge copper from etchant spray.
- Partially clogged spray nozzle fan reducing hydraulic impingement at trace sidewalls.

**Standard Step-by-Step Repair Procedure (SOP-SMT-35):**
1. **Verify ESD Grounding, Chemical PPE & Engage Lockout/Tagout (LOTO)** on `SMT Line-04` etching recirculation pump before sampling chemical tank.
2. **Rebalance Etchant Tank Chemistry:** Titrate HCl/oxidizer feed to restore ORP `520–560 mV` and Specific Gravity `1.30`, and clear plugged spray manifold nozzles (`1.8 bar`).
3. **Check Developer Dwell & Temperature:** Hold carbonate developer bath at `30 deg C +/- 1 deg C` so dry-film sidewalls develop cleanly.
4. **AOI Edge Sharpness Audit:** Inspect 3 `CTRL-BRD-V3` boards on `SMT Line-04`; confirm smooth trace edges with 0 `Spur` protrusions.

---

## Section 3.6: Spurious Copper — Etchant Chemistry Drift & Photoresist Residue
**Defect Class:** `Spurious Copper` (`spurious_copper` / `Spurious Copper Residue`) — `SMT Line-04`, `CTRL-BRD-V3`, `PCB-712`
**Symptom Pattern:** Isolated stray copper islands or residual foil flecks stranded on bare FR4 solder-mask regions between circuit nets.

**Root Causes:**
- Etchant tank chemistry drift combined with airborne dust particulates sticking onto dry-film photoresist before UV exposure.
- Incomplete copper bath regeneration causing localized etch stall in wide ground-clearance areas.
- Contaminated rinse water leaving residual photoresist scum shielding tiny copper spots during etching.

**Standard Step-by-Step Repair Procedure (SOP-SMT-36):**
1. **Verify ESD Protection, PPE & Engage Lockout/Tagout (LOTO)** on UV exposure room drive and chemical etch manifold prior to maintenance.
2. **Restore Etchant Chemistry & Clean UV Mylar Frame:** Rebalance `CuCl2` ORP (`> 500 mV`), clean cleanroom air-knife ionizers, and wipe UV exposure glass with IPA.
3. **Flush Final Spray Rinse Filter:** Replace 5-micron rinse cartridge to prevent photoresist scum redeposition on bare laminate.
4. **Verify Clean Laminate Under AOI:** Inspect 3 `CTRL-BRD-V3` boards (`Batch PCB-712`); confirm 0 `Spurious Copper` islands.

---

## Section 6.3: Legacy SMT Stencil & Conveyor Alignment Baseline
**Symptom Pattern:** Stencil under-wipe solvent depletion or conveyor edge-guide rail pinch on legacy `Line-01` (`PCB-CTRL-V3`) runs (`#WO-116`).
1. **Engage LOTO / Cool-Down Interlock** before opening hood latches.
2. **Replenish IPA under-wipe roll** and check `+0.3 mm` rail parallelism clearance.
3. **Verify 3 test boards** cleanly with 0 defects.
