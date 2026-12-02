# UAV Actuator Control PCB — Requirements

Status: **DRAFT — Phase 1**, waiting for user confirmation of the items marked *Needs confirmation*.
Rev: 0.1 (2026-12-02)

Legend: **C-xx** Confirmed · **P-xx** Proposed (designer suggestion, not yet approved) · **A-xx** Assumption · **T-xx** TBD · **R-xx** Risk

---

## 1. Confirmed Requirements (from user)

| ID | Requirement |
|---|---|
| C-01 | Carrier PCB for a lightweight gate actuator on a UAV-mounted cage, cage 80 × 150 × 150 mm. |
| C-02 | Gate is a lightweight fishing-line net. |
| C-03 | Exactly **one** motor. |
| C-04 | Slide rail, cage, and transmission are owned by other team members. This project = electronics hardware + control interface only. |
| C-05 | Prototype is tested with an unloaded mechanism and dummy load only. |
| C-06 | User command source: FPV radio AUX switch -> Flight Controller (FC) -> this board. |
| C-07 | MCU = **Espressif ESP32-S3-DevKitC-1** (off-the-shelf), plugged into the carrier via removable female headers. No redesign of ESP32-S3 chip / RF / flash / PSRAM / USB. |
| C-08 | Power source: **4S LiPo** (nominal 14.8 V, 16.8 V full) via **XT60**. |
| C-09 | Board must provide: DevKit headers, on-board buck/boost, FC signal connector, power input + protection, logic/motor power distribution, DC motor driver, servo interface, limit-switch interface, status LEDs, hardware enable/disable, debug interface + test points. |
| C-10 | Interfaces to FC: RC servo PWM input, UART TX, UART RX, common GND (minimum). |
| C-11 | Motor driver must stay safely disabled during MCU reset, boot, GPIO floating, and comms loss. No un-commanded actuation. |
| C-12 | Tentative PCB targets: 50 × 65 mm (adjustable), 2 layers, 1 oz Cu, 1.0–1.6 mm thick, 0603/0805 passives, 4 mounting holes (size/position TBD), vibration-resistant connectors. |
| C-13 | Priority order: Electrical safety > Reliability > No impact on FC operation > Testability > Weight > Area > Cost > Extras. |
| C-14 | KiCad 10.0 (verified 10.0.8) is the EDA tool; files must open in KiCad 10. |
| C-15 | (User decision 2026-12-02) **FC connector = JST-GH 1.25 mm, 6-pin** (SM06B-GHS-TB). Replaces P-13. |
| C-16 | (User decision 2026-12-02) **Primary actuator = brushed DC motor + limit switches.** The servo interface stays as an alternative. Replaces P-01. |
| C-17 | (User decision 2026-12-02) **FC firmware = PX4 or not yet known** → the interface stays generic (PWM + UART, no protocol-specific hardware). |
| C-18 | (User decision 2026-12-02) **Hardware ARM = toggle switch mounted on the airframe**, wired to the board's ARM connector. Open = disarmed. Resolves T-08. |
| C-19 | (User decision 2026-12-02) **FC = Holybro Pixhawk 6C Mini (tentative)**, PX4. |
| C-27 | (User 2026-12-02) DevKit module = **ESP32-S3-WROOM-1-N16R8** (octal PSRAM → GPIO35/36/37 unavailable, consistent with C-26). Board revision (v1.0/v1.1) still unknown, so GPIO38 and GPIO48 are both avoided. |
| C-28 | (User 2026-12-02) **No PCB size limit** for now; **no mounting holes reserved** in this revision. |
| C-29 | (User 2026-12-02) Motor connector = **JST-SH 6-pin** (Pololu encoder pinout). Answers design_review C1. |
| C-34 | (User delegated to designer, 2026-12-02) **ARM switch location:** mounted on the outside of the cage frame on the aft side, away from the gate opening and the propeller arcs, so it can be reached with the drone on the ground and props stopped. Sub-miniature latching toggle with a lever guard (prevents accidental bumps), labelled ARM; up/ON = armed. Twisted 2-wire lead ≤ 30 cm to J6. Answers design_review C3. |
| C-35 | (User 2026-12-02) Schematic Rev 0.1 accepted to proceed to Phase 5 placement. The open datasheet items (design_review §B) stay open and must be closed before fabrication. |

