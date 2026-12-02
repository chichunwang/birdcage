"""Hand-designed power-stage layout ("buck cell") following TI LMR51430 SLUSEF4A §9.4 / fig. 9-10.

IC at the cell origin, rotation 0 -> pins: GND(1) top-left, SW(2) mid-left, VIN(3) bottom-left,
CB(6) top-right, EN(5) mid-right, FB(4) bottom-right.
  * inductor left of SW (SW copper ~1.5 mm), output caps above-left with GND to the top pour
  * input HF cap + bulk caps directly BELOW the IC: VIN pad left, GND pad right
  * GND trace UNDER the IC body (between the pad rows) from GND pin to the input-cap GND (TI fig. 9-10)
  * bootstrap cap top-right, its SW side returned on top around the IC (keeps B.Cu solid)
  * FB divider at the FB pin; VOUT sense taken at the output-cap plane, routed along the cell edge
  * local VIN / VOUT copper zones (priority above the GND pour), GND stitching vias,
    B.Cu keep-out (no tracks) under the hot loop
All coordinates in mm, board-relative (top-left origin, y down). Footprint pad offsets were
measured from the KiCad libraries (.tmp/phase5/pads2.py).
"""
from __future__ import annotations

BUCKS = {
    # name: origin, refs, cout list, EN divider (top, bottom) or None, VOUT net
    "buck2_12V": {"origin": (19.0, 29.0), "ic": "U4", "l": "L2", "chf": "C15", "cin": ["C13", "C14"],
                  "cout": ["C17", "C18", "C19"], "cb": "C16", "rtop": "R9", "rbot": "R10",
                  "en": None, "vin": "VBAT_PROT", "vout": "V_ACT", "sw": "/SW2"},
    "buck1_5V": {"origin": (46.0, 29.0), "ic": "U2", "l": "L1", "chf": "C8", "cin": ["C6", "C7"],
                 "cout": ["C10", "C11"], "cb": "C9", "rtop": "R4", "rbot": "R5",
                 "en": ("R6", "R7"), "vin": "VBAT_PROT", "vout": "5V_LOGIC", "sw": "/SW1"},
}


def cell(name: str):
    """Return (placements, copper) for one buck cell in board coordinates."""
    c = BUCKS[name]
    ox, oy = c["origin"]

    def P(x, y):
        return (round(ox + x, 3), round(oy + y, 3))

    place = {
        c["ic"]: (*P(0, 0), 0),
        c["l"]: (*P(-6.6, 0), 180),              # pad1 (SW) on the right, next to the SW pin
        c["chf"]: (*P(-0.55, 2.55), 0),           # pad1 VIN left / pad2 GND right
        c["cin"][0]: (*P(-1.0, 4.7), 0),
        c["cin"][1]: (*P(-1.0, 7.1), 0),
        c["cb"]: (*P(2.9, -2.9), 90),             # rot 90: pad1 (CB) down, pad2 (SW) up
        c["rbot"]: (*P(2.9, 3.2), 270),           # rot 270: pad1 (FB) up, pad2 (GND) down
        c["rtop"]: (*P(4.6, 3.2), 90),            # rot 90: pad1 (VOUT) down, pad2 (FB) up
    }
    for i, ref in enumerate(c["cout"]):
        place[ref] = (*P(-9.4 - 3.4 * i, -6.0), 90)   # pad1 (VOUT) down, pad2 (GND) up
    if c["en"]:
        rtop_en, rbot_en = c["en"]
        place[rbot_en] = (*P(4.6, -1.2), 90)      # pad1 (EN) down, pad2 (GND) up
        place[rtop_en] = (*P(7.0, 0.0), 180)      # pad1 (VBAT) right, pad2 (EN) left

    vin, vout, sw = c["vin"], c["vout"], c["sw"]
    fb = f"FB:{c['ic']}"     # resolved to the real (auto-named) net by pad lookup
    cbn = f"CB:{c['ic']}"
    en = f"EN:{c['ic']}"
    tracks = [
        # (net, width, [points])
        (vin, 0.5, [P(-1.325, 0.95), P(-1.325, 2.55)]),                       # VIN pin -> HF cap
        ("GND", 0.4, [P(-1.137, -0.95), P(0.0, -0.95), P(0.0, 2.55)]),         # GND under the IC body
        (sw, 0.6, [P(-1.137, 0.0), P(-3.875, 0.0)]),                           # SW pin -> inductor
        (cbn, 0.3, [P(1.137, -0.95), P(2.9, -0.95), P(2.9, -2.075)]),         # CB pin -> boot cap
        (sw, 0.3, [P(2.9, -3.725), P(2.9, -4.4), P(-2.25, -4.4), P(-2.25, 0.0)]),  # boot cap -> SW
        (fb, 0.25, [P(1.137, 0.95), P(2.9, 0.95), P(2.9, 2.375)]),            # FB pin -> divider
        (fb, 0.25, [P(2.9, 2.375), P(4.6, 2.375)]),
        # VOUT sense (Rev 0.3): tapped by a via inside the output-cap plane, run on B.Cu just
        # outside the hot-loop keep-out, back up to F.Cu next to the top FB resistor. On F.Cu it
        # used to enclose the VIN plane, which forced the autorouter to bring VIN in across the
        # output plane / under the inductor (review 2, item 1).
        (vout, 0.3, [P(-12.0, 1.2), P(-12.0, 10.0), P(4.6, 10.0), P(4.6, 5.3)], "B"),
        (vout, 0.3, [P(4.6, 5.3), P(4.6, 4.025)]),
    ]
    net_vias = [(vout, P(-12.0, 1.2)), (vout, P(4.6, 5.3))]
    if c["en"]:
        tracks += [(en, 0.25, [P(1.137, 0.0), P(4.6, 0.0), P(6.175, 0.0)])]
    xs_cout = [-9.4 - 3.4 * i for i in range(len(c["cout"]))]
    vias = [P(-1.137, -1.95), P(1.6, 3.35), P(1.9, 5.9), P(1.9, 8.6), P(2.9, 5.0), P(0.9, 8.75),
            P(-3.4, -5.2), P(-5.2, -5.2)]
    vias += [P(x, -8.3) for x in xs_cout]
    if c["en"]:
        vias.append(P(4.6, -3.0))
    left = min(xs_cout) - 1.8
    zones = [
        (vin, [P(-0.4, 1.45), P(-2.2, 1.45), P(-2.2, 2.3), P(-11.0, 2.3), P(-11.0, 9.0), P(-0.4, 9.0)]),
        (vout, [P(-7.6, 1.9), P(-7.6, -5.3), P(left, -5.3), P(left, 1.9)]),
    ]
    keepout_bcu = [P(-11.5, -9.0), P(3.8, -9.0), P(3.8, 9.5), P(-11.5, 9.5)]
    # F.Cu "no tracks" (vias allowed): output plane between the inductor output pad and the output
    # caps, plus the gap under the inductor body between its SW and VOUT pads. A foreign track
    # there split the V_ACT plane into two islands in the Rev-3 autoroute. The strip at the
    # left edge of the output plane stays free for the locked output exit (board_routes()).
    kx = left + 2.2
    keepout_fcu = [P(kx, -5.3), P(-5.5, -5.3), P(-5.5, 3.4), P(-7.6, 3.4), P(-7.6, 1.9), P(kx, 1.9)]
    return place, {"tracks": tracks, "vias": vias, "net_vias": net_vias, "zones": zones,
                   "keepout_bcu": keepout_bcu, "keepout_fcu": keepout_fcu}


