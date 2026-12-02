"""Hand-made schematic placement for generate_schematic.py (readable, wired schematic).

Units: g = 2.54 mm grid. POS[ref] = (x_g, y_g, rotation, mirror) with mirror in (None, "x", "y").
KiCad transform (verified with .tmp/pwrtest/mirror.py): rotate CCW first, then mirror.

Connection styles (see generate_schematic.py):
  * PER_PIN_POWER nets get a power symbol on every pin (GND, +3V3).
  * Other POWER_NETS are wired inside each block and get ONE power symbol per block.
  * Signal nets are wired inside a block; nets that leave the block get ONE net label.
  * LABEL_PINS: pins that get their own label instead of being wired (used where wiring would
    cross other nets; the label name is the net name, so connectivity is unchanged).
  * LOCAL_POWER_PINS: pins of a wired power net that get their own power symbol.
"""

PAPER = ("A2", 594.0, 420.0)

# Block frames (x0, y0, x1, y1) in g, with titles from design.BLOCK_TITLES
FRAMES = {
    "A_POWER_IN":    (5, 5, 85, 52),
    "B_BUCK_5V":     (87, 5, 142, 52),
    "C_BUCK_VACT":   (144, 5, 228, 52),
    "D_DEVKIT":      (5, 54, 71, 113),
    "E_FC_IF":       (73, 54, 140, 113),
    "F_ARM_LOGIC":   (142, 54, 228, 113),
    "G_MOTOR_DRV":   (5, 115, 85, 158),
    "H_SERVO_LIMIT": (87, 115, 140, 158),
    "P_FLAGS":       (142, 115, 180, 135),
}

B = 87   # block B x offset (g)
Cx = 144  # block C x offset (g)

