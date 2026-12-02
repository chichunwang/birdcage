# System Architecture

Status: **DRAFT — Phase 1** (Rev 0.1, 2026-12-02). Values marked *(prelim)* are recalculated in Phase 3.

## 1. System Block Diagram

```mermaid
flowchart LR
  subgraph DRONE[Drone]
    BAT[4S LiPo<br/>12.0–17.4 V]
    FC[Flight Controller<br/>model TBD]
    RX[RC Receiver] --> FC
  end

  BAT -- XT60 Y-harness --> J_PWR

  subgraph PCB[UAV Actuator Carrier PCB]
    J_PWR[XT60 input] --> F1[Fuse 5 A]
    F1 --> Q1[Reverse polarity<br/>P-MOSFET]
    Q1 --> TVS[TVS + bulk C<br/>VBAT_PROT]
    TVS --> BUCK1[Buck #1<br/>LMR51430<br/>5V_LOGIC]
    TVS --> BUCK2[Buck #2<br/>LMR51430<br/>V_ACT 12 V DC variant<br/>6 V servo variant<br/>EN = ARM]
    TVS --> JP_VM{VM select<br/>jumper}
    BUCK2 --> JP_VM
    BUCK1 --> D_OR[Schottky /<br/>ideal diode]
    D_OR --> DEVKIT[ESP32-S3-DevKitC-1<br/>J1 / J3 sockets]
    DEVKIT -- 3V3 --> LOGIC[3V3 logic:<br/>buffers, AND gates,<br/>pull-ups, LEDs]

    J_FC[FC connector<br/>PWM / UART / GND] --> BUF[74LVC1G17 buffers<br/>+ ESD + series R]
    BUF --> DEVKIT
    DEVKIT -- UART TX --> J_FC

    J_ARM[ARM plug /<br/>switch] --> AND[74LVC1G08<br/>nSLEEP = ARM AND EN_REQ]
    DEVKIT -- EN_REQ --> AND
    AND --> DRV[DRV8876 H-bridge]
    JP_VM --> DRV
    DEVKIT -- PH / EN PWM --> DRV
    DRV -- nFAULT / IPROPI --> DEVKIT
    DRV --> J_MOT[Motor connector]

    BUCK2 --> J_SERVO[Servo connector<br/>V_ACT / SIG / GND]
    DEVKIT -- SERVO_PWM --> AND2[AND with ARM] --> J_SERVO

    J_LIM[Limit switches<br/>OPEN / CLOSE, NC] --> FILT[RC filter + ESD] --> DEVKIT
    DEVKIT --> LEDS[Status / Fault LEDs]
    J_DBG[Debug header + TPs] --- DEVKIT
  end

  FC --- J_FC
```

## 2. Power Architecture

| Rail | Source | Consumers | Notes |
|---|---|---|---|
| VBAT_RAW | XT60 | — | Unprotected |
| VBAT_PROT | after fuse + reverse-polarity FET + TVS | Buck #1, Buck #2, DRV8876 VM (jumper option), VBAT ADC divider | 12.0–17.4 V |
| 5V_LOGIC | Buck #1 (LMR51430, set ≈ 5.3 V *(prelim)*) | → Schottky → DevKit J1-21 "5V" (≈ 5.0 V after the diode) | DevKit's own SGM2212 LDO makes 3V3 |
| 3V3 | DevKit J1-1/2 (DevKit LDO output) | Buffers, AND gates, pull-ups, LEDs, VREF divider (small loads only, < 50 mA total) | Do not load the DevKit LDO heavily |
| V_ACT | Buck #2 (LMR51430), EN driven by ARM. **DC-motor variant: 12.0 V (default, P-15)**; servo variant: 6.0 V (FB resistor change) | DRV8876 VM (default, via JP_VM); servo power only in the servo variant (JP_SERVO, DNP by default) | Isolates actuator stall from the logic rail. Regulated 12 V keeps motor speed constant from a full to a nearly empty 4S |

