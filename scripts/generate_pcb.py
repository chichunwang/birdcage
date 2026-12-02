"""Generate hardware/UAV_Actuator.kicad_pcb (placement stage) from scripts/design.py.

Run with KiCad's bundled Python (pcbnew):
    "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" scripts/generate_pcb.py [--force]

* Footprints are linked to schematic symbols via the deterministic symbol UUIDs used by
  generate_schematic.py, so `kicad-cli pcb drc --schematic-parity` can check consistency.
* Placement is explicit (PLACEMENT / GRIDS below). No routing is done at this stage.
* Refuses to overwrite a board edited after the last generation unless --force.
* Board stack-up / rules: 2 layers, 1 oz, 1.6 mm, net classes in the .kicad_pro, custom rules in
  UAV_Actuator.kicad_dru (see docs/pcb_layout.md for the trace-width calculation).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "hardware"
PCB = HW / "UAV_Actuator.kicad_pcb"
PRO = HW / "UAV_Actuator.kicad_pro"
STATE = Path(__file__).with_name(".gen_state.json")
FPDIR = Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints")
LOCAL_FP = ROOT / "libraries" / "footprints"
SCH_NS = uuid.UUID("2d0c9a52-7a3e-4c1e-8f5d-5b8f1c6e0b11")   # must match generate_schematic.py

BOARD_W, BOARD_H = 83.0, 74.0
SHIFT_Y_FROM, SHIFT_Y = 36.0, 9.0   # Rev 0.2 layout: everything below the buck band moved down 9 mm

import power_layout  # noqa: E402

# Parts moved out of the buck band when the TI-style buck cells were introduced (Rev 0.2)
RELOCATED = {
    "C21": (47.0, 11.5, 90, "F"), "C22": (47.0, 15.5, 90, "F"),
    "R14": (5.5, 41.0, 0, "F"), "R16": (5.5, 43.6, 0, "F"), "R15": (10.5, 41.0, 180, "F"),
    "R12": (14.5, 41.0, 0, "F"), "R13": (17.8, 41.0, 0, "F"), "C20": (21.1, 41.0, 0, "F"),
    "U3": (33.0, 41.0, 0, "F"), "C12": (36.5, 41.0, 90, "F"),
    "TP4": (30.0, 33.0, 0, "B"), "TP5": (39.0, 43.0, 0, "B"),
    "TP6": (2.0, 36.5, 0, "B"), "TP7": (5.0, 45.8, 0, "B"),   # TP7 clear of TP18/TP19 (review 2)
    "C34": (8.5, 51.0, 180, "F"),   # 100 nF right at the DRV8876 VM pin (review 1, item 2)
}

# B.Cu "no tracks" area under the DRV8876 (thermal pad heat spreading + GND return)
# (Rev 0.2b: only under the exposed pad, so the 0.65 mm-pitch logic pins can still escape)
DRIVER_KEEPOUT = [(12.2, 49.3), (15.8, 49.3), (15.8, 54.7), (12.2, 54.7)]
SHEET_OFFSET = (60.0, 50.0)      # board top-left corner on the A4 sheet (mm)
DEVKIT_PIN1 = (57.0, 2.6)

# ref -> (x, y, rotation_deg, side)   side: "F" top, "B" bottom
PLACEMENT: dict[str, tuple] = {
    # --- A. power entry (top-left) ---
    "J1": (17.5, 12.0, 90, "F"), "F1": (25.0, 4.8, 0, "F"), "Q1": (32.0, 4.8, 0, "F"),
    "U1": (32.0, 10.0, 0, "F"), "C1": (27.5, 10.0, 90, "F"), "C2": (27.5, 13.6, 0, "F"),
    "D1": (36.6, 4.8, 0, "F"), "C3": (43.6, 5.4, 0, "F"), "C4": (36.8, 9.6, 90, "F"),
    "R2": (40.5, 11.8, 0, "F"), "R3": (40.5, 14.2, 0, "F"), "C5": (44.0, 14.2, 0, "F"),
    # --- LED column next to the DevKit (resistor x=50, LED x=53) ---
    "R1": (50.0, 3.0, 0, "F"), "D2": (53.3, 3.0, 180, "F"),
    "R8": (50.0, 6.0, 0, "F"), "D3": (53.3, 6.0, 180, "F"),
    "R11": (50.0, 9.0, 0, "F"), "D4": (53.3, 9.0, 180, "F"),
    "R17": (50.0, 12.0, 0, "F"), "D5": (53.3, 12.0, 180, "F"),
    "R18": (50.0, 15.0, 0, "F"), "D6": (53.3, 15.0, 180, "F"),
    "R36": (50.0, 18.0, 0, "F"), "D12": (53.3, 18.0, 180, "F"),
    # --- B. buck 5 V (centre) ---
    "U2": (36.0, 23.0, 180, "F"), "C6": (36.0, 19.6, 0, "F"), "C7": (31.4, 20.6, 90, "F"),
    "C8": (39.6, 20.4, 90, "F"), "C9": (36.0, 26.2, 0, "F"), "L1": (44.6, 24.0, 0, "F"),
    "C10": (42.4, 30.8, 0, "F"), "C11": (47.4, 30.8, 0, "F"),
    "R4": (31.4, 24.4, 0, "F"), "R5": (31.4, 26.8, 0, "F"), "R6": (31.4, 29.2, 0, "F"),
    "R7": (31.4, 31.6, 0, "F"), "U3": (36.4, 33.0, 0, "F"), "C12": (39.8, 34.6, 90, "F"),
    "C21": (53.0, 22.6, 90, "F"), "C22": (53.0, 26.4, 90, "F"),
    # --- C. buck 12 V (left) ---
    "U4": (7.0, 23.2, 180, "F"), "C13": (7.0, 19.6, 0, "F"), "C14": (2.6, 22.6, 90, "F"),
    "C15": (10.6, 20.8, 90, "F"), "C16": (7.0, 26.4, 0, "F"), "L2": (16.6, 24.4, 0, "F"),
    "C17": (25.2, 20.8, 0, "F"), "C18": (25.2, 24.4, 0, "F"), "C19": (25.2, 28.0, 0, "F"),
    "R9": (2.6, 26.8, 90, "F"), "R10": (5.4, 29.2, 0, "F"),
    "R12": (9.4, 31.8, 0, "F"), "R13": (12.8, 31.8, 0, "F"), "C20": (16.2, 31.8, 0, "F"),
    "R14": (21.0, 32.4, 0, "F"), "R15": (21.0, 35.2, 0, "F"), "R16": (26.0, 32.4, 0, "F"),
    # --- G. motor driver (left middle) ---
    "J7": (3.4, 41.0, 270, "F"), "U10": (14.0, 43.0, 180, "F"),
    "C33": (8.6, 39.0, 90, "F"), "C34": (8.6, 43.0, 90, "F"), "C32": (8.6, 46.6, 90, "F"),
    "C35": (11.6, 36.8, 90, "F"), "C38": (25.0, 50.4, 0, "F"),
    "J8": (2.0, 49.2, 0, "F"),
    # --- E/F. logic ICs (centre bottom) ---
    "U5": (31.6, 39.0, 0, "F"), "C23": (31.6, 42.2, 0, "F"),
    "U6": (37.2, 39.0, 0, "F"), "C24": (37.2, 42.2, 0, "F"),
    "U7": (42.8, 39.0, 0, "F"), "C26": (42.8, 42.2, 0, "F"),
    "U8": (31.6, 45.6, 0, "F"), "C27": (31.6, 48.8, 0, "F"),
    "U9": (37.2, 45.6, 0, "F"), "C29": (37.2, 48.8, 0, "F"),
    "J3": (53.0, 39.6, 0, "F"),
    # --- bottom-edge connectors (openings face the bottom edge) ---
    "J4": (7.5, 61.6, 0, "F"), "J5": (18.6, 61.6, 0, "F"), "J6": (27.6, 61.6, 0, "F"),
    "J9": (36.0, 61.6, 0, "F"), "J10": (44.4, 61.6, 0, "F"),
    # ESD row right above the connectors
    "D7": (6.0, 57.2, 0, "F"), "D8": (9.4, 57.2, 0, "F"), "D9": (18.6, 57.2, 0, "F"),
    "D10": (25.6, 57.2, 0, "F"), "D11": (29.0, 57.2, 0, "F"), "D13": (36.0, 57.2, 0, "F"),
    "D14": (44.4, 57.2, 0, "F"),
    # --- DevKit sockets ---
    "J2": (DEVKIT_PIN1[0], DEVKIT_PIN1[1], 0, "F"),
    # --- test points on the bottom side, under their nets ---
    "TP1": (25.0, 8.4, 0, "B"), "TP2": (37.0, 13.4, 0, "B"), "TP3": (22.0, 16.0, 0, "B"),
    "TP4": (47.0, 27.0, 0, "B"), "TP5": (41.0, 36.0, 0, "B"), "TP6": (25.0, 25.0, 0, "B"),
    "TP7": (17.0, 35.0, 0, "B"), "TP8": (53.0, 31.0, 0, "B"), "TP9": (60.5, 7.7, 0, "B"),
    "TP10": (76.4, 5.1, 0, "B"), "TP11": (76.4, 8.2, 0, "B"), "TP12": (76.4, 43.2, 0, "B"),
    "TP13": (37.0, 36.0, 0, "B"), "TP14": (31.5, 36.0, 0, "B"), "TP15": (60.5, 25.5, 0, "B"),
    "TP16": (45.0, 36.0, 0, "B"), "TP17": (28.0, 36.0, 0, "B"), "TP18": (8.0, 36.0, 0, "B"),
    "TP19": (11.0, 36.0, 0, "B"), "TP20": (24.0, 47.0, 0, "B"), "TP21": (27.5, 47.0, 0, "B"),
    "TP22": (20.0, 36.0, 0, "B"), "TP23": (23.0, 36.0, 0, "B"),
}

# (refs, x0, y0, columns, dx, dy, rotation) -> 0603 grids near their circuits
GRIDS = [
    # DRV8876 logic-side passives (right of U10)
    (["R33", "R34", "R41", "R39", "R40", "C31", "R37", "R38", "C30", "R35", "R31"],
     20.4, 38.0, 3, 3.3, 2.5, 0),
    # encoder / servo passives (below U10)
    (["R42", "R43", "R44", "C36", "C37", "R45", "R46", "R47"], 7.6, 49.4, 4, 3.3, 2.0, 0),
    # enable-logic passives (right of U7/U9)
    (["R29", "R30", "C28", "R32", "R27", "R28", "C25"], 41.6, 45.0, 3, 3.3, 2.4, 0),
    # FC / ARM / limit front-end resistors (band above the ESD row)
    (["R19", "R20", "R22", "R23", "R21", "R24", "R25", "R26", "R48", "R49", "C39", "R50", "R51",
      "C40"], 6.6, 53.4, 7, 3.3, 2.2, 0),
]

SILK_REF_HIDDEN = ("Resistor_SMD:", "Capacitor_SMD:C_0603", "Capacitor_SMD:C_0805")  # refs on F.Fab only
NETLIST = ROOT / "outputs" / "reports" / "UAV_Actuator.net"
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"


def netlist_map() -> dict[tuple[str, str], str]:
    """(ref, pad) -> net name exactly as KiCad names it (incl. 'unconnected-(...)' nets)."""
    import subprocess
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from sexpr import find, find_all, parse
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(NETLIST),
                    str(HW / "UAV_Actuator.kicad_sch")], check=True, capture_output=True)
    tree = parse(NETLIST.read_text(encoding="utf-8"))
    out = {}
    for net in find_all(find(tree, "nets"), "net"):
        name = str(find(net, "name")[1])
        for node in find_all(net, "node"):
            out[(str(find(node, "ref")[1]), str(find(node, "pin")[1]))] = name
    return out


def uid_sym(ref: str) -> str:
    return str(uuid.uuid5(SCH_NS, f"sym:{ref}"))


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def load_fp(fpid: str):
    lib, name = fpid.split(":")
    base = LOCAL_FP if lib == "UAV_Actuator" else FPDIR
    fp = pcbnew.FootprintLoad(str(base / f"{lib}.pretty"), name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def resolve_positions() -> dict[str, tuple]:
    pos = dict(PLACEMENT)
    for refs, x0, y0, cols, dx, dy, rot in GRIDS:
        for i, r in enumerate(refs):
            pos[r] = (round(x0 + (i % cols) * dx, 3), round(y0 + (i // cols) * dy, 3), rot, "F")
    # Rev 0.2: shift the lower half down, drop the old buck-band positions, apply cells + relocations
    for r, (x, y, rot, side) in list(pos.items()):
        if y >= SHIFT_Y_FROM and r != "J2":
            pos[r] = (x, round(y + SHIFT_Y, 3), rot, side)
    cell_place, _ = power_layout.all_cells()
    for r, (x, y, rot) in cell_place.items():
        pos[r] = (x, y, rot, "F")
    pos.update(RELOCATED)
    board_parts = [p.ref for p in design.PARTS if p.footprint]
    missing = [r for r in board_parts if r not in pos]
    extra = [r for r in pos if r not in board_parts]
    if missing or extra:
        raise SystemExit(f"placement table mismatch: missing={missing} extra={extra}")
    return pos


def setup_board(board) -> None:
    ds = board.GetDesignSettings()
    board.SetCopperLayerCount(2)
    ds.SetBoardThickness(mm(1.6))
    ds.m_MinClearance = mm(0.2)
    ds.m_TrackMinWidth = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_HoleClearance = mm(0.25)
    # outline
    rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECTANGLE)
    rect.SetStart(pcbnew.VECTOR2I(mm(0), mm(0)))
    rect.SetEnd(pcbnew.VECTOR2I(mm(BOARD_W), mm(BOARD_H)))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(mm(0.1))
    board.Add(rect)
    # title / fab notes
    tb = board.GetTitleBlock()
    tb.SetTitle("UAV Actuator Carrier")
    tb.SetRevision("0.1")
    tb.SetDate("2026-12-02")
    tb.SetCompany("PROTOTYPE - NOT RELEASED FOR FABRICATION")
    for text, y in (("UAV ACTUATOR REV 0.1 PROTOTYPE", 1.2), ):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(pcbnew.B_SilkS)
        t.SetPosition(pcbnew.VECTOR2I(mm(28), mm(BOARD_H - 3.0)))
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
        t.SetMirrored(True)
        board.Add(t)


def add_zones(board, nets) -> None:
    gnd = nets.get("GND") or nets["/GND"]
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetZoneName(f"GND_{'TOP' if layer == pcbnew.F_Cu else 'BOT'}")
        poly = z.Outline()
        poly.NewOutline()
        for x, y in ((0.3, 0.3), (BOARD_W - 0.3, 0.3), (BOARD_W - 0.3, BOARD_H - 0.3), (0.3, BOARD_H - 0.3)):
            poly.Append(mm(x), mm(y))
        z.SetMinThickness(mm(0.25))
        z.SetLocalClearance(mm(0.3))
        # SMD pads solid (low inductance for decoupling/GND returns), thermal spokes on THT only
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetAssignedPriority(0)
        board.Add(z)
    # no copper pour under the antenna end of the ESP32-S3 module (tracks to J1/J3 pins allowed)
    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetZoneName("ANTENNA_NO_POUR")
    ka.SetLayerSet(pcbnew.LSET.AllCuMask())
    ka.SetDoNotAllowZoneFills(True)
    ka.SetDoNotAllowTracks(False)
    ka.SetDoNotAllowVias(False)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowFootprints(False)
    poly = ka.Outline()
    poly.NewOutline()
    # Between the two socket rows only (no pads inside), so the Specctra export's keepout does
    # not block the J1/J3 pin 1-3 connections.
    x0, x1 = DEVKIT_PIN1[0] + 1.4, DEVKIT_PIN1[0] + 22.86 - 1.4
    for x, y in ((x0, 0.0), (x1, 0.0), (x1, 9.0), (x0, 9.0)):
        poly.Append(mm(x), mm(y))
    board.Add(ka)
    # 0.5 mm "no tracks" band along the board edge (keeps autorouted copper off the edge)
    band = pcbnew.ZONE(board)
    band.SetIsRuleArea(True)
    band.SetZoneName("EDGE_BAND_NO_TRACKS")
    band.SetLayerSet(pcbnew.LSET.AllCuMask())
    band.SetDoNotAllowTracks(True)
    band.SetDoNotAllowVias(True)
    band.SetDoNotAllowZoneFills(False)
    band.SetDoNotAllowPads(False)
    band.SetDoNotAllowFootprints(False)
    poly = band.Outline()
    poly.NewOutline()
    for x, y in ((0, 0), (BOARD_W, 0), (BOARD_W, BOARD_H), (0, BOARD_H)):
        poly.Append(mm(x), mm(y))
    poly.AddHole(pcbnew.SHAPE_LINE_CHAIN())
    hole = poly.Hole(0, 0)
    for x, y in ((0.5, 0.5), (BOARD_W - 0.5, 0.5), (BOARD_W - 0.5, BOARD_H - 0.5), (0.5, BOARD_H - 0.5)):
        hole.Append(mm(x), mm(y))
    hole.SetClosed(True)
    board.Add(band)


def add_power_copper(board, nets) -> None:
    """Locked, hand-designed copper of the buck cells (power_layout.py)."""
    def pad_net(ref, num):
        f = next(f for f in board.GetFootprints() if f.GetReference() == ref)
        return next(p for p in f.Pads() if p.GetNumber() == num).GetNetname()

    def resolve(net):
        if ":" in net:
            kind, ref = net.split(":")
            return pad_net(ref, {"FB": "4", "CB": "6", "EN": "5"}[kind])
        return net if net in nets else ("/" + net if "/" + net in nets else net)

    def add_track(net, w, pts, layer="F"):
        ni = nets[resolve(net)]
        for a, b in zip(pts[:-1], pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
            t.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
            t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu if layer == "F" else pcbnew.B_Cu)
            t.SetNet(ni)
            t.SetLocked(True)
            board.Add(t)

    def add_via(net, x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        v.SetDrill(mm(0.3))
        v.SetWidth(mm(0.6))
        v.SetNet(nets[resolve(net)])
        v.SetLocked(True)
        board.Add(v)

    def add_keepout(name, layer, pts):
        ka = pcbnew.ZONE(board)
        ka.SetIsRuleArea(True)
        ka.SetZoneName(name)
        ka.SetLayer(layer)
        ka.SetDoNotAllowTracks(True)
        ka.SetDoNotAllowVias(False)
        ka.SetDoNotAllowZoneFills(False)
        ka.SetDoNotAllowPads(False)
        ka.SetDoNotAllowFootprints(False)
        poly = ka.Outline()
        poly.NewOutline()
        for x, y in pts:
            poly.Append(mm(x), mm(y))
        board.Add(ka)

    _, copper = power_layout.all_cells()
    copper = copper + [("driver", {"tracks": [], "vias": [], "zones": [], "keepout_bcu": DRIVER_KEEPOUT})]
    trunk_tracks, trunk_vias = power_layout.board_routes()
    for net, w, pts, layer in trunk_tracks:
        add_track(net, w, pts, layer)
    for net, (x, y) in trunk_vias:
        add_via(net, x, y)
    for name, cu in copper:
        for tr in cu["tracks"]:
            add_track(*tr)
        for x, y in cu["vias"]:
            add_via("GND", x, y)
        for net, (x, y) in cu.get("net_vias", []):
            add_via(net, x, y)
        if cu.get("keepout_fcu"):
            add_keepout(f"{name}_FCU_NO_TRACKS", pcbnew.F_Cu, cu["keepout_fcu"])
        for net, poly_pts in cu["zones"]:
            z = pcbnew.ZONE(board)
            z.SetLayer(pcbnew.F_Cu)
            z.SetNet(nets[resolve(net)])
            z.SetZoneName(f"{name}_{net}")
            poly = z.Outline()
            poly.NewOutline()
            for x, y in poly_pts:
                poly.Append(mm(x), mm(y))
            z.SetMinThickness(mm(0.25))
            z.SetLocalClearance(mm(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetAssignedPriority(2)
            z.SetLocked(True)
            board.Add(z)
        add_keepout(f"{name}_BCU_NO_TRACKS", pcbnew.B_Cu, cu["keepout_bcu"])


def write_project_rules() -> None:
    pro = json.loads(PRO.read_text(encoding="utf-8"))
    ns = pro.setdefault("net_settings", {})

    def cls(name, width, clearance, via_d=0.6, via_drill=0.3, prio=0):
        return {"name": name, "track_width": width, "clearance": clearance, "via_diameter": via_d,
                "via_drill": via_drill, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                "bus_width": 12, "wire_width": 6, "line_style": 0, "priority": prio,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                "tuning_profile": ""}
    ns["classes"] = [cls("Default", 0.25, 0.2, prio=2147483647),
                     cls("HighCurrent", 1.2, 0.2, 0.8, 0.4, 0),
                     cls("Motor", 0.6, 0.2, 0.8, 0.4, 1),
                     cls("Power", 0.5, 0.2, 0.6, 0.3, 2),
                     cls("GND", 0.5, 0.2, 0.6, 0.3, 3)]
    ns.setdefault("meta", {"version": 5})
    ns["netclass_assignments"] = None
    # power-symbol nets are global (no "/" prefix); labelled nets are local ("/NAME")
    def pat(n):
        return [n, f"/{n}"]
    ns["netclass_patterns"] = (
        [{"netclass": "HighCurrent", "pattern": p} for n in
         ("VBAT_RAW", "VBAT_FUSED", "VBAT_PROT", "SW1", "SW2", "V_ACT", "V_SERVO", "VM") for p in pat(n)]
        + [{"netclass": "Motor", "pattern": p} for n in ("MOT_OUT1", "MOT_OUT2") for p in pat(n)]
        + [{"netclass": "Power", "pattern": p} for n in ("5V_LOGIC", "5V_DEVKIT", "+3V3") for p in pat(n)]
        + [{"netclass": "GND", "pattern": p} for p in pat("GND")])
    PRO.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")


def build() -> None:
    pos = resolve_positions()
    pinmap = netlist_map()
    board = pcbnew.BOARD()
    setup_board(board)
    nets = {}
    for n in sorted(set(pinmap.values())):
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        nets[n] = ni
    # sanity: every design pin must be in the netlist (validate.py checks connectivity in detail;
    # block-local nets without a label carry KiCad auto names such as "Net-(R6-Pad2)")
    for p in design.PARTS:
        for pin, want in p.pins.items():
            if want != design.NC and not p.ref.startswith("#") and (p.ref, pin) not in pinmap:
                raise SystemExit(f"pin {p.ref}.{pin} ({want}) missing from the netlist")
    for p in design.PARTS:
        if not p.footprint:
            continue
        x, y, rot, side = pos[p.ref]
        fp = load_fp(p.footprint)
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        fp.SetPath(pcbnew.KIID_PATH(f"/{uid_sym(p.ref)}"))
        fp.SetSheetfile("UAV_Actuator.kicad_sch")
        fp.SetSheetname("")
        for k in ("MPN", "Manufacturer", "Rating", "Verified", "Note"):
            if k in p.fields:
                fp.SetField(k, p.fields[k])
                for f in fp.GetFields():
                    if f.GetName() == k:
                        f.SetVisible(False)
        if p.fields.get("Datasheet"):
            fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(p.fields["Datasheet"])
        if p.dnp:
            fp.SetDNP(True)
        ref = fp.Reference()
        ref.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        ref.SetTextThickness(mm(0.12))
        if p.footprint.startswith(SILK_REF_HIDDEN):
            ref.SetVisible(False)   # assembly drawing (F.Fab) keeps ${REFERENCE}
        board.Add(fp)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientationDegrees(rot)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        for pad in fp.Pads():
            net = pinmap.get((p.ref, pad.GetNumber()))
            if net:
                pad.SetNet(nets[net])
    add_zones(board, nets)
    add_power_copper(board, nets)
    # Design coordinates are relative to the board's top-left corner; shift the whole board onto
    # the A4 drawing sheet and put the aux/grid origin on the board corner.
    off = pcbnew.VECTOR2I(mm(SHEET_OFFSET[0]), mm(SHEET_OFFSET[1]))
    for item in (list(board.GetFootprints()) + list(board.GetDrawings()) + list(board.Zones())
                 + list(board.GetTracks())):
        item.Move(off)
    ds = board.GetDesignSettings()
    ds.SetAuxOrigin(off)
    ds.SetGridOrigin(off)
    board.Save(str(PCB))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if PCB.exists() and not args.force:
        cur = hashlib.sha256(PCB.read_bytes()).hexdigest()
        if state.get("pcb_sha256") and cur != state["pcb_sha256"]:
            raise SystemExit(f"{PCB.name} was modified after the last generation; use --force to overwrite.")
    write_project_rules()
    build()
    state["pcb_sha256"] = hashlib.sha256(PCB.read_bytes()).hexdigest()
    STATE.write_text(json.dumps(state, indent=2))
    print(f"wrote {PCB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
