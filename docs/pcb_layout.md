# Phase 5 — PCB Layout (Rev 0.2)

## Rev 0.2 changes (after layout review 1, docs/layout_review.md)

| Change | Detail |
|---|---|
| Board | **83 × 74 mm**. Everything below the buck band moved down by 9 mm to make room for proper buck cells |
| Buck cells | [`scripts/power_layout.py`](../scripts/power_layout.py), following TI LMR51430 fig. 9-10. The IC sits at rot 0 (GND/SW/VIN on the left).<br>• Inductor on the SW pin (~0.6 mm of SW copper).<br>• 100 nF HF cap + 2 × 4.7 µF directly below the IC (VIN pad left, GND pad right).<br>• GND trace under the IC body between the pad rows.<br>• Bootstrap cap top-right, its SW return on top.<br>• FB divider at the FB pin; VOUT sense taken at the output-cap plane and run along the cell edge.<br>• Local VIN / VOUT copper zones (priority 2), GND stitching vias.<br>• **B.Cu keep-out (no tracks) under the whole hot loop** |
| Locked copper | All cell tracks/vias/zones are locked and exported to Freerouting as `(type fix)` |
| Driver | C34 (100 nF) moved next to the VM pin; B.Cu keep-out under the DRV8876 |
| GND pour | SMD pads connect solid; thermal spokes on THT pads only (removes the 26 "starved thermal" errors) |
| GND stitching | `route_pcb.py stitch_gnd()`: 4 mm grid of vias wherever both layers carry GND pour, plus one via into every isolated top-layer GND island |
| Edge band | 0.5 mm "no tracks / no vias" ring along the board edge |
| Rules | HighCurrent floor 0.3 mm. Current-carrying paths are checked ≥ 0.5 mm by `review_pcb.py`. HighCurrent clearance 0.25 mm (IPC-2221B B2 for 16–30 V is 0.1 mm). Rationale is in the `.kicad_dru` header |

# Phase 5 — PCB Layout (Rev 0.1, superseded where Rev 0.2 says otherwise)

Status: **PLACEMENT DONE, WAITING FOR USER APPROVAL. Routing has not started.**
PROTOTYPE / NOT RELEASED FOR FABRICATION.

* Generator: [`scripts/generate_pcb.py`](../scripts/generate_pcb.py). It needs KiCad's bundled Python.
* Board file: [`hardware/UAV_Actuator.kicad_pcb`](../hardware/UAV_Actuator.kicad_pcb)
* Placement images:
  * `outputs/renders/placement_top_3d.png`
  * `outputs/renders/placement_iso_3d.png`
  * `outputs/renders/placement_bottom_3d.png`
  * `outputs/renders/placement_top_fab.pdf` (assembly view with references)
  * `outputs/renders/placement_bottom_fab.pdf`

## 1. Board

| Item | Value | Reason |
|---|---|---|
| Size | **83 × 65 mm** rectangle | C-28: no size limit. Height is set by the DevKit (62.74 mm) |
| Layers / Cu / thickness | 2 layers, 1 oz, 1.6 mm | C-12 |
| Mounting holes | None this revision | C-28 (risk R-08: secure with foam tape or zip ties) |
| Min track / clearance / via | 0.2 mm / 0.2 mm / 0.6 mm pad, 0.3 mm drill | Common 2-layer fab capability (fab house T-10 still open) |
| GND | Pour on both layers (outline placed; filled at routing) | Continuous ground, short return paths |
| Antenna | Rule area `ANTENNA_NO_POUR` (no copper pour) at the DevKit antenna end, y < 9 mm. The DevKit top edge is flush with the board top edge, so the WROOM antenna overhangs the carrier | Antenna keep-out. Tracks to J1/J3 pins 1–3 are still allowed |

## 2. Placement rationale

```
 ┌───────────────────────────────────────────────┬───────────────────────────┐ y=0
 │ XT60 ─ F1 ─ Q1/U1 ─ D1 TVS ─ C3     LED column │ J1 row  (DevKit)   J3 row │
 │ (cable enters from the left edge)              │  antenna end ↑ (no pour)  │
 │ Buck#2 12 V (U4, L2, C17-19)  Buck#1 5 V (U2,L1)│                          │
 │ J7 motor ◄ DRV8876 + passives   logic U5–U9    │ J3 debug  (sockets 22.86) │
 │ J8 servo   encoder RCs         filters / ESD   │                           │
 │ J4 FC_UART  J5 FC_PWM  J6 ARM  J9 LIM  J10 LIM │  USB end ↓ (accessible)   │
 └───────────────────────────────────────────────┴───────────────────────────┘ y=65
 x=0                                            x≈55                        x=83
```

* **Power flows left to right, then down:** XT60 → fuse → ideal diode → TVS → bulk cap on the top edge. Both bucks sit directly below. Each buck's high-di/dt loop (input caps → VIN → GND) is kept within about 5 mm of its IC.
* **Motor loop isolated:** DRV8876 and J7 sit in the left-middle area. VM comes from R14 directly above. Motor current never passes under the logic area or the DevKit.
* **Sensitive signals:** the FC, ARM and limit inputs enter on the bottom edge, pass through the ESD row and RC filters, then reach the logic ICs. They run away from the switch nodes (SW1/SW2) and the motor outputs.
* **Connectors:** all latching GH and SH connectors open toward a board edge (bottom or left). The XT60 cable enters from the left edge.
* **Maintenance:** nothing is placed under the DevKit, so it can be unplugged and probed. The test points (TP1–TP23) are on the **bottom side** under their nets, so probing does not interfere with the top side.
* **LEDs** sit in one column next to the DevKit, all visible: PWR, 5V, ARMED, STATUS, FW-FAULT, DRV-FAULT.
* **Pin 1 / polarity:** footprint silk pin-1 markers plus the XT60 "+/−" marks. Connector function labels go on silk at routing.

