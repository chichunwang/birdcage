"""Helpers to load KiCad library symbols (official + project-local) and their pin geometry."""
from __future__ import annotations

import copy
import math
from pathlib import Path

from sexpr import find, find_all, parse, q

KICAD_SYM_DIR = Path(r"C:\Program Files\KiCad\10.0\share\kicad\symbols")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_SYM_DIR = PROJECT_ROOT / "libraries" / "symbols"

_lib_cache: dict[str, list] = {}


def _lib_path(lib: str) -> Path:
    local = LOCAL_SYM_DIR / f"{lib}.kicad_sym"
    if local.exists():
        return local
    return KICAD_SYM_DIR / f"{lib}.kicad_sym"


def _load_lib(lib: str) -> list:
    if lib not in _lib_cache:
        _lib_cache[lib] = parse(_lib_path(lib).read_text(encoding="utf-8"))
    return _lib_cache[lib]


def _raw_symbol(lib: str, name: str) -> list:
    for s in find_all(_load_lib(lib), "symbol"):
        if s[1] == name:
            return s
    raise KeyError(f"{lib}:{name} not found")


def flattened_symbol(lib_id: str) -> list:
    """Return the symbol node (named 'Lib:Name') with any `extends` resolved."""
    lib, name = lib_id.split(":", 1)
    sym = copy.deepcopy(_raw_symbol(lib, name))
    ext = find(sym, "extends")
    if ext:
        parent = copy.deepcopy(_raw_symbol(lib, ext[1]))
        pname = parent[1]
        # child keeps its own top-level non-unit items; parent supplies the units/graphics
        child_props = [c for c in sym[2:] if isinstance(c, list) and c[0] == "property"]
        child_names = {c[1] for c in child_props}
        new = ["symbol", q(name)]
        for c in parent[2:]:
            if isinstance(c, list) and c[0] == "property" and c[1] in child_names:
                continue
            if isinstance(c, list) and c[0] == "symbol":
                c = copy.deepcopy(c)
                c[1] = q(c[1].replace(pname, name, 1))
            new.append(c)
        # insert child properties after the flags, before units
        idx = next(i for i, c in enumerate(new) if isinstance(c, list) and c[0] == "symbol")
        new[idx:idx] = child_props
        sym = new
    sym[1] = q(lib_id)
    return sym


def symbol_pins(lib_id: str) -> list[dict]:
    """Pins of unit 1 / common unit: number, name, type, x, y (lib coords, y up), angle."""
    sym = flattened_symbol(lib_id)
    pins = []
    for unit in find_all(sym, "symbol"):
        suffix = unit[1].rsplit("_", 2)
        if len(suffix) < 3 or suffix[-2] not in ("0", "1") or suffix[-1] not in ("0", "1"):
            continue
        for p in find_all(unit, "pin"):
            at = find(p, "at")
            pins.append({
                "type": p[1],
                "number": str(find(p, "number")[1]),
                "name": str(find(p, "name")[1]),
                "x": float(at[1]), "y": float(at[2]), "angle": float(at[3]) if len(at) > 3 else 0.0,
                "length": float(find(p, "length")[1]) if find(p, "length") else 2.54,
            })
    return pins


def symbol_bbox(lib_id: str) -> tuple[float, float, float, float]:
    """(xmin, ymin, xmax, ymax) in lib coords (y up) covering pins and body rectangles."""
    pins = symbol_pins(lib_id)
    xs = [p["x"] for p in pins] or [0.0]
    ys = [p["y"] for p in pins] or [0.0]
    sym = flattened_symbol(lib_id)
    for unit in find_all(sym, "symbol"):
        for r in find_all(unit, "rectangle"):
            s, e = find(r, "start"), find(r, "end")
            xs += [float(s[1]), float(e[1])]
            ys += [float(s[2]), float(e[2])]
        for pl in find_all(unit, "polyline"):
            pts = find(pl, "pts")
            for xy in find_all(pts, "xy"):
                xs.append(float(xy[1]))
                ys.append(float(xy[2]))
    return min(xs), min(ys), max(xs), max(ys)


def transform(px: float, py: float, rot: float) -> tuple[float, float]:
    """Lib coords (y up) rotated CCW by `rot` -> sheet offset (y down)."""
    r = math.radians(rot)
    x = px * math.cos(r) - py * math.sin(r)
    y = px * math.sin(r) + py * math.cos(r)
    return round(x, 4), round(-y, 4)