**Why two bucks:** the servo or motor current at stall (A-04: up to ~2.5 A) and its steps would pull a shared 5 V rail below the SGM2212 dropout and brown out the ESP32 (risk R-01). Separate converters with separate output capacitors decouple this. Both use the same part (one BOM line).

**Back-feed (R-03):** the DevKit already blocks DevKit→USB back-feed with 1N5819HW diodes on both VBUS inputs. The remaining path is USB VBUS → DevKit VCC_5V → J1-21 → our buck output. A Schottky (or ideal diode) between 5V_LOGIC and J1-21 blocks it. With USB plugged in and the battery connected, the higher of the two supplies wins through the diodes and nothing is shorted.

## 3. Actuator Architecture Comparison: Servo vs Brushed DC

| Criterion | A. RC Servo | B. Brushed DC gear motor + driver |
|---|---|---|
| Motion | Angular, typically 90–180° (continuous-rotation servos lose position feedback) | Unlimited rotation; drives a spool, belt, or lead screw over any stroke |
| Fit to a 150 mm cage / sliding gate | Needs a linkage or arm. Long strokes are awkward. | Natural fit for a slide rail with a spool or lead screw |
| Position knowledge | Internal potentiometer, no external feedback to the MCU | Needs limit switches (planned) and optionally an encoder |
| Electronics on this PCB | Power rail + 1 PWM signal (simple) | H-bridge, current sense, fault handling (more parts) |
| Safety controls | Can only cut power or the signal; stall current is set by the servo | Hardware current limit (ITRIP), nSLEEP, nFAULT, current telemetry |
| Stall behaviour | Draws stall current continuously while holding against an obstruction (heat, brownout risk) | Current regulated to ITRIP; firmware detects stall from IPROPI and stops |
| Supply | 5–6 V (8.4 V for HV servos), needs a dedicated buck | Can run directly from 4S (DRV8876 up to 37 V) or from V_ACT |
| Weight | 9–60 g | N20 gear motor ≈ 10–12 g, plus driver (< 1 g) |
| Holding force when off | Little or none when unpowered | Worm or lead screw can self-lock; spur gearbox usually does not |
| Firmware complexity | Low | Medium (state machine, limits, timeout, stall detection) |

**Recommendation:** B (brushed DC) as the primary option, because of the sliding gate geometry and because hardware current limiting and fault feedback serve priority #1 (safety). The servo interface stays populated on the board as option A at little cost. The actuator **type is a user decision (T-03)**. Both interfaces are kept on the PCB either way.

## 4. Safety / Enable Chain (C-11)

```
ARM plug (closed = armed) ─┐   pull-down 100k → default DISARMED
                           AND (74LVC1G08, 3V3) ──RC──► DRV8876 nSLEEP (internal 100k pull-down + external pull-down)
GPIO6 EN_REQ ──────────────┘   pull-down 100k → default LOW during reset/boot

ARM ──► Buck #2 EN  (V_ACT = motor VM / servo power exists only when armed → two independent hardware cut-offs for the DC motor)
ARM AND GPIO10 ──► servo signal
```

| Condition | Result |
|---|---|
| ESP32 in reset / boot / GPIO floating | EN_REQ is pulled low → nSLEEP low → H-bridge Hi-Z |
| ARM plug removed | nSLEEP low regardless of firmware. V_ACT off, so the servo is unpowered |
| DevKit not inserted | 3V3 absent → AND gate unpowered, nSLEEP pull-down → Hi-Z |
| DRV8876 fault (OCP/TSD/UVLO) | Outputs disabled by IC. nFAULT → fault LED (hardware) + GPIO7 |
| FC signal lost | Firmware timeout (P-12) → EN_REQ low |
| EN/PH inputs floating | DRV8876 internal 100 kΩ pull-downs → EN = 0 → brake (low-side). Combined with nSLEEP low → Hi-Z |

**ARM source (C-18): airframe toggle switch.** Because the switch sits on a long wire, the ARM input gets series R + RC filter + ESD clamp. The switch is wired between 3V3 (via 1 kΩ) and the ARM net, with a 100 kΩ pull-down. A broken wire or an unplugged connector therefore reads as DISARMED. Connector: 2-pin JST-GH (latching).

