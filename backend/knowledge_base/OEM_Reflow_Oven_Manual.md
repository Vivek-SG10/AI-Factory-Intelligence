# OEM Reflow-Oven & SMT Line-01 — Quality & Process Maintenance Manual

**Equipment Family:** SMT Stencil Printer & Convection Reflow Line (`Line-01`, `SMT-Line-01`)
**Applicable SKUs:** `PCB-CTRL-V3`, `PCB-IOT-M1`
**Document ID:** `OEM-SMT-RO-REV3`

---

## Section 2.0: Thermal & Electrical Lockout Safety
1. Initiate oven cool-down mode until all heating zones drop below `45 deg C`.
2. Engage LOTO on main 3-phase breaker before opening hood latches or adjusting conveyor rails.

---

## Section 6.3: Solder Bridges, Trace Scratches & Stencil Drift Troubleshooting
**Symptom Pattern:** Fine solder bridges across 0.5 mm pitch IC pins, scraped solder-mask (`Hairline Scratch`) near board edges, or recurring skewed paste deposits across consecutive PCB serials.

**Root Causes:**
- Stencil under-wipe solvent depletion or clogged wiper paper causing paste smearing and solder bridges.
- Conveyor edge-guide rail pinch or warped rail support scratching PCB solder mask during transfer.
- Reflow zone 3/4 peak thermal drift (`> 252 deg C` or conveyor speed variation) causing cold joints or tombstoning.

**Standard Step-by-Step Repair Procedure (SOP-SMT-06):**
1. **Engage LOTO / Cool-Down Interlock** before accessing stencil carriage or reflow rail guides.
2. **Inspect & Clean Stencil Underside:** Replenish isopropyl wipe roll, perform ultrasonic aperture check on fine-pitch pads, and recalibrate fiducial camera offset (`<= 0.02 mm`).
3. **Adjust Conveyor Edge-Guide Clearance:** Measure rail parallelism with board width gauge (`+0.3 mm` clearance) and smooth any burrs on transfer fingers causing trace scratches.
4. **Thermal Profile & AOI Verification:** Run 3 bare/populated verification boards through inspection camera; confirm zero bridges, clean QR/serial OCR readability, and zero trace scratches.
