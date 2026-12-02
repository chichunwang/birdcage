# Phase 3 — Schematic Design (Rev 0.2, 2026-12-02)

## Rev 0.2: readable, wired schematic (user request: "draw real wires, fewer labels")

* Symbols are hand-placed in circuit order per block ([`scripts/schematic_layout.py`](../scripts/schematic_layout.py)): power flows left→right, pull-ups above, pull-downs/decoupling below.
* An orthogonal maze router in `generate_schematic.py` draws the wires inside each block:
  * no crossings of other nets
  * bend penalty
  * pin exit rays reserved
  * junction dots at T points
  * iterative re-ordering until every group routes (current result: **0 label fallbacks**)
* GND and +3V3 use power symbols on every pin. The other rails (VBAT_PROT, 5V_LOGIC, 5V_DEVKIT, V_ACT, VM) are wired inside each block and carry **one** power symbol per block.
* Net labels remain only:
  * for signals that leave a block (for example DevKit GPIOs ↔ driver)
  * as net names on connector, switch-node and motor-output wires
* The DRV8876 project symbol pins were re-arranged for drawing clarity: VM/VCP/CPH/CPL on top, outputs on the right. **Pin numbers are unchanged** (TI SLVSDS7B).
* Verification (`scripts/validate.py`): ERC 0. The netlist **connectivity** is compared pin by pin with design.py: every design net must be exactly one KiCad net with no extra pins. Block-local nets without a label get KiCad auto-names (`Net-(...)`); this is allowed and checked.
* Visual review: `scripts/render_crops.py` renders each block to `outputs/renders/sch_<block>.png`.

> **PROTOTYPE / NOT RELEASED FOR FABRICATION.** Items marked **[verify]** still need a datasheet check.

* Source of truth: [`scripts/design.py`](../scripts/design.py), which lists every pin → net.
* Generated schematic: [`hardware/UAV_Actuator.kicad_sch`](../hardware/UAV_Actuator.kicad_sch), A2, blocks A–H.
* Regenerate with:
  1. `python scripts/generate_library.py`
  2. `python scripts/generate_schematic.py`
  3. `python scripts/validate.py`

Inputs: the user decisions C-15 to C-28 and the proposals P-14 to P-16 approved on 2026-12-02 (motor: Pololu 12 V HPCB 30:1 with encoder).

## A. Power input & protection

```
XT60 (J1) ─ F1 5 A ─ VBAT_FUSED ─ Q1 CSD18543Q3A (S→D) ─ VBAT_PROT ─┬─ D1 TVS2200 ─ GND
                         └ U1 LM74700 (ANODE/EN)      (CATHODE) ┘   ├─ C3 47 µF/35 V + C4 4.7 µF
                                                                    ├─ D2 PWR LED (10 k)
                                                                    └─ R2/R3 100 k/12 k → VBAT_SENSE
```

| Item | Decision | Calculation / source |
|---|---|---|
| XT60 polarity | J1 pin 1 = **GND**, pin 2 = **VBAT+** | The KiCad footprint `AMASS_XT60PW-M` puts pad 1 next to the "−" silk mark and pad 2 next to "+" (read from the .kicad_mod) |
| Fuse F1 | 5 A fast-acting, 32 VDC, 1206 (Eaton TR-3216FF5-R **[verify]**) | Worst-case input 1.8 A (servo variant) or 1.2 A (DC variant) → 2.8× margin |
| Reverse polarity | LM74700-Q1 ideal-diode controller + CSD18543Q3A (60 V, 8.1 mΩ) | LM74700 ANODE ±65 V abs (SNOSD17G). The MOSFET VGS rating of ±20 V is above the 15 V minimum the controller requires. Vth is 2.0 V typ. At 1.2 A the loss is about 20 mV × 1.2 A ≈ 24 mW (regulated forward drop) |
| LM74700 caps | VCAP 100 nF (≥ 0.1 µF and ≥ 10 × Ciss); CIN 100 nF (≥ 22 nF); COUT ≥ 100 nF (C4 4.7 µF) | SNOSD17G §10.1.1.2.3 |
| EN | Tied to ANODE → always on | Datasheet: "can be connected to ANODE for always ON operation" |
| TVS D1 | TVS2200, after the FET (protected side) | VRWM 22 V > 17.4 V (4S LiHV full). VBR ≥ 24.6 V. Clamp ≈ 28 V at 40 A 8/20 µs. This is below LMR51430 VIN abs max (38 V) and DRV8876 VM abs max (40 V). It sits after the FET so a reversed battery does not forward-bias the TVS (IF max 500 mA) |
| Bulk | C3 47 µF/35 V aluminium (damps the battery-lead LC) + C4 4.7 µF/50 V X7R | 35 V > 28 V clamp |
| VBAT_SENSE | 100 k / 12 k → 17.4 V = 1.86 V; 28 V clamp = 3.0 V | ESP32-S3 ADC ATTEN3 effective range 0–2900 mV (datasheet v2.2 table 5-6) |