def board_routes():
    """Locked board-level power routes (board coordinates), designed by hand because the
    autorouter has no notion of current paths:
      * VBAT_PROT trunk: C4 (protection output bulk cap) -> corridor between the two buck cells
        -> buck1 VIN plane from the left, buck2 VIN plane from below. 1.2 mm = 2.7 A (IPC-2221,
        1 oz, dT 10 C), stubs 1.0 mm.
      * buck output exits (1.0 mm) from the left edge of each output plane, so the load current
        no longer flows through the 0.3 mm FB-sense trace. The 5 V exit hops to B.Cu (2+2 vias)
        under the VBAT branch to reach U3 (LM66100).
    Returns (tracks [(net, width, pts, layer)], vias [(net, (x, y))])."""
    b1x, b1y = BUCKS["buck1_5V"]["origin"]
    b2x, b2y = BUCKS["buck2_12V"]["origin"]
    xc = 27.0                       # corridor between the cells
    yb = b2y + 10.4                 # trunk row below buck2 (clear of the B.Cu sense at +10.0)
    vin_b1_y = b1y + 6.0            # enters the buck1 VIN plane from the left
    left2 = -9.4 - 3.4 * 2 - 1.8    # output-plane left edges (see cell())
    left1 = -9.4 - 3.4 * 1 - 1.8
    ex2, ex1 = b2x + left2 + 0.9, b1x + left1 + 0.9
    tracks = [
        ("VBAT_PROT", 1.2, [(36.8, 11.08), (36.8, 19.5), (xc, 19.5), (xc, yb), (b2x - 6.0, yb)], "F"),
        ("VBAT_PROT", 1.0, [(b2x - 6.0, yb), (b2x - 6.0, b2y + 8.4)], "F"),
        ("VBAT_PROT", 1.2, [(xc, vin_b1_y), (b1x - 10.4, vin_b1_y)], "F"),
        ("V_ACT", 1.0, [(ex2, b2y + 1.4), (ex2, b2y + 10.5)], "F"),
        ("5V_LOGIC", 1.0, [(ex1, b1y + 1.4), (ex1, b1y + 4.6)], "F"),
        ("5V_LOGIC", 1.0, [(ex1, b1y + 4.6), (ex1, b1y + 7.4)], "B"),
        ("5V_LOGIC", 1.0, [(ex1, b1y + 7.4), (ex1, b1y + 10.5)], "F"),
    ]
    vias = [("5V_LOGIC", (ex1 + dx, b1y + y)) for y in (4.6, 7.4) for dx in (-0.4, 0.4)]
    return tracks, vias


def all_cells():
    place, copper = {}, []
    for n in BUCKS:
        p, cu = cell(n)
        place.update(p)
        copper.append((n, cu))
    return place, copper
