"""Dump pins and key properties of KiCad library symbols (for datasheet cross-checking).

Usage: python scripts/dump_symbol.py <Lib> <Symbol> [<Lib> <Symbol> ...]
"""
import re
import sys
from pathlib import Path

SYM_DIR = Path(r"C:\Program Files\KiCad\10.0\share\kicad\symbols")


def extract_block(text: str, start: int) -> str:
    """Return the balanced S-expression starting at index `start` (which must be '(')."""
    depth = 0
    in_str = False
    i = start
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
        i += 1
    raise ValueError("unbalanced")


def dump(lib: str, name: str) -> None:
    text = (SYM_DIR / f"{lib}.kicad_sym").read_text(encoding="utf-8")
    m = re.search(r'\n\t\(symbol "' + re.escape(name) + r'"', text)
    if not m:
        print(f"== {lib}:{name} NOT FOUND")
        return
    block = extract_block(text, m.start() + 2)
    print(f"== {lib}:{name}")
    ext = re.search(r'\(extends "([^"]+)"\)', block)
    if ext:
        print(f"   extends {ext.group(1)}")
    for prop in ("Footprint", "Datasheet", "Description"):
        pm = re.search(r'\(property "' + prop + r'" "([^"]*)"', block)
        if pm:
            print(f"   {prop}: {pm.group(1)}")
    pins = re.findall(
        r'\(pin (\w+) \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', block, re.S
    )
    for ptype, pname, pnum in sorted(pins, key=lambda p: (len(p[2]), p[2])):
        print(f"   pin {pnum:>4}  {pname:<12} {ptype}")


if __name__ == "__main__":
    args = sys.argv[1:]
    for lib, sym in zip(args[0::2], args[1::2]):
        dump(lib, sym)
