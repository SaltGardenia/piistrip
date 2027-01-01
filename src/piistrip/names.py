# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""What piistrip knows about names.

About 5,400 first names, 40,000 surnames, which of them are everyday words
too ("Will", "Sales"), and a scorer of how name-like a word the lists do not
have looks from its letters ("Oyelaran" yes, "Quarterly" no). The data is
names.json, which the browser version reads too.
"""

from __future__ import annotations

import base64
import json
import math
import unicodedata
from array import array
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources


@dataclass(frozen=True)
class NameKind:
    """What the lists say a word is, and whether it is an everyday word too."""

    first: bool
    surname: bool
    word: bool


@dataclass(frozen=True)
class _Lists:
    first: frozenset[str]
    surnames: frozenset[str]
    ambiguous: frozenset[str]
    weights: array[int]
    scale: float
    bias: float
    buckets: int


@lru_cache(maxsize=1)
def _lists() -> _Lists:
    data = json.loads(resources.files("piistrip").joinpath("names.json").read_text(encoding="utf-8"))
    scorer = data["scorer"]
    return _Lists(
        first=frozenset(data["first"].split("|")),
        surnames=frozenset(data["surnames"].split("|")),
        ambiguous=frozenset(data["ambiguous"].split("|")),
        weights=array("b", base64.b64decode(scorer["weights"])),
        scale=scorer["scale"],
        bias=scorer["bias"],
        buckets=scorer["buckets"],
    )


def _plain(word: str) -> str:
    return word.lower().replace(".", "").replace("’", "").replace("'", "")


def _unaccented(word: str) -> str:
    """A word without its accents: the lists have "muller" and "garcia" for "Müller" and "García".

    Looked up only when the word as written is not listed.
    """
    folded = "".join(ch for ch in unicodedata.normalize("NFD", word) if not "\u0300" <= ch <= "\u036f")
    return folded.replace("ß", "ss")


def name_kind(word: str) -> NameKind:
    lists = _lists()
    w = _plain(word)
    u = _unaccented(w)
    return NameKind(
        first=w in lists.first or u in lists.first,
        surname=w in lists.surnames or u in lists.surnames,
        word=w in lists.ambiguous,
    )


def _units(text: str) -> list[int]:
    """The UTF-16 code units of `text`, whatever this machine's byte order."""
    raw = text.encode("utf-16-le")
    return [raw[i] | (raw[i + 1] << 8) for i in range(0, len(raw), 2)]


def _fnv(units: list[int]) -> int:
    """FNV-1a over UTF-16 code units, as the data's scorer was trained."""
    h = 0x811C9DC5
    for unit in units:
        h ^= unit
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def name_likeness(word: str) -> float:
    """How name-like a word looks from its letters, 0 to 1.

    A logistic regression over the word's 2- to 4-letter pieces. About 9 in
    10 right on words it never saw, so it only ever adds to other signs.
    """
    lists = _lists()
    units = _units("^" + _plain(word) + "$")
    z = lists.bias
    for n in range(2, 5):
        for i in range(len(units) - n + 1):
            z += lists.weights[_fnv(units[i : i + n]) % lists.buckets] * lists.scale
    try:
        return 1 / (1 + math.exp(-z))
    except OverflowError:
        return 0.0
