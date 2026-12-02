# Layout Review 1 — Freerouting result (2026-12-02)

Board: `hardware/UAV_Actuator.kicad_pcb` after Freerouting v2.6.0 (40 passes, 17 min), imported **without** post-widening.
Data:
* `scripts/review_pcb.py` → `outputs/reports/layout_review.json`
* DRC → `outputs/reports/drc_routed_raw.json`
* Images (tracks shown without the zone fill):
  * `outputs/renders/pcb_review_full.png`
  * `outputs/renders/pcb_review_bucks.png`
  * `outputs/renders/pcb_review_driver.png`

**Verdict: NOT acceptable as is.** The board is connected (18 unconnected items remain), but the layout logic around the switching regulators, the motor driver and the ground plane does not meet basic power-layout practice.

## 1. Switching regulators (U2 5 V, U4 12 V) — what a buck layout must avoid

| Rule (TI LMR51430 layout guidance / general practice) | Measured | Status |
|---|---|---|
| Input caps (CIN) right at VIN/GND pins, so the hot loop VIN→HS FET→LS FET→GND→CIN is as small as possible (≤ 1–2 mm) | CIN→VIN 2.6–5.8 mm; CIN-GND→IC-GND 4.4–7.5 mm | ✗ loop too large |
| SW node: short, compact copper, inductor right at the SW pin; no other nets running along it | SW1 8.3 mm, SW2 9.3 mm; **VBAT_PROT runs 0.45 mm beside SW1 and SW2**; **ARM (enable signal) 0.97 mm from SW2** | ✗ |
| No signal traces on the layer under the switching loop (it must stay a solid GND return) | Under buck 1 on B.Cu: MOT_IPROPI_ADC **30.6 mm**, MOT_PH 22.5 mm, ARM 22.3 mm, VACT_SENSE 21.5 mm, … Under buck 2: ENC_A/B 50 mm, MOT_EN 18.8 mm | ✗ analog and control lines under the hot loops |
| FB trace short, taken at the output cap, routed away from SW and the inductor | FB1 9.8 mm / FB2 9.4 mm, 2.1 mm from the SW node | ⚠ too long |
| CB (bootstrap) loop short | 2.4 mm | ✓ |

## 2. Motor driver (U10 DRV8876)

| Item | Measured | Status |
|---|---|---|
| VM decoupling (C34 100 nF, C35 10 µF) next to the VM pin | 3.1 / 3.8 mm | ⚠ target ≤ 1.5 mm |
| VM path | 35.6 mm, 4 vias, 0.5 mm wide | ⚠ long, via-heavy |
| OUT1/OUT2 | 0.375–0.5 mm, 1–2 vias each | ⚠ target 0.6–0.8 mm, no vias |
| Copper under the driver (thermal pad heat spreading) | B.Cu under U10/J7 is crossed by MOT_EN, ENC_A/B, R19 net, … (≈ 170 mm of signal) | ✗ cuts the GND plane under the thermal pad |

## 3. Ground and power distribution

| Item | Measured | Status |
|---|---|---|
| GND plane continuity | Top pour 54 islands, bottom pour 20 islands. Bottom layer carries 1257 mm of signal traces | ✗ fragmented return paths |
| GND pads isolated | 14 GND items unconnected (pads or pour islands without a via) | ✗ |
| HighCurrent widths | All 0.5 mm; VBAT_FUSED/VBAT_PROT have 0.25 mm necks | ⚠ OK for the DC-motor variant (≤ 1.2 A, 0.5 mm ≈ 1.45 A at ΔT 10 °C); **not** OK for the servo variant (V_ACT up to 2.5 A) |
| Analog nets vs. switch nodes | ≥ 5.5 mm everywhere | ✓ |
| Other DRC | 2 tracks end short of a pad (U10 VM, U10 OUT2); 3 V_SERVO tracks too close to the board edge; 26 GND thermal-relief spokes starved | ✗ |
| Custom rule "0.3 mm around HighCurrent tracks" | 63 hits at 0.25–0.29 mm | Rule is stricter than needed. IPC-2221B B2 (external, uncoated, 16–30 V) requires 0.1 mm, so 0.25 mm gives ≥ 2.5× margin. Proposed: relax to 0.25 mm |

## 4. Fix plan (proposed, needs approval: it changes the approved placement locally)

1. **Placement refinements** (bucks and driver only):
   * Each buck: C8/C15 (100 nF) and one 4.7 µF at the VIN/GND pins (≤ 1.5 mm); the inductor at the SW pin (SW ≤ 3 mm); COUT right after the inductor, with its GND returning to the IC GND on top copper; FB divider next to the FB pin.
   * Driver: C34/C35 at the VM pin; charge-pump caps at their pins.
2. **Script-routed critical nets, locked before autorouting:**
   * buck hot loops, SW, CB, FB
   * VIN / VOUT short wide copper
   * VM and OUT1/OUT2 at 0.8 mm on top, no vias
   * VBAT_PROT / V_ACT trunks at 1.0–1.2 mm, or top-layer pours
3. **Keep-outs for the autorouter:**
   * no tracks on B.Cu under both bucks and under the driver (solid GND return / heat spreading)
   * no foreign nets within 1 mm of the SW nodes
4. **GND stitching:** multiple vias at every IC/CIN/COUT GND pad and the thermal pad, plus a perimeter stitch. SMD pads connect solidly to the pour (thermal relief only on THT).
5. **Re-run Freerouting for the remaining signals**, then repeat this review with the same metrics. Acceptance targets:
   * CIN loop ≤ 2 mm
   * 0 tracks under the hot loops
   * GND bottom pour = 1 region (outside the DevKit area)
   * HighCurrent ≥ 1.0 mm except pad necks
   * DRC clean
