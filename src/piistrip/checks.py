# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""The checks the rules in rules.json name.

Each takes the text a pattern matched and says whether it really is that
kind of detail (a check digit, a valid date, a sensible range). A match
that fails is dropped.

Kept line for line with web/engine/checks.mjs.
"""

from __future__ import annotations

import re
from typing import Callable

_NOT_DIGIT = re.compile(r"[^0-9]")
_DIGIT = re.compile(r"[0-9]")
_DECIMAL = re.compile(r"[-+]?[0-9]+\.[0-9]+")


def _digits(s: str) -> str:
    return _NOT_DIGIT.sub("", s)


def _luhn(d: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(d)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return len(d) > 0 and total % 10 == 0


def _weighted(d: str, weights: list[int]) -> int:
    """Sum of each digit times its weight."""
    return sum(w * int(d[i]) for i, w in enumerate(weights))


_DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"
_CF_ODD = [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23]
_EIN_PREFIXES = frozenset(
    "01 02 03 04 05 06 10 11 12 13 14 15 16 20 21 22 23 24 25 26 27 30 31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46 "
    "47 48 50 51 52 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 71 72 73 74 75 76 77 80 81 82 83 84 85 86 87 88 90 "
    "91 92 93 94 95 98 99".split()
)


def _has_digit(v: str) -> bool:
    return bool(_DIGIT.search(v))


def _phone_digits(v: str) -> bool:
    return 9 <= len(_digits(v)) <= 15


def _phone_loose(v: str) -> bool:
    # After a label ("Phone:", "Fax:") a shorter, local number counts too.
    return 7 <= len(_digits(v)) <= 18


def _luhn_card(v: str) -> bool:
    d = _digits(v)
    return 12 <= len(d) <= 19 and _luhn(d)


def _us_ssn(v: str) -> bool:
    # Area 000, 666 and 900-999 are never issued; nor group 00 or serial 0000.
    d = _digits(v)
    if len(d) != 9:
        return False
    area = int(d[:3])
    return area != 0 and area != 666 and area < 900 and d[3:5] != "00" and d[5:] != "0000"


def _us_ein(v: str) -> bool:
    return v[:2] in _EIN_PREFIXES


def _us_aba(v: str) -> bool:
    d = _digits(v)
    if len(d) != 9:
        return False
    bank = int(d[:2])
    if not (bank <= 12 or 21 <= bank <= 32 or 61 <= bank <= 72 or bank == 80):
        return False
    return _weighted(d, [3, 7, 1, 3, 7, 1, 3, 7, 1]) % 10 == 0


def _gps(v: str) -> bool:
    # Two decimal numbers: the first within 90 either way, the second within 180.
    # Without a degree sign or N, S, E, W it needs four decimals, or "1.250, 2.500" would pass.
    n = _DECIMAL.findall(v)
    if len(n) != 2 or abs(float(n[0])) > 90 or abs(float(n[1])) > 180:
        return False
    return bool(re.search(r"[°NSEW]", v)) or all(len(x.split(".")[1]) >= 4 for x in n)


def _secretish(v: str) -> bool:
    # Not a placeholder ("${PASSWORD}", "<token>") and not a plain word ("required").
    if re.match(r"[$<{%\[(*]", v) or re.fullmatch(r"\*+", v):
        return False
    return bool(_DIGIT.search(v) or re.search(r"[^A-Za-z0-9]", v) or (re.search(r"[a-z]", v) and re.search(r"[A-Z]", v[1:])))


def _ipv6(v: str) -> bool:
    # At least two groups and a digit, so "a::b" in code is not an address.
    return len([part for part in v.split(":") if part]) >= 2 and bool(_DIGIT.search(v))


def _de_steuer_id(v: str) -> bool:
    # Germany's tax ID: in the first ten digits exactly one digit comes two or three times, then a check digit.
    d = _digits(v)
    if len(d) != 11:
        return False
    counts: dict[str, int] = {}
    for c in d[:10]:
        counts[c] = counts.get(c, 0) + 1
    repeats = [n for n in counts.values() if n > 1]
    if len(repeats) != 1 or repeats[0] > 3:
        return False
    product = 10
    for c in d[:10]:
        total = (int(c) + product) % 10
        if total == 0:
            total = 10
        product = (total * 2) % 11
    check = 11 - product
    return (0 if check == 10 else check) == int(d[10])


def _fr_nir(v: str) -> bool:
    # France's social security number: 13 characters and a two-digit key, 97 minus the number modulo 97.
    s = v.replace(" ", "").upper().replace("2A", "19", 1).replace("2B", "18", 1)
    if not re.fullmatch(r"[0-9]{15}", s):
        return False
    return 97 - (int(s[:13]) % 97) == int(s[13:])


def _es_dni(v: str) -> bool:
    s = re.sub(r"[ -]", "", v).upper()
    return _DNI_LETTERS[int(s[:8]) % 23] == s[8]


def _es_nie(v: str) -> bool:
    s = re.sub(r"[ -]", "", v).upper()
    return _DNI_LETTERS[int(str("XYZ".index(s[0])) + s[1:8]) % 23] == s[8]


def _it_cf(v: str) -> bool:
    s = v.upper()
    total = 0
    for i in range(15):
        c = ord(s[i])
        n = c - 48 if c <= 57 else c - 65
        # Counted from one, the odd places use the table (digits as A to J).
        total += _CF_ODD[n] if i % 2 == 0 else n
    return chr(65 + (total % 26)) == s[15]


def _pl_pesel(v: str) -> bool:
    d = _digits(v)
    month = int(d[2:4]) % 20
    day = int(d[4:6])
    if month < 1 or month > 12 or day < 1 or day > 31:
        return False
    return (10 - (_weighted(d, [1, 3, 7, 9, 1, 3, 7, 9, 1, 3]) % 10)) % 10 == int(d[10])


def _se_dk(v: str) -> bool:
    # Sweden: YYMMDD-NNNN with a Luhn check. Denmark: DDMMYY-NNNN, a real date.
    d = _digits(v)[-10:]
    a, b, c = int(d[0:2]), int(d[2:4]), int(d[4:6])
    swedish = 1 <= b <= 12 and (1 <= c <= 31 or 61 <= c <= 91) and _luhn(d)
    danish = len(_digits(v)) == 10 and "-" in v and 1 <= a <= 31 and 1 <= b <= 12
    return swedish or danish


def _ie_pps(v: str) -> bool:
    s = v.upper()
    second = 0 if len(s) < 9 or s[8] == "W" else ord(s[8]) - 64
    total = _weighted(s, [8, 7, 6, 5, 4, 3, 2]) + second * 9
    return "WABCDEFGHIJKLMNOPQRSTUV"[total % 23] == s[7]


def _be_nn(v: str) -> bool:
    # Belgium: 97 minus the first nine digits modulo 97; born from 2000, with a 2 in front.
    d = _digits(v)
    base = int(d[:9])
    check = int(d[9:])
    return 97 - (base % 97) == check or 97 - ((2000000000 + base) % 97) == check


def _ca_sin(v: str) -> bool:
    # Canada's social insurance number: nine digits with a Luhn check; none starts with 0 or 8.
    d = _digits(v)
    return len(d) == 9 and d[0] not in "08" and _luhn(d)


def _au_tfn(v: str) -> bool:
    # Australia's tax file number: nine digits, weighted, divisible by 11.
    d = _digits(v)
    return len(d) == 9 and _weighted(d, [1, 4, 3, 7, 5, 8, 6, 9, 10]) % 11 == 0


def _au_medicare(v: str) -> bool:
    # Australia's Medicare card: the ninth digit checks the first eight.
    d = _digits(v)
    return len(d) >= 10 and _weighted(d, [1, 3, 7, 9, 1, 3, 7, 9]) % 10 == int(d[8])


_VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
# Verhoeff's tables, row after row: multiplication in the group D5, and the permutation.
_VERHOEFF_D = [int(c) for c in "0123456789123406789523401789563401289567401239567859876043216598710432765982104387659321049876543210"]
_VERHOEFF_P = [int(c) for c in "01234567891576283094580379614289160437257046913258365840972146308529719431052876"]


def _verhoeff(v: str) -> bool:
    # India's Aadhaar: twelve digits with a Verhoeff check.
    d = _digits(v)
    if len(d) != 12:
        return False
    c = 0
    for i in range(len(d)):
        c = _VERHOEFF_D[c * 10 + _VERHOEFF_P[(i % 8) * 10 + int(d[len(d) - 1 - i])]]
    return c == 0


def _vin(v: str) -> bool:
    # A vehicle's VIN: the ninth character checks the other sixteen (North American cars; many others follow it).
    total = 0
    for i in range(17):
        at = "0123456789.ABCDEFGH..JKLMN.P.R..STUVWXYZ".find(v[i]) if i < len(v) else -1
        total += (at % 10) * _VIN_WEIGHTS[i]
    return "0123456789X"[total % 11] == v[8]


def _nl_bsn(v: str) -> bool:
    # The Netherlands: the "eleven test".
    d = _digits(v)
    return len(d) == 9 and int(d) > 0 and (_weighted(d, [9, 8, 7, 6, 5, 4, 3, 2]) - int(d[8])) % 11 == 0


CHECKS: dict[str, Callable[[str], bool]] = {
    "has_digit": _has_digit,
    "phone_digits": _phone_digits,
    "phone_loose": _phone_loose,
    "luhn": _luhn_card,
    "us_ssn": _us_ssn,
    "us_ein": _us_ein,
    "us_aba": _us_aba,
    "gps": _gps,
    "secretish": _secretish,
    "ipv6": _ipv6,
    "de_steuer_id": _de_steuer_id,
    "fr_nir": _fr_nir,
    "es_dni": _es_dni,
    "es_nie": _es_nie,
    "it_cf": _it_cf,
    "pl_pesel": _pl_pesel,
    "se_dk": _se_dk,
    "ie_pps": _ie_pps,
    "be_nn": _be_nn,
    "nl_bsn": _nl_bsn,
    "ca_sin": _ca_sin,
    "au_tfn": _au_tfn,
    "au_medicare": _au_medicare,
    "verhoeff": _verhoeff,
    "vin": _vin,
}