PMODE is tied to GND (PH/EN mode, latched at power-up). IMODE = 62 kΩ to GND *(prelim)*: cycle-by-cycle chopping and **outputs latched off on overcurrent**, cleared only by toggling nSLEEP.

## 5. Flight Controller Connector Options (user to choose — T-06)

| Option | Pitch / Lock | Pros | Cons | KiCad footprint (verified present) |
|---|---|---|---|---|
| **1. JST-GH 1.25 mm, 6-pin (SM06B-GHS-TB)** — *recommended* | 1.25 mm, **positive latch** | Pixhawk / ArduPilot standard; latch holds under vibration; ready-made cables | Crimping needs a fine tool | `Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal` |
| 2. JST-SH 1.0 mm, 4/6-pin | 1.0 mm, friction only | Very common on Betaflight/INAV FCs (same cable on both ends) | No latch; can back out under vibration (glue needed) | `Connector_JST:JST_SH_SM0xB-SRSS-TB_...` |
| 3. 2.54 mm pin header (3-pin servo + 4-pin UART) | 2.54 mm, friction | Cheapest; Dupont / servo cables | Poor vibration resistance; easy to plug in reversed | `Connector_PinHeader_2.54mm:...` |
| 4. Solder pads + strain-relief hole | — | Lightest; most vibration resistant | Not removable; rework is harder | custom pads |

**Chosen: option 1 (C-15), FC = Pixhawk 6C Mini (C-19).** The Pixhawk 6C Mini puts the UART (TELEM, 6-pin) and the PWM outputs on separate JST-GH ports, so the board has two JST-GH connectors. Both can then use stock cables.

**J_FC_UART — JST-GH 6-pin (SM06B-GHS-TB), Pixhawk TELEM pinout, 1:1 cable to TELEM2**

| Pin | FC side (C-32) | This board | Direction (from this board) | Level | Note |
|---|---|---|---|---|---|
| 1 | +5 V VCC out | **NC** | — | — | Never connected (P-09: no paralleled supplies) |
| 2 | FC TX (out) | FC_TX → ESP RX (GPIO18) | In | 3.3 V | 74LVC1G17 buffer + 220 Ω + ESD |
| 3 | FC RX (in) | ESP TX (GPIO17) → FC_RX | Out | 3.3 V | 100 Ω series |
| 4 | CTS (in) | NC (test pad) | — | — | No flow control |
| 5 | RTS (out) | NC (test pad) | — | — | — |
| 6 | GND | GND | — | 0 V | Signal reference (see R-04) |

**J_FC_PWM — JST-GH 3-pin (SM03B-GHS-TB), custom 3-wire cable from one MAIN or AUX output**

| Pin | Signal | Direction | Level | Note |
|---|---|---|---|---|
| 1 | FC_PWM | In | 3.3 V (5 V possible on modded MAIN, C-30) | 74LVC1G17 buffer (5.5 V-tolerant input) + 220 Ω + ESD + 100 kΩ pull-down (no pulse = stop) |
| 2 | NC | — | — | The FC "+" (VDD_SERVO) wire is **not** connected |
| 3 | GND | — | 0 V | — |

The exact wire order on the FC side is set by the harness, because the 6C Mini PWM pin order is only given as an image. The harness drawing will be added in Phase 3.

## 6. Mechanical Layout Concept (for Phase 5)

* DevKit sockets on top, with the WROOM antenna end overhanging the carrier edge (copper keepout otherwise). USB ports at the opposite edge, reachable.
* Power section (XT60, fuse, FET, TVS, bucks) and motor driver on one short edge, away from the FC signal connector and the ADC traces.
* The DevKit occupies 25.4 × 62.7 mm. On a 50 × 65 mm carrier, the passives and power stage under the DevKit area must be low-profile (socket height gives about 8.5 mm of clearance with standard sockets; verify the socket part).
