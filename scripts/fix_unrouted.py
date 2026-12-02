"""Route the connections the autorouter left open (KiCad Python, numpy).

For every "unconnected items" pair reported by KiCad DRC (non-GND nets):
  * rasterise other-net copper (pads, tracks, vias, non-GND zone fills) on a 0.1 mm grid around the pair
  * dilate it by (track half-width + clearance), add B.Cu keep-outs and the edge band
  * A* over (x, y, layer) with bend + via costs, from the copper of item A to the copper of item B
  * write the path back as tracks (+ vias), then KiCad DRC checks the result
GND islands are left to route_pcb.stitch_gnd().
"""
from __future__ import annotations

import heapq
import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "hardware" / "UAV_Actuator.kicad_pcb"
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
REP = ROOT / "outputs" / "reports" / "drc_fix_unrouted.json"
RES = 0.1          # grid mm
VIA_D, VIA_DRILL = 0.6, 0.3
WIDTH = {"HighCurrent": 0.5, "Motor": 0.5, "Power": 0.4}
CLASS_NETS = {"HighCurrent": {"VBAT_RAW", "VBAT_FUSED", "VBAT_PROT", "SW1", "SW2", "V_ACT", "V_SERVO", "VM"},
              "Motor": {"MOT_OUT1", "MOT_OUT2"}, "Power": {"5V_LOGIC", "5V_DEVKIT", "+3V3"}}
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
TO, FROM = pcbnew.ToMM, pcbnew.FromMM


def cls_of(net):
    n = net.lstrip("/")
    for c, s in CLASS_NETS.items():
        if n in s:
            return c
    return None


def poly_mask(xs, ys, ring_pts):
    """Even-odd point-in-polygon for grid centres (xs, ys 2-D arrays)."""
    inside = np.zeros(xs.shape, bool)
    n = len(ring_pts)
    for i in range(n):
        x1, y1 = ring_pts[i]
        x2, y2 = ring_pts[(i + 1) % n]
        cond = (y1 > ys) != (y2 > ys)
        with np.errstate(divide="ignore", invalid="ignore"):
            xint = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (xs < xint)
    return inside


def seg_mask(xs, ys, a, b, r):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return (xs - ax) ** 2 + (ys - ay) ** 2 <= r * r
    t = np.clip(((xs - ax) * dx + (ys - ay) * dy) / L2, 0, 1)
    return (xs - (ax + t * dx)) ** 2 + (ys - (ay + t * dy)) ** 2 <= r * r


def dilate(mask, r_cells):
    """Disk dilation (cell centres within r_cells), via OR of shifted copies."""
    if r_cells <= 0:
        return mask
    out = mask.copy()
    ny, nx = mask.shape
    pad = np.pad(mask, r_cells)
    for di in range(-r_cells, r_cells + 1):
        for dj in range(-r_cells, r_cells + 1):
            if di * di + dj * dj > r_cells * r_cells:
                continue
            out |= pad[r_cells + di:r_cells + di + ny, r_cells + dj:r_cells + dj + nx]
    return out


