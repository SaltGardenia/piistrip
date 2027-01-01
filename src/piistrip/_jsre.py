# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""Patterns written once, for both versions of piistrip.

The browser version (web/engine/) and this one must find the same details,
so the patterns here are written the way JavaScript reads them and turned
into what Python's ``re`` reads:

  \\p{Lu} \\p{Ll} \\p{L} \\p{N}   Unicode letters and numbers, which ``re`` lacks
  \\d \\w \\b                    ASCII only, as in JavaScript
  \\s                           JavaScript's own list of white space
  $                             the very end of the text
"""

from __future__ import annotations

import re
import sys
import unicodedata
from functools import cache

# What JavaScript's \s matches.
WS = "\t\n\x0b\x0c\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_WORD = "A-Za-z0-9_"
_BOUNDARY = f"(?:(?<![{_WORD}])(?=[{_WORD}])|(?<=[{_WORD}])(?![{_WORD}]))"

_WS_RUN = re.compile(f"[{WS}]+")
_WS_START = re.compile(f"^[{WS}]+")
_WS_END = re.compile(f"[{WS}]+$")


@cache
def _categories() -> dict[str, str]:
    """The ranges of every letter and number, by the start of its category."""
    wanted = ("Lu", "Ll", "L", "N")
    ranges: dict[str, list[list[int]]] = {name: [] for name in wanted}
    for point in range(sys.maxunicode + 1):
        category = unicodedata.category(chr(point))
        for name in wanted:
            if not category.startswith(name):
                continue
            runs = ranges[name]
            if runs and runs[-1][1] == point - 1:
                runs[-1][1] = point
            else:
                runs.append([point, point])

    def escape(point: int) -> str:
        return f"\\u{point:04x}" if point <= 0xFFFF else f"\\U{point:08x}"

    return {
        name: "".join(escape(a) if a == b else f"{escape(a)}-{escape(b)}" for a, b in runs)
        for name, runs in ranges.items()
    }


def _escape(pattern: str, i: int, in_class: bool) -> tuple[str, int]:
    """What the escape at `i` (a backslash and what follows) becomes, and where the pattern goes on."""
    nxt = pattern[i + 1]
    if nxt == "p":
        end = pattern.index("}", i)
        ranges = _categories()[pattern[i + 3 : end]]
        return (ranges if in_class else f"[{ranges}]"), end + 1
    if nxt in "dws":
        inner = {"d": "0-9", "w": _WORD, "s": WS}[nxt]
        return (inner if in_class else f"[{inner}]"), i + 2
    if nxt in "DS":
        if in_class:
            raise ValueError(f"\\{nxt} inside a class is not supported: {pattern!r}")
        return ("[^0-9]" if nxt == "D" else f"[^{WS}]"), i + 2
    if nxt == "b" and not in_class:
        return _BOUNDARY, i + 2
    return "\\" + nxt, i + 2


def _translate(pattern: str) -> str:
    out: list[str] = []
    in_class = False
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            piece, i = _escape(pattern, i, in_class)
            out.append(piece)
            continue
        if ch == "[" and not in_class:
            in_class = True
        elif ch == "]" and in_class:
            in_class = False
        out.append(r"\Z" if ch == "$" and not in_class else ch)
        i += 1
    return "".join(out)


@cache
def compile_js(pattern: str, ignore_case: bool = False) -> re.Pattern[str]:
    """Compile a pattern written the JavaScript way."""
    return re.compile(_translate(pattern), re.IGNORECASE if ignore_case else 0)


def trim(text: str) -> str:
    return _WS_END.sub("", _WS_START.sub("", text))


def trim_end(text: str) -> str:
    return _WS_END.sub("", text)


def split_ws(text: str) -> list[str]:
    """Split on runs of white space; like JavaScript, an edge run leaves an empty piece."""
    return _WS_RUN.split(text)


def one_space(text: str) -> str:
    return _WS_RUN.sub(" ", text)
