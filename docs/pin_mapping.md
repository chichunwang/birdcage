# GPIO Allocation & Connector Pin Mapping

Status: **PROPOSED — Phase 1/2 draft, not yet approved.** Final mapping is frozen in Phase 3 after T-01/T-02/T-06/T-09.

## 1. Pins NOT used (and why)

| GPIO | Reason |
|---|---|
| 0, 3, 45, 46 | Strapping pins (boot mode, JTAG source, VDD_SPI voltage, ROM log) |
| 19, 20 | Native USB D-/D+ (ESP32-S3 USB port, also used for USB-JTAG) |
| 26–32 | Internal SPI flash (not on the headers) |
| 33–37 | Octal flash/PSRAM on R8/R16 modules (35–37 are on the headers; treated as unavailable per A-03) |
| 38 | v1.1 on-board RGB LED (may be used by firmware as a status LED) |
| 48 | v1.0 on-board RGB LED |
| 43, 44 | UART0 console via the on-board USB-UART bridge (exposed only as test points) |

## 2. Proposed allocation

| GPIO | DevKit pin | Net | Dir | Function | Default-safe state |
|---|---|---|---|---|---|
| 1 | J3-4 | MOT_IPROPI | AI (ADC1_CH0) | DRV8876 current sense | — |
| 2 | J3-5 | VBAT_SENSE | AI (ADC1_CH1) | Battery divider | — |
| 4 | J1-4 | MOT_EN | DO (LEDC PWM) | DRV8876 EN/IN1 | Pull-down 100 k (plus IC internal) |
| 5 | J1-5 | MOT_PH | DO | DRV8876 PH/IN2 | Pull-down 100 k |
| 6 | J1-6 | MOT_EN_REQ | DO | → AND gate → nSLEEP | Pull-down 100 k (disabled) |
| 7 | J1-7 | MOT_nFAULT | DI | DRV8876 nFAULT (open-drain) | Pull-up 10 k to 3V3 |
| 8 | J1-12 | VACT_SENSE | AI (ADC1_CH7) | V_ACT rail monitor (optional) | — |
| 9 | J1-15 | FC_PWM_IN | DI (capture) | FC AUX PWM via buffer | Buffer output |
| 10 | J1-16 | SERVO_PWM | DO | → AND (ARM) → servo signal | Pull-down 100 k |
| 11 | J1-17 | LIM_OPEN | DI | Limit switch "open", NC to GND | Pull-up 10 k → reads 1 = limit reached / wire broken |
| 12 | J1-18 | LIM_CLOSE | DI | Limit switch "close", NC to GND | Pull-up 10 k |
| 13 | J1-19 | ARM_SENSE | DI | Reads the ARM signal (read-back) | Divider / series R |
| 14 | J1-20 | LED_STATUS | DO | Status LED | — |
| 17 | J1-10 | FC_UART_TX | DO (U1TXD) | ESP TX → FC RX | — |
| 18 | J1-11 | FC_UART_RX | DI (U1RXD) | FC TX → ESP RX via buffer | — |
| 21 | J3-18 | LED_FAULT | DO | Firmware fault LED | — |
| 39 | J3-9 | DBG0 | — | Debug header (MTCK) | — |
| 40 | J3-8 | DBG1 | — | Debug header (MTDO) | — |
| 41 | J3-7 | DBG2 | — | Debug header (MTDI) | — |
| 42 | J3-6 | DBG3 | — | Debug header (MTMS) | — |
| 15 | J1-8 | ENC_A | DI (PCNT) | Motor encoder channel A (P-16) | 10 k pull-up to 3V3 |
| 16 | J1-9 | ENC_B | DI (PCNT) | Motor encoder channel B | 10 k pull-up to 3V3 |
| 47 | J3-17 | SPARE | — | Test point only | — |

Open item: the ESP32-S3 datasheet lists pins that show glitches at power-up. GPIO4/5/6/10 must be checked against that table in Phase 3. A glitch on MOT_EN_REQ is additionally blocked by ARM and by the RC filter in front of nSLEEP.

## 3. DevKit power pins used

| DevKit pin | Net | Use |
|---|---|---|
| J1-1, J1-2 | 3V3 | Logic supply for buffers / pull-ups (DevKit LDO output; small loads only) |
| J1-3 | RST (EN) | Test point + optional external reset button |
| J1-21 | 5V | Fed from 5V_LOGIC through a Schottky / ideal diode |
| J1-22, J3-1, J3-21, J3-22 | GND | All tied to the logic ground |

External connector tables (pin number / signal / voltage / polarity) will be added in Phase 3 for: J_PWR (XT60), J_FC, J_MOT, J_SERVO, J_LIM_OPEN, J_LIM_CLOSE, J_ARM, J_DBG.
