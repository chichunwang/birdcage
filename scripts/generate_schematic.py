"""Generate hardware/UAV_Actuator.kicad_sch (KiCad 10) as a WIRED, human-readable schematic.

Inputs : scripts/design.py (pins -> nets, the electrical source of truth)
         scripts/schematic_layout.py (hand-made symbol placement + connection styles)
Method : * symbols placed per schematic_layout.POS (rotation + mirror)
         * GND / +3V3 -> power symbol on each pin; other rails -> wired + one power symbol per block
         * nets inside a block are routed with real orthogonal wires by a grid maze router
           (no crossings of other nets, bend penalty, junction dots at T points)
         * nets leaving a block get ONE local net label per block
         * anything the router cannot place falls back to a net label (reported)
Safety : deterministic UUIDs; refuses to overwrite a hand-edited file (hash) unless --force.
Check  : scripts/validate.py compares the exported KiCad netlist pin-by-pin with design.py.
"""
from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import uuid
from collections import defaultdict
from pathlib import Path

import design
import schematic_layout as L
from kicad_lib import flattened_symbol, symbol_bbox, symbol_pins
from sexpr import dumps, q

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hardware" / "UAV_Actuator.kicad_sch"
STATE = Path(__file__).with_name(".gen_state.json")
NS = uuid.UUID("2d0c9a52-7a3e-4c1e-8f5d-5b8f1c6e0b11")
PROJECT = "UAV_Actuator"
ROOT_UUID = str(uuid.uuid5(NS, "root-sheet"))
G = 2.54          # layout unit
C = 1.27          # router cell
CHAR = 1.15       # label character width (mm) at 1.27 mm text
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
CUSTOM_BBOX = {"Connector:TestPoint": (-1.27, 0.0, 1.27, 3.3), "Device:L": (-1.0, -3.81, 1.0, 3.81)}

REPORT: list[str] = []


def uid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


# ----------------------------------------------------------------------------- geometry
def xform(px: float, py: float, rot: float, mir: str | None) -> tuple[float, float]:
    """lib point (y up) -> sheet offset (y down): rotate CCW, then mirror."""
    r = math.radians(rot)
    x = px * math.cos(r) - py * math.sin(r)
    y = -(px * math.sin(r) + py * math.cos(r))
    if mir == "y":
        x = -x
    elif mir == "x":
        y = -y
    return round(x, 4), round(y, 4)


def pin_dir(angle: float, rot: float, mir: str | None) -> tuple[int, int]:
    """Unit vector (sheet) of the pin pointing from its connection point toward the body."""
    dx, dy = xform(math.cos(math.radians(angle)), math.sin(math.radians(angle)), rot, mir)
    return int(round(dx)), int(round(dy))


def cell(v: float) -> int:
    return int(round(v / C))


def mmv(c: int) -> float:
    return round(c * C, 4)


class Placed:
    def __init__(self, part):
        self.part = part
        x, y, rot, mir = L.POS[part.ref]
        self.x, self.y, self.rot, self.mir = x * G, y * G, rot, mir
        self.pins = {}
        for p in symbol_pins(part.lib_id):
            ox, oy = xform(p["x"], p["y"], rot, mir)
            px, py = round(self.x + ox, 4), round(self.y + oy, 4)
            d = pin_dir(p["angle"], rot, mir)
            self.pins.setdefault(p["number"], []).append(
                {"x": px, "y": py, "out": (-d[0], -d[1]), "type": p["type"], "name": p["name"]})
        bb = CUSTOM_BBOX.get(part.lib_id) or symbol_bbox(part.lib_id)
        pts = [xform(a, b, rot, mir) for a in (bb[0], bb[2]) for b in (bb[1], bb[3])]
        self.bbox = (self.x + min(p[0] for p in pts), self.y + min(p[1] for p in pts),
                     self.x + max(p[0] for p in pts), self.y + max(p[1] for p in pts))


