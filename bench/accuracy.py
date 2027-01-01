# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""Measure piistrip on two public test sets, and print the numbers.

Neither set is kept in this repository. Fetch them, then run this script:

1. Microsoft's Presidio project: 1,500 made-up English sentences with every
   personal detail marked (presidio-research, MIT licence).

       curl -LO https://raw.githubusercontent.com/microsoft/presidio-research/master/data/synth_dataset_v2.json

2. Gretel's financial documents: made-up contracts, statements, emails and
   forms in English, German, Spanish, Swedish, Italian, Dutch and French
   (gretelai/synthetic_pii_finance_multilingual, Apache 2.0 licence). The
   first 1,500 documents of its test split, 100 to a page:

       mkdir gretel
       URL="https://datasets-server.huggingface.co/rows?dataset=gretelai%2Fsynthetic_pii_finance_multilingual"
       for i in $(seq 0 14); do
         curl -s "$URL&config=default&split=test&offset=$((i*100))&length=100" -o gretel/page-$(printf %02d $i).json
       done

       python bench/accuracy.py synth_dataset_v2.json gretel > bench/RESULTS.md

How it counts:

  found   a marked detail counts as found when piistrip's finds cover at
          least half of its characters, whatever label piistrip gave it
          (what matters is that it is gone from the text).
  right   one of piistrip's finds counts as right when it touches any
          marked detail.

piistrip runs as it comes: the switches for every date and every web
address are off.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import piistrip
from piistrip.detect import detect

Sample = tuple[str, list[tuple[int, int, str]], str]  # the text, its marked details, its language


@dataclass
class TestSet:
    title: str
    about: str
    looked_for: dict[str, str]  # the set's kinds piistrip sets out to find => what to call them
    not_looked_for: dict[str, str]  # kinds it marks that piistrip leaves alone on purpose
    note: str  # what to know when reading "how much of what it took out was marked"
    samples: list[Sample]


def presidio(path: Path) -> TestSet:
    samples = [
        (s["full_text"], [(x["start_position"], x["end_position"], x["entity_type"]) for x in s["spans"]], "English")
        for s in json.loads(path.read_text(encoding="utf-8"))
    ]
    return TestSet(
        title="Presidio's sentences",
        about=f"`synth_dataset_v2.json` from Microsoft's presidio-research: {len(samples):,} made-up English sentences.",
        looked_for={
            "PERSON": "Names", "STREET_ADDRESS": "Street addresses", "ZIP_CODE": "Postcodes", "PHONE_NUMBER": "Phone numbers",
            "EMAIL_ADDRESS": "Email addresses", "CREDIT_CARD": "Card numbers", "IBAN_CODE": "IBANs",
            "US_SSN": "US Social Security numbers", "US_DRIVER_LICENSE": "US driving licences", "IP_ADDRESS": "IP addresses",
        },
        not_looked_for={
            "GPE": "Countries, cities and states", "ORGANIZATION": "Organisations", "DATE_TIME": "Dates and times",
            "TITLE": "Job titles and \"Dr.\"", "AGE": "Ages", "NRP": "Nationalities", "DOMAIN_NAME": "Website addresses",
        },
        note="",
        samples=samples,
    )


def gretel(folder: Path) -> TestSet:
    samples: list[Sample] = []
    for page in sorted(folder.glob("page-*.json")):
        for row in json.loads(page.read_text(encoding="utf-8"))["rows"]:
            doc = row["row"]
            spans = [(s["start"], s["end"], s["label"]) for s in json.loads(doc["pii_spans"]) if s["end"] > s["start"]]
            samples.append((doc["generated_text"], spans, "French" if doc["language"] == "France" else doc["language"]))
    return TestSet(
        title="Gretel's financial documents",
        about=(
            f"The first {len(samples):,} documents of the test split of `gretelai/synthetic_pii_finance_multilingual`: made-up"
            " contracts, statements, emails and forms in seven languages."
        ),
        looked_for={
            "name": "Names", "first_name": "First names", "last_name": "Surnames", "street_address": "Street addresses",
            "email": "Email addresses", "phone_number": "Phone numbers", "date_of_birth": "Dates of birth", "iban": "IBANs",
            "credit_card_number": "Card numbers", "ssn": "US Social Security numbers", "bank_routing_number": "Routing numbers",
            "passport_number": "Passport numbers", "driver_license_number": "Driver's licenses", "ipv4": "IP addresses (v4)",
            "ipv6": "IP addresses (v6)", "local_latlng": "GPS coordinates", "password": "Passwords", "api_key": "API keys",
        },
        not_looked_for={
            "date": "Dates", "company": "Companies", "time": "Times", "date_time": "Dates with times", "swift_bic_code": "SWIFT codes",
            "bban": "Bank account numbers without a label", "account_pin": "PINs", "credit_card_security_code": "Card security codes",
            "customer_id": "Customer numbers", "employee_id": "Employee numbers", "user_name": "User names",
        },
        note=(
            "This set does not mark postcodes, tax and company numbers, vehicle numbers, or the address and phone number of a"
            " company. piistrip takes those out, and each one counts against this figure. Most of the rest are capitalised"
            " words in a form or contract that it took for a name."
        ),
        samples=samples,
    )