POS = {
    # ---------------- A. power input ----------------
    "J1": (10, 17, 180, None),
    "F1": (16, 16, 90, None),
    "TP1": (22.5, 13.5, 0, None),
    "C2": (20, 18.5, 0, None),
    "C1": (18, 25.5, 180, None),
    "Q1": (27, 17, 90, "y"),
    "U1": (27, 26, 0, None),
    "D1": (34, 20, 0, "y"),
    "TP2": (37.5, 13.5, 0, None),
    "C3": (42, 18.5, 0, None),
    "C4": (46, 18.5, 0, None),
    "R1": (50, 18.5, 0, None),
    "D2": (50, 23, 90, None),
    "R2": (55, 18.5, 0, None),
    "R3": (55, 23, 0, None),
    "C5": (58.5, 23, 0, None),
    "TP3": (13, 21, 0, None),
    # ---------------- B. buck 5 V ----------------
    "C6": (B + 2, 18.5, 0, None), "C7": (B + 5.5, 18.5, 0, None), "C8": (B + 9, 18.5, 0, None),
    "R6": (B + 10, 27.5, 0, None), "R7": (B + 10, 32, 0, None),
    "U2": (B + 17, 24, 0, None),
    "C9": (B + 24, 20.5, 0, None),
    "L1": (B + 28, 24, 90, None),
    "TP4": (B + 31.5, 21, 0, None),
    "C10": (B + 32, 27.5, 0, None), "C11": (B + 35.5, 27.5, 0, None),
    "R4": (B + 25, 29.5, 0, None), "R5": (B + 25, 34, 0, None),
    "R8": (B + 39, 30.5, 0, None), "D3": (B + 39, 35, 90, None),
    "U3": (B + 45, 25, 0, None),
    "TP5": (B + 50, 21, 0, None),
    "C12": (B + 52, 27.5, 0, None),
    # ---------------- C. buck 12 V ----------------
    "C13": (Cx + 2, 18.5, 0, None), "C14": (Cx + 5.5, 18.5, 0, None), "C15": (Cx + 9, 18.5, 0, None),
    "U4": (Cx + 17, 24, 0, None),
    "C16": (Cx + 24, 20.5, 0, None),
    "L2": (Cx + 28, 24, 90, None),
    "TP6": (Cx + 31.5, 21, 0, None),
    "C17": (Cx + 32, 27.5, 0, None), "C18": (Cx + 35.5, 27.5, 0, None), "C19": (Cx + 39, 27.5, 0, None),
    "R9": (Cx + 25, 29.5, 0, None), "R10": (Cx + 25, 34, 0, None),
    "R11": (Cx + 43, 30.5, 0, None), "D4": (Cx + 43, 35, 90, None),
    "R12": (Cx + 50, 30.5, 0, None), "R13": (Cx + 50, 35, 0, None), "C20": (Cx + 53.5, 35, 0, None),
    "R14": (Cx + 60, 24, 90, None),
    "R15": (Cx + 60, 18, 90, None),
    "R16": (Cx + 60, 30, 90, None),
    "TP7": (Cx + 65, 21, 0, None),
    # ---------------- D. DevKit ----------------
    "J2": (38, 84, 0, None),
    "C21": (9, 75, 0, None), "C22": (12, 75, 0, None),
    "TP8": (16, 76, 180, None),
    "TP9": (25, 75, 90, None),
    "TP10": (52, 74, 270, None), "TP11": (56, 75, 270, None), "TP12": (49, 87, 0, None),
    "J3": (58, 80, 0, "x"),          # flipped so DBG3..DBG0 line up with GPIO42..39
    "R17": (20, 92, 270, None), "D5": (15.5, 92, 0, None),
    "R18": (52, 90, 90, None), "D6": (57, 90, 180, None),
    # ---------------- E. FC interface ----------------
    "J4": (77, 70, 0, "y"),
    "D7": (86, 65.5, 270, None),
    "R19": (92, 64, 90, None),
    "R20": (96, 60.5, 180, None),
    "U5": (107, 64, 0, None),
    "C23": (114, 60.5, 0, None),
    "TP14": (113, 66, 180, None),
    "D8": (86, 77.5, 270, None),
    "R21": (92, 76, 270, None),
    "TP15": (97, 78, 180, None),
    "J5": (77, 88, 0, "y"),
    "D9": (86, 87.5, 270, None),
    "R22": (92, 86, 90, None),
    "R23": (96, 89.5, 0, None),
    "U6": (107, 86, 0, None),
    "C24": (114, 82.5, 0, None),
    "TP13": (113, 88, 180, None),
    # ---------------- F. ARM logic ----------------
    "J6": (146, 70, 0, "y"),
    "R24": (154, 61.5, 0, None),
    "D10": (158, 64.5, 270, None),
    "D11": (154, 70.5, 270, None),
    "R25": (162, 69, 90, None),
    "R26": (167, 71.5, 0, None), "C25": (170, 71.5, 0, None),
    "U7": (180, 69, 0, None),
    "C26": (186, 62.5, 0, None),
    "R27": (189, 72.5, 0, None),
    "R28": (194, 65, 90, None),
    "TP16": (196, 71.5, 180, None),
    "U8": (209, 82, 0, None),
    "C27": (215, 76.5, 0, None),
    "R30": (218, 82, 90, None),
    "C28": (222, 84.5, 0, None), "R31": (224, 84.5, 0, None),
    "TP17": (223, 79, 0, None),
    "U9": (209, 98, 0, None),
    "C29": (215, 92.5, 0, None),
    "R29": (190, 105, 0, None), "R32": (196, 105, 0, None),
    # ---------------- G. motor driver ----------------
    "U10": (40, 136, 0, None),
    "C33": (36, 126, 270, None),
    "C32": (43, 126, 90, None),
    "C34": (30, 127.5, 0, None), "C35": (27, 127.5, 0, None),
    "R37": (17, 132.5, 0, None), "R38": (19, 140.5, 0, None), "C30": (15.5, 140.5, 0, None),
    "TP20": (22, 140, 180, None), "R40": (25, 141.5, 0, None), "C31": (25, 147, 0, None),
    "R39": (28, 141, 0, None), "R41": (31, 142, 0, None),
    "J7": (66, 133, 0, None),
    "TP19": (47, 133, 0, None), "TP18": (55, 138.5, 180, None),
    "R44": (61, 132, 270, None), "R43": (57, 133, 270, None), "R42": (52, 134, 90, None),
    "C36": (68, 143.5, 0, None), "C37": (72, 143.5, 0, None),
    "R45": (76, 143.5, 0, None), "R46": (80, 143.5, 0, None),
    "R33": (12, 124.5, 0, None), "TP22": (16, 121, 0, None),
    "R34": (22, 124.5, 0, None), "TP23": (26, 121, 0, None),
    "R35": (12, 149.5, 0, None), "R36": (16, 146.5, 0, None), "D12": (16, 151, 90, None),
    "TP21": (20, 154, 180, None),
    # ---------------- H. servo + limit switches ----------------
    "J8": (91, 124, 0, "y"),
    "R47": (98, 123, 270, None),
    "C38": (97, 128.5, 0, None),
    "J9": (91, 136, 0, "y"),
    "D13": (96, 137.5, 270, None),
    "R48": (100, 131.5, 0, None),
    "R49": (106, 135, 90, None),
    "C39": (110, 137.5, 0, None),
    "J10": (91, 149, 0, "y"),
    "D14": (96, 150.5, 270, None),
    "R50": (100, 144.5, 0, None),
    "R51": (106, 148, 90, None),
    "C40": (110, 150.5, 0, None),
    # ---------------- PWR_FLAGs ----------------
    "#FLG01": (147, 124, 0, None),
    "#FLG02": (152, 126, 180, None),
    "#FLG03": (158, 126, 180, None),
    "#FLG04": (164, 126, 180, None),
    "#FLG05": (170, 126, 180, None),
    "#FLG06": (176, 126, 180, None),
}

PER_PIN_POWER = {"GND": "power:GND", "+3V3": "power:+3V3"}
POWER_NETS = {"VBAT_PROT": "power:VCC", "5V_LOGIC": "power:VCC", "5V_DEVKIT": "power:VCC",
              "V_ACT": "power:VCC", "VM": "power:VCC"}

LABEL_PINS = {
    ("U4", "5"),                                      # Buck#2 EN = ARM (from block F)
    ("R16", "2"),                                     # V_SERVO to block H
    ("U8", "2"), ("U9", "2"),                         # gate B inputs from DevKit
    ("R29", "1"), ("R32", "1"),                       # their pull-downs
    ("U10", "1"), ("U10", "2"), ("U10", "3"), ("U10", "4"),
    ("C36", "1"), ("C37", "1"), ("R45", "2"), ("R46", "2"),
}
LOCAL_POWER_PINS = {("R15", "1"), ("R6", "1")}

# Block-local nets that still get ONE name label (connector nets, switch nodes, motor outputs)
# so that the PCB and the netlist carry meaningful names / net classes.
NAMED_NETS = {"VBAT_RAW", "VBAT_FUSED", "SW1", "SW2", "MOT_OUT1", "MOT_OUT2", "FC_TX_IN",
              "FC_RX_OUT", "FC_PWM_IN", "ARM_IN", "ARM_SRC", "LIM_OPEN_IN", "LIM_CLOSE_IN",
              "SERVO_SIG"}