## 3. Net classes and trace widths

IPC-2221, external layer, 1 oz (35 µm = 1.378 mil), ΔT = 10 °C. The formula is I = 0.048 · ΔT^0.44 · A^0.725, with A in mil².

| Width | Area (mil²) | I @ ΔT 10 °C | I @ ΔT 20 °C |
|---|---|---|---|
| 0.25 mm | 13.6 | 0.88 A | 1.19 A |
| 0.5 mm | 27.1 | 1.45 A | 1.97 A |
| 0.6 mm | 32.5 | 1.65 A | 2.24 A |
| 1.0 mm | 54.3 | 2.39 A | 3.25 A |
| 1.2 mm | 65.1 | 2.73 A | 3.71 A |

| Class | Nets | Width (min by DRU) | Worst current | Margin |
|---|---|---|---|---|
| HighCurrent | VBAT_RAW/FUSED/PROT, SW1, SW2, V_ACT, V_SERVO, VM | 1.2 mm (≥ 1.0) | 1.8 A battery (servo variant); V_ACT 2.5 A servo stall | ≥ 1.5× at 10 °C / 1.5× at 20 °C. Pours are used where possible |
| Motor | MOT_OUT1/2 | 0.6 mm (≥ 0.5) | 0.80 A (ITRIP) | 2× |
| Power | 5V_LOGIC, 5V_DEVKIT, +3V3, ENC_VCC | 0.5 mm (≥ 0.4) | 0.6 A | 2.4× |
| GND | GND (where not poured) | 0.5 mm | — | Pour on both layers |
| Default | Signals | 0.25 mm | < 10 mA | — |

Custom rules ([`hardware/UAV_Actuator.kicad_dru`](../hardware/UAV_Actuator.kicad_dru)):
* Minimum width per class.
* 0.3 mm clearance from HighCurrent tracks to other nets.
* No vias on switch nodes.
* One documented exception: the CSD18543Q3A internal gate–source pad gap is 0.14 mm by package design.

## 4. DRC at placement stage (2026-12-02)

Command: `kicad-cli pcb drc --schematic-parity --severity-all` (via `scripts/drc_summary.py`).

| Category | Count | Status |
|---|---|---|
| Courtyard overlaps, shorts, clearance, drill | **0** | OK |
| Schematic parity | **0** | OK. Footprints are linked to symbols by deterministic UUID; nets come from the KiCad netlist |
| Unconnected items | 294 | **Expected: not routed yet** |
| Silkscreen warnings (overlap / over copper / edge) | 38 | Cleaned up during routing (reference positions) |

Fix applied during placement: the DRV8876 footprint was switched to the variant **without** built-in 0.2 mm vias. Thermal vias (0.3 mm drill, per TI SLVSDS7B fig. 19) will be added during routing.

## 5. Routing flow (Phase 5b)

| Item | Value |
|---|---|
| Autorouter | **Freerouting v2.6.0** (official GitHub release `freerouting-2.6.0.jar`, 66,225,929 bytes, SHA-256 `A2929FE37767A71D119F52AC99A1615A9AA2B0538742FA514DDAFD72A7785729`). Downloaded with user approval into `tools/` (git-ignored). Runs on Java 25 (installed by the user) |
| Script | [`scripts/route_pcb.py`](../scripts/route_pcb.py), run with KiCad's Python |
| DRV8876 thermal vias | 12 × 0.3 mm drill / 0.6 mm vias at 1.0 × 1.2 mm pitch under the exposed pad (TI SLVSDS7B fig. 19 uses 0.3 mm drill on a 1.2 mm grid) |
| Routing widths (DSN) | HighCurrent 0.5 / Motor 0.5 / Power 0.4 / GND 0.4 / signals 0.25 mm. These are narrow enough to reach the 0.65 mm-pitch DRV8876 pins and the SOT-23 pins |
| Post-widening | Each power track is tried at its target width (1.2 / 0.6 / 0.5 mm). DRC-guided step-back (1.0 → 0.8 → 0.6) only where clearance forces it |
| GND | Planes on both layers. Freerouting connects GND pads to the planes with vias |
| Manual review | Power, GND, motor and sensitive nets are reviewed after autorouting (section 6). A clean DRC alone is not accepted as proof of a correct layout |

## 6. Open points for routing / review

1. The XT60, NANO2 fuse and SRP7028A have no 3D models in the KiCad library. The 3D render shows pads only for these parts.
2. Socket height for J2 (clearance under the DevKit) depends on the socket part chosen (design_review B-list).
3. Ground strategy: one solid GND. The motor return goes J7 → DRV PGND → pour → C17–C19 / input caps, kept on the left side, away from the FC GND pin (R-04).
