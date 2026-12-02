# Component Selection

Status: **DRAFT — Phase 2.** Main ICs are checked against the manufacturer datasheets. Items marked **[verify]** still need a datasheet check before the schematic is frozen. Prices and stock are not yet checked (T-10, distributor).

## 1. DC Motor Driver Comparison

Sources: TI datasheets DRV8876 (SLVSDS7B, Nov 2019) and DRV8874 (SLVSF66A, Dec 2019), read directly. DRV8833 (SLVSAR1E) and DRV8870 (SLVSCY8B) from TI product pages and datasheet feature lists.

| Parameter | **DRV8876 (PWP)** | DRV8874 (PWP) | DRV8833 (PWP) | DRV8870 (DDA) |
|---|---|---|---|---|
| Operating VM | 4.5–37 V | 4.5–37 V | 2.7–10.8 V | 6.5–45 V |
| Abs max VM | 40 V | 40 V | 11.8 V | 50 V (product page) |
| Works on 4S directly (17.4 V)? | **Yes** | **Yes** | **No** (needs a motor pre-regulator) | Yes |
| Peak output current | 3.5 A (ROC "peak") | 6 A | 2 A per bridge | 3.6 A |
| Continuous current | Not specified as a number; thermally limited. **≈ 1.0 A RMS on our 2L/1 oz board** (see power_budget.md §4) | ≈ 1.8 A RMS (same method) | 1.5 A RMS per bridge (VM = 5 V, 25 °C, datasheet) | Not specified; thermally limited |
| RDS(on) HS + LS | 700 mΩ typ (350 + 350, max 420 each) | 200 mΩ typ (100 + 100) | 360 mΩ | 565 mΩ |
| RθJA (JEDEC) | 44.3 °C/W | 36.0 °C/W | — | — |
| Current regulation | ITRIP = VREF / (RIPROPI · AIPROPI), fixed off-time or cycle-by-cycle (IMODE) | Same | PWM current regulation with external sense resistor | VREF + external ISEN resistor |
| Current sense output | **IPROPI, 1000 µA/A** (±4 % at 0.5–2 A) | IPROPI, 450 µA/A | None | None (voltage across the sense resistor only) |
| OCP trip | 3.5 A min / 5.5 A typ | 6 A min / 10 A typ | Yes | Yes |
| Protection | UVLO (4.35 V falling), CPUV, OCP (retry or latch), TSD 160 °C min, nFAULT | Same | UVLO, OCP, TSD, nFAULT | UVLO, OCP, TSD, **no fault pin** |
| Logic levels | VIH 1.5 V min, VIL 0.8 V max, abs max 5.75 V → **3.3 V OK** | Same | **[verify]** | **[verify]** |
| Sleep / enable | nSLEEP (internal 100 kΩ pull-down), tWAKE 1 ms | Same | nSLEEP | No pin (both inputs low → sleep) |
| Safe default | EN/IN1, PH/IN2 internal 100 kΩ pull-downs; nSLEEP low → Hi-Z | Same | — | — |
| Control modes | PMODE: PH/EN, PWM, independent half-bridge | Same | IN/IN | IN/IN |
| PWM frequency | ≤ 100 kHz | ≤ 100 kHz | — | — |
| Package | HTSSOP-16 PowerPAD (5.0 × 4.4 mm) or VQFN-16 3 × 3 | HTSSOP-16 PowerPAD only | HTSSOP-16 / TSSOP-16 / WQFN-16 | HSOIC-8 PowerPAD |
| Hand assembly | Moderate (0.65 mm pitch + exposed pad; needs a hot-air or reflow paste stencil) | Same | Same | Easier (1.27 mm pitch) |
| KiCad symbol | **Not in official lib → project-local** | Not in official lib (same symbol, pin-compatible) | `Driver_Motor:DRV8833PWP` | `Driver_Motor:DRV8870DDA` |
| Cost / availability | **[verify]** (TI list price not shown on the product page) | **[verify]** | **[verify]** | **[verify]** |

### Decision (proposed): **DRV8876PWPR**, with a DRV8874PWPR drop-in option

* DRV8833 is rejected for 4S: its 10.8 V maximum would force a dedicated motor buck, and it has no IPROPI current telemetry.
* DRV8870 has no fault pin and no current-sense output. That is weaker for priority #1 (safety) and for testability.
* DRV8876 and DRV8874 are pin-to-pin compatible (same PWP pin table, verified in both datasheets). The PCB uses one footprint. Only RIPROPI, the VREF divider, and the fuse change if the motor needs more current.
* **Peak vs continuous:** the 3.5 A figure is a peak rating (ROC note: "Power dissipation and thermal limits must be observed"). The design uses ≈ 1.0 A RMS continuous for the DRV8876 on this board.

