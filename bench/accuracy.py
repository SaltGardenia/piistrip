# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""Measure piistrip on a public test set, and print the numbers.

The test set is the one Microsoft's Presidio project publishes for this
purpose: 1,500 made-up English sentences with every personal detail marked
(presidio-research, data/synth_dataset_v2.json, MIT licence). It is not kept
in this repository. Fetch it, then run:

    curl -LO https://raw.githubusercontent.com/microsoft/presidio-research/master/data/synth_dataset_v2.json
    python bench/accuracy.py synth_dataset_v2.json

How it counts:

  found   a marked detail counts as found when piistrip's finds cover at
          least half of its characters, whatever label piistrip gave it
          (what matters is that it is gone from the text).
  right   one of piistrip's finds counts as right when it touches any
          marked detail.

It prints a Markdown table; bench/RESULTS.md is that output.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import piistrip  # noqa: E402
from piistrip.detect import detect  # noqa: E402

# The test set's kinds that piistrip sets out to find, and what to call them.
LOOKED_FOR = {
    "PERSON": "Names",
    "STREET_ADDRESS": "Street addresses",
    "ZIP_CODE": "Postcodes",
    "PHONE_NUMBER": "Phone numbers",
    "EMAIL_ADDRESS": "Email addresses",
    "CREDIT_CARD": "Card numbers",
    "IBAN_CODE": "IBANs",
    "US_SSN": "US Social Security numbers",
    "US_DRIVER_LICENSE": "US driving licences",
    "IP_ADDRESS": "IP addresses",
}
# Kinds it marks that piistrip leaves alone on purpose: on their own they do not say who someone is.
NOT_LOOKED_FOR = {
    "GPE": "Countries, cities and states",
    "ORGANIZATION": "Organisations",
    "DATE_TIME": "Dates and times (piistrip takes only a date of birth, after its label)",
    "TITLE": "Job titles and \"Dr.\"",
    "AGE": "Ages",
    "NRP": "Nationalities",
    "DOMAIN_NAME": "Website addresses",
}


def covered(start: int, end: int, finds: list[tuple[int, int]]) -> int:
    """How many characters of start..end lie inside the finds."""
    return sum(max(0, min(end, e) - max(start, s)) for s, e in finds)


def main() -> None:
    samples = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    marked: Counter[str] = Counter()
    found: Counter[str] = Counter()
    finds_total = finds_right = 0

    for sample in samples:
        text = sample["full_text"]
        finds = [(f.start, f.end) for f in detect(text)]
        spans = [(s["start_position"], s["end_position"], s["entity_type"]) for s in sample["spans"]]
        for start, end, kind in spans:
            marked[kind] += 1
            if covered(start, end, finds) * 2 >= end - start:
                found[kind] += 1
        for start, end in finds:
            finds_total += 1
            if any(start < e and s < end for s, e, _ in spans):
                finds_right += 1

    def rows(kinds: dict[str, str]) -> list[str]:
        out = []
        for kind, label in kinds.items():
            share = f"{100 * found[kind] / marked[kind]:.0f}%" if marked[kind] else "n/a"
            out.append(f"| {label} | {marked[kind]} | {found[kind]} | {share} |")
        return out

    looked = sum(marked[k] for k in LOOKED_FOR)
    looked_found = sum(found[k] for k in LOOKED_FOR)
    print(f"# Accuracy on a public test set\n")
    print(f"piistrip {piistrip.__version__}, on `synth_dataset_v2.json` from Microsoft's presidio-research: {len(samples):,} made-up")
    print("English sentences with every personal detail marked. Run it yourself with `python bench/accuracy.py`.\n")
    print("## The kinds piistrip looks for\n")
    print("| Kind | Marked in the test set | Found | Share found |\n|---|---:|---:|---:|")
    print("\n".join(rows(LOOKED_FOR)))
    print(f"| **All of these** | **{looked}** | **{looked_found}** | **{100 * looked_found / looked:.0f}%** |\n")
    print(f"Of the {finds_total:,} details piistrip took out, {finds_right:,} ({100 * finds_right / finds_total:.0f}%) were marked as personal in the test set.\n")
    print("## How to read these numbers\n")
    print("- **What it takes out is almost always right.** That is the design: rules and check digits, no guessing.")
    print("- **Numbers with a shape are found reliably**: cards, IBANs, emails, Social Security numbers, IP addresses.")
    print("- **Names are the weak spot.** A name is found from a clue (\"Dear\", \"Mr\", \"Name:\", a sign-off, an email address) or")
    print("  from lists of known names. Much of this test set is a bare first name in a made-up line of dialogue, with no clue.")
    print("- **Addresses**: the test set glues street shapes from many countries to random towns, which no rule fits.")
    print("  Addresses written the usual US, UK, South African, German, French, Spanish, Italian and Dutch way do better.")
    print("- This is why piistrip shows you every find and asks you to read the stripped text before you send it.\n")
    print("## Kinds the test set marks that piistrip leaves alone\n")
    print("| Kind | Marked in the test set | Taken out anyway | Share |\n|---|---:|---:|---:|")
    print("\n".join(rows(NOT_LOOKED_FOR)))


if __name__ == "__main__":
    main()
