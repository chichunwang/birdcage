# Design Review Log

## Review 1 — Schematic Rev 0.1 (2026-12-02) — status: **WAITING FOR USER REVIEW**

Automated checks passed (see schematic_design.md, verification log). PCB layout (Phase 5) must not start until the user signs off the items below.

### A. Checked by the designer (agent)

| # | Item | Result |
|---|---|---|
| 1 | DRV8876 symbol pins vs TI SLVSDS7B PWP pin table (all 16 + PAD) | OK |
| 2 | LMR51430, LM74700, LM66100, 74LVC1G08/17 KiCad symbol pins vs TI pin tables | OK |
| 3 | DevKit symbol pin names vs Espressif v1.1 header tables (44 pins); row spacing 22.86 mm from the Espressif DXF | OK |
| 4 | XT60 polarity vs footprint silk marks (pad 1 = −) | OK, J1-1 = GND |
| 5 | No paralleled supplies: FC +5 V and VDD_SERVO NC; USB vs buck separated by LM66100; VM fed by exactly one 0 Ω link | OK |
| 6 | Strapping / USB / PSRAM / RGB GPIOs unused | OK |
| 7 | Motor disabled in reset / boot / floating / ARM-off / DevKit-removed states (hardware only) | OK by analysis; to be tested in bring-up |
| 8 | Voltage ratings: everything on VBAT_PROT ≥ 35 V (TVS clamp ≈ 28 V); V_ACT parts ≥ 25 V; 5 V parts ≤ 6 V abs (LM66100 is the most limited, at 6 V) | OK |
| 9 | ERC: 0 violations, no exclusions | OK |

### B. Open items — need datasheet confirmation **[verify]** (vendor sites blocked automated fetch)

| # | Part | What to confirm |
|---|---|---|
| B1 | Eaton TR-3216FF5-R fuse | DC voltage rating ≥ 32 V, interrupting rating ≥ battery short-circuit current (4S packs can deliver > 100 A: **a 1206 fuse may not be rated to interrupt this**. Consider a Littelfuse 456 / Nano2 or a blade-style fuse in the battery lead) |
| B2 | TVS2200 pins 2/3/5/6 | KiCad maps them to GND/IN; confirm with TI figure 6-1 |
| B3 | CSD18543Q3A pinout | S = 1–3, G = 4, D = 5–8 + pad (standard NexFET SON3×3); confirm with the datasheet drawing |
| B4 | Bourns SRP7028A-6R8M | Isat / Irms in the current datasheet revision |
| B5 | Panasonic EEE-FK1V470P | 35 V / 47 µF, ripple current, case size 6.3 × 5.8 |
| B6 | 22 µF / 25 V 1210 and 4.7 µF / 50 V 1206 X7R | Effective capacitance at DC bias (12 V on 25 V parts) |
| B7 | Pololu 6-pin SH cable | Whether the female-female cable is 1:1. J7 pin order is copied from the motor-side pinout |
| B8 | TPD1E10B06 SOD-523 | Pin 1/2 orientation (bidirectional, so polarity does not matter electrically) |

### C. Questions for the user / mechanical team

| # | Question |
|---|---|
| C1 | Is a JST-SH (non-latching) motor connector acceptable? It matches Pololu's ready-made cable. The alternative is JST-GH with a custom cable. |
| C2 | Battery-lead fuse (B1): keep the on-board 1206 fuse, or add an inline fuse in the XT60 pigtail? |
| C3 | Where will the airframe ARM switch be mounted, and how long is the wire (currently assumed < 50 cm)? |

### D. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Designer | Claude (agent) | 2026-12-02 | Ready for review |
| Reviewer | Ricky | 2026-12-02 | Proceed to Phase 5. Motor connector JST-SH OK (C1). ARM switch location delegated to the designer (C3 → requirements C-34). Fuse (C2): designer changed F1 to a NANO2 451 footprint; breaking-capacity check still open (B1) |