### Verified facts about the Pixhawk 6C Mini (Holybro docs: technical-specification, pixhawk-6c-mini-ports, pwm-signal-voltage-mod)

| ID | Fact |
|---|---|
| C-30 | 14 PWM outputs: 8 from IO (MAIN), 6 from FMU (AUX). PWM signal level is **3.3 V by default**. On newer batches, MAIN (IO) can be changed to 5 V with a solder-bridge mod; AUX (FMU) cannot be changed. |
| C-31 | All ports are JST-GH 1.25 mm unless noted. PWM port pins: S = signal, + = VDD_SERVO (0–36 V servo rail), − = GND. |
| C-32 | TELEM1 / TELEM2: JST-GH 6-pin. **Pin 1 = +5 V VCC (output)**, 2 = TX (out, 3.3 V), 3 = RX (in, 3.3 V), 4 = CTS (in), 5 = RTS (out), 6 = GND. |
| C-33 | FC MCU STM32H743 (FMU) + STM32F103 (IO). 5 V tolerance of FC inputs: **not stated** → our board drives only 3.3 V into the FC. |

### Verified facts about the DevKitC-1 (from Espressif v1.1 docs, schematic and dimension drawing)

| ID | Fact | Source |
|---|---|---|
| C-20 | Two 1×22 headers, J1 and J3, 2.54 mm pitch. | Espressif dimension drawing DXF_ESP32-S3-DevKitC-1_V1.1_20220429 |
| C-21 | Board 25.40 × 62.74 mm; header centres 1.27 mm from each long edge -> **J1–J3 row spacing 22.86 mm**. | same drawing |
| C-22 | J1 pin 1 = 3V3, J3 pin 1 = G, both at the **antenna end**; the micro-USB ports are at the opposite end (pin 22). | same drawing + user guide v1.1 |
| C-23 | Power options (5V pin, 3V3 pin, USB) are stated as **mutually exclusive**. | user guide v1.1 |
| C-24 | Each USB VBUS reaches the board VCC_5V rail through a Schottky diode (1N5819HW-7-F, D1 and D7). VCC_5V is connected to J1 pin 21. The 5 V→3.3 V LDO is SGM2212-3.3. | schematic SCH_ESP32-S3-DevKitC-1_V1.1_20221130 |
| C-25 | On v1.1 the RGB LED is on GPIO38 (v1.0: GPIO48). | user guide v1.1 |
| C-26 | GPIO35/36/37 are not available on modules with octal flash/PSRAM. | user guide v1.1 |

## 2. Proposed Requirements (need user approval)

