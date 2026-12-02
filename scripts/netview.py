"""Net-coloured layout view for review (KiCad Python writes SVG; PyMuPDF renders PNG).

Usage:
  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" scripts/netview.py            -> .tmp/netview/*.svg
  .venv\\Scripts\\python.exe scripts/netview.py --png x0 y0 x1 y1 name             -> outputs/renders/net_<name>_<layer>.png
Colours: GND grey, VBAT* orange, V_ACT/VM purple, 5V* / +3V3 green, SW* red, motor outputs brown,
FB/sense cyan, other signals blue. Zones are drawn from their *filled* polygons (zones are refilled first).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / ".tmp" / "netview"
OFF = (60.0, 50.0)


def colour(net: str) -> str:
    n = net.lstrip("/")
    if n == "GND":
        return "#9a9a9a"
    if n.startswith("VBAT"):
        return "#ff9900"
    if n in ("V_ACT", "VM", "V_SERVO"):
        return "#9b30ff"
    if n.startswith("5V") or n == "+3V3":
        return "#2ca02c"
    if n.startswith("SW"):
        return "#e00000"
    if n.startswith("MOT_OUT"):
        return "#8b4513"
    if "FB" in n or "SENSE" in n or "IPROPI" in n:
        return "#00b5c8"
    return "#1f5fd0"


def dump_svg() -> None:
    import pcbnew
    b = pcbnew.LoadBoard(str(ROOT / "hardware" / "UAV_Actuator.kicad_pcb"))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    TO = pcbnew.ToMM
    TMP.mkdir(parents=True, exist_ok=True)
    for lname, lid in (("top", pcbnew.F_Cu), ("bottom", pcbnew.B_Cu)):
        el = []
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid):
                continue
            polys = z.GetFilledPolysList(lid)
            for i in range(polys.OutlineCount()):
                path = ""
                for ring in [polys.Outline(i)] + [polys.Hole(i, h) for h in range(polys.HoleCount(i))]:
                    pts = [ring.CPoint(k) for k in range(ring.PointCount())]
                    path += "M" + " L".join(f"{TO(p.x) - OFF[0]:.3f},{TO(p.y) - OFF[1]:.3f}" for p in pts) + " Z "
                op = "0.35" if z.GetNetname() == "GND" else "0.55"
                el.append(f'<path d="{path}" fill="{colour(z.GetNetname())}" fill-opacity="{op}" '
                          f'fill-rule="evenodd" stroke="none"/>')
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                el.append(f'<circle cx="{TO(p.x) - OFF[0]:.3f}" cy="{TO(p.y) - OFF[1]:.3f}" r="{TO(t.GetWidth(lid)) / 2:.3f}" '
                          f'fill="{colour(t.GetNetname())}" stroke="black" stroke-width="0.05"/>')
                continue
            if t.GetLayer() != lid:
                continue
            s, e = t.GetStart(), t.GetEnd()
            el.append(f'<line x1="{TO(s.x) - OFF[0]:.3f}" y1="{TO(s.y) - OFF[1]:.3f}" x2="{TO(e.x) - OFF[0]:.3f}" '
                      f'y2="{TO(e.y) - OFF[1]:.3f}" stroke="{colour(t.GetNetname())}" '
                      f'stroke-width="{TO(t.GetWidth()):.3f}" stroke-linecap="round"/>')
        for f in b.GetFootprints():
            for pd in f.Pads():
                if not pd.IsOnLayer(lid):
                    continue
                poly = pd.GetEffectivePolygon(lid, pcbnew.ERROR_INSIDE)
                if poly.OutlineCount() == 0:
                    continue
                ring = poly.Outline(0)
                pts = " ".join(f"{TO(ring.CPoint(k).x) - OFF[0]:.3f},{TO(ring.CPoint(k).y) - OFF[1]:.3f}"
                               for k in range(ring.PointCount()))
                el.append(f'<polygon points="{pts}" fill="{colour(pd.GetNetname())}" stroke="black" '
                          f'stroke-width="0.04"/>')
            if lid == (pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu):
                p = f.GetPosition()
                el.append(f'<text x="{TO(p.x) - OFF[0]:.2f}" y="{TO(p.y) - OFF[1]:.2f}" font-size="0.9" '
                          f'fill="black" text-anchor="middle">{f.GetReference()}</text>')
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 85 76" width="850mm" height="760mm">'
               f'<rect x="-1" y="-1" width="85" height="76" fill="white"/>'
               f'<rect x="0" y="0" width="83" height="74" fill="#f4f1e0" stroke="black" stroke-width="0.1"/>'
               + "".join(el) + "</svg>")
        (TMP / f"{lname}.svg").write_text(svg, encoding="utf-8")
        print("wrote", TMP / f"{lname}.svg")


def render_png(x0, y0, x1, y1, name) -> None:
    import pymupdf
    for lname in ("top", "bottom"):
        doc = pymupdf.open(TMP / f"{lname}.svg")
        page = doc[0]
        sx = page.rect.width / 85.0
        clip = pymupdf.Rect((x0 + 1) * sx, (y0 + 1) * sx, (x1 + 1) * sx, (y1 + 1) * sx)
        pix = page.get_pixmap(clip=clip, matrix=pymupdf.Matrix(1.4, 1.4))
        out = ROOT / "outputs" / "renders" / f"net_{name}_{lname}.png"
        pix.save(out)
        print(out.relative_to(ROOT), pix.width, pix.height)


if __name__ == "__main__":
    if "--png" in sys.argv:
        i = sys.argv.index("--png")
        x0, y0, x1, y1 = map(float, sys.argv[i + 1:i + 5])
        render_png(x0, y0, x1, y1, sys.argv[i + 5])
    else:
        dump_svg()
