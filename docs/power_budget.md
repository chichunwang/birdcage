# Power Budget (preliminary)

Status: **DRAFT — Phase 1/2**. Motor numbers are placeholders until T-03 is answered.

## 1. Loads

| Rail | Load | Typ | Peak | Basis |
|---|---|---|---|---|
| 5V_LOGIC | ESP32-S3-DevKitC-1 (Wi-Fi off) | 100 mA | — | Assumption; to be measured during bring-up |
| 5V_LOGIC | ESP32-S3-DevKitC-1 (Wi-Fi TX bursts, if used) | — | 500 mA | Design allowance (USB 2.0 budget) |
| 3V3 (from DevKit LDO) | Buffers, AND gates, pull-ups, VREF divider, 3–4 LEDs at 1–2 mA | 10 mA | 20 mA | — |
| V_ACT | Servo (option A), 6.0 V | 0.2 A | 2.5 A stall | A-04 placeholder |
| V_ACT → VM | DC motor, proposed Pololu 12 V HPCB 30:1 (P-14) at 12.0 V | ≤ 0.19 A (25 % of stall, Pololu guidance) | 0.75 A stall (Pololu) — ITRIP 0.80 A | Pololu comparison table |

**Design target, 5V_LOGIC:** 0.6 A continuous. The LMR51430 is rated 3 A, so it runs well within its rating.
**Design target, V_ACT:** 3.0 A peak (LMR51430 rating). The high-side current limit (3.67 A min, 4.76 A typ) limits the servo stall current.

## 2. Input current (worst case, at 12.0 V battery)

| Contributor | Calculation | Input current |
|---|---|---|
| 5V_LOGIC | 5.3 V × 0.6 A / 0.85 / 12.0 V | 0.31 A |
| V_ACT (servo stall) | 6.0 V × 2.5 A / 0.88 / 12.0 V | 1.42 A |
| V_ACT 12 V (DC motor at ITRIP, DC variant) | 12.0 V × 0.8 A / 0.9 / 12.0 V | 0.89 A |
| **Worst case** (logic + servo stall) | | **≈ 1.8 A** |

Proposed fuse: **5 A fast-acting SMD** (≈ 2.7× the worst-case input current). Final choice in Phase 2 after the stall current is known (T-03).

## 3. Buck #1 inductor (preliminary, LMR51430 at 500 kHz)

L = Vout·(1 − Vout/Vin_max) / (fsw · ΔIL)
= 5.3 · (1 − 5.3/17.4) / (500 kHz · 0.4 A) ≈ **18 µH** for a 0.6 A load (ΔIL ≈ 40 % of 1 A design current). A 15–22 µH inductor with Isat ≥ 1.5 A is proposed. This will be re-checked against the datasheet "Inductor Selection" section in Phase 3.

Buck #2, DC-motor variant (V_ACT 12.0 V, 1 A design, ΔIL 0.3 A): L = 12 · (1 − 12/17.4) / (500 k · 0.3 A) ≈ **25 µH** → 22–27 µH, Isat ≥ 1.5 A. At 12.0 V in (empty battery) the buck runs in dropout (98 % max duty) and V_ACT tracks the battery at about 11.8 V, which is acceptable.

Buck #2, servo variant (V_ACT 6.0 V, 3 A design): L = 6.0 · (1 − 6.0/17.4) / (500 k · 1.2 A) ≈ **6.6 µH** → 6.8 µH, Isat ≥ 5 A (above the 4.76 A typ high-side current limit).

## 4. DC motor driver dissipation (DRV8876PWP, 2-layer, 1 oz)

From datasheet eq. 17/18 and Fig. 23 (2-layer, 1 oz: RθJA ≈ 60 °C/W with ≈ 6 cm² top + bottom copper):

| I_RMS | P_RDS = I²·(0.35+0.35)·1.4 (hot) | P_SW + P_VM (16.8 V, 20 kHz) | T_J at T_A = 50 °C |
|---|---|---|---|
| 0.5 A | 0.25 W | 0.10 W | 71 °C |
| 1.0 A | 0.98 W | 0.13 W | 117 °C |
| 1.2 A | 1.41 W | 0.14 W | 143 °C (too close to the 160 °C TSD minimum) |

→ **Realistic continuous rating on this board: ≈ 1.0 A RMS** for the DRV8876, against its 3.5 A *peak* rating. If the motor needs more than about 1 A continuous, use the DRV8874 (same footprint, RDS(on) 200 mΩ total; ≈ 1.8 A RMS by the same method: 1.8² × 0.28 + 0.18 ≈ 1.09 W → T_J ≈ 115 °C).