# ----------------------------------------------------------------------------- grid / router
class Grid:
    def __init__(self, w_mm: float, h_mm: float):
        self.W, self.H = cell(w_mm), cell(h_mm)
        self.owner: dict[tuple[int, int], str] = {}   # "#" hard obstacle, else net name
        self.soft: dict[tuple[int, int], int] = defaultdict(int)
        self.reserve: dict[tuple[int, int], str] = {}  # pin exit rays: costly for other nets

    def block_rect(self, x0, y0, x1, y1, tag="#"):
        for i in range(cell(x0), cell(x1) + 1):
            for j in range(cell(y0), cell(y1) + 1):
                if self.owner.get((i, j)) in (None, "#"):
                    self.owner[(i, j)] = tag

    def soft_rect(self, x0, y0, x1, y1, w=4):
        for i in range(cell(x0), cell(x1) + 1):
            for j in range(cell(y0), cell(y1) + 1):
                self.soft[(i, j)] += w

    def free(self, c, net):
        if not (0 < c[0] < self.W and 0 < c[1] < self.H):
            return False
        o = self.owner.get(c)
        return o is None or o == net

    def route(self, start, start_out, goals: set, net: str):
        """Dijkstra from `start` (leaving in direction start_out) to any cell in `goals`."""
        sx, sy = start
        first = (sx + start_out[0], sy + start_out[1])
        if first in goals:
            return [start, first]
        if not self.free(first, net):
            return None
        pq = [(1, first, DIRS.index(start_out))]
        best = {(first, DIRS.index(start_out)): 1}
        prev = {(first, DIRS.index(start_out)): (start, None)}
        while pq:
            cost, c, d = heapq.heappop(pq)
            if c in goals:
                path = [c]
                key = (c, d)
                while key in prev:
                    pc, pd = prev[key]
                    path.append(pc)
                    if pd is None:
                        break
                    key = (pc, pd)
                return path[::-1]
            if best.get((c, d), 1e9) < cost:
                continue
            for nd, (dx, dy) in enumerate(DIRS):
                if (nd + 2) % 4 == d:
                    continue
                n = (c[0] + dx, c[1] + dy)
                if n not in goals and not self.free(n, net):
                    continue
                nc = cost + 1 + (4 if nd != d else 0) + self.soft.get(n, 0)
                rv = self.reserve.get(n)
                if rv is not None and rv != net:
                    nc += 25
                # keep a little distance from other nets' wires
                for ax, ay in DIRS:
                    o = self.owner.get((n[0] + ax, n[1] + ay))
                    if o not in (None, "#", net):
                        nc += 2
                if nc < best.get((n, nd), 1e9):
                    best[(n, nd)] = nc
                    prev[(n, nd)] = (c, d)
                    heapq.heappush(pq, (nc, n, nd))
        return None


def path_segments(path):
    segs = []
    if len(path) < 2:
        return segs
    s = path[0]
    for i in range(1, len(path) - 1):
        a, b, c = path[i - 1], path[i], path[i + 1]
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            segs.append((s, b))
            s = b
    segs.append((s, path[-1]))
    return segs