## B. Logic power — 5V_LOGIC → DevKit

| Item | Value | Calculation / source |
|---|---|---|
| U2 | LMR51430XFDDCR (500 kHz, FPWM) | SLUSEF4A |
| Feedback | R4 = 100 k, R5 = 13.7 k | Vout = 0.6 × (1 + 100/13.7) = **4.98 V** (TI table 9-1 values for 5 V) |
| Inductor L1 | 6.8 µH, Bourns SRP7028A-6R8M (Isat 8 A, Irms 4.5 A **[verify rev]**) | TI table 9-1 (5 V / 500 kHz = 6.8 µH). Isat 8 A > HS current limit max 6.68 A. ΔiL at 17.4 V = 5 × 12.4 / (17.4 × 6.8 µ × 500 k) = **1.05 A p-p** |
| COUT | 2 × 22 µF / 25 V X7R 1210 | TI table 9-1 |
| CIN | 2 × 4.7 µF / 50 V X7R + 100 nF | Datasheet §9.2.2.6 (rating ≈ 2 × VIN max) |
| CBOOT | 100 nF X7R (≥ 16 V) | §9.2.2.7 |
| UVLO | R6 = 634 k, R7 = 100 k → rising 1.227 × 7.34 = **9.0 V**, falling 1.08 × 7.34 ≈ **7.9 V** | Eq. 15. Prevents running from a wrong or empty pack |
| Back-feed block | U3 LM66100 (1.5 A, 79 mΩ), CE tied to VOUT | With USB plugged in, the DevKit VCC_5V (USB through 1N5819) is higher than VIN, so U3 turns off and the buck is not back-fed. Drop at 0.6 A ≈ 50 mV → DevKit 5V ≈ 4.93 V |
| Load | DevKit ≤ 0.5 A (ESP32-S3 Wi-Fi TX peak 340 mA at 3.3 V, datasheet table 5-7) | LMR51430 3 A rating is ample |

## C. Actuator power — V_ACT 12 V, enabled by ARM

| Item | Value | Calculation / source |
|---|---|---|
| U4 | LMR51430XFDDCR, **EN = ARM** (3.3 V logic > 1.36 V max EN threshold) | ARM removed → V_ACT off → motor and servo unpowered (second hardware cut-off) |
| Feedback | R9 = 100 k, R10 = 5.23 k → **12.07 V** | TI table 9-1 (12 V) |
| Inductor L2 | 6.8 µH SRP7028A-6R8M (same part as L1) | ΔiL = 12 × 5.4 / (17.4 × 6.8 µ × 500 k) = 1.10 A p-p. K_IND = 0.37 of 3 A, inside the 0.2–0.6 window (eq. 11). TI's table suggests 12 µH; 6.8 µH is used to keep one BOM line and Isat 8 A |
| COUT | 3 × 22 µF / 25 V X7R 1210 | TI table 9-1 |
| Dropout | At 12.0 V in, V_ACT ≈ 11.7 V (98 % max duty) | Acceptable for the motor |
| VM select | R14 0 Ω (V_ACT → VM) **fitted**; R15 0 Ω (VBAT_PROT → VM) **DNP** | Fit only one. validate.py enforces this |
| Servo link | R16 0 Ω V_ACT → V_SERVO **DNP** | **Servo variant:** R10 = 11.0 k (V_ACT = 6.05 V) and fit R16 |
| ARMED LED | D4 amber from V_ACT (10 k ≈ 1 mA) | Lit = actuator power present |

