"""Minimal S-expression parser / serializer for KiCad files.

Strings are kept as `QStr` so quoting survives a round trip.
"""
from __future__ import annotations


class QStr(str):
    """A quoted string token."""


def parse(text: str):
    tokens = _tokenize(text)
    pos = 0

    def read():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            lst = []
            while tokens[pos] != ")":
                lst.append(read())
            pos += 1
            return lst
        return tok

    return read()


def _tokenize(text: str):
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c in "()":
            out.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while text[j] != '"':
                if text[j] == "\\":
                    nxt = text[j + 1]
                    buf.append({"n": "\n", "t": "\t", "\\": "\\", '"': '"'}.get(nxt, nxt))
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            out.append(QStr("".join(buf)))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n()"':
                j += 1
            out.append(text[i:j])
            i = j
    return out


def q(s) -> QStr:
    return QStr(s)


def _atom(a) -> str:
    if isinstance(a, QStr):
        return '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(a, float):
        s = f"{a:.4f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return str(a)


# Lists whose children are written on one line (short coordinate-like forms).
_INLINE = {"at", "xy", "start", "end", "mid", "center", "size", "font", "offset", "length",
           "width", "type", "color", "diameter", "uuid", "unit", "body_style", "lib_id",
           "reference", "page", "justify", "hide", "radius", "thickness", "bold", "italic",
           "show_name", "do_not_autoplace", "exclude_from_sim", "in_bom", "on_board",
           "in_pos_files", "dnp", "fields_autoplaced", "version", "generator",
           "generator_version", "paper", "extends", "pin_numbers", "drill", "layers", "rect_delta",
           "roundrect_rratio", "net", "layer", "attr", "descr", "tags", "embedded_fonts",
           "embedded_files", "duplicate_pin_numbers_are_jumpers", "power", "title", "date",
           "rev", "company", "comment", "convert", "name", "number"}


def dumps(node, indent: int = 0) -> str:
    if not isinstance(node, list):
        return _atom(node)
    head = node[0] if node else ""
    simple = all(not isinstance(c, list) for c in node)
    if simple or (head in _INLINE and all(
            not isinstance(c, list) or all(not isinstance(cc, list) for cc in c) for c in node)):
        return "(" + " ".join(dumps(c) if isinstance(c, list) else _atom(c) for c in node) + ")"
    pad = "\t" * (indent + 1)
    parts = []
    line = "(" + _atom(head)
    rest = node[1:]
    # keep leading atoms on the head line
    while rest and not isinstance(rest[0], list):
        line += " " + _atom(rest[0])
        rest = rest[1:]
    parts.append(line)
    for c in rest:
        parts.append("\n" + pad + dumps(c, indent + 1))
    parts.append("\n" + "\t" * indent + ")")
    return "".join(parts)


def find(node, key):
    """First child list whose head == key."""
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def find_all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]
