"""Generate the project-local KiCad library (symbols + footprints).

Outputs (deterministic, safe to re-run):
  libraries/symbols/UAV_Actuator.kicad_sym
      - DRV8876PWP            : pins per TI SLVSDS7B Pin Functions table (PWP column)
      - ESP32-S3-DevKitC-1    : J1 = pins 1..22, J3 = pins 23..44 (J3 pin n -> 22+n),
                                per Espressif user guide v1.1 header block tables
  libraries/footprints/UAV_Actuator.pretty/ESP32-S3-DevKitC-1_Socket.kicad_mod
      - 2 x 1x22 female sockets, 2.54 mm pitch, rows 22.86 mm apart
        (Espressif dimension drawing DXF_ESP32-S3-DevKitC-1_V1.1_20220429:
         board 25.40 x 62.74 mm, header centres 1.27 mm from each long edge)
"""
from __future__ import annotations

import uuid
from pathlib import Path

from sexpr import dumps, q

ROOT = Path(__file__).resolve().parents[1]
SYM_OUT = ROOT / "libraries" / "symbols" / "UAV_Actuator.kicad_sym"
FP_DIR = ROOT / "libraries" / "footprints" / "UAV_Actuator.pretty"
NS = uuid.UUID("6f1b8c1e-0b7a-4d55-9a57-2b5c3c6a1a01")


def uid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


def font(size=1.27):
    return ["effects", ["font", ["size", size, size]]]


def prop(name, value, x, y, hide=False, justify=None):
    p = ["property", q(name), q(value), ["at", x, y, 0]]
    eff = font()
    if justify:
        eff.append(["justify", justify])
    if hide:
        eff.append(["hide", "yes"])
    p.append(eff)
    return p


def pin(ptype, x, y, angle, name, number, length=2.54, hidden=False):
    p = ["pin", ptype, "line", ["at", x, y, angle], ["length", length]]
    if hidden:
        p.append(["hide", "yes"])
    p += [["name", q(name), font()], ["number", q(number), font()]]
    return p


def rect(x1, y1, x2, y2):
    return ["rectangle", ["start", x1, y1], ["end", x2, y2],
            ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]


def symbol(name, ref, value, footprint, datasheet, descr, body, pins, ref_xy, val_xy, keywords=""):
    s = ["symbol", q(name),
         ["pin_names", ["offset", 1.016]],
         ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
         prop("Reference", ref, *ref_xy, justify="left"),
         prop("Value", value, *val_xy, justify="left"),
         prop("Footprint", footprint, 0, 0, hide=True),
         prop("Datasheet", datasheet, 0, 0, hide=True),
         prop("Description", descr, 0, 0, hide=True)]
    if keywords:
        s.append(prop("ki_keywords", keywords, 0, 0, hide=True))
    s.append(["symbol", q(f"{name}_0_1"), body])
    s.append(["symbol", q(f"{name}_1_1")] + pins)
    return s


def drv8876() -> list:
    # Pin numbers per TI SLVSDS7B (PWP). Pin *placement* is chosen for a readable schematic:
    # logic on the left, charge-pump/VM on top (caps drawn above), outputs right, grounds bottom.
    left = [("1", "EN/IN1", "input", 7.62), ("2", "PH/IN2", "input", 5.08),
            ("3", "~{SLEEP}", "input", 2.54), ("4", "~{FAULT}", "open_collector", 0.0),
            ("5", "VREF", "input", -2.54), ("6", "IPROPI", "output", -5.08),
            ("7", "IMODE", "input", -7.62), ("16", "PMODE", "input", -10.16)]
    top = [("11", "VM", "power_in", -7.62), ("12", "VCP", "passive", -2.54),
           ("13", "CPH", "passive", 2.54), ("14", "CPL", "passive", 7.62)]
    right = [("10", "OUT2", "output", 2.54), ("8", "OUT1", "output", 0.0)]
    bottom = [("15", "GND", "power_in", -2.54), ("9", "PGND", "power_in", 0.0),
              ("17", "PAD", "power_in", 2.54)]
    pins = [pin(t, -12.7, y, 0, n, num) for num, n, t, y in left]
    pins += [pin(t, x, 15.24, 270, n, num) for num, n, t, x in top]
    pins += [pin(t, 12.7, y, 180, n, num) for num, n, t, y in right]
    pins += [pin(t, x, -15.24, 90, n, num) for num, n, t, x in bottom]
    return symbol(
        "DRV8876PWP", "U", "DRV8876PWP",
        "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
        "https://www.ti.com/lit/ds/symlink/drv8876.pdf",
        "37V 3.5A-peak H-bridge motor driver, IPROPI current sense/regulation, HTSSOP-16 PowerPAD "
        "(pins per TI SLVSDS7B PWP)",
        rect(-10.16, 12.7, 10.16, -12.7), pins, (11.43, 13.97), (11.43, -13.97),
        "motor driver H-bridge brushed DC")