## D. ESP32-S3-DevKitC-1 carrier

* Project-local symbol `UAV_Actuator:ESP32-S3-DevKitC-1`. Pins 1–22 = J1-1…22, pins 23–44 = J3-1…22. Every pin name was checked against the Espressif v1.1 header tables.
* Project-local footprint `ESP32-S3-DevKitC-1_Socket`: two 1×22 rows, 2.54 mm pitch, 22.86 mm apart. Pin 1 of each row is at the antenna end. The fab layer shows the DevKit outline.
* Power: 5V_DEVKIT → J1-21. The DevKit LDO (SGM2212) makes +3V3 (J1-1/2), which feeds only light 3.3 V loads (< 30 mA).
* Unused / forbidden pins left NC:
  * GPIO0, 3, 45, 46 — strapping (datasheet table 3-1)
  * GPIO19/20 — USB
  * GPIO35–37 — octal PSRAM on N16R8
  * GPIO38/48 — on-board RGB LED
* GPIO43/44 (UART0) are on test points only.
* Power-up glitch table: the ESP32-S3 datasheet v2.2 contains no glitch table. Motor safety therefore does not rely on GPIO state at power-up (see F).

## E. Flight-controller interface (Pixhawk 6C Mini)

| Signal | Path | Reason |
|---|---|---|
| FC TX → ESP RX | J4-2 → ESD → 220 Ω → 100 k pull-up → **74LVC1G17** → GPIO18 | Input tolerates 5.5 V, Ioff protects an unpowered board, Schmitt input. Pull-up keeps UART idle-high when unplugged |
| ESP TX → FC RX | GPIO17 → **1 k** → ESD → J4-3 | 3.3 V matches the FC. The 1 k limits back-powering an unpowered FC pin to < 3 mA |
| FC PWM → ESP | J5-1 → ESD → 220 Ω → 100 k pull-down → **74LVC1G17** → GPIO9 | Works with 3.3 V or 5 V (MAIN mod). No pulse means low means no command |
| FC +5 V (TELEM pin 1), FC VDD_SERVO | **Not connected** | P-09: never parallel supplies |

## F. Hardware ARM & enable logic

```
3V3 ─1k─ J6-1 ═ airframe switch ═ J6-2 ─10k─┬─100k─GND   ┌──────────────── U4 EN (V_ACT on/off)
                                            └─100n─GND   │
                                          74LVC1G17 ─ ARM ┼─ 1k ─ GPIO13 (read-back)
                                                          ├─ U8 AND(ARM, GPIO6 EN_REQ) ─10k─┬─ DRV nSLEEP
                                                          │                       10n + 100k┘
                                                          └─ U9 AND(ARM, GPIO10) ─220─ servo signal
```

| Failure / state | Result (hardware only) |
|---|---|
| Switch open, wire broken, J6 unplugged | ARM = 0 → V_ACT off, nSLEEP = 0, servo signal = 0 |
| DevKit removed / 3V3 absent | ARM pulled low (R27), gates unpowered, nSLEEP pulled low (R31) |
| ESP32 reset / boot / GPIO floating | EN_REQ (R29), SERVO_PWM (R32), MOT_EN/PH (R33/R34 + IC internal) all pulled low |
| µs glitch on EN_REQ | 10 k / 10 nF (0.1 ms) filter + DRV8876 tWAKE 1 ms |
| Short of the ARM wire to GND | R24 limits the current to 3.3 mA |

## G. DC motor driver DRV8876 (pins checked against SLVSDS7B)