| ID | Proposal | Reason |
|---|---|---|
| P-01 | Primary actuator: **brushed DC gear motor + limit switches**. Servo kept as an alternative (populate option). | See architecture.md §3. |
| P-02 | Motor driver **TI DRV8876PWP** (footprint compatible with **DRV8874PWP** as a higher-current drop-in). | 4S-capable (37 V operating), IPROPI current sense, hardware current limit, nSLEEP, nFAULT. See component_selection.md. |
| P-03 | Two separate buck regulators: **5V_LOGIC** (DevKit + logic) and **V_ACT** (servo / optional low-voltage motor rail, ~6.0 V). | Actuator stall current must not brown out the ESP32. |
| P-04 | DC motor VM selectable by solder jumper: **VBAT_PROT (direct 4S)** or **V_ACT (≈6 V)**. Default chosen after motor rating is known. | Motor rated voltage is TBD. |
| P-05 | Hardware **ARM** input (remove-before-flight plug or switch). Motor nSLEEP = ARM AND MCU_ENABLE (hardware AND gate). ARM also enables the V_ACT buck. Unplugged or open = disarmed. | Satisfies C-11 independently of firmware. |
| P-06 | 5V_LOGIC feeds DevKit J1 pin 21 through a **Schottky / ideal-diode** so the DevKit USB VBUS cannot back-feed into the buck. | C-23, C-24. |
| P-07 | Limit switches wired **normally closed (NC) to GND**. An open circuit or broken wire reads as "limit reached". | Fail-safe. |
| P-08 | FC→ESP inputs (PWM, UART RX) go through a 74LVC1G17 buffer powered from 3.3 V (input tolerant to 5.5 V), with series resistor and ESD protection. | FC signal voltage (3.3 V or 5 V) is unknown. |
| P-09 | The board **never** drives power into the FC connector. Only the common GND is shared. | No paralleled supplies. |
| P-10 | Hardware fault LED driven directly by DRV8876 nFAULT (works without firmware), plus power LEDs on VBAT_PROT / 5V_LOGIC / V_ACT, plus firmware status LED. | Testability. |
| P-11 | Battery voltage and motor current (IPROPI) monitored on ESP32 ADC1. | Brown-out / stall detection. |
| P-12 | Firmware watchdog: if FC PWM/UART is lost for more than a timeout (proposal: 500 ms), the motor is commanded to stop and nSLEEP goes low. | C-11 (comms loss). Firmware is outside this hardware scope, but the hardware must support it. |
| P-13 | ~~FC connector~~ → C-15. Implemented as **two JST-GH connectors**: J_FC_UART (6-pin, Pixhawk TELEM pinout, so a standard 1:1 GH-6 cable from TELEM2 plugs straight in) and J_FC_PWM (3-pin: S / NC / GND, from a MAIN or AUX output). | Avoids a custom split harness. The FC +5 V and VDD_SERVO pins are left unconnected (P-09). |
| P-14 | **Motor: Pololu Micro Metal Gearmotor HPCB 12 V, 30:1, with encoder** (Pololu #5211 side connector / #5210 back connector; #3038 without encoder). Alternatives: 15:1 (faster) or 50:1 (stronger). | Fast (1100 rpm no-load), datasheet-grade specs, stall 0.75 A @ 12 V suits the DRV8876, 12 CPR encoder for position/speed control. See component_selection.md §5. |
| P-15 | **V_ACT = 12.0 V** (DC motor variant) and **VM = V_ACT** by default. The servo connector power is a DNP jumper in this variant (6 V servo variant = different FB resistor + jumper). | Regulated motor voltage (no 17.4 V over-voltage on a 12 V motor, constant speed over battery discharge). ARM cuts motor power physically as well as through nSLEEP. Replaces the default in P-04. |
| P-16 | Encoder interface: JST-GH 4-pin (3V3 / ENC_A / ENC_B / GND), GPIO15 / GPIO16 (PCNT). | Speed/position feedback for fast, controlled moves. |

## 3. Assumptions (used for planning only — not facts)

| ID | Assumption | Impact if wrong |
|---|---|---|
| A-01 | 4S LiPo or LiHV: 12.0 V (empty, 3.0 V/cell) to 17.4 V (LiHV full). Design range for the input stage: 10–18 V continuous, with transients up to the TVS clamp. | Buck and driver voltage ratings |
| A-02 | Battery is shared with the drone (XT60 Y-harness). Transients from ESC regen and plugging in are present. | TVS and bulk capacitor sizing |
| A-03 | DevKitC-1 v1.1 with ESP32-S3-WROOM-1 (exact flash/PSRAM variant unknown, so GPIO35-37 are treated as unavailable). | GPIO table |
| A-04 | Lightweight gate, low force. Likely motor class: N20-type micro gear motor (6 V or 12 V, stall < 1.5 A) or 9–25 g micro/standard servo (stall < 2.5 A). | Driver choice, fuse rating |
| A-05 | Ambient temperature during test: up to 50 °C (sun, enclosure). | Thermal derating |
| A-06 | Firmware will be written separately; hardware only guarantees safe defaults. | — |

## 4. TBD Items (must be resolved before the step listed)

| ID | Item | Blocks | Owner |
|---|---|---|---|
| T-01 | ~~FC model~~ → resolved by C-19 (Pixhawk 6C Mini, PX4). Still open: which PWM output channel (MAIN or AUX) and which TELEM port | Firmware / harness only | User |
| T-02 | ~~FC signal voltage~~ → 3.3 V default (C-30, C-32). The 5 V-tolerant buffer is kept because the MAIN output can be modded to 5 V | — | — |
| T-03 | Motor part: **proposal P-14 awaiting user confirmation** | Driver ITRIP, V_ACT voltage, connectors (Phase 3) | User |
| T-04 | Mechanism stroke, travel time, load force, end-stop method | Limit switch type, firmware timeout | Mechanical team |
| T-05 | ~~Max PCB size / mounting holes~~ → C-28 (unconstrained, no holes this revision). Still open: how the board is fixed to the airframe (see R-08) | Layout (Phase 5) | User / mechanical team |
| T-06 | ~~FC connector type~~ → resolved by C-15 (JST-GH 6-pin) | — | — |
| T-07 | Limit switch part / connector (2-wire NC microswitch?) | Connector choice | Mechanical team |
| T-08 | ~~ARM source~~ → resolved by C-18 (airframe toggle switch). Still open: switch part, wire length, and whether it is reachable with the props removed | ARM connector type | User |
| T-09 | Board revision of the DevKit in hand (v1.0 or v1.1) and module variant (N8, N8R8, N16R8…) | GPIO table | User |
| T-10 | Fabrication house (JLCPCB / PCBWay / other) and whether PCBA is used | DRC rules, BOM part numbers | User |
| T-11 | Weight budget for the board | Connector and part choice | User |

## 5. Design Risks

| ID | Risk | Mitigation |
|---|---|---|
| R-01 | Motor stall or servo stall browns out the ESP32. | Separate bucks (P-03), bulk capacitance, DRV8876 current regulation, firmware stall detection via IPROPI. |
| R-02 | Un-commanded actuation at power-up, reset, or boot (GPIO glitches / floating). | nSLEEP default low (internal pull-down, external pull-down, and AND gate with ARM). PMODE latched. RC filter on nSLEEP request. Avoid strapping pins. Check ESP32-S3 power-up glitch table (Phase 3). |
| R-03 | DevKit USB plugged in while the board is battery-powered causes two supplies on 5V. | Diode/ideal-diode on our 5V feed (P-06). The DevKit already has Schottky diodes on its USB VBUS inputs (C-24). |
| R-04 | Ground loop: FC GND wire in parallel with the battery negative (Y-harness). Motor return current could flow through the thin signal GND wire. | Motor current returns only via XT60. Keep the FC GND pin as a signal reference. Optional 0 Ω / ferrite footprint on the FC GND pin. Keep the motor loop physically small. |
| R-05 | 4S transients exceed the abs max ratings (DRV8876 VM 40 V, LMR51430 VIN 38 V). | TVS after the reverse-polarity FET, clamp below 38 V. Bulk electrolytic. Verify on the bench (bringup). |
| R-06 | Plug-in inrush / XT60 spark with bulk capacitors. | Keep input capacitance moderate. Optional anti-spark is out of scope for v1 (documented). |
| R-07 | Driving a 6 V motor directly from 16.8 V if the VM jumper is set wrong. | Default jumper to V_ACT until the motor is confirmed. Silkscreen warning. ITRIP hardware limit. Firmware duty limit. |
| R-08 | Vibration loosens the DevKit in its sockets, and with no mounting holes (C-28) the carrier itself must be held by foam tape / zip ties. | Full-length 1×22 sockets; tie-down with a strap over the DevKit; revisit holes in the next revision. |
| R-13 | HPCB motor stalled at the end stop: Pololu warns stalls can thermally damage HP/HPCB motors "on the order of seconds" and recommends ≤ 25 % of stall current for continuous operation. | Limit switches + firmware stall cut-off from IPROPI (target < 200 ms) + ITRIP hardware limit + encoder-based slow-down near the ends. |
| R-14 | High gate speed (≈ 0.3–0.4 m/s) means coasting/overshoot past the limit switch. | Brake (EN = 0 → low-side slow decay) on limit, encoder-based deceleration, limit switch placed with an over-travel margin (mechanical team). |
| R-09 | Antenna detuning by copper or carbon frame near the WROOM antenna. | Antenna overhangs the carrier edge or has a copper keepout. Note carbon-frame proximity. |
| R-10 | Peak current mistaken for continuous current in driver selection. | Continuous current estimated from datasheet thermal data for a 2-layer board (component_selection.md §2). |
| R-11 | IPROPI/ITRIP accuracy at low current (±7.5 mA offset below 0.15 A). | Use for stall detection only, not precise torque. |
| R-12 | Unknown FC signal voltage (5 V into ESP32 would damage it). | Buffer with 5.5 V-tolerant input (P-08). |