# Espressif ESP32-S3-DevKitC-1 v1.1 header tables (user guide "Header Block").
J1 = [("3V3", "power_out"), ("3V3", "passive"), ("RST", "passive"), ("GPIO4", "bidirectional"),
      ("GPIO5", "bidirectional"), ("GPIO6", "bidirectional"), ("GPIO7", "bidirectional"),
      ("GPIO15", "bidirectional"), ("GPIO16", "bidirectional"), ("GPIO17", "bidirectional"),
      ("GPIO18", "bidirectional"), ("GPIO8", "bidirectional"), ("GPIO3", "bidirectional"),
      ("GPIO46", "bidirectional"), ("GPIO9", "bidirectional"), ("GPIO10", "bidirectional"),
      ("GPIO11", "bidirectional"), ("GPIO12", "bidirectional"), ("GPIO13", "bidirectional"),
      ("GPIO14", "bidirectional"), ("5V", "power_in"), ("GND", "power_in")]
J3 = [("GND", "power_in"), ("TX/GPIO43", "bidirectional"), ("RX/GPIO44", "bidirectional"),
      ("GPIO1", "bidirectional"), ("GPIO2", "bidirectional"), ("GPIO42", "bidirectional"),
      ("GPIO41", "bidirectional"), ("GPIO40", "bidirectional"), ("GPIO39", "bidirectional"),
      ("GPIO38", "bidirectional"), ("GPIO37", "bidirectional"), ("GPIO36", "bidirectional"),
      ("GPIO35", "bidirectional"), ("GPIO0", "bidirectional"), ("GPIO45", "bidirectional"),
      ("GPIO48", "bidirectional"), ("GPIO47", "bidirectional"), ("GPIO21", "bidirectional"),
      ("GPIO20", "bidirectional"), ("GPIO19", "bidirectional"), ("GND", "power_in"),
      ("GND", "power_in")]


def devkit() -> list:
    pins = []
    for i, (n, t) in enumerate(J1):
        pins.append(pin(t, -17.78, 27.94 - 2.54 * i, 0, n, str(i + 1)))
    for i, (n, t) in enumerate(J3):
        pins.append(pin(t, 17.78, 27.94 - 2.54 * i, 180, n, str(23 + i)))
    body = rect(-15.24, 30.48, 15.24, -27.94)
    return symbol(
        "ESP32-S3-DevKitC-1", "J", "ESP32-S3-DevKitC-1",
        "UAV_Actuator:ESP32-S3-DevKitC-1_Socket",
        "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html",
        "Espressif ESP32-S3-DevKitC-1 plugged into 2x 1x22 sockets. Pins 1-22 = J1-1..22, "
        "pins 23-44 = J3-1..22",
        body, pins, (-15.24, 31.75), (-15.24, -30.48), "ESP32 devkit socket carrier")


def write_symbols() -> None:
    lib = ["kicad_symbol_lib", ["version", 20251024], ["generator", q("uav_actuator_gen")],
           ["generator_version", q("1.0")], drv8876(), devkit()]
    SYM_OUT.parent.mkdir(parents=True, exist_ok=True)
    SYM_OUT.write_text(dumps(lib) + "\n", encoding="utf-8")


def fp_line(x1, y1, x2, y2, layer, width, key):
    return ["fp_line", ["start", x1, y1], ["end", x2, y2],
            ["stroke", ["width", width], ["type", "solid"]], ["layer", q(layer)], ["uuid", q(uid(key))]]