# ----------------------------------------------------------------------------- builder
class Builder:
    def __init__(self):
        self.items: list = []
        self.wires: dict[str, list] = defaultdict(list)   # net -> [(c1, c2)]
        self.pinpts: dict[str, list] = defaultdict(list)  # net -> [cells of pin ends]
        self.pwr_n = 0
        self.lbl_n = 0
        self.grid = Grid(L.PAPER[1], L.PAPER[2])

    # -- primitives
    def wire(self, net, a, b):
        if a == b:
            return
        self.wires[net].append((a, b))
        xs, ys = sorted((a[0], b[0])), sorted((a[1], b[1]))
        for i in range(xs[0], xs[1] + 1):
            for j in range(ys[0], ys[1] + 1):
                self.grid.owner[(i, j)] = net

    def power_symbol(self, net, at, out):
        """Place a power symbol whose pin is at cell `at`, body pointing toward `out`."""
        lib = L.PER_PIN_POWER.get(net) or L.POWER_NETS[net]
        sp = symbol_pins(lib)[0]
        bx, by = pin_dir(sp["angle"], 0, None)          # body direction at rot 0
        ang_body = math.degrees(math.atan2(-by, bx))
        ang_out = math.degrees(math.atan2(-out[1], out[0]))
        rot = int(round((ang_out - ang_body) % 360))
        self.pwr_n += 1
        ref = f"#PWR{self.pwr_n:03d}"
        x, y = mmv(at[0]), mmv(at[1])
        vx, vy = out
        val_at = (x + vx * 3.6, y + vy * 3.6 + (0 if vy else -0.0))
        node = ["symbol", ["lib_id", q(lib)], ["at", x, y, rot], ["unit", 1], ["body_style", 1],
                ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"], ["in_pos_files", "no"],
                ["dnp", "no"], ["uuid", q(uid(f"pwr:{ref}"))],
                ["property", q("Reference"), q(ref), ["at", x, y, 0], ["effects", ["font", ["size", 1.27, 1.27]],
                                                                       ["hide", "yes"]]],
                ["property", q("Value"), q(net), ["at", round(val_at[0], 3), round(val_at[1], 3), 0],
                 ["effects", ["font", ["size", 1.0, 1.0]]]],
                ["property", q("Footprint"), q(""), ["at", x, y, 0], ["effects", ["font", ["size", 1.27, 1.27]], ["hide", "yes"]]],
                ["property", q("Datasheet"), q(""), ["at", x, y, 0], ["effects", ["font", ["size", 1.27, 1.27]], ["hide", "yes"]]],
                ["pin", q(sp["number"]), ["uuid", q(uid(f"pwrpin:{ref}"))]],
                ["instances", ["project", q(PROJECT), ["path", q(f"/{ROOT_UUID}"), ["reference", q(ref)], ["unit", 1]]]]]
        self.items.append(node)
        # obstacle: the symbol body + value text
        self.grid.owner[at] = net
        x0, x1 = sorted((x, x + vx * 3.8))
        y0, y1 = sorted((y, y + vy * 3.8))
        tw = len(net) * 0.95 / 2 + 0.6
        if vy:
            self.grid.block_rect(x0 - max(1.3, tw), y0 + (C if vy > 0 else 0), x1 + max(1.3, tw), y1 - (0 if vy > 0 else C))
        else:
            self.grid.block_rect(x0 + (C if vx > 0 else 0), y0 - 1.3, x1 - (0 if vx > 0 else C), y1 + 1.3)

    def label(self, net, at, out):
        """Local label at cell `at`, text running in direction `out` (horizontal preferred)."""
        x, y = mmv(at[0]), mmv(at[1])
        dx, dy = out
        if dx < 0:
            ang, just = 180, "right bottom"
        elif dx > 0:
            ang, just = 0, "left bottom"
        elif dy < 0:
            ang, just = 90, "left bottom"
        else:
            ang, just = 270, "right bottom"
        self.lbl_n += 1
        self.items.append(["label", q(net), ["at", x, y, ang],
                           ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + just.split()],
                           ["uuid", q(uid(f"label:{net}:{at}"))]])
        self.grid.owner[at] = net
        n = int(math.ceil(len(net) * CHAR / C)) + 1
        for k in range(1, n + 1):
            cx, cy = at[0] + dx * k, at[1] + dy * k
            self.grid.owner.setdefault((cx, cy), "#")
            if dx:
                self.grid.owner.setdefault((cx, cy - 1), "#")
            else:
                self.grid.owner.setdefault((cx - 1, cy), "#")

    def can_extend(self, start, d, n, net):
        c = start
        for _ in range(n):
            c = (c[0] + d[0], c[1] + d[1])
            if not self.grid.free(c, net):
                return False
            rv = self.grid.reserve.get(c)
            if rv is not None and rv != net:
                return False
        return True

    def label_on_wire(self, net, tree: set) -> bool:
        """Net name written directly on a horizontal run of its own wire (classic style)."""
        n = int(math.ceil(len(net) * CHAR / C)) + 1
        for c in sorted(tree, key=lambda c: (c[1], c[0])):
            run = all((c[0] + k, c[1]) in tree for k in range(0, n + 1))
            if not run:
                continue
            if all(self.grid.owner.get((c[0] + k, c[1] - 1)) is None and
                   self.grid.soft.get((c[0] + k, c[1] - 1), 0) == 0 for k in range(0, n + 1)):
                x, y = mmv(c[0]), mmv(c[1])
                self.lbl_n += 1
                self.items.append(["label", q(net), ["at", x, y, 0],
                                   ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "bottom"]],
                                   ["uuid", q(uid(f"label:{net}:{c}"))]])
                for k in range(0, n + 1):
                    self.grid.owner.setdefault((c[0] + k, c[1] - 1), "#")
                return True
        return False

    def text_free(self, start, d, n):
        for k in range(1, n + 1):
            c = (start[0] + d[0] * k, start[1] + d[1] * k)
            if self.grid.owner.get(c) is not None:
                return False
            side = (c[0], c[1] - 1) if d[0] else (c[0] - 1, c[1])
            if self.grid.owner.get(side) is not None:
                return False
        return True

    # -- attachments at a pin end
    def attach_power_at_pin(self, net, pend, out):
        natural = (0, 1) if net == "GND" else (0, -1)
        if out == natural:
            self.power_symbol(net, pend, out)
            return
        if out[1] == 0 and self.can_extend(pend, out, 2, net):
            mid = (pend[0] + out[0] * 2, pend[1])
            if self.can_extend(mid, natural, 2, net):
                end = (mid[0], mid[1] + natural[1] * 2)
                self.wire(net, pend, mid)
                self.wire(net, mid, end)
                self.power_symbol(net, end, natural)
                return
        if self.can_extend(pend, out, 2, net):
            end = (pend[0] + out[0] * 2, pend[1] + out[1] * 2)
            self.wire(net, pend, end)
            self.power_symbol(net, end, out)
            return
        self.power_symbol(net, pend, out)

    def attach_label_at_pin(self, net, pend, out):
        n = int(math.ceil(len(net) * CHAR / C)) + 1
        if out[0] != 0:
            if self.can_extend(pend, out, 2, net) and self.text_free((pend[0] + out[0] * 2, pend[1]), out, n):
                end = (pend[0] + out[0] * 2, pend[1])
                self.wire(net, pend, end)
                self.label(net, end, out)
                return True
        else:
            for side in ((1, 0), (-1, 0)):
                if self.can_extend(pend, out, 2, net):
                    end = (pend[0], pend[1] + out[1] * 2)
                    if self.text_free(end, side, n):
                        self.wire(net, pend, end)
                        self.label(net, end, side)
                        return True
        self.label(net, pend, out if out[0] else (1, 0))
        REPORT.append(f"tight label {net} at {pend}")
        return False

    def attach_to_tree(self, net, tree: set, kind: str):
        """Hang ONE power symbol (kind='power') or label (kind='label') off a routed tree."""
        n = int(math.ceil(len(net) * CHAR / C)) + 1
        cands = sorted(tree, key=lambda c: (c[1], c[0]) if kind == "power" else (c[0], c[1]))
        if kind == "power":
            natural = (0, 1) if net == "GND" else (0, -1)

            def clean(c):
                return all(self.grid.soft.get((c[0] + dx, c[1] + natural[1] * k), 0) == 0
                           for k in range(1, 5) for dx in (-2, -1, 0, 1, 2))
            for c in [c for c in cands if clean(c)] + cands:
                if self.can_extend(c, natural, 3, net):
                    end = (c[0], c[1] + natural[1] * 2)
                    self.wire(net, c, end)
                    self.power_symbol(net, end, natural)
                    return True
            for c in cands:
                for d in DIRS:
                    if self.can_extend(c, d, 3, net):
                        end = (c[0] + d[0] * 2, c[1] + d[1] * 2)
                        self.wire(net, c, end)
                        self.power_symbol(net, end, d)
                        return True
        else:
            if self.label_on_wire(net, tree):
                return True
            for c in cands:
                for d in ((-1, 0), (1, 0)):
                    if self.can_extend(c, d, 2, net):
                        end = (c[0] + d[0] * 2, c[1])
                        if self.text_free(end, d, n):
                            self.wire(net, c, end)
                            self.label(net, end, d)
                            return True
            for c in cands:
                for d in ((0, -1), (0, 1)):
                    if self.can_extend(c, d, 2, net):
                        end = (c[0], c[1] + d[1] * 2)
                        for side in ((1, 0), (-1, 0)):
                            if self.text_free(end, side, n):
                                self.wire(net, c, end)
                                self.label(net, end, side)
                                return True
        return False


