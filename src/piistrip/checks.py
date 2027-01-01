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


def luhn(digits: str) -> bool:
    """The Luhn check, on a string of digits (card numbers, SA ID numbers)."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return len(digits) > 0 and total % 10 == 0


def is_sa_id(digits: str) -> bool:
    """A South African ID number: YYMMDD, four digits, citizenship 0-2, a digit, a Luhn check digit."""
    if not re.fullmatch(r"[0-9]{13}", digits):
        return False
    month = int(digits[2:4])
    day = int(digits[4:6])
    if month < 1 or month > 12 or day < 1 or day > 31:
        return False
    if digits[10] not in "012":
        return False
    return luhn(digits)


def is_nhs_number(digits: str) -> bool:
    """An NHS number: ten digits starting 4, 6 or 7, with a modulus-11 check."""
    if not re.fullmatch(r"[467][0-9]{9}", digits):
        return False
    total = sum(int(digits[i]) * (10 - i) for i in range(9))
    check = 11 - (total % 11)
    if check == 10:
        return False
    return (0 if check == 11 else check) == int(digits[9])


def is_iban(iban: str) -> bool:
    """An IBAN, without spaces and in upper case: mod-97 of the rearranged number is 1."""
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", iban):
        return False
    moved = iban[4:] + iban[:4]
    rest = 0
    for ch in moved:
        n = str(ord(ch) - 55) if ch >= "A" else ch
        for d in n:
            rest = (rest * 10 + int(d)) % 97
    return rest == 1


def is_uk_ni(ni: str) -> bool:
    """A UK National Insurance number, without spaces and in upper case."""
    if not re.fullmatch(r"[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z][0-9]{6}[A-D]", ni):
        return False
    return ni[:2] not in ("BG", "GB", "KN", "NK", "NT", "TN", "ZZ")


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
    return 12 <= len(d) <= 19 and luhn(d)


def _us_ssn(v: str) -> bool:
    # Area 000, 666 and 900-999 are never issued; nor group 00 or serial 0000.
    d = _digits(v)
    if len(d) != 9:
        return False
    area = int(d[:3])
    return area not in (0, 666) and area < 900 and d[3:5] != "00" and d[5:] != "0000"


def _us_ein(v: str) -> bool:
    return v[:2] in _EIN_PREFIXES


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
    swedish = 1 <= b <= 12 and (1 <= c <= 31 or 61 <= c <= 91) and luhn(d)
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
    return len(d) == 9 and d[0] not in "08" and luhn(d)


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


def _ch_ahv(v: str) -> bool:
    # Switzerland: the AHV / AVS number is 13 digits that start with 756 and end in an EAN-13 check digit.
    d = _digits(v)
    return len(d) == 13 and d.startswith("756") and (10 - _weighted(d, [1, 3] * 6) % 10) % 10 == int(d[12])


def _ch_uid(v: str) -> bool:
    # Switzerland: a company number (UID) is nine digits; the last is 11 minus the weighted sum modulo 11.
    d = _digits(v)
    check = (11 - _weighted(d, [5, 4, 3, 2, 7, 6, 5, 4]) % 11) % 11 if len(d) == 9 else 10
    return check != 10 and check == int(d[8])


def _card(v: str) -> bool:
    # A card: 13 to 19 digits that pass Luhn, and not a South African ID (which passes it too).
    d = _digits(v)
    return 13 <= len(d) <= 19 and luhn(d) and not is_sa_id(d)


def _phone_lead(v: str) -> bool:
    # A phone number written in full: it starts with +, 0 or (0, and has 9 to 15 digits.
    return v.startswith(("+", "0", "(0")) and 9 <= len(_digits(v)) <= 15


def _pt_nif(v: str) -> bool:
    # Portugal: nine digits, never starting with 0 (4 is in use: 45 is a person who lives abroad), and a last digit of 11 minus the
    # weighted sum of the other eight modulo 11, taken as zero below a remainder of two.
    d = _digits(v)
    if len(d) != 9 or d[0] == "0":
        return False
    remainder = _weighted(d, [9, 8, 7, 6, 5, 4, 3, 2]) % 11
    return (0 if remainder < 2 else 11 - remainder) == int(d[8])


CHECKS: dict[str, Callable[[str], bool]] = {
    "sa_id": lambda v: is_sa_id(_digits(v)),
    "nhs": lambda v: is_nhs_number(_digits(v)),
    "iban": lambda v: is_iban(v.replace(" ", "")),
    "card": _card,
    "uk_ni": lambda v: is_uk_ni(v.replace(" ", "").upper()),
    "phone_lead": _phone_lead,
    "has_digit": _has_digit,
    "phone_digits": _phone_digits,
    "phone_loose": _phone_loose,
    "luhn": _luhn_card,
    "us_ssn": _us_ssn,
    "us_ein": _us_ein,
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
    "ch_ahv": _ch_ahv,
    "ch_uid": _ch_uid,
    "pt_nif": _pt_nif,
    "ca_sin": _ca_sin,
    "au_tfn": _au_tfn,
    "au_medicare": _au_medicare,
    "verhoeff": _verhoeff,
    "vin": _vin,
}
