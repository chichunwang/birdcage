"""Layout review metrics for the routed board (run with KiCad's Python).

Prints/writes outputs/reports/layout_review.json with, per concern:
  * buck input loops (CIN -> VIN / CIN GND -> IC GND): pad-to-pad distance, same-layer GND copper?
  * switch node (SW1/SW2): copper length/area, layers used, other nets running within 1.0 mm,
    copper of other nets on the opposite layer under the SW node / inductor
  * FB / CB nets: length, minimum distance to the SW node
  * motor: OUT1/OUT2/VM width + length, VM decoupling distance
  * analog nets vs. switch nodes (min distance)
  * HighCurrent / Motor / Power: min / max track width per net, via count
  * bottom-layer signal tracks crossing the buck areas (GND return under the hot loops)
  * GND zone islands and isolated GND pads
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "hardware" / "UAV_Actuator.kicad_pcb"
OUT = ROOT / "outputs" / "reports" / "layout_review.json"

B = pcbnew.LoadBoard(str(PCB))
TO = pcbnew.ToMM


def fp(ref):
    return next(f for f in B.GetFootprints() if f.GetReference() == ref)


def pad(ref, num):
    return next(p for p in fp(ref).Pads() if p.GetNumber() == num)


def pt(v):
    return (TO(v.x), TO(v.y))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return dist(p, a)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return dist(p, (ax + t * dx, ay + t * dy))


def segs_dist(s1, s2):
    (a, b), (c, d) = s1, s2
    return min(seg_dist(a, c, d), seg_dist(b, c, d), seg_dist(c, a, b), seg_dist(d, a, b))


tracks = [t for t in B.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
vias = [t for t in B.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
by_net = defaultdict(list)
for t in tracks:
    by_net[t.GetNetname()].append(t)
vias_by_net = defaultdict(list)
for v in vias:
    vias_by_net[v.GetNetname()].append(v)


def net_tracks(name):
    return by_net.get(name, []) + by_net.get("/" + name, [])


def tseg(t):
    return (pt(t.GetStart()), pt(t.GetEnd()))


def layer(t):
    return B.GetLayerName(t.GetLayer())


def min_dist_nets(a, b):
    best = 1e9
    for t1 in net_tracks(a):
        for t2 in net_tracks(b):
            if t1.GetLayer() != t2.GetLayer():
                continue
            d = segs_dist(tseg(t1), tseg(t2)) - (TO(t1.GetWidth()) + TO(t2.GetWidth())) / 2
            best = min(best, d)
    return round(best, 3) if best < 1e8 else None


def length(name):
    return round(sum(TO(t.GetLength()) for t in net_tracks(name)), 2)


def widths(name):
    ws = [round(TO(t.GetWidth()), 3) for t in net_tracks(name)]
    return (min(ws), max(ws)) if ws else (None, None)


def neighbours(name, radius=1.0):
    """Other nets with copper (same layer) within `radius` mm (edge-to-edge) of this net's tracks."""
    res = defaultdict(lambda: 1e9)
    for t1 in net_tracks(name):
        s1 = tseg(t1)
        for t2 in tracks:
            n2 = t2.GetNetname()
            if n2.lstrip("/") == name or t2.GetLayer() != t1.GetLayer():
                continue
            d = segs_dist(s1, tseg(t2)) - (TO(t1.GetWidth()) + TO(t2.GetWidth())) / 2
            if d < radius:
                res[n2] = min(res[n2], round(d, 3))
    return dict(sorted(res.items(), key=lambda kv: kv[1]))


def area_box(refs, margin=1.0):
    xs, ys = [], []
    for r in refs:
        bb = fp(r).GetBoundingBox(False)
        xs += [TO(bb.GetLeft()), TO(bb.GetRight())]
        ys += [TO(bb.GetTop()), TO(bb.GetBottom())]
    return (min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)


def tracks_in_box(box, layer_name, exclude=("GND",)):
    x0, y0, x1, y1 = box
    hits = defaultdict(float)
    for t in tracks:
        if layer(t) != layer_name or t.GetNetname().lstrip("/") in exclude:
            continue
        (ax, ay), (bx, by) = tseg(t)
        if (x0 <= ax <= x1 and y0 <= ay <= y1) or (x0 <= bx <= x1 and y0 <= by <= y1):
            hits[t.GetNetname()] += TO(t.GetLength())
    return {k: round(v, 1) for k, v in sorted(hits.items(), key=lambda kv: -kv[1])}


