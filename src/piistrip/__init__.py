# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""piistrip: take the personal details out of a piece of text, and put them back later from a key.

    from piistrip import strip_text, restore_text

    stripped = strip_text("Dear Thabo Mokoena, your ID number is 8001015009087.")
    stripped.text   # 'Dear [Name 1], your ID number is [SA ID 1].'
    stripped.key    # keep this; never send it

    restore_text("Thank you, [Name 1].", stripped.key).text   # 'Thank you, Thabo Mokoena.'

For a review step between finding and replacing, use find() and strip().

Nothing here sends anything anywhere: there is no network code in this
package, and it uses no other package.

It finds most details, not all of them. Read the result before sending it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .detect import LABELS, Finding, detect, header_type
from .pseudonymise import (
    Entity,
    Key,
    assign_labels,
    build_matchers,
    count_labels,
    entities_from,
    manual_entity,
    parse_key,
    replace_all,
    restore,
)

__version__ = "0.2.0"

__all__ = [
    "LABELS",
    "Entity",
    "Finding",
    "Key",
    "Restored",
    "Stripped",
    "detect",
    "find",
    "header_type",
    "manual_entity",
    "parse_key",
    "restore_text",
    "strip",
    "strip_text",
]


@dataclass
class Stripped:
    """Text with labels in place of the details, and the key that turns them back."""

    text: str
    key: Key
    entities: list[Entity]
    counts: dict[str, int]


@dataclass
class Restored:
    """Text with the details back in. `unknown` are labels the key does not hold."""

    text: str
    restored: int
    unknown: list[str]


def find(text: str) -> list[Entity]:
    """The personal details found in `text`, in the order first found.

    Each one starts accepted; set `accepted = False` on any that should stay
    as it is, and add any that were missed with manual_entity().
    """
    return entities_from(detect(text))


def strip(text: str, entities: list[Entity], key: Optional[Key] = None) -> Stripped:
    """`text` with every accepted detail replaced by its label.

    Pass a key from earlier and the same detail keeps the label it had.
    """
    labels, new_key = assign_labels(entities, key)
    matchers = build_matchers(entities, labels)
    return Stripped(text=replace_all(text, matchers), key=new_key, entities=entities, counts=count_labels([text], matchers))


def strip_text(text: str, key: Optional[Key] = None) -> Stripped:
    """find() and strip() in one step, with every find accepted."""
    return strip(text, find(text), key)


def restore_text(text: str, key: Key) -> Restored:
    """`text` with every label the key knows turned back into its detail."""
    out, restored, unknown = restore(text, key)
    return Restored(text=out, restored=restored, unknown=unknown)