def fp_rect(x1, y1, x2, y2, layer, width, key):
    return ["fp_rect", ["start", x1, y1], ["end", x2, y2],
            ["stroke", ["width", width], ["type", "solid"]], ["fill", "no"],
            ["layer", q(layer)], ["uuid", q(uid(key))]]


def fp_text(text, x, y, layer, key, size=1.0):
    return ["fp_text", "user", q(text), ["at", x, y, 0], ["layer", q(layer)], ["uuid", q(uid(key))],
            ["effects", ["font", ["size", size, size], ["thickness", 0.15]]]]


def write_devkit_footprint() -> None:
    name = "ESP32-S3-DevKitC-1_Socket"
    pitch, row = 2.54, 22.86
    # Board outline relative to J1 pin 1 (0,0): x -1.27..24.13; y -1.40..61.34
    # (62.74 mm long, last pin centre 8.00 mm from the USB end; antenna end is y<0).
    bx1, bx2, by1, by2 = -1.27, 24.13, -1.40, 61.34
    fp = ["footprint", q(name), ["version", 20260206], ["generator", q("uav_actuator_gen")],
          ["layer", q("F.Cu")],
          ["descr", q("Socket carrier for Espressif ESP32-S3-DevKitC-1: 2x 1x22 female headers, "
                      "2.54 mm pitch, rows 22.86 mm apart. Outline per Espressif DXF v1.1 (approx. "
                      "end margins).")],
          ["tags", q("ESP32-S3 DevKitC socket 2.54mm")],
          ["property", q("Reference"), q("REF**"), ["at", row / 2, by1 - 2.0, 0], ["layer", q("F.SilkS")],
           ["uuid", q(uid("fp-ref"))], ["effects", ["font", ["size", 1, 1], ["thickness", 0.15]]]],
          ["property", q("Value"), q(name), ["at", row / 2, by2 + 2.0, 0], ["layer", q("F.Fab")],
           ["uuid", q(uid("fp-val"))], ["effects", ["font", ["size", 1, 1], ["thickness", 0.15]]]],
          ["attr", "through_hole"]]
    # silkscreen: the two socket strips
    for side, x in (("L", 0.0), ("R", row)):
        fp.append(fp_rect(x - 1.33, -1.33, x + 1.33, 21 * pitch + 1.33, "F.SilkS", 0.12, f"silk-{side}"))
    # pin-1 marks
    fp.append(fp_line(-2.2, -1.33, -2.2, 1.0, "F.SilkS", 0.12, "pin1-mark"))
    # fab: DevKit outline + labels
    fp.append(fp_rect(bx1, by1, bx2, by2, "F.Fab", 0.1, "fab-outline"))
    fp.append(fp_text("ANTENNA END (keep copper out under overhang)", row / 2, by1 + 1.5, "F.Fab",
                      "fab-ant", 0.8))
    fp.append(fp_text("USB END", row / 2, by2 - 1.5, "F.Fab", "fab-usb", 0.8))
    fp.append(fp_text("J1", 0, -3.0, "F.SilkS", "silk-j1"))
    fp.append(fp_text("J3", row, -3.0, "F.SilkS", "silk-j3"))
    # courtyard around the plugged-in DevKit
    fp.append(fp_rect(bx1 - 0.5, by1 - 0.5, bx2 + 0.5, by2 + 0.5, "F.CrtYd", 0.05, "crtyd"))
    for i in range(22):
        for base, x in ((1, 0.0), (23, row)):
            num = base + i
            shape = "rect" if num in (1, 23) else "circle"
            fp.append(["pad", q(str(num)), "thru_hole", shape, ["at", x, round(i * pitch, 4)],
                       ["size", 1.7, 1.7], ["drill", 1], ["layers", q("*.Cu"), q("*.Mask")],
                       ["remove_unused_layers", "no"], ["uuid", q(uid(f"pad-{num}"))]])
    fp.append(["embedded_fonts", "no"])
    FP_DIR.mkdir(parents=True, exist_ok=True)
    (FP_DIR / f"{name}.kicad_mod").write_text(dumps(fp) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_symbols()
    write_devkit_footprint()
    print(f"wrote {SYM_OUT.relative_to(ROOT)} and {FP_DIR.relative_to(ROOT)}")
