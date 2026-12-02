"""Single source of truth for the UAV actuator schematic (Phase 3 design, Rev 0.1).

Every component lists ALL of its symbol pins -> net. "NC" = explicit no-connect.
Design calculations and rationale: docs/schematic_design.md.
The schematic generator and validate.py both consume this file.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NC = "NC"

# footprint shorthands
FP = {
    "R0603": "Resistor_SMD:R_0603_1608Metric",
    "R1206": "Resistor_SMD:R_1206_3216Metric",
    "C0603": "Capacitor_SMD:C_0603_1608Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "C1210": "Capacitor_SMD:C_1210_3225Metric",
    "LED0603": "LED_SMD:LED_0603_1608Metric",
    "SOD523": "Diode_SMD:D_SOD-523",
    "SOT235": "Package_TO_SOT_SMD:SOT-23-5",
    "TP": "TestPoint:TestPoint_Pad_D1.5mm",
}


@dataclass
class Part:
    ref: str
    lib_id: str
    value: str
    footprint: str
    pins: dict[str, str]
    block: str
    rot: int | None = None          # None -> generator default
    dnp: bool = False
    fields: dict[str, str] = field(default_factory=dict)


PARTS: list[Part] = []


def add(*a, **k) -> Part:
    p = Part(*a, **k)
    PARTS.append(p)
    return p


def R(ref, value, n1, n2, block, fp="R0603", dnp=False, **fields):
    return add(ref, "Device:R", value, FP[fp], {"1": n1, "2": n2}, block, dnp=dnp, fields=fields)


def C(ref, value, n1, n2, block, fp="C0603", dnp=False, **fields):
    if fp == "C0603":
        fields.setdefault("Rating", "50V X7R")
    return add(ref, "Device:C", value, FP[fp], {"1": n1, "2": n2}, block, dnp=dnp, fields=fields)


def LED(ref, color, anode, cathode, block):
    return add(ref, "Device:LED", color, FP["LED0603"], {"2": anode, "1": cathode}, block,
               fields={"Rating": "0603 LED, If ~1-2 mA"})


def ESD(ref, net, block):
    return add(ref, "Device:D_TVS", "TPD1E10B06", FP["SOD523"], {"1": net, "2": "GND"}, block,
               fields={"MPN": "TPD1E10B06DYAR", "Manufacturer": "Texas Instruments",
                       "Datasheet": "https://www.ti.com/lit/ds/symlink/tpd1e10b06.pdf",
                       "Verified": "TI product page: Vrwm 5.5 V, 12 pF, IEC 61000-4-2 30 kV",
                       "Note": "Footprint pin 1/2 vs SOD-523 marking to be checked in layout"})


def TP(ref, net, block):
    return add(ref, "Connector:TestPoint", net, FP["TP"], {"1": net}, block)


def GATE_AND(ref, a, b, y, block):
    return add(ref, "74xGxx:74LVC1G08", "SN74LVC1G08DBVR", FP["SOT235"],
               {"1": a, "2": b, "3": "GND", "4": y, "5": "+3V3"}, block,
               fields={"MPN": "SN74LVC1G08DBVR", "Manufacturer": "Texas Instruments",
                       "Datasheet": "https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf",
                       "Verified": "TI datasheet: VCC 1.65-5.5 V, VI 0-5.5 V, Ioff, DBV pinout 1A 2B 3GND 4Y 5VCC"})


def BUF(ref, a, y, block):
    return add(ref, "74xGxx:74LVC1G17", "SN74LVC1G17DBVR", FP["SOT235"],
               {"1": NC, "2": a, "3": "GND", "4": y, "5": "+3V3"}, block,
               fields={"MPN": "SN74LVC1G17DBVR", "Manufacturer": "Texas Instruments",
                       "Datasheet": "https://www.ti.com/lit/ds/symlink/sn74lvc1g17.pdf",
                       "Verified": "TI datasheet: VI 0-5.5 V (5 V tolerant at VCC 3.3 V), Ioff, "
                                   "DBV pinout 1NC 2A 3GND 4Y 5VCC"})


# ---------------------------------------------------------------- A. Power input & protection
A = "A_POWER_IN"
add("J1", "Connector_Generic:Conn_01x02", "XT60PW-M",
    "Connector_AMASS:AMASS_XT60PW-M_1x02_P7.20mm_Horizontal",
    {"1": "GND", "2": "VBAT_RAW"}, A,
    fields={"MPN": "XT60PW-M", "Manufacturer": "AMASS",
            "Note": "Footprint pad 1 is next to the '-' silk mark, pad 2 next to '+' (checked in the KiCad "
                    "footprint) -> pin1 = GND, pin2 = VBAT+",
            "Verified": "footprint only; AMASS ratings [verify]"})
add("F1", "Device:Fuse", "5A fast", "Fuse:Fuse_Littelfuse-NANO2-451_453",
    {"1": "VBAT_RAW", "2": "VBAT_FUSED"}, A,
    fields={"MPN": "0451005.MRL", "Manufacturer": "Littelfuse",
            "Rating": "5 A very-fast NANO2 451; needs DC rating >= 32 V and breaking capacity for a 4S LiPo short",
            "Verified": "no - Littelfuse site blocked automated fetch [verify rating + breaking capacity]",
            "Note": "Rev 0.1 change: 1206 -> NANO2 footprint for higher breaking capacity (design_review B1)"})
add("U1", "Power_Management:LM74700", "LM74700QDBVRQ1", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "LM_VCAP", "2": "GND", "3": "VBAT_FUSED", "4": "VBAT_PROT", "5": "Q1_GATE",
     "6": "VBAT_FUSED"}, A,
    fields={"MPN": "LM74700QDBVRQ1", "Manufacturer": "Texas Instruments",
            "Datasheet": "https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf",
            "Verified": "TI SNOSD17G: ANODE +-65 V abs, pinout 1VCAP 2GND 3EN 4CATHODE 5GATE 6ANODE; "
                        "EN tied to ANODE = always on"})
add("Q1", "Transistor_FET:CSD18543Q3A", "CSD18543Q3A",
    "Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET",
    {"1": "VBAT_FUSED", "2": "VBAT_FUSED", "3": "VBAT_FUSED", "4": "Q1_GATE", "5": "VBAT_PROT"}, A,
    fields={"MPN": "CSD18543Q3A", "Manufacturer": "Texas Instruments",
            "Datasheet": "https://www.ti.com/lit/ds/symlink/csd18543q3a.pdf",
            "Verified": "TI SLPS633: 60 V, +-20 V VGS, 8.1 mohm @10 V, Vth 2.0 V typ. "
                        "Pinout S=1-3 G=4 D=5-8 from KiCad symbol [verify vs datasheet figure]"})
C("C1", "100n", "LM_VCAP", "VBAT_FUSED", A, Rating="25V X7R (VCAP-ANODE <= 15 V)")
C("C2", "100n", "VBAT_FUSED", "GND", A, Rating="50V X7R (LM74700 CIN >= 22 nF)")
add("D1", "Power_Protection:TVS2200DRV", "TVS2200DRVR",
    "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
    {"1": "GND", "2": "GND", "3": "GND", "4": "VBAT_PROT", "5": "VBAT_PROT", "6": "VBAT_PROT",
     "7": "GND"}, A,
    fields={"MPN": "TVS2200DRVR", "Manufacturer": "Texas Instruments",
            "Datasheet": "https://www.ti.com/lit/ds/symlink/tvs2200.pdf",
            "Verified": "TI SLVSED5C: VRWM 22 V, VBR 24.6 V min, clamp ~28 V @ 40 A 8/20us. "
                        "Pins 2/3/5/6 names not in text table -> KiCad mapping (GND/IN) [verify figure 6-1]"})
add("C3", "Device:C_Polarized", "47u 35V", "Capacitor_SMD:CP_Elec_6.3x5.8",
    {"1": "VBAT_PROT", "2": "GND"}, A,
    fields={"MPN": "EEE-FK1V470P", "Manufacturer": "Panasonic", "Rating": "47 uF 35 V aluminium, case D",
            "Verified": "no [verify]"})
C("C4", "4.7u", "VBAT_PROT", "GND", A, fp="C1206", Rating="50V X7R")
R("R1", "10k", "VBAT_PROT", "LED_PWR_A", A)
LED("D2", "GREEN PWR", "LED_PWR_A", "GND", A)
R("R2", "100k", "VBAT_PROT", "VBAT_SENSE", A, Rating="1%")
R("R3", "12k", "VBAT_SENSE", "GND", A, Rating="1%")
C("C5", "100n", "VBAT_SENSE", "GND", A)
TP("TP1", "VBAT_FUSED", A)
TP("TP2", "VBAT_PROT", A)
TP("TP3", "GND", A)

# ---------------------------------------------------------------- B. Buck #1 -> 5V_LOGIC
B = "B_BUCK_5V"
BUCK_FIELDS = {"MPN": "LMR51430XFDDCR", "Manufacturer": "Texas Instruments",
               "Datasheet": "https://www.ti.com/lit/ds/symlink/lmr51430.pdf",
               "Verified": "TI SLUSEF4A: VIN 4.5-36 V (38 V abs), 3 A, VFB 0.6 V, 500 kHz FPWM"}
L_FIELDS = {"MPN": "SRP7028A-6R8M", "Manufacturer": "Bourns",
            "Rating": "6.8 uH, Irms 4.5 A, Isat 8 A (> LMR51430 HS limit 6.68 A max), DCR 60 mohm max",
            "Verified": "Bourns table via distributor search [verify datasheet rev]"}
add("U2", "Regulator_Switching:LMR51430", "LMR51430XFDDCR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "GND", "2": "SW1", "3": "VBAT_PROT", "4": "FB1", "5": "EN1", "6": "CB1"}, B,
    fields=dict(BUCK_FIELDS))
C("C6", "4.7u", "VBAT_PROT", "GND", B, fp="C1206", Rating="50V X7R")
C("C7", "4.7u", "VBAT_PROT", "GND", B, fp="C1206", Rating="50V X7R")
C("C8", "100n", "VBAT_PROT", "GND", B, Rating="50V X7R")
C("C9", "100n", "CB1", "SW1", B, Rating="50V X7R (Cboot >= 16 V)")
add("L1", "Device:L", "6.8u", "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    {"1": "SW1", "2": "5V_LOGIC"}, B, fields=dict(L_FIELDS))
C("C10", "22u", "5V_LOGIC", "GND", B, fp="C1210", Rating="25V X7R")
C("C11", "22u", "5V_LOGIC", "GND", B, fp="C1210", Rating="25V X7R")
R("R4", "100k", "5V_LOGIC", "FB1", B, Rating="1%")
R("R5", "13.7k", "FB1", "GND", B, Rating="1%  -> Vout = 0.6*(1+100/13.7) = 4.98 V")
R("R6", "634k", "VBAT_PROT", "EN1", B, Rating="1%  UVLO rising 9.0 V")
R("R7", "100k", "EN1", "GND", B, Rating="1%")
add("U3", "Power_Management:LM66100DCK", "LM66100DCKR", "Package_TO_SOT_SMD:SOT-363_SC-70-6",
    {"1": "5V_LOGIC", "2": "GND", "3": "5V_DEVKIT", "4": NC, "5": NC, "6": "5V_DEVKIT"}, B,
    fields={"MPN": "LM66100DCKR", "Manufacturer": "Texas Instruments",
            "Datasheet": "https://www.ti.com/lit/ds/symlink/lm66100.pdf",
            "Verified": "TI SLVSEZ8A: 1.5-5.5 V, 1.5 A, 79 mohm; CE tied to VOUT = reverse-current blocking"})
C("C12", "4.7u", "5V_DEVKIT", "GND", B, fp="C0805", Rating="10V X7R")
R("R8", "2.2k", "5V_LOGIC", "LED_5V_A", B)
LED("D3", "GREEN 5V", "LED_5V_A", "GND", B)
TP("TP4", "5V_LOGIC", B)
TP("TP5", "5V_DEVKIT", B)

# ---------------------------------------------------------------- C. Buck #2 -> V_ACT (12 V)
Cb = "C_BUCK_VACT"
add("U4", "Regulator_Switching:LMR51430", "LMR51430XFDDCR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "GND", "2": "SW2", "3": "VBAT_PROT", "4": "FB2", "5": "ARM", "6": "CB2"}, Cb,
    fields=dict(BUCK_FIELDS))
C("C13", "4.7u", "VBAT_PROT", "GND", Cb, fp="C1206", Rating="50V X7R")
C("C14", "4.7u", "VBAT_PROT", "GND", Cb, fp="C1206", Rating="50V X7R")
C("C15", "100n", "VBAT_PROT", "GND", Cb, Rating="50V X7R")
C("C16", "100n", "CB2", "SW2", Cb, Rating="50V X7R")
add("L2", "Device:L", "6.8u", "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    {"1": "SW2", "2": "V_ACT"}, Cb, fields=dict(L_FIELDS))
C("C17", "22u", "V_ACT", "GND", Cb, fp="C1210", Rating="25V X7R")
C("C18", "22u", "V_ACT", "GND", Cb, fp="C1210", Rating="25V X7R")
C("C19", "22u", "V_ACT", "GND", Cb, fp="C1210", Rating="25V X7R")
R("R9", "100k", "V_ACT", "FB2", Cb, Rating="1%")
R("R10", "5.23k", "FB2", "GND", Cb, Rating="1%  -> Vout = 0.6*(1+100/5.23) = 12.07 V")
R("R11", "10k", "V_ACT", "LED_ARM_A", Cb)
LED("D4", "AMBER ARMED", "LED_ARM_A", "GND", Cb)
R("R12", "100k", "V_ACT", "VACT_SENSE", Cb, Rating="1%")
R("R13", "12k", "VACT_SENSE", "GND", Cb, Rating="1%")
C("C20", "100n", "VACT_SENSE", "GND", Cb)
R("R14", "0R", "V_ACT", "VM", Cb, fp="R1206",
  Note="VM source select: FIT for V_ACT (default, DC-motor variant). Fit only ONE of R14/R15.")
R("R15", "0R", "VBAT_PROT", "VM", Cb, fp="R1206", dnp=True,
  Note="VM source select: VBAT direct (DNP). Fit only ONE of R14/R15.")
R("R16", "0R", "V_ACT", "V_SERVO", Cb, fp="R1206", dnp=True,
  Note="Servo power link: DNP in DC-motor variant (V_ACT = 12 V!). Servo variant: R10 -> 11.0k (6.0 V) and fit.")
TP("TP6", "V_ACT", Cb)
TP("TP7", "VM", Cb)

# ---------------------------------------------------------------- D. ESP32-S3-DevKitC-1 carrier
D = "D_DEVKIT"
devkit_pins = {
    # J1 (pins 1-22)
    "1": "+3V3", "2": "+3V3", "3": "ESP_EN", "4": "MOT_EN", "5": "MOT_PH", "6": "MOT_EN_REQ",
    "7": "MOT_nFAULT", "8": "ENC_A", "9": "ENC_B", "10": "FC_UART_TX_ESP", "11": "FC_UART_RX_ESP",
    "12": "VACT_SENSE", "13": NC, "14": NC, "15": "FC_PWM_ESP", "16": "SERVO_PWM", "17": "LIM_OPEN",
    "18": "LIM_CLOSE", "19": "ARM_SENSE", "20": "LED_STATUS", "21": "5V_DEVKIT", "22": "GND",
    # J3 (pins 23-44 = J3-1..22)
    "23": "GND", "24": "U0TXD", "25": "U0RXD", "26": "MOT_IPROPI_ADC", "27": "VBAT_SENSE",
    "28": "DBG3", "29": "DBG2", "30": "DBG1", "31": "DBG0", "32": NC, "33": NC, "34": NC, "35": NC,
    "36": NC, "37": NC, "38": NC, "39": "SPARE_IO47", "40": "LED_FAULT", "41": NC, "42": NC,
    "43": "GND", "44": "GND",
}
add("J2", "UAV_Actuator:ESP32-S3-DevKitC-1", "ESP32-S3-DevKitC-1 (N16R8)",
    "UAV_Actuator:ESP32-S3-DevKitC-1_Socket", devkit_pins, D,
    fields={"MPN": "2x 1x22 2.54 mm female header (e.g. Samtec SSW-122-01-T-S)",
            "Note": "NC: GPIO3/46/0/45 strapping, GPIO19/20 USB, GPIO35-37 octal PSRAM (N16R8), "
                    "GPIO38/48 on-board RGB LED (v1.1/v1.0)"})
C("C21", "10u", "+3V3", "GND", D, fp="C0805", Rating="10V X7R")
C("C22", "100n", "+3V3", "GND", D)
add("J3", "Connector_Generic:Conn_01x06", "DEBUG", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
    {"1": "+3V3", "2": "DBG0", "3": "DBG1", "4": "DBG2", "5": "DBG3", "6": "GND"}, D,
    fields={"Note": "1=3V3 2=GPIO39 3=GPIO40 4=GPIO41 5=GPIO42 6=GND (3.3 V logic)"})
R("R17", "1k", "LED_STATUS", "LED_STAT_A", D)
LED("D5", "GREEN STATUS", "LED_STAT_A", "GND", D)
R("R18", "1k", "LED_FAULT", "LED_FLT_A", D)
LED("D6", "RED FW-FAULT", "LED_FLT_A", "GND", D)
TP("TP8", "+3V3", D)
TP("TP9", "ESP_EN", D)
TP("TP10", "U0TXD", D)
TP("TP11", "U0RXD", D)
TP("TP12", "SPARE_IO47", D)

# ---------------------------------------------------------------- E. Flight-controller interface
E = "E_FC_IF"
add("J4", "Connector_Generic:Conn_01x06", "FC_UART (Pixhawk TELEM)",
    "Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal",
    {"1": NC, "2": "FC_TX_IN", "3": "FC_RX_OUT", "4": NC, "5": NC, "6": "GND"}, E,
    fields={"MPN": "SM06B-GHS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "1:1 GH-6 cable to Pixhawk 6C Mini TELEM2. 1=+5V(FC) NOT CONNECTED, 2=FC TX->us, "
                    "3=us->FC RX, 4=CTS NC, 5=RTS NC, 6=GND. 3.3 V logic."})
add("J5", "Connector_Generic:Conn_01x03", "FC_PWM",
    "Connector_JST:JST_GH_SM03B-GHS-TB_1x03-1MP_P1.25mm_Horizontal",
    {"1": "FC_PWM_IN", "2": NC, "3": "GND"}, E,
    fields={"MPN": "SM03B-GHS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "1=PWM from FC MAIN/AUX (3.3 V, 5 V tolerant), 2=FC servo-rail +V NOT CONNECTED, 3=GND"})
ESD("D7", "FC_TX_IN", E)
ESD("D8", "FC_RX_OUT", E)
ESD("D9", "FC_PWM_IN", E)
R("R19", "220", "FC_TX_IN", "FC_TX_F", E)
R("R20", "100k", "FC_TX_F", "+3V3", E, Note="UART idle-high bias when unplugged")
BUF("U5", "FC_TX_F", "FC_UART_RX_ESP", E)
C("C23", "100n", "+3V3", "GND", E)
R("R21", "1k", "FC_UART_TX_ESP", "FC_RX_OUT", E,
  Note="Limits back-powering of an unpowered FC RX pin to < 3 mA")
R("R22", "220", "FC_PWM_IN", "FC_PWM_F", E)
R("R23", "100k", "FC_PWM_F", "GND", E, Note="No PWM / unplugged -> low = no command")
BUF("U6", "FC_PWM_F", "FC_PWM_ESP", E)
C("C24", "100n", "+3V3", "GND", E)
TP("TP13", "FC_PWM_ESP", E)
TP("TP14", "FC_UART_RX_ESP", E)
TP("TP15", "FC_UART_TX_ESP", E)

# ---------------------------------------------------------------- F. ARM switch & enable logic
F = "F_ARM_LOGIC"
add("J6", "Connector_Generic:Conn_01x02", "ARM_SW",
    "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal",
    {"1": "ARM_SRC", "2": "ARM_IN"}, F,
    fields={"MPN": "SM02B-GHS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "Airframe toggle switch between pin1 (3V3 via 1k) and pin2. Closed = ARMED. "
                    "Open/broken wire = DISARMED."})
R("R24", "1k", "+3V3", "ARM_SRC", F, Note="Short-circuit limit for the switch wire")
ESD("D10", "ARM_SRC", F)
ESD("D11", "ARM_IN", F)
R("R25", "10k", "ARM_IN", "ARM_F", F)
R("R26", "100k", "ARM_F", "GND", F, Note="Default DISARMED")
C("C25", "100n", "ARM_F", "GND", F, Note="10k x 100n = 1 ms debounce")
BUF("U7", "ARM_F", "ARM", F)
C("C26", "100n", "+3V3", "GND", F)
R("R27", "100k", "ARM", "GND", F, Note="Keeps ARM / Buck#2 EN low when 3V3 is absent")
R("R28", "1k", "ARM", "ARM_SENSE", F)
GATE_AND("U8", "ARM", "MOT_EN_REQ", "NSLEEP_G", F)
C("C27", "100n", "+3V3", "GND", F)
R("R29", "100k", "MOT_EN_REQ", "GND", F, Note="GPIO6 floating/reset -> motor disabled")
R("R30", "10k", "NSLEEP_G", "MOT_nSLEEP", F)
C("C28", "10n", "MOT_nSLEEP", "GND", F, Note="10k x 10n = 0.1 ms glitch filter")
R("R31", "100k", "MOT_nSLEEP", "GND", F, Note="High level 3.0 V > VIH 1.5 V")
GATE_AND("U9", "ARM", "SERVO_PWM", "SERVO_SIG_G", F)
C("C29", "100n", "+3V3", "GND", F)
R("R32", "100k", "SERVO_PWM", "GND", F)
TP("TP16", "ARM", F)
TP("TP17", "MOT_nSLEEP", F)

# ---------------------------------------------------------------- G. DC motor driver
G = "G_MOTOR_DRV"
add("U10", "UAV_Actuator:DRV8876PWP", "DRV8876PWPR",
    "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
    {"1": "MOT_EN", "2": "MOT_PH", "3": "MOT_nSLEEP", "4": "MOT_nFAULT", "5": "MOT_VREF",
     "6": "MOT_IPROPI", "7": "MOT_IMODE", "8": "MOT_OUT1", "9": "GND", "10": "MOT_OUT2", "11": "VM",
     "12": "MOT_VCP", "13": "MOT_CPH", "14": "MOT_CPL", "15": "GND", "16": "GND", "17": "GND"}, G,
    fields={"MPN": "DRV8876PWPR", "Manufacturer": "Texas Instruments",
            "Datasheet": "https://www.ti.com/lit/ds/symlink/drv8876.pdf",
            "Verified": "TI SLVSDS7B pin table (PWP) checked pin-by-pin; PMODE=GND -> PH/EN mode"})
R("R33", "100k", "MOT_EN", "GND", G)
R("R34", "100k", "MOT_PH", "GND", G)
R("R35", "10k", "+3V3", "MOT_nFAULT", G)
R("R36", "1k", "+3V3", "LED_DRVF_A", G)
LED("D12", "RED DRV-FAULT", "LED_DRVF_A", "MOT_nFAULT", G)
R("R37", "10k", "+3V3", "MOT_VREF", G, Rating="1%")
R("R38", "15.4k", "MOT_VREF", "GND", G, Rating="1%  VREF = 2.00 V -> ITRIP = 0.80 A")
C("C30", "100n", "MOT_VREF", "GND", G)
R("R39", "2.49k", "MOT_IPROPI", "GND", G, Rating="1%  RIPROPI: 2.49 V = 1.0 A")
R("R40", "1k", "MOT_IPROPI", "MOT_IPROPI_ADC", G)
C("C31", "10n", "MOT_IPROPI_ADC", "GND", G)
R("R41", "62k", "MOT_IMODE", "GND", G, Rating="1%  IMODE level 3: cycle-by-cycle, OCP latched")
C("C32", "22n", "MOT_CPH", "MOT_CPL", G, Rating="50V X7R (VM-rated)")
C("C33", "100n", "MOT_VCP", "VM", G, Rating="25V X7R (>=16 V)")
C("C34", "100n", "VM", "GND", G, Rating="50V X7R")
C("C35", "10u", "VM", "GND", G, fp="C1210", Rating="50V X7R")
add("J7", "Connector_Generic:Conn_01x06", "MOTOR+ENC (Pololu)",
    "Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal",
    {"1": "GND", "2": "ENC_B_IN", "3": "ENC_A_IN", "4": "ENC_VCC", "5": "MOT_OUT2", "6": "MOT_OUT1"}, G,
    fields={"MPN": "SM06B-SRSS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "Pololu micro metal gearmotor encoder pinout: 1 GND, 2 B, 3 A, 4 VCC (2.7-18 V), "
                    "5 M2, 6 M1. Cable mapping (1:1?) [verify with Pololu 6-pin SH cable]"})
R("R42", "22", "+3V3", "ENC_VCC", G, Note="Limits fault current if the encoder cable is crushed")
R("R43", "100", "ENC_A_IN", "ENC_A", G)
R("R44", "100", "ENC_B_IN", "ENC_B", G)
C("C36", "1n", "ENC_A", "GND", G)
C("C37", "1n", "ENC_B", "GND", G)
R("R45", "10k", "+3V3", "ENC_A", G, dnp=True, Note="Pololu encoder has its own pull-ups (per product page)")
R("R46", "10k", "+3V3", "ENC_B", G, dnp=True)
TP("TP18", "MOT_OUT1", G)
TP("TP19", "MOT_OUT2", G)
TP("TP20", "MOT_IPROPI", G)
TP("TP21", "MOT_nFAULT", G)
TP("TP22", "MOT_EN", G)
TP("TP23", "MOT_PH", G)

# ---------------------------------------------------------------- H. Servo & limit switches
H = "H_SERVO_LIMIT"
add("J8", "Connector_Generic:Conn_01x03", "SERVO", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
    {"1": "SERVO_SIG", "2": "V_SERVO", "3": "GND"}, H,
    fields={"Note": "1=signal (3.3 V), 2=+V (only when R16 fitted), 3=GND. Standard S/+/- servo order."})
R("R47", "220", "SERVO_SIG_G", "SERVO_SIG", H)
C("C38", "10u", "V_SERVO", "GND", H, fp="C1210", Rating="25V X7R")
add("J9", "Connector_Generic:Conn_01x02", "LIM_OPEN",
    "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal",
    {"1": "LIM_OPEN_IN", "2": "GND"}, H,
    fields={"MPN": "SM02B-GHS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "NC microswitch to GND. Open/broken = limit reached."})
add("J10", "Connector_Generic:Conn_01x02", "LIM_CLOSE",
    "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal",
    {"1": "LIM_CLOSE_IN", "2": "GND"}, H,
    fields={"MPN": "SM02B-GHS-TB(LF)(SN)", "Manufacturer": "JST",
            "Note": "NC microswitch to GND. Open/broken = limit reached."})
ESD("D13", "LIM_OPEN_IN", H)
ESD("D14", "LIM_CLOSE_IN", H)
R("R48", "10k", "+3V3", "LIM_OPEN_IN", H)
R("R49", "1k", "LIM_OPEN_IN", "LIM_OPEN", H)
C("C39", "100n", "LIM_OPEN", "GND", H)
R("R50", "10k", "+3V3", "LIM_CLOSE_IN", H)
R("R51", "1k", "LIM_CLOSE_IN", "LIM_CLOSE", H)
C("C40", "100n", "LIM_CLOSE", "GND", H)

# ---------------------------------------------------------------- P. Power flags (ERC drivers)
P = "P_FLAGS"
for i, net in enumerate(["GND", "VBAT_FUSED", "VBAT_PROT", "5V_LOGIC", "V_ACT", "VM"], start=1):
    add(f"#FLG{i:02d}", "power:PWR_FLAG", "PWR_FLAG", "", {"1": net}, P)

BLOCK_TITLES = {
    "A_POWER_IN": "A. POWER INPUT: XT60 -> 5 A fuse -> ideal-diode reverse protection -> 22 V TVS",
    "B_BUCK_5V": "B. LOGIC POWER: LMR51430 buck 5.0 V -> LM66100 ideal diode -> DevKit 5V pin",
    "C_BUCK_VACT": "C. ACTUATOR POWER: LMR51430 buck 12.0 V (EN = ARM) -> VM select",
    "D_DEVKIT": "D. ESP32-S3-DevKitC-1 CARRIER (J1 = pins 1-22, J3 = pins 23-44)",
    "E_FC_IF": "E. FLIGHT CONTROLLER INTERFACE (Pixhawk 6C Mini, JST-GH)",
    "F_ARM_LOGIC": "F. HARDWARE ARM & ENABLE LOGIC (nSLEEP = ARM AND EN_REQ)",
    "G_MOTOR_DRV": "G. DC MOTOR DRIVER DRV8876 (PH/EN, ITRIP 0.8 A) + POLOLU MOTOR/ENCODER",
    "H_SERVO_LIMIT": "H. SERVO OPTION & LIMIT SWITCHES (NC to GND, fail-safe)",
    "P_FLAGS": "PWR_FLAG (ERC drivers)",
}