class Window:
    def __init__(self, board, x0, y0, x1, y1):
        self.b = board
        self.x0, self.y0 = x0, y0
        self.nx = int((x1 - x0) / RES) + 1
        self.ny = int((y1 - y0) / RES) + 1
        gx = x0 + np.arange(self.nx) * RES
        gy = y0 + np.arange(self.ny) * RES
        self.xs, self.ys = np.meshgrid(gx, gy)
        self.netmap = {lay: np.zeros((self.ny, self.nx), np.int32) for lay in LAYERS}
        self.keep = {lay: np.zeros((self.ny, self.nx), bool) for lay in LAYERS}
        self.bbox = (x0, y0, x1, y1)

    def _sub(self, bx0, by0, bx1, by1):
        i0 = max(0, int((by0 - self.y0) / RES) - 1)
        i1 = min(self.ny, int((by1 - self.y0) / RES) + 2)
        j0 = max(0, int((bx0 - self.x0) / RES) - 1)
        j1 = min(self.nx, int((bx1 - self.x0) / RES) + 2)
        return i0, i1, j0, j1

    def stamp(self, lay, net, bb, fn):
        bx0, by0, bx1, by1 = bb
        if bx1 < self.x0 or by1 < self.y0 or bx0 > self.x0 + self.nx * RES or by0 > self.y0 + self.ny * RES:
            return
        i0, i1, j0, j1 = self._sub(bx0, by0, bx1, by1)
        if i0 >= i1 or j0 >= j1:
            return
        m = fn(self.xs[i0:i1, j0:j1], self.ys[i0:i1, j0:j1])
        sub = self.netmap[lay][i0:i1, j0:j1]
        sub[m] = net if net > 0 else -1

    def build(self):
        b = self.b
        for z in b.Zones():
            for lay in LAYERS:
                if not z.IsOnLayer(lay):
                    continue
                if z.GetIsRuleArea():
                    if z.GetDoNotAllowTracks():
                        o = z.Outline()
                        for i in range(o.OutlineCount()):
                            ring = o.Outline(i)
                            pts = [(TO(ring.CPoint(k).x), TO(ring.CPoint(k).y)) for k in range(ring.PointCount())]
                            m = poly_mask(self.xs, self.ys, pts)
                            for h in range(o.HoleCount(i)):
                                hr = o.Hole(i, h)
                                hp = [(TO(hr.CPoint(k).x), TO(hr.CPoint(k).y)) for k in range(hr.PointCount())]
                                m &= ~poly_mask(self.xs, self.ys, hp)
                            self.keep[lay] |= m
                    continue
                if z.GetNetname() == "GND":
                    continue
                fp = z.GetFilledPolysList(lay)
                for i in range(fp.OutlineCount()):
                    ring = fp.Outline(i)
                    pts = [(TO(ring.CPoint(k).x), TO(ring.CPoint(k).y)) for k in range(ring.PointCount())]
                    xs_ = [p[0] for p in pts]
                    ys_ = [p[1] for p in pts]
                    self.stamp(lay, z.GetNetCode(), (min(xs_), min(ys_), max(xs_), max(ys_)),
                               lambda X, Y, pts=pts: poly_mask(X, Y, pts))
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                cx, cy, r = TO(p.x), TO(p.y), TO(t.GetWidth(pcbnew.F_Cu)) / 2
                for lay in LAYERS:
                    self.stamp(lay, t.GetNetCode(), (cx - r, cy - r, cx + r, cy + r),
                               lambda X, Y, cx=cx, cy=cy, r=r: (X - cx) ** 2 + (Y - cy) ** 2 <= r * r)
            else:
                s, e = t.GetStart(), t.GetEnd()
                a, c = (TO(s.x), TO(s.y)), (TO(e.x), TO(e.y))
                r = TO(t.GetWidth()) / 2
                bb = (min(a[0], c[0]) - r, min(a[1], c[1]) - r, max(a[0], c[0]) + r, max(a[1], c[1]) + r)
                self.stamp(t.GetLayer(), t.GetNetCode(), bb,
                           lambda X, Y, a=a, c=c, r=r: seg_mask(X, Y, a, c, r))
        for f in b.GetFootprints():
            for pd in f.Pads():
                for lay in LAYERS:
                    if not pd.IsOnLayer(lay):
                        continue
                    poly = pd.GetEffectivePolygon(lay, pcbnew.ERROR_INSIDE)
                    if poly.OutlineCount() == 0:
                        continue
                    ring = poly.Outline(0)
                    pts = [(TO(ring.CPoint(k).x), TO(ring.CPoint(k).y)) for k in range(ring.PointCount())]
                    xs_ = [p[0] for p in pts]
                    ys_ = [p[1] for p in pts]
                    self.stamp(lay, pd.GetNetCode() if pd.GetNetCode() > 0 else -1,
                               (min(xs_), min(ys_), max(xs_), max(ys_)),
                               lambda X, Y, pts=pts: poly_mask(X, Y, pts))
                    if pd.GetDrillSize().x > 0:
                        p = pd.GetPosition()
                        cx, cy = TO(p.x), TO(p.y)
                        r = TO(pd.GetDrillSize().x) / 2 + 0.1
                        for l2 in LAYERS:
                            self.stamp(l2, pd.GetNetCode() if pd.GetNetCode() > 0 else -1,
                                       (cx - r, cy - r, cx + r, cy + r),
                                       lambda X, Y, cx=cx, cy=cy, r=r: (X - cx) ** 2 + (Y - cy) ** 2 <= r * r)

    def route(self, net, src_items, dst_items, width, clr):
        rc = int(math.ceil((width / 2 + clr) / RES))
        rv = int(math.ceil((VIA_D / 2 + clr) / RES))
        blocked, via_block, own = {}, None, {}
        for lay in LAYERS:
            other = (self.netmap[lay] != 0) & (self.netmap[lay] != net)
            blocked[lay] = dilate(other, rc) | dilate(self.keep[lay], int(math.ceil(width / 2 / RES)))
            own[lay] = self.netmap[lay] == net
        via_block = dilate((self.netmap[LAYERS[0]] != 0) & (self.netmap[LAYERS[0]] != net), rv) | \
            dilate((self.netmap[LAYERS[1]] != 0) & (self.netmap[LAYERS[1]] != net), rv) | \
            self.keep[LAYERS[0]] & False

        def item_cells(items):
            cells = set()
            for it in items:
                for li, lay in enumerate(LAYERS):
                    if not it.IsOnLayer(lay):
                        continue
                    if it.Type() == pcbnew.PCB_PAD_T:
                        poly = it.GetEffectivePolygon(lay, pcbnew.ERROR_INSIDE)
                        ring = poly.Outline(0)
                        pts = [(TO(ring.CPoint(k).x), TO(ring.CPoint(k).y)) for k in range(ring.PointCount())]
                        m = poly_mask(self.xs, self.ys, pts)
                    elif it.Type() == pcbnew.PCB_VIA_T:
                        p = it.GetPosition()
                        m = (self.xs - TO(p.x)) ** 2 + (self.ys - TO(p.y)) ** 2 <= (VIA_D / 2) ** 2
                    else:
                        s, e = it.GetStart(), it.GetEnd()
                        m = seg_mask(self.xs, self.ys, (TO(s.x), TO(s.y)), (TO(e.x), TO(e.y)),
                                     TO(it.GetWidth()) / 2)
                    for i, j in zip(*np.nonzero(m)):
                        cells.add((int(i), int(j), li))
            return cells

        src = item_cells(src_items)
        dst = item_cells(dst_items)
        if not src or not dst:
            return None
        di = float(np.mean([c[0] for c in dst]))
        dj = float(np.mean([c[1] for c in dst]))
        dst_r = max(math.hypot(c[0] - di, c[1] - dj) for c in dst)   # keeps the heuristic admissible

        def free(i, j, li):
            if not (0 <= i < self.ny and 0 <= j < self.nx):
                return False
            lay = LAYERS[li]
            return own[lay][i, j] or not blocked[lay][i, j]

        pq, best, prev, closed = [], {}, {}, set()
        for c in src:
            best[(c, -1)] = 0
            heapq.heappush(pq, (0, c, -1))
        dirs = [(0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        n_exp = 0
        while pq and n_exp < 3000000:
            f, c, d = heapq.heappop(pq)
            cost = best.get((c, d), 1e18)
            if c in dst:
                path = [c]
                key = (c, d)
                while key in prev:
                    key = prev[key]
                    path.append(key[0])
                return path[::-1]
            if (c, d) in closed:
                continue
            closed.add((c, d))
            n_exp += 1
            i, j, li = c
            for nd, (a, bb_) in enumerate(dirs):
                n = (i + a, j + bb_, li)
                if not free(*n):
                    continue
                step = 1.414 if a and bb_ else 1.0
                nc = cost + step + (2.0 if (d != -1 and d != nd and d < 8) else 0) + (1.5 if li == 1 else 0)
                if nc < best.get((n, nd), 1e18):
                    best[(n, nd)] = nc
                    prev[(n, nd)] = (c, d)
                    h = max(0.0, math.hypot(n[0] - di, n[1] - dj) - dst_r)
                    heapq.heappush(pq, (nc + h, n, nd))
            # via
            n = (i, j, 1 - li)
            if not via_block[i, j] and free(*n):
                nc = cost + 25
                if nc < best.get((n, 8), 1e18):
                    best[(n, 8)] = nc
                    prev[(n, 8)] = (c, d)
                    h = max(0.0, math.hypot(n[0] - di, n[1] - dj) - dst_r)
                    heapq.heappush(pq, (nc + h, n, 8))
        return None

    def commit(self, path, net_item, width):
        b = self.b
        added = 0
        seg_start = path[0]
        for k in range(1, len(path)):
            p0, p1 = path[k - 1], path[k]
            if p1[2] != p0[2]:
                self._track(seg_start, p0, net_item, width)
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(FROM(self.x0 + p0[1] * RES), FROM(self.y0 + p0[0] * RES)))
                v.SetWidth(FROM(VIA_D))
                v.SetDrill(FROM(VIA_DRILL))
                v.SetNet(net_item)
                b.Add(v)
                seg_start = p1
                added += 1
                continue
            if k + 1 < len(path):
                p2 = path[k + 1]
                if p2[2] == p1[2] and (p1[0] - p0[0], p1[1] - p0[1]) == (p2[0] - p1[0], p2[1] - p1[1]):
                    continue
            self._track(seg_start, p1, net_item, width)
            seg_start = p1
            added += 1
        return added

    def _track(self, a, c, net_item, width):
        if a[:2] == c[:2]:
            return
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(pcbnew.VECTOR2I(FROM(self.x0 + a[1] * RES), FROM(self.y0 + a[0] * RES)))
        t.SetEnd(pcbnew.VECTOR2I(FROM(self.x0 + c[1] * RES), FROM(self.y0 + c[0] * RES)))
        t.SetWidth(FROM(width))
        t.SetLayer(LAYERS[a[2]])
        t.SetNet(net_item)
        self.b.Add(t)


def main() -> None:
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-error", "-o", str(REP), str(PCB)],
                   capture_output=True)
    d = json.loads(REP.read_text(encoding="utf-8"))
    board = pcbnew.LoadBoard(str(PCB))
    by_uuid = {}
    for t in board.GetTracks():
        by_uuid[t.m_Uuid.AsString()] = t
    for f in board.GetFootprints():
        for p in f.Pads():
            by_uuid[p.m_Uuid.AsString()] = p
    done = fail = 0
    for v in d.get("unconnected_items", []):
        items = [by_uuid.get(i.get("uuid")) for i in v["items"]]
        if None in items or len(items) != 2:
            continue
        net = items[0].GetNetname()
        if net == "GND":
            continue
        cls = cls_of(net)
        w = WIDTH.get(cls, 0.2)
        clr = 0.25 if cls == "HighCurrent" else 0.2
        pts = []
        for it in items:
            bb = it.GetBoundingBox()
            pts += [(TO(bb.GetLeft()), TO(bb.GetTop())), (TO(bb.GetRight()), TO(bb.GetBottom()))]
        x0 = min(p[0] for p in pts) - 6
        y0 = min(p[1] for p in pts) - 6
        x1 = max(p[0] for p in pts) + 6
        y1 = max(p[1] for p in pts) + 6
        win = Window(board, x0, y0, x1, y1)
        win.build()
        path = win.route(items[0].GetNetCode(), [items[0]], [items[1]], w, clr)
        if path is None:
            fail += 1
            print(f"  FAIL {net}: {v['items'][0]['description']} -> {v['items'][1]['description']}")
            continue
        win.commit(path, items[0].GetNet(), w)
        done += 1
        print(f"  routed {net} ({len(path)} cells)")
    board.Save(str(PCB))
    print(f"fix_unrouted: {done} routed, {fail} failed")


if __name__ == "__main__":
    main()