def covered(start: int, end: int, finds: list[tuple[int, int]]) -> int:
    """How many characters of start..end lie inside the finds."""
    return sum(max(0, min(end, e) - max(start, s)) for s, e in finds)


def report(test: TestSet) -> None:
    marked: Counter[str] = Counter()
    found: Counter[str] = Counter()
    by_language: dict[str, list[int]] = {}
    finds_total = finds_right = 0

    for text, spans, language in test.samples:
        finds = [(f.start, f.end) for f in detect(text)]
        for start, end, kind in spans:
            marked[kind] += 1
            hit = covered(start, end, finds) * 2 >= end - start
            found[kind] += hit
            if kind in test.looked_for:
                tally = by_language.setdefault(language, [0, 0])
                tally[0] += 1
                tally[1] += hit
        for start, end in finds:
            finds_total += 1
            finds_right += any(start < e and s < end for s, e, _ in spans)

    def rows(kinds: dict[str, str]) -> list[str]:
        return [
            f"| {label} | {marked[kind]} | {found[kind]} | {100 * found[kind] / marked[kind]:.0f}% |"
            for kind, label in kinds.items() if marked[kind]
        ]

    looked = sum(marked[k] for k in test.looked_for)
    looked_found = sum(found[k] for k in test.looked_for)
    print(f"## {test.title}\n\n{test.about}\n")
    print("### The kinds piistrip looks for\n")
    print("| Kind | Marked in the test set | Found | Share found |\n|---|---:|---:|---:|")
    print("\n".join(rows(test.looked_for)))
    print(f"| **All of these** | **{looked}** | **{looked_found}** | **{100 * looked_found / looked:.0f}%** |\n")
    share = 100 * finds_right / finds_total
    print(f"Of the {finds_total:,} details piistrip took out, {finds_right:,} ({share:.0f}%) were marked as personal in the test set.\n")
    if test.note:
        print(test.note + "\n")
    if len(by_language) > 1:
        print("### By language\n\n| Language | Marked | Found | Share found |\n|---|---:|---:|---:|")
        for language, (total, hits) in sorted(by_language.items(), key=lambda item: -item[1][0]):
            print(f"| {language} | {total} | {hits} | {100 * hits / total:.0f}% |")
        print()
    print("### Kinds the test set marks that piistrip leaves alone\n")
    print("| Kind | Marked in the test set | Taken out anyway | Share |\n|---|---:|---:|---:|")
    print("\n".join(rows(test.not_looked_for)) + "\n")


def main() -> None:
    print("# Accuracy on public test sets\n")
    print(f"piistrip {piistrip.__version__}. Run it yourself: the top of `bench/accuracy.py` says how to fetch the two test sets.\n")
    print("A marked detail counts as found when piistrip's finds cover at least half of it, whatever label it got.")
    print("piistrip runs as it comes: the switches for every date and every web address are off.\n")
    print("## How to read these numbers\n")
    print("- **What it takes out is almost always right.** That is the design: rules and check digits, no AI, no guessing.")
    print("- **Numbers with a shape are found reliably**: cards, IBANs, emails, Social Security numbers, IP addresses.")
    print("- **Names are the hard part.** A name is found from a clue (\"Dear\", \"Mr\", \"My name is\", a sign-off, an email")
    print("  address) or from lists of known names. A name no list knows, with no clue around it, is missed.")
    print("- **English is strongest.** The second set shows it: other languages have fewer clue words and shorter name lists.")
    print("- **Addresses**: those written the usual US, UK, South African, German, French, Spanish, Italian and Dutch way are")
    print("  found; Presidio's set glues street shapes from many countries to random towns, which no rule fits.")
    print("- This is why piistrip shows you every find and asks you to read the stripped text before you send it.\n")
    for arg in sys.argv[1:]:
        path = Path(arg)
        report(gretel(path) if path.is_dir() else presidio(path))


if __name__ == "__main__":
    main()