### DRV8876 PWP pinout (datasheet Pin Functions table, verified)

| Pin | Name | Type | Connection on this board |
|---|---|---|---|
| 1 | EN/IN1 | I | GPIO4 MOT_EN (PWM), 100 kΩ pull-down |
| 2 | PH/IN2 | I | GPIO5 MOT_PH, 100 kΩ pull-down |
| 3 | nSLEEP | I | AND(ARM, EN_REQ) through an RC filter, 100 kΩ pull-down |
| 4 | nFAULT | OD | 10 kΩ pull-up to 3V3, GPIO7, hardware fault LED (≤ 5 mA IOD) |
| 5 | VREF | I | Divider from 3V3 (≤ 3.6 V) |
| 6 | IPROPI | O | RIPROPI to GND, RC to GPIO1 (ADC) |
| 7 | IMODE | I | 62 kΩ to GND (cycle-by-cycle, latched OCP) — DNP options for 20 kΩ / GND / open |
| 8 | OUT1 | O | Motor + |
| 9 | PGND | PWR | Power ground |
| 10 | OUT2 | O | Motor − |
| 11 | VM | PWR | VM-select jumper; 0.1 µF + bulk capacitor rated for VM |
| 12 | VCP | PWR | 100 nF, 16 V X7R to VM |
| 13 | CPH | PWR | 22 nF X7R, rated for VM, between CPH and CPL |
| 14 | CPL | PWR | ↑ |
| 15 | GND | PWR | Device ground |
| 16 | PMODE | I | GND → PH/EN mode |
| PAD | — | — | GND, thermal vias (datasheet sim: 0.3 mm drill, 1.2 mm grid) |

Preliminary current-limit values (datasheet eq. 3–7):
RIPROPI = 2.49 kΩ 1 % (IPROPI 2.49 V ↔ 1.0 A, which stays inside the ESP32-S3 ADC range at 12 dB attenuation).
For the proposed 12 V HPCB motor (stall 0.75 A @ 12 V, §5): VREF = 3.3 V × 15.4 k / (10 k + 15.4 k) = 2.00 V → **ITRIP = 2.00 / (2.49 k × 1000 µA/A) ≈ 0.80 A**. This sits just above the motor's stall current, so it catches wiring shorts and over-voltage cases without limiting normal starts. Stall protection itself is done in firmware (IPROPI + encoder + limit switches). An optional 10 nF capacitor on IPROPI filters transients (datasheet §7.3.3.2).

## 2. Buck Converters

| Parameter | **TI LMR51430** (verified, SLUSEF4A) | Diodes AP63205 | TI LMR33630 |
|---|---|---|---|
| VIN operating | 4.5–36 V | **[verify]** (PDF not readable) | 3.8–36 V |
| VIN abs max | 38 V | [verify] | [verify] |
| IOUT | 3 A | 2 A [verify] | 3 A |
| Output | Adjustable, VFB 0.6 V ±1.5 % | Fixed 5 V | Adjustable |
| fsw | 500 kHz or 1.1 MHz (X / Y), PFM or FPWM (F) | [verify] | 400 k / 1.4 M / 2.1 MHz |
| HS current limit | 3.67 / 4.76 / 6.68 A (min / typ / max) | [verify] | [verify] |
| UVLO | 3.89 V rising typ, precision EN (1.227 V rising) | [verify] | Precision EN |
| Soft start | 4.0 ms internal | — | — |
| Package | SOT-23-6 (DBV), 2.9 × 1.6 mm | TSOT-23-6 | HSOIC-8 / VQFN-12 |
| KiCad | `Regulator_Switching:LMR51430` → `Package_TO_SOT_SMD:SOT-23-6` (verified) | `Regulator_Switching:AP63205WU` | — |

**Decision (proposed): LMR51430XFDDCR** (500 kHz, FPWM) for both 5V_LOGIC and V_ACT.
* At 17.4 V in and 5.3 V out, the duty cycle is 30 %. On-time at 500 kHz ≈ 610 ns, well above the 70 ns minimum.
* 38 V abs max gives room for the TVS clamp (≈ 32 V, see below).
* FPWM gives a fixed frequency and lower ripple. PFM (LMR51430XDDCR) would draw less at idle but has variable-frequency noise. Either fits the same footprint.
* One part number for both rails. EN on Buck #2 provides the ARM-controlled actuator power.
* Inductor and capacitor values will be recalculated from the datasheet application section in Phase 3 (preliminary values in power_budget.md §3).

## 3a. Phase 3 final choices (supersedes the candidate table in §3)

Several vendor sites (Littelfuse, Diodes Inc., Nexperia) block automated datasheet access. Where possible, parts were therefore switched to TI parts whose datasheets could be read and checked:

| Function | Chosen part | Key verified data (source) |
|---|---|---|
| Reverse polarity | TI **LM74700-Q1** + TI **CSD18543Q3A** (replaces the P-MOSFET + Zener) | ANODE ±65 V abs; FET 60 V, ±20 V VGS, 8.1 mΩ @ 10 V (SNOSD17G, SLPS633) |
| TVS | TI **TVS2200DRVR** (replaces SMBJ20A) | VRWM 22 V, VBR ≥ 24.6 V, flat clamp ≈ 28 V @ 40 A (SLVSED5C) |
| 5 V back-feed block | TI **LM66100DCKR** ideal diode (replaces the Schottky) | 1.5 A, 79 mΩ, reverse-current blocking with CE = VOUT (SLVSEZ8A) |
| ESD on connectors | TI **TPD1E10B06DYAR** | Vrwm 5.5 V, 12 pF, ±30 kV IEC 61000-4-2 (TI product page) |
| Logic | TI **SN74LVC1G08DBVR / SN74LVC1G17DBVR** | VI 0–5.5 V independent of VCC, Ioff (TI datasheets) |
| Fuse | Eaton **TR-3216FF5-R** 5 A 32 V 1206 | Distributor data only **[verify]** — see design_review.md B1 |
| Inductors | Bourns **SRP7028A-6R8M** (both bucks) | 6.8 µH, Isat 8 A, Irms 4.5 A (Bourns table via distributors) **[verify rev]** |
| Bulk | Panasonic **EEE-FK1V470P** 47 µF 35 V | **[verify]** |
| Motor connector | JST **SM06B-SRSS-TB** (Pololu encoder pinout) | Pololu #5211 page |

## 3. Other Major Components (Phase 2 candidates — superseded by §3a)

| Function | Candidate (Mfr / MPN) | Package | Key rating needed | Reason | Status |
|---|---|---|---|---|---|
| Power connector | AMASS XT60PW-M (horizontal PCB male) | THT | 30 A cont., 500 V | User-specified XT60; PCB-mount version avoids a pigtail | footprint verified present; part [verify] |
| Fuse | Littelfuse 0451005.MRL (5 A, very fast, Nano2) or Bel 0685 series | 2410 / 1206 | ≥ 32 V DC rating, 5 A | 2.7× the worst-case input | [verify] |
| Reverse polarity | P-MOSFET, −40 V Vds, ≤ 20 mΩ @ −10 V, + 12 V Zener gate clamp + 100 kΩ | SOT-23 / PowerPAK / DPAK | Vds ≥ 40 V (TVS clamp), Vgs ±20 V | Low loss (< 0.1 W at 2 A) | candidate MPN TBD |
| TVS | Littelfuse SMBJ20A (unidirectional) | SMB | VRWM 20 V > 17.4 V; VC ≈ 32.4 V < 38 V (LMR51430) and 40 V (DRV8876) | Clamps ESC / plug-in transients | values [verify] |
| Bulk capacitor | 47 µF / 35 V low-ESR aluminium polymer or electrolytic + 2 × 4.7 µF / 50 V X7R 1206 | SMD can / 1206 | ≥ 35 V | Battery lead inductance, motor ripple | [verify] |
| 5V back-feed diode | Schottky 2 A / 40 V (e.g. SS24 / B240A class) or ideal diode | SMA | IF ≥ 1 A, low VF | Blocks USB → buck back-feed (R-03) | [verify] |
| Logic AND | Nexperia / TI 74LVC1G08 | SOT-23-5 / SOT-353 | 3.3 V supply, inputs 5.5 V tolerant | Hardware enable chain | KiCad `74xGxx` present |
| Input buffer | 74LVC1G17 (Schmitt) | SOT-23-5 / SOT-353 | Input tolerates 5 V while powered from 3.3 V | FC voltage unknown (R-12) | [verify] |
| ESD | Semtech / Littelfuse SM712 or a low-cap TVS array (e.g. TPD4E05U06) | SOT-23 / USON | Working voltage ≥ 5 V | External connectors | KiCad SM712 present |
| DevKit sockets | 2 × 1×22 female header, 2.54 mm, row spacing 22.86 mm | THT | — | Removable MCU | footprint present |
| FC connector | JST SM06B-GHS-TB (if option 1 is chosen) | SMD R/A | — | Latching | footprint present |
| Motor / servo / limit / ARM connectors | JST-GH or JST-PH (2.0 mm, latching friction) depending on wire gauge | — | Motor: ≥ 2 A per pin (PH: 2 A; GH: 1 A per pin, so 2 pins in parallel per pole) | Vibration | [verify] after T-03 |

## 5. Motor Recommendation (P-14 — awaiting user confirmation)

Goal (user): **fast** gate motion. Source: Pololu micro metal gearmotor category comparison table and product #3036 specs page (read 2026-12-02). Pololu calls stall values "theoretical"/extrapolated.