LAST = {}


def build() -> list:
    """Run the router several times, promoting groups that failed, and keep the best result."""
    best = None
    priority: set = set()
    for attempt in range(8):
        REPORT.clear()
        sch, b = build_once(priority)
        score = len(b.failed_groups)
        if best is None or score < best[0]:
            best = (score, sch, b, list(REPORT))
        if score == 0:
            break
        priority = priority | b.failed_groups
    score, sch, b, rep = best
    REPORT[:] = rep
    LAST["builder"] = b
    print(f"router: {score} group(s) with label fallback after {attempt + 1} attempt(s)")
    return sch


def build_once(priority: set):
    b = Builder()
    b.failed_groups = set()
    grid = b.grid
    placed = {p.ref: Placed(p) for p in design.PARTS}
    missing = [p.ref for p in design.PARTS if p.ref not in L.POS]
    if missing:
        raise SystemExit(f"schematic_layout.POS missing: {missing}")

    # 1) symbol obstacles (body hard, one-cell ring around it soft) and pin corridors
    for pl in placed.values():
        x0, y0, x1, y1 = pl.bbox
        grid.soft_rect(x0 - C, y0 - C, x1 + C, y1 + C, 5)
        grid.block_rect(x0, y0, x1, y1)
    for pl in placed.values():
        for num, plist in pl.pins.items():
            net = pl.part.pins[num]
            tag = net if net != design.NC else f"NC:{pl.part.ref}:{num}"
            for pp in plist:
                c0 = (cell(pp["x"]), cell(pp["y"]))
                grid.owner[c0] = tag
                c1 = (c0[0] + pp["out"][0], c0[1] + pp["out"][1])
                if grid.owner.get(c1) in (None, "#"):
                    grid.owner[c1] = tag
                for k in range(2, 7):
                    ck = (c0[0] + pp["out"][0] * k, c0[1] + pp["out"][1] * k)
                    grid.reserve.setdefault(ck, tag)

    # 2) symbol instances + field text (soft obstacles)
    lib_ids = sorted({p.lib_id for p in design.PARTS} | set(L.PER_PIN_POWER.values()) | set(L.POWER_NETS.values()))
    for pl in placed.values():
        b.items.append(symbol_node(pl, grid))

    # 3) collect terminals per (net, block)
    groups: dict[tuple[str, str], list] = defaultdict(list)
    blocks_of_net: dict[str, set] = defaultdict(set)
    for pl in placed.values():
        for num, plist in pl.pins.items():
            net = pl.part.pins[num]
            if net == design.NC:
                if plist[0]["type"] != "no_connect":
                    b.items.append(["no_connect", ["at", plist[0]["x"], plist[0]["y"]],
                                    ["uuid", q(uid(f"nc:{pl.part.ref}:{num}"))]])
                continue
            pp = plist[0]           # stacked pins share one connection point
            groups[(net, pl.part.block)].append((pl.part.ref, num, pp))
            blocks_of_net[net].add(pl.part.block)

    # 4) per-pin power symbols and forced labels first (they claim their space)
    routed_groups = []
    for (net, blk), terms in sorted(groups.items()):
        rest = []
        for ref, num, pp in terms:
            pend = (cell(pp["x"]), cell(pp["y"]))
            if net in L.PER_PIN_POWER or (ref, num) in L.LOCAL_POWER_PINS:
                b.attach_power_at_pin(net, pend, pp["out"])
            elif (ref, num) in L.LABEL_PINS:
                b.attach_label_at_pin(net, pend, pp["out"])
            else:
                rest.append((ref, num, pp))
        if rest:
            needs_exit = (net in L.POWER_NETS or len(blocks_of_net[net]) > 1
                          or len(rest) < len(terms) or net in L.NAMED_NETS)
            routed_groups.append((net, blk, rest, needs_exit))

    # 5) route groups (small spans first)
    def span(g):
        xs = [t[2]["x"] for t in g[2]]
        ys = [t[2]["y"] for t in g[2]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    def facing_pair(terms):
        """Indices of two pins that face each other on one line (drawn first, as a straight wire)."""
        for i, (_, _, a) in enumerate(terms):
            for j, (_, _, c) in enumerate(terms):
                if i >= j:
                    continue
                if abs(a["y"] - c["y"]) < 0.01 and a["out"][1] == 0 and c["out"][1] == 0:
                    lft, rgt = (a, c) if a["x"] < c["x"] else (c, a)
                    if lft["out"] == (1, 0) and rgt["out"] == (-1, 0):
                        return i, j
                if abs(a["x"] - c["x"]) < 0.01 and a["out"][0] == 0 and c["out"][0] == 0:
                    top, bot = (a, c) if a["y"] < c["y"] else (c, a)
                    if top["out"] == (0, 1) and bot["out"] == (0, -1):
                        return i, j
        return None

    order = sorted(routed_groups, key=lambda g: (0 if (g[0], g[1]) in priority else 1,
                                                 0 if facing_pair(g[2]) else 1, span(g)))
    for net, blk, rest, needs_exit in order:
        tree = set()
        fp = facing_pair(rest)
        if fp:
            i, j = fp
            rest = [rest[i], rest[j]] + [t for k, t in enumerate(rest) if k not in (i, j)]
        first = rest[0][2]
        tree.add((cell(first["x"]), cell(first["y"])))
        b.pinpts[net].append((cell(first["x"]), cell(first["y"])))
        failed = []
        others = rest[1:2] + sorted(rest[2:], key=lambda t: abs(t[2]["x"] - first["x"]) + abs(t[2]["y"] - first["y"]))
        for ref, num, pp in others:
            start = (cell(pp["x"]), cell(pp["y"]))
            b.pinpts[net].append(start)
            path = grid.route(start, pp["out"], tree, net)
            if path is None:
                ray = []
                for k in range(1, 16):
                    ck = (start[0] + pp["out"][0] * k, start[1] + pp["out"][1] * k)
                    o = grid.owner.get(ck)
                    if o not in (None, net):
                        ray.append(f"{k}:{o}")
                REPORT.append(f"  blocked {net} {ref}.{num} start={start} out={pp['out']} ray={ray[:4]}")
                failed.append((ref, num, pp))
                continue
            for s, e in path_segments(path):
                b.wire(net, s, e)
            tree.update(path)
        if failed:
            b.failed_groups.add((net, blk))
            REPORT.append(f"route fallback {net}/{blk}: {[(r, n) for r, n, _ in failed]}")
            for ref, num, pp in failed:
                b.attach_label_at_pin(net, (cell(pp["x"]), cell(pp["y"])), pp["out"])
            needs_exit = True
        if needs_exit:
            kind = "power" if net in L.POWER_NETS else "label"
            if not b.attach_to_tree(net, tree, kind):
                b.failed_groups.add((net, blk))
                REPORT.append(f"exit fallback {net}/{blk}")
                pp = first
                if kind == "power":
                    b.power_symbol(net, (cell(pp["x"]), cell(pp["y"])), pp["out"])
                else:
                    b.label(net, (cell(pp["x"]), cell(pp["y"])), pp["out"] if pp["out"][0] else (1, 0))

    # 6) wires -> split at T points, junctions
    for net, segs in b.wires.items():
        pts = set()
        for a, c in segs:
            pts.add(a)
            pts.add(c)
        pts |= set(b.pinpts[net])
        split = []
        for a, c in segs:
            inner = sorted([p for p in pts if on_segment(p, a, c) and p not in (a, c)],
                           key=lambda p: abs(p[0] - a[0]) + abs(p[1] - a[1]))
            chain = [a] + inner + [c]
            split += list(zip(chain[:-1], chain[1:]))
        deg = defaultdict(int)
        for a, c in split:
            deg[a] += 1
            deg[c] += 1
            b.items.append(["wire", ["pts", ["xy", mmv(a[0]), mmv(a[1])], ["xy", mmv(c[0]), mmv(c[1])]],
                            ["stroke", ["width", 0], ["type", "default"]],
                            ["uuid", q(uid(f"w:{net}:{a}:{c}"))]])
        for p in b.pinpts[net]:
            if deg.get(p):
                deg[p] += 1
        for p, d in deg.items():
            if d >= 3:
                b.items.append(["junction", ["at", mmv(p[0]), mmv(p[1])], ["diameter", 0],
                                ["color", 0, 0, 0, 0], ["uuid", q(uid(f"j:{net}:{p}"))]])

    # 7) frames, titles, notes
    deco = []
    for name, (x0, y0, x1, y1) in L.FRAMES.items():
        deco.append(["rectangle", ["start", x0 * G, y0 * G], ["end", x1 * G, y1 * G],
                     ["stroke", ["width", 0.3], ["type", "dash"]], ["fill", ["type", "none"]],
                     ["uuid", q(uid(f"frame:{name}"))]])
        deco.append(["text", q(design.BLOCK_TITLES[name]), ["exclude_from_sim", "no"],
                     ["at", x0 * G + 2, y0 * G + 5, 0],
                     ["effects", ["font", ["size", 2.0, 2.0], ["thickness", 0.36], ["bold", "yes"]],
                      ["justify", "left", "bottom"]], ["uuid", q(uid(f"title:{name}"))]])

    sch = ["kicad_sch", ["version", 20260306], ["generator", q("eeschema")],
           ["generator_version", q("10.0")], ["uuid", q(ROOT_UUID)], ["paper", q(L.PAPER[0])],
           ["title_block", ["title", q("UAV Actuator Carrier - ESP32-S3 / DRV8876")],
            ["date", q("2026-12-02")], ["rev", q("0.2")],
            ["company", q("PROTOTYPE - NOT RELEASED FOR FABRICATION")],
            ["comment", 1, q("Generated by scripts/generate_schematic.py (design.py + schematic_layout.py)")],
            ["comment", 2, q("Design notes: docs/schematic_design.md")]],
           ["lib_symbols"] + [flattened_symbol(l) for l in lib_ids]]
    sch += deco + b.items
    sch.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    sch.append(["embedded_fonts", "no"])
    b.summary = (f"power symbols: {b.pwr_n}, labels: {b.lbl_n}, wire segments: "
                 f"{sum(len(v) for v in b.wires.values())}")
    return sch, b


def on_segment(p, a, c):
    if a[0] == c[0] == p[0]:
        return min(a[1], c[1]) <= p[1] <= max(a[1], c[1])
    if a[1] == c[1] == p[1]:
        return min(a[0], c[0]) <= p[0] <= max(a[0], c[0])
    return False


def symbol_node(pl: Placed, grid: Grid) -> list:
    p = pl.part
    is_flag = p.ref.startswith("#")
    in_bom = not is_flag and p.lib_id != "Connector:TestPoint"
    node = ["symbol", ["lib_id", q(p.lib_id)], ["at", pl.x, pl.y, pl.rot]]
    if pl.mir:
        node.append(["mirror", pl.mir])
    node += [["unit", 1], ["body_style", 1], ["exclude_from_sim", "no"],
             ["in_bom", "yes" if in_bom else "no"], ["on_board", "no" if is_flag else "yes"],
             ["in_pos_files", "no" if is_flag else "yes"], ["dnp", "yes" if p.dnp else "no"],
             ["uuid", q(uid(f"sym:{p.ref}"))]]
    x0, y0, x1, y1 = pl.bbox
    w, h = x1 - x0, y1 - y0
    fang = 90 if pl.rot in (90, 270) else 0
    two_pin = len(pl.pins) <= 2 and p.lib_id != "Connector:TestPoint"
    if two_pin and h > w:            # vertical passive: fields to the right
        rpos, vpos, just = (x1 + 1.0, (y0 + y1) / 2 - 0.8), (x1 + 1.0, (y0 + y1) / 2 + 1.6), "left"
    elif two_pin:                     # horizontal passive: ref above, value below
        rpos, vpos, just = ((x0 + x1) / 2, y0 - 0.9), ((x0 + x1) / 2, y1 + 2.0), None
    elif p.lib_id == "Connector:TestPoint":
        rpos, vpos, just = (x1 + 0.6, (y0 + y1) / 2 + 0.5), (x1, y1), "left"
    else:
        # ICs: reference above the body, value below-left (clear of bottom GND pins/symbols)
        rpos, vpos, just = (x0, y0 - 1.0), (x0, y1 + 2.2), "left"
        top_pins = any(pp["out"] == (0, -1) and pp["type"] != "no_connect"
                       for plist in pl.pins.values() for pp in plist)
        if p.lib_id.startswith("74xGxx:"):
            vpos = (x1 - 6.0, y1 - 0.3)          # beside the GND pin, lower right
        elif not top_pins and not p.lib_id.startswith(("Connector_Generic:", "UAV_Actuator:ESP32")):
            vpos = (x0 + len(p.ref) * CHAR + 2.0, y0 - 1.0)   # same line as the reference
        elif not p.lib_id.startswith(("Connector_Generic:", "UAV_Actuator:ESP32")):
            vtw = len(p.value) * CHAR
            vpos = (x0 - vtw - 0.5, y1 + 1.0)
    if p.lib_id.startswith("Connector_Generic:") and pl.mir != "y":
        rpos, vpos, just = (x1, y0 - 1.0), (x1, y1 + 2.2), "right"

    # KiCad applies the symbol rotation/mirror to field justification, so for any transformed
    # symbol the text is written centred at the intended position instead of justified.
    plain = pl.rot == 0 and pl.mir is None

    def centre(pos, text):
        tx, ty = pos
        tw = len(text) * CHAR
        if just == "left":
            return tx + tw / 2, ty
        if just == "right":
            return tx - tw / 2, ty
        return tx, ty

    def eff(hide=False):
        e = ["effects", ["font", ["size", 1.27, 1.27]]]
        if just and plain:
            e.append(["justify", just])
        if hide:
            e.append(["hide", "yes"])
        return e

    fields = []
    for pos, text in ((rpos, p.ref), (vpos, p.value)):
        if not plain:
            pos = centre(pos, text)
        tx, ty = pos
        tw = len(text) * CHAR
        if plain and just == "left":
            grid.soft_rect(tx, ty - 1.3, tx + tw, ty, 4)
        elif plain and just == "right":
            grid.soft_rect(tx - tw, ty - 1.3, tx, ty, 4)
        else:
            grid.soft_rect(tx - tw / 2, ty - 1.3, tx + tw / 2, ty, 4)
        fields.append(pos)
    rpos, vpos = fields
    is_tp = p.lib_id == "Connector:TestPoint"
    node.append(["property", q("Reference"), q(p.ref), ["at", round(rpos[0], 3), round(rpos[1], 3), fang],
                 eff(is_flag)])
    node.append(["property", q("Value"), q(p.value), ["at", round(vpos[0], 3), round(vpos[1], 3), fang],
                 eff(is_flag or is_tp)])
    node.append(["property", q("Footprint"), q(p.footprint), ["at", pl.x, pl.y, 0], eff(True)])
    node.append(["property", q("Datasheet"), q(p.fields.get("Datasheet", "")), ["at", pl.x, pl.y, 0], eff(True)])
    node.append(["property", q("Description"), q(""), ["at", pl.x, pl.y, 0], eff(True)])
    for k in ("MPN", "Manufacturer", "Rating", "Verified", "Note"):
        if k in p.fields:
            node.append(["property", q(k), q(p.fields[k]), ["at", pl.x, pl.y, 0], eff(True)])
    for num in sorted({pp["number"] for pp in symbol_pins(p.lib_id)}, key=lambda s: (len(s), s)):
        node.append(["pin", q(num), ["uuid", q(uid(f"pin:{p.ref}:{num}"))]])
    node.append(["instances", ["project", q(PROJECT),
                               ["path", q(f"/{ROOT_UUID}"), ["reference", q(p.ref)], ["unit", 1]]]])
    return node


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite even if edited by hand")
    args = ap.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if OUT.exists() and not args.force:
        cur = hashlib.sha256(OUT.read_bytes()).hexdigest()
        if state.get("sch_sha256") and cur != state["sch_sha256"]:
            raise SystemExit(f"{OUT.name} was modified after the last generation; "
                             "re-run with --force to overwrite (manual edits will be lost).")
    text = dumps(build()) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    state["sch_sha256"] = hashlib.sha256(OUT.read_bytes()).hexdigest()
    STATE.write_text(json.dumps(state, indent=2))
    print(LAST["builder"].summary)
    for r in REPORT:
        print("  note:", r)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(design.PARTS)} symbols)")


if __name__ == "__main__":
    main()
