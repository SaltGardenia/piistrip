# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""What every finder shares.

The rules of rules.json, turned into patterns that can run, and the two
ways of reading a pattern's matches.

Kept line for line with web/engine/base.mjs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ._jsre import compile_js
from ._rules import RULES


@dataclass
class Finding:
    """One find: where it is, what kind it is, and how it is written.

    `weak`: a bare number that only passed a check; a find with a label wins
    over it.
    """

    start: int
    end: int
    type: str
    value: str
    cell: bool = False
    weak: bool = False


# Where a match is, and its text: (start, end, text).
Span = tuple[int, int, str]

# The word each kind of detail is replaced with: [Name 1], [UK NI number 1].
LABELS: dict[str, str] = dict(RULES["labels"])

# Which find wins when two overlap: lower first.
PRIORITY: dict[str, int] = {kind: i + 1 for i, kind in enumerate(RULES["priority"])}

_WORDS: dict[str, list[str]] = RULES["words"]
_FRAGMENTS: dict[str, str] = RULES["fragments"]
_PATTERNS: dict[str, str] = RULES["patterns"]

# Capitalised words that are not names, so "Dear Sir" and "Invoice Total" stay as they are. Lower case.
NOT_NAMES = frozenset(_WORDS["not_names"])
# How a letter is closed. The line after one is looked at for a name; an address ends before one.
SIGN_OFFS: list[str] = _WORDS["signoffs"]
# Countries, states and cities that are also first names. Lower case.
PLACES = frozenset(_WORDS["places"])


def _ci(words: str) -> str:
    """A label in either case: "Name" matches "name", "Name" and "NAME"."""
    either = re.sub(r"[A-Za-z]", lambda m: f"[{m.group().lower()}{m.group().upper()}]", words)
    return either.replace(" ", r"\s+")


def label_group(labels: list[str]) -> str:
    return "(?:" + "|".join(_ci(label) for label in labels) + ")"


# {WORD}, {labels:name_labels}, {words:titles}, {phrases:greetings}; not the {L} of \p{L}.
_PLACEHOLDER = re.compile(r"(?<!\\p)\{([A-Z_]+|(?:labels|words|phrases):[a-z_]+)\}")


def _piece(match: re.Match[str]) -> str:
    """What a placeholder stands for: "WORD", or "labels:name_labels"."""
    name = match.group(1)
    kind, _, word_list = name.partition(":")
    if not word_list:
        if name not in _FRAGMENTS:
            raise ValueError(f"rules.json has no fragment {name}")
        return _FRAGMENTS[name]
    if word_list not in _WORDS:
        raise ValueError(f"rules.json has no word list {word_list}")
    words = _WORDS[word_list]
    if kind == "labels":
        return label_group(words)
    return "|".join(words).replace(" ", r"[ \t]+") if kind == "phrases" else "|".join(words)


def fill(pattern: str) -> str:
    """A pattern of rules.json with every placeholder filled in, pieces inside pieces too."""
    out = pattern
    while True:
        filled = _PLACEHOLDER.sub(_piece, out)
        if filled == out:
            return out
        out = filled


def pattern(name: str) -> re.Pattern[str]:
    """A named pattern of rules.json, ready to run."""
    if name not in _PATTERNS:
        raise ValueError(f"rules.json has no pattern {name}")
    return compile_js(fill(_PATTERNS[name]))


def spans(text: str, compiled: re.Pattern[str]) -> list[Span]:
    """Every match of the pattern, as (start, end, matched text)."""
    return [(m.start(), m.end(), m.group()) for m in compiled.finditer(text) if m.group() != ""]


def tail_spans(text: str, compiled: re.Pattern[str]) -> list[Span]:
    """Like spans(), for a pattern whose LAST group is the detail, at the end of the match."""
    out: list[Span] = []
    for m in compiled.finditer(text):
        found = m.group(compiled.groups)
        if not found:
            continue
        out.append((m.end() - len(found), m.end(), found))
    return out