R = {}
for tag, ic, cins, l, cb, sw, fb, couts in (
        ("buck1_5V", "U2", ["C6", "C7", "C8"], "L1", "C9", "SW1", None, ["C10", "C11"]),
        ("buck2_12V", "U4", ["C13", "C14", "C15"], "L2", "C16", "SW2", None, ["C17", "C18", "C19"])):
    vin = pt(pad(ic, "3").GetPosition())
    gnd = pt(pad(ic, "1").GetPosition())
    fbnet = pad(ic, "4").GetNetname()
    cbnet = pad(ic, "6").GetNetname()
    swnet = pad(ic, "2").GetNetname().lstrip("/")
    R[tag] = {
        "cin_to_VIN_mm": {c: round(dist(pt(pad(c, "1").GetPosition()), vin), 2) for c in cins},
        "cin_gnd_to_IC_gnd_mm": {c: round(dist(pt(pad(c, "2").GetPosition()), gnd), 2) for c in cins},
        "sw_net": swnet,
        "sw_track_length_mm": length(swnet),
        "sw_layers": sorted({layer(t) for t in net_tracks(swnet)}),
        "sw_vias": len(vias_by_net.get("/" + swnet, [])),
        "sw_neighbours_within_1mm": neighbours(swnet, 1.0),
        "fb_net": fbnet, "fb_length_mm": round(sum(TO(t.GetLength()) for t in by_net.get(fbnet, [])), 2),
        "fb_vias": len(vias_by_net.get(fbnet, [])),
        "fb_min_dist_to_sw_mm": min_dist_nets(fbnet.lstrip("/"), swnet) if by_net.get(fbnet) else None,
        "cb_length_mm": round(sum(TO(t.GetLength()) for t in by_net.get(cbnet, [])), 2),
        "bottom_tracks_under_buck_mm": tracks_in_box(area_box([ic, l] + cins + couts), "B.Cu"),
    }

R["motor"] = {n: {"width_min_max": widths(n), "length_mm": length(n),
                  "vias": len(vias_by_net.get("/" + n, []) + vias_by_net.get(n, []))}
              for n in ("MOT_OUT1", "MOT_OUT2", "VM")}
R["motor"]["C34_to_VM_pin_mm"] = round(dist(pt(pad("C34", "1").GetPosition()), pt(pad("U10", "11").GetPosition())), 2)
R["motor"]["C35_to_VM_pin_mm"] = round(dist(pt(pad("C35", "1").GetPosition()), pt(pad("U10", "11").GetPosition())), 2)
R["motor"]["bottom_tracks_under_driver_mm"] = tracks_in_box(area_box(["U10", "J7"]), "B.Cu")

analog = ["MOT_IPROPI_ADC", "VBAT_SENSE", "VACT_SENSE"]
R["analog_min_dist_to_sw"] = {a: {s: min_dist_nets(a, s) for s in ("SW1", "SW2", "MOT_OUT1", "MOT_OUT2")}
                              for a in analog}
R["power_widths"] = {n: {"width_min_max": widths(n), "length_mm": length(n),
                         "vias": len(vias_by_net.get(n, []) + vias_by_net.get("/" + n, []))}
                     for n in ("VBAT_RAW", "VBAT_FUSED", "VBAT_PROT", "V_ACT", "V_SERVO", "5V_LOGIC",
                               "5V_DEVKIT", "+3V3")}
R["bottom_layer_signal_length_mm"] = round(sum(TO(t.GetLength()) for t in tracks if layer(t) == "B.Cu"
                                               and t.GetNetname() != "GND"), 1)
R["top_layer_signal_length_mm"] = round(sum(TO(t.GetLength()) for t in tracks if layer(t) == "F.Cu"
                                            and t.GetNetname() != "GND"), 1)
R["via_count"] = len(vias)
R["gnd_vias"] = len(vias_by_net.get("GND", []))
zones = {}
for z in B.Zones():
    if z.GetIsRuleArea():
        continue
    zones[z.GetZoneName()] = {"filled_outlines": z.GetFilledPolysList(z.GetLayer()).OutlineCount()}
R["gnd_zone_islands"] = zones

OUT.write_text(json.dumps(R, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(R, indent=1, ensure_ascii=False))