### Pololu Micro Metal Gearmotor, HPCB (high-power, carbon brush), 12 V

| Ratio | No-load speed @12 V | Stall torque @12 V | Stall current @12 V | Max power | Product # (no enc / ext. shaft / encoder back / encoder side) |
|---|---|---|---|---|---|
| 15:1 | 2200 rpm | 0.25 kg·cm | 0.75 A | 1.4 W | 4788 / 4789 / 5208 / 5209 |
| **30:1** | **1100 rpm** | **0.39 kg·cm** | **0.75 A** | 1.1 W | **3038 / 3049 / 5210 / 5211** |
| 50:1 | 650 rpm | 0.67 kg·cm | 0.75 A | 1.1 W | 3039 / 3050 / 5212 / 5213 |

Common: 10 × 12 mm gearbox, 3 mm D-shaft, ≈ 9.5 g (checked for #3036; other ratios **[verify]**). Gearbox instantaneous torque limit 2 kg·cm. Pololu recommends ≤ 25 % of stall current for continuous operation and warns that stalls can damage HP/HPCB motors "on the order of seconds".

### Gate speed estimate

These figures rest on **assumptions**: a 10 mm diameter spool/pulley (the mechanical team owns the transmission) and a 120 mm stroke. Operating point = 25 % of stall torque, which gives ≈ 75 % of no-load speed.

| Ratio | Speed at operating point | Linear speed (π·10 mm) | Continuous pull force (25 % stall, r = 5 mm) | 120 mm stroke time |
|---|---|---|---|---|
| 15:1 | 1650 rpm | ≈ 0.86 m/s | ≈ 1.2 N | ≈ 0.14 s |
| **30:1** | **825 rpm** | **≈ 0.43 m/s** | **≈ 1.9 N** | **≈ 0.28 s** |
| 50:1 | 490 rpm | ≈ 0.26 m/s | ≈ 3.3 N | ≈ 0.47 s |

### Recommendation: **12 V HPCB 30:1 with encoder (Pololu #5211 side connector, or #5210 back connector)**

* **Fast:** about 0.3 s for the full stroke under the assumptions above, while keeping about 2 N of continuous force for net friction and rail drag. Choose 15:1 only if the net is nearly frictionless; choose 50:1 if the mechanical team needs more force.
* **12 V winding:** stall current is 0.75 A, well inside the DRV8876's ≈ 1.0 A continuous rating on this board. The 6 V version would draw 1.5 A at stall, which is over that rating.
* **Datasheet-grade specs:** generic N20 motors usually have no reliable manufacturer datasheet, which the project rules require.
* **Encoder (12 CPR on the motor shaft → ≈ 360 counts per output revolution at 30:1):** enables controlled deceleration before the limit switches (R-14) and fast stall detection (R-13). Encoder supply range and output type are **[verify]** on the encoder product page before the schematic is frozen.
* **Supply:** V_ACT regulated to 12.0 V (P-15) → the motor never sees the 17.4 V battery voltage, and its speed does not change as the battery discharges.
* **Price / stock:** **[verify]** (Pololu direct or a local distributor).

## 4. Part record template (filled in Phase 3 for every BOM line)

`Ref | Manufacturer | MPN | Datasheet URL | Package | KiCad Symbol | KiCad Footprint | Key ratings | Reason`

| Ref (TBD) | Manufacturer | MPN | Datasheet URL | Package | Symbol | Footprint | Reason |
|---|---|---|---|---|---|---|---|
| U_DRV | Texas Instruments | DRV8876PWPR | https://www.ti.com/lit/ds/symlink/drv8876.pdf | HTSSOP-16 PowerPAD | `UAV_Actuator:DRV8876PWP` (project-local, pins per datasheet table) | `Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm_ThermalVias` (EP / mask to be checked against TI land pattern PWP0016J) | §1 |
| U_BUCK1, U_BUCK2 | Texas Instruments | LMR51430XFDDCR | https://www.ti.com/lit/ds/symlink/lmr51430.pdf | SOT-23-6 | `Regulator_Switching:LMR51430` | `Package_TO_SOT_SMD:SOT-23-6` | §2 |
| J_PWR | AMASS | XT60PW-M | [verify] | THT | `Connector_Generic:Conn_01x02` | `Connector_AMASS:AMASS_XT60PW-M_1x02_P7.20mm_Horizontal` | C-08 |
| MCU | Espressif | ESP32-S3-DevKitC-1 (via sockets) | https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html | 2 × 1×22, 2.54 mm | `Connector_Generic:Conn_01x22` × 2 (or a project-local DevKit symbol) | `Connector_PinSocket_2.54mm:PinSocket_1x22_P2.54mm_Vertical` × 2, 22.86 mm apart | C-07 |