| Item | Value | Source / calculation |
|---|---|---|
| PMODE | GND → PH/EN mode (latched at power-up) | Table 3: EN = 0 → brake; nSLEEP = 0 → Hi-Z |
| IMODE | 62 k → quad level 3: cycle-by-cycle chopping, **OCP latched off** | Table 6 (R_QI3 57.6–66.4 k) |
| VREF | 10 k / 15.4 k from 3V3 → **2.00 V** | ≤ 3.6 V ROC |
| RIPROPI | 2.49 k → ITRIP = 2.00 / (2.49 k × 1000 µA/A) = **0.80 A** | Eq. 3. Motor stall at 12 V is 0.75 A (Pololu) |
| IPROPI → ADC | 1 k + 10 nF (τ = 10 µs) → GPIO1; 2.49 V = 1.0 A | ADC ATTEN3 range 2.9 V |
| nFAULT | 10 k pull-up + D12 red LED (1 k: 1.4 mA ≤ IOD 5 mA) → GPIO7 | Lights without firmware |
| Charge pump | CPH–CPL 22 nF/50 V X7R, VCP–VM 100 nF/25 V X7R | Pin table |
| VM decoupling | 100 nF + 10 µF/50 V X7R near the IC; V_ACT bulk 66 µF | Pin table + §9 bulk |
| Thermal | 2-layer 1 oz, about 1.0 A RMS max (power_budget.md §4). Motor RMS ≤ 0.19 A (Pololu 25 % rule) → T_J ≈ 50 + 0.15 W × 60 ≈ 59 °C | Fig. 23 |
| Motor + encoder | J7 JST-SH 6-pin in Pololu order: 1 GND, 2 B, 3 A, 4 VCC, 5 M2, 6 M1 | Pololu #5211 page |
| Encoder | VCC = 3V3 via 22 Ω (Pololu range 2.7–18 V). A/B: 100 Ω + 1 nF. 10 k pull-ups DNP (encoder already pulls up to VCC) | 3.3 V outputs → GPIO15/16 (PCNT) |

## H. Servo option & limit switches

* Servo J8 (2.54 mm 3-pin, S / + / −): signal from U9 through 220 Ω. Power only when R16 is fitted (servo variant).
* Limit switches J9 / J10 (JST-GH 2-pin), NC microswitch to GND.
  * Front end: 10 k pull-up to 3V3 → 1 k / 100 nF (0.1 ms) → GPIO11 / 12, with ESD on the connector pin.
  * Open circuit or broken wire reads 1 = "limit reached" (fail-safe).

## External connector summary

| Ref | Type | Pin: signal (level, polarity) |
|---|---|---|
| J1 | XT60PW-M | 1: GND (−) · 2: VBAT+ 12.0–17.4 V |
| J4 | JST-GH 6 | 1: NC (FC +5 V) · 2: FC_TX in, 3.3 V · 3: FC_RX out, 3.3 V · 4: NC · 5: NC · 6: GND |
| J5 | JST-GH 3 | 1: FC_PWM in, 3.3 / 5 V · 2: NC (FC servo rail) · 3: GND |
| J6 | JST-GH 2 | 1: ARM_SRC 3.3 V via 1 k · 2: ARM_IN (switch closed = ARMED) |
| J7 | JST-SH 6 | 1: GND · 2: ENC_B · 3: ENC_A · 4: ENC_VCC 3.3 V · 5: M2 · 6: M1 (0–12 V, ≤ 0.8 A) |
| J8 | 2.54 mm 1×3 | 1: SERVO signal 3.3 V · 2: V_SERVO (servo variant only) · 3: GND |
| J9 / J10 | JST-GH 2 | 1: LIM input (NC switch to GND, 3.3 V pull-up) · 2: GND |
| J3 | 2.54 mm 1×6 | 1: 3V3 · 2: GPIO39 · 3: GPIO40 · 4: GPIO41 · 5: GPIO42 · 6: GND |

## Verification log (Phase 4, run 2026-12-02)

| Check | Command | Result |
|---|---|---|
| ERC | `kicad-cli sch erc --severity-all --exit-code-violations` | **0 violations**. No exclusions; no pin-type edits on official symbols |
| Netlist vs design | `scripts/validate.py` (exports the netlist and compares every pin) | **391 pin connections, 0 mismatches**, 97 nets, no single-node nets |
| Design rules | `scripts/validate.py` | One VM link only; servo link DNP at 12 V; FC power pins NC; forbidden GPIOs NC → pass |

Outputs:
* `outputs/reports/erc.rpt`, `erc.json`
* `outputs/reports/UAV_Actuator.net`
* `outputs/UAV_Actuator_schematic_PROTOTYPE.pdf`
* `outputs/assembly/UAV_Actuator_BOM_PROTOTYPE.csv`

ERC = 0 shows only that the schematic is internally consistent. It does not prove the design is correct; see design_review.md.
