"""Autoroute hardware/UAV_Actuator.kicad_pcb with Freerouting, then post-process.

Run with KiCad's bundled Python:
    "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" scripts/route_pcb.py [--passes N] [--skip-route]

Steps
 1. load the placement board (generate_pcb.py output), add DRV8876 thermal vias (TI SLVSDS7B fig. 19:
    0.3 mm drill, ~1.0-1.2 mm grid under the exposed pad)
 2. export Specctra DSN and rewrite its net classes with ROUTING widths (narrow enough to reach
    0.65 mm-pitch pads; widened again in step 5)
 3. run Freerouting (tools/freerouting-*.jar, Java >= 25 for 2.6.0) headless; its user-data/log
    directory is kept inside .tmp/freerouting
 4. import the SES result
 5. widen tracks to the class TARGET width wherever DRC clearance allows (iterative, DRC-guided)
 6. fill zones, save, report

The routed board is a starting point: power, GND, motor and sensitive nets are reviewed by hand
afterwards (docs/pcb_layout.md, routing review section).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "hardware" / "UAV_Actuator.kicad_pcb"
WORK = ROOT / ".tmp" / "freerouting"
JAR = sorted((ROOT / "tools").glob("freerouting-*.jar"))[-1] if (ROOT / "tools").exists() else None
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STATE = Path(__file__).with_name(".gen_state.json")

# net-name patterns -> (routing width mm, routing clearance mm, target width mm)
CLASSES = {
    "HighCurrent": (["VBAT_RAW", "VBAT_FUSED", "VBAT_PROT", "SW1", "SW2", "V_ACT", "V_SERVO", "VM"],
                    0.5, 0.25, 1.2),
    "Motor": (["MOT_OUT1", "MOT_OUT2"], 0.5, 0.2, 0.6),
    "Power": (["5V_LOGIC", "5V_DEVKIT", "+3V3"], 0.4, 0.2, 0.5),
    "GND": (["GND"], 0.4, 0.2, 0.5),
}
DEFAULT_W, DEFAULT_CLR = 0.25, 0.2


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def net_class_of(name: str) -> str | None:
    bare = name.lstrip("/")
    for cls, (nets, *_rest) in CLASSES.items():
        if bare in nets:
            return cls
    return None


def add_thermal_vias(board) -> int:
    fp = next(f for f in board.GetFootprints() if f.GetReference() == "U10")
    gnd = board.FindNet("GND")
    existing = {(v.GetPosition().x, v.GetPosition().y) for v in board.GetTracks()
                if v.Type() == pcbnew.PCB_VIA_T}
    n = 0
    for dx in (-1.0, 0.0, 1.0):
        for dy in (-1.8, -0.6, 0.6, 1.8):
            p = fp.GetPosition() + pcbnew.VECTOR2I(mm(dx), mm(dy))
            if (p.x, p.y) in existing:
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(p)
            v.SetDrill(mm(0.3))
            v.SetWidth(mm(0.6))
            v.SetNet(gnd)
            v.SetIsFree(False)
            board.Add(v)
            n += 1
    return n


def rewrite_dsn_classes(dsn_text: str) -> str:
    """Set ROUTING width/clearance in every exported class (KiCad exports the target widths)."""
    if "(class HighCurrent" in dsn_text:
        def fix(m):
            name, body = m.group(1), m.group(0)
            if name in CLASSES:
                _, w, clr, _ = CLASSES[name]
            else:
                w, clr = DEFAULT_W, DEFAULT_CLR
            body = re.sub(r"\(width \d+(\.\d+)?\)", f"(width {w * 1000:.0f})", body)
            body = re.sub(r"\(clearance \d+(\.\d+)?\)", f"(clearance {clr * 1000:.0f})", body)
            return body
        return re.sub(r"\(class (\S+)(?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)", fix, dsn_text)
    start = dsn_text.index("(class kicad_default")
    depth, i = 0, start
    while True:
        c = dsn_text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        i += 1
    block = dsn_text[start:i + 1]
    head_end = block.index("(circuit") if "(circuit" in block else block.index("(rule")
    names_part = block[len("(class kicad_default"):head_end]
    tail = block[head_end:]
    tokens = re.findall(r'"[^"]*"|[^\s()]+', names_part)
    tokens = [t for t in tokens if t not in ('""',)]
    buckets: dict[str, list[str]] = {"kicad_default": []}
    for t in tokens:
        name = t.strip('"')
        cls = net_class_of(name)
        buckets.setdefault(cls or "kicad_default", []).append(t)
    circuit = re.search(r"\(circuit.*?\)\s*\)", tail, re.S)
    circuit_txt = circuit.group(0) if circuit else ""
    out = []
    for cls, nets in buckets.items():
        if not nets:
            continue
        if cls == "kicad_default":
            w, clr = DEFAULT_W, DEFAULT_CLR
        else:
            _, w, clr, _ = CLASSES[cls]
        out.append(f"(class {cls} {' '.join(nets)}\n      {circuit_txt}\n"
                   f"      (rule (width {w * 1000:.0f}) (clearance {clr * 1000:.0f})))")
    return dsn_text[:start] + "\n    ".join(out) + dsn_text[i + 1:]


def run_freerouting(dsn: Path, ses: Path, passes: int) -> None:
    if JAR is None:
        raise SystemExit("tools/freerouting-*.jar not found")
    cmd = ["java", "-jar", str(JAR), "-de", str(dsn), "-do", str(ses), "-mp", str(passes),
           "--gui.enabled=false", f"--user_data_path={WORK}"]
    print("run:", " ".join(cmd))
    with open(WORK / "freerouting_stdout.log", "w", encoding="utf-8") as so:
        r = subprocess.run(cmd, stdout=so, stderr=subprocess.STDOUT, timeout=3600)
    if r.returncode != 0 or not ses.exists():
        raise SystemExit(f"Freerouting failed (exit {r.returncode}); see {WORK / 'freerouting_stdout.log'}")


def drc_json(path: Path) -> dict:
    subprocess.run([CLI, "pcb", "drc", "--severity-error", "--format", "json", "-o", str(path), str(PCB)],
                   capture_output=True)
    return json.loads(path.read_text(encoding="utf-8"))


def widen_local(board, clearance_hc: float = 0.25, clearance: float = 0.2) -> tuple[int, int]:
    """Widen power tracks to the largest ladder width that collides with no other-net copper.

    Geometric check with KiCad's own shapes (tracks, vias, pads on the same layer, plus the
    board edge band); zones are ignored here because they are refilled afterwards."""
    items = []
    for t in board.GetTracks():
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
            if t.IsOnLayer(lay):
                items.append((t.GetNetCode(), lay, t))
    for f in board.GetFootprints():
        for p in f.Pads():
            for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(lay):
                    items.append((p.GetNetCode(), lay, p))
    bboxes = [(it[0], it[1], it[2], it[2].GetBoundingBox()) for it in items]
    edge = board.GetBoardEdgesBoundingBox()
    widened = tried = 0
    for t in list(board.GetTracks()):
        if t.Type() != pcbnew.PCB_TRACE_T or t.IsLocked():
            continue
        cls = net_class_of(t.GetNetname())
        if not cls:
            continue
        target = CLASSES[cls][3]
        cur = pcbnew.ToMM(t.GetWidth())
        ladder = [w for w in (target, 1.0, 0.8, 0.6) if cur + 1e-3 < w <= target]
        if not ladder:
            continue
        tried += 1
        clr = mm(clearance_hc if cls == "HighCurrent" else clearance)
        lay = t.GetLayer()
        for w in ladder:
            t.SetWidth(mm(w))
            shape = t.GetEffectiveShape(lay)
            tb = t.GetBoundingBox()
            tb.Inflate(clr)
            ok = edge.Contains(tb.GetOrigin()) and edge.Contains(tb.GetEnd())
            if ok:
                for net, l2, other, ob in bboxes:
                    if l2 != lay or net == t.GetNetCode() or other is t or not tb.Intersects(ob):
                        continue
                    if shape.Collide(other.GetEffectiveShape(lay), clr):
                        ok = False
                        break
            if ok:
                widened += 1
                break
        else:
            t.SetWidth(mm(cur))
    return widened, tried


def widen_tracks() -> None:
    """Try target widths; revert, step by step, tracks that create clearance violations."""
    steps = {}
    board = pcbnew.LoadBoard(str(PCB))
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_TRACE_T:
            continue
        cls = net_class_of(t.GetNetname())
        if not cls:
            continue
        target = CLASSES[cls][3]
        cur = pcbnew.ToMM(t.GetWidth())
        if target > cur + 1e-3:
            ladder = [w for w in (target, 1.0, 0.8, 0.6) if cur < w <= target]
            steps[str(t.m_Uuid.AsString())] = ladder + [cur]
            t.SetWidth(mm(ladder[0]))
    board.Save(str(PCB))
    for it in range(6):
        d = drc_json(WORK / f"widen_{it}.json")
        bad = set()
        for v in d.get("violations", []):
            if v["type"] not in ("clearance", "shorting_items", "tracks_crossing", "copper_edge_clearance",
                                 "hole_clearance"):
                continue
            for item in v["items"]:
                if item.get("uuid") in steps:
                    bad.add(item["uuid"])
        if not bad:
            break
        board = pcbnew.LoadBoard(str(PCB))
        for t in board.GetTracks():
            u = str(t.m_Uuid.AsString())
            if u in bad and len(steps[u]) > 1:
                steps[u].pop(0)
                t.SetWidth(mm(steps[u][0]))
        board.Save(str(PCB))
        print(f"  widen pass {it}: reverted {len(bad)} track(s) one step")


def _filled(board, layer):
    out = []
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(layer):
            out.append(z.GetFilledPolysList(layer))
    return out


def _inside(polys, x, y, margin) -> bool:
    pts = [(x, y), (x + margin, y), (x - margin, y), (x, y + margin), (x, y - margin),
           (x + margin * 0.7, y + margin * 0.7), (x - margin * 0.7, y - margin * 0.7),
           (x + margin * 0.7, y - margin * 0.7), (x - margin * 0.7, y + margin * 0.7)]
    for px, py in pts:
        v = pcbnew.VECTOR2I(mm(px), mm(py))
        if not any(p.Contains(v) for p in polys):
            return False
    return True


def stitch_gnd(board, pitch: float = 4.0) -> int:
    """GND stitching vias where BOTH layers have GND pour around the spot (no other copper nearby),
    plus at least one via into every top-layer GND island that has none."""
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    top, bot = _filled(board, pcbnew.F_Cu), _filled(board, pcbnew.B_Cu)
    gnd = board.FindNet("GND")
    bb = board.GetBoardEdgesBoundingBox()
    x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
    x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
    existing = [(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y))
                for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
    added = []

    def far_from_vias(x, y, d=1.2):
        return all((x - a) ** 2 + (y - b) ** 2 > d * d for a, b in existing + added)

    def add(x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        v.SetDrill(mm(0.3))
        v.SetWidth(mm(0.6))
        v.SetNet(gnd)
        board.Add(v)
        added.append((x, y))

    margin = 0.3 + 0.3 + 0.1          # via radius + zone clearance + slack
    y = y0 + 2.0
    while y < y1 - 1.5:
        x = x0 + 2.0
        while x < x1 - 1.5:
            if _inside(top, x, y, margin) and _inside(bot, x, y, margin) and far_from_vias(x, y, 2.0):
                add(x, y)
            x += pitch
        y += pitch
    # islands: every top GND fill outline needs a via to the bottom plane
    for p in top:
        for i in range(p.OutlineCount()):
            ring = p.Outline(i)
            bbi = ring.BBox()
            has = any(ring.PointInside(pcbnew.VECTOR2I(mm(a), mm(b))) for a, b in existing + added)
            if has:
                continue
            xs = pcbnew.ToMM(bbi.GetLeft())
            xe = pcbnew.ToMM(bbi.GetRight())
            ys = pcbnew.ToMM(bbi.GetTop())
            ye = pcbnew.ToMM(bbi.GetBottom())
            done = False
            yy = ys
            while yy <= ye and not done:
                xx = xs
                while xx <= xe and not done:
                    if (ring.PointInside(pcbnew.VECTOR2I(mm(xx), mm(yy))) and _inside(top, xx, yy, margin)
                            and _inside(bot, xx, yy, margin) and far_from_vias(xx, yy, 0.9)):
                        add(xx, yy)
                        done = True
                    xx += 0.25
                yy += 0.25
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return len(added)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=40)
    ap.add_argument("--skip-route", action="store_true", help="only export the DSN")
    ap.add_argument("--reuse-ses", action="store_true", help="import the existing SES, do not re-run")
    ap.add_argument("--no-widen", action="store_true", help="keep Freerouting widths")
    ap.add_argument("--incremental", action="store_true",
                    help="route only what is still open on the current board (keeps existing tracks)")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)

    if args.incremental:
        board = pcbnew.LoadBoard(str(PCB))
        # bring the driver keep-out in line with generate_pcb.DRIVER_KEEPOUT (EP area only)
        import generate_pcb as gp
        for z in board.Zones():
            if z.GetIsRuleArea() and z.GetZoneName() == "driver_BCU_NO_TRACKS":
                o = z.Outline()
                o.RemoveAllContours()
                o.NewOutline()
                for x, y in gp.DRIVER_KEEPOUT:
                    o.Append(mm(x + gp.SHEET_OFFSET[0]), mm(y + gp.SHEET_OFFSET[1]))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(str(PCB))
        dsn, ses = WORK / "UAV_Actuator_inc.dsn", WORK / "UAV_Actuator_inc.ses"
        if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
            raise SystemExit("DSN export failed")
        dsn.write_text(rewrite_dsn_classes(dsn.read_text(encoding="utf-8")), encoding="utf-8")
        if ses.exists():
            ses.unlink()
        run_freerouting(dsn, ses, args.passes)
        board = pcbnew.LoadBoard(str(PCB))
        if not pcbnew.ImportSpecctraSES(board, str(ses)):
            raise SystemExit("SES import failed")
        if not args.no_widen:
            print("widened %d / %d power tracks" % widen_local(board))
        print("GND stitching vias added:", stitch_gnd(board))
        board.Save(str(PCB))
        return

    board = pcbnew.LoadBoard(str(PCB))
    print("thermal vias added:", add_thermal_vias(board))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())      # local VIN/VOUT planes exported as planes
    board.Save(str(PCB))
    dsn, ses = WORK / "UAV_Actuator.dsn", WORK / "UAV_Actuator.ses"
    if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
        raise SystemExit("DSN export failed")
    dsn.write_text(rewrite_dsn_classes(dsn.read_text(encoding="utf-8")), encoding="utf-8")
    print("DSN:", dsn.relative_to(ROOT))
    if args.skip_route:
        return
    if not args.reuse_ses:
        if ses.exists():
            ses.unlink()
        run_freerouting(dsn, ses, args.passes)
    board = pcbnew.LoadBoard(str(PCB))
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        raise SystemExit("SES import failed")
    if not args.no_widen:
        print("widened %d / %d power tracks" % widen_local(board))
    print("GND stitching vias added:", stitch_gnd(board))
    board.Save(str(PCB))
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    import hashlib
    st["pcb_sha256"] = hashlib.sha256(PCB.read_bytes()).hexdigest()
    st["pcb_stage"] = "routed"
    STATE.write_text(json.dumps(st, indent=2))
    print("routed board saved")


if __name__ == "__main__":
    main()
