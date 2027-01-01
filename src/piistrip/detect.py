# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""Find personal details in a piece of text.

Two kinds of finder:

  Numbers with a check built in (SA ID, NHS number, IBAN, card number) and
  fixed shapes (email, UK National Insurance number, UK postcode, phone).
  These are reliable: a match that fails its check is dropped.

  Names and street addresses, which have no shape. These are found from the
  words around them ("Mr", "Dear", "Name:", "Kind regards", "Address:"), the
  name lists and scorer in names.py, the names in email addresses, and
  street words ("Road", "Straat"). They miss some and catch some that are
  not, which is why every find should be shown to the person to accept or
  reject before anything is sent.

This file is kept line for line with web/engine/detect.mjs. Change both, and
run both sets of tests: cases/cases.json holds them to the same answers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Callable, Optional

from ._jsre import compile_js, split_ws, trim, trim_end
from ._rules import RULES
from .checks import CHECKS
from .names import name_kind, name_likeness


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


# The word each kind of detail is replaced with: [Name 1], [UK NI number 1].
LABELS: dict[str, str] = {
    "name": "Name",
    "address": "Address",
    "postcode": "Postcode",
    "email": "Email",
    "phone": "Phone",
    "uk_ni": "UK NI number",
    "nhs": "NHS number",
    "sa_id": "SA ID",
    "id": "ID number",
    "iban": "IBAN",
    "card": "Card",
    "bank_account": "Bank account",
    "sort_code": "Sort code",
    "dob": "Date of birth",
    "passport": "Passport",
    "tax_ref": "Tax number",
    "ip": "IP address",
    **RULES["labels"],
}

# Which find wins when two overlap: lower first.
PRIORITY: dict[str, int] = {kind: i + 1 for i, kind in enumerate(RULES["priority"])}

Span = tuple[int, int, str]

# ------------------------------------------------------------------ checks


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


def _digits_of(s: str) -> str:
    return re.sub(r"[^0-9]", "", s)


# ------------------------------------------------------------------- words

UPPER = r"\p{Lu}"
# "O'Connor" and "D'Souza" too: a capital, an apostrophe, then the word.
WORD = "(?:" + UPPER + "['’])?" + UPPER + r"[\p{Ll}]+(?:['’-]" + UPPER + r"?[\p{Ll}]+)*"
PARTICLE = "(?:van|von|de|du|der|den|le|la|da|di|del|ter|ten|bin|al|" + "|".join(RULES["words"]["particles"]) + ")"
_PARTICLE_WORD = re.compile("^" + PARTICLE + r"\Z")
NAME_PART = "(?:" + PARTICLE + r"\s+){0,2}(?:" + WORD + "|" + UPPER + r"\.?)"
NAME_RUN = NAME_PART + r"(?:[ \t]+" + NAME_PART + "){0,3}"

# Capitalised words that are not names, so "Dear Sir" and "Invoice Total" stay as they are.
NOT_NAMES = frozenset("""
    a an and the of for to in on at by with from or as is it be we our your my his her their this that these those
    sir madam madame mam customer client colleague team all whom concern hello hi dear regards kind thanks thank yours sincerely faithfully
    monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
    street st road rd avenue ave lane ln drive dr close crescent cres way place pl court ct terrace gardens grove square sq boulevard blvd park row mews walk parade highway
    limited ltd pty plc inc llc cc bank group company services service holdings trust department office branch head
    invoice account number date total amount balance payment statement reference ref report page section table summary note notes
    south north east west africa african united kingdom england scotland wales ireland london johannesburg cape town durban pretoria
    please yes no not new old mr mrs ms miss dr prof
    director manager chair chairperson chairman secretary officer chief ceo cfo coo cto president vice partner consultant analyst accountant clerk
    assistant supervisor lead engineer attorney advocate doctor nurse teacher administrator coordinator representative agent auditor trustee executor
    sales marketing finance financial human resources legal operations procurement payroll admin support technical senior junior acting deputy general
""".split() + RULES["words"]["not_names"])

# Street words: a number, capitalised words, then one of these is a street address.
STREET = (
    "(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Close|Crescent|Cres|Way|Place|Pl|Court|Ct|Terrace|Tce|Gardens|Gdns|"
    "Grove|Square|Sq|Boulevard|Blvd|Hill|Row|Mews|Walk|Parade|Highway|Hwy|Rise|View|Circle|Straat|Str|Weg|Laan|Rylaan|Singel|" + "|".join(RULES["words"]["street_words"]) + ")"
)

UK_POSTCODE = r"[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}"


def _ci(words: str) -> str:
    """A label in either case: "Name" matches "name", "Name" and "NAME"."""
    either = re.sub(r"[A-Za-z]", lambda m: f"[{m.group().lower()}{m.group().upper()}]", words)
    return either.replace(" ", r"\s+")


def _label_group(labels: list[str]) -> str:
    return "(?:" + "|".join(_ci(label) for label in labels) + ")"


NAME_LABELS = _label_group([
    "full name", "name and surname", "name", "surname", "last name", "first names", "first name", "given names",
    "given name", "forenames", "forename", "employee name", "employee", "client name", "client", "customer name",
    "customer", "patient name", "patient", "applicant", "tenant", "landlord", "member", "beneficiary", "policyholder",
    "policy holder", "account holder", "contact person", "contact", "next of kin", "spouse", "witness", "signed by",
    "signed", "attention", "attn", "prepared for", "insured", *RULES["words"]["name_labels"],
])
ADDRESS_LABELS = _label_group([
    "residential address", "postal address", "physical address", "home address", "street address", "address",
    *RULES["words"]["address_labels"],
])

# How a letter is closed. The line after one is looked at for a name; an address ends before one.
SIGN_OFFS = [
    "kind regards", "best regards", "warm regards", "regards", "yours sincerely", "yours faithfully", "sincerely",
    "many thanks", "thanks", "thank you", "best wishes", "cheers", "vriendelike groete", "groete",
    *RULES["words"]["signoffs"],
]

# ----------------------------------------------------------------- finders


def _spans(text: str, pattern: re.Pattern[str]) -> list[Span]:
    """Every match of the pattern, as (start, end, matched text)."""
    return [(m.start(), m.end(), m.group()) for m in pattern.finditer(text) if m.group() != ""]


def _tail_spans(text: str, pattern: re.Pattern[str]) -> list[Span]:
    """Like _spans(), for a pattern whose LAST group is the detail, at the end of the match."""
    out: list[Span] = []
    for m in pattern.finditer(text):
        found = m.group(pattern.groups)
        if not found:
            continue
        out.append((m.end() - len(found), m.end(), found))
    return out


def _bare(word: str) -> str:
    """A word without one trailing full stop."""
    return word[:-1] if word.endswith(".") else word


def _trim_name(run: str) -> Optional[str]:
    """Drop edge words that are not names ("John Smith Invoice"); None if nothing name-like is left."""
    words = split_ws(run)

    def not_name(w: str) -> bool:
        return _bare(w.lower()) in NOT_NAMES

    while words and not_name(words[-1]):
        words.pop()
    while words and not_name(words[0]):
        words.pop(0)
    if not words:
        return None
    # At least one real word, not only initials ("S.I.").
    if not any(len(_bare(w)) > 1 and "." not in w for w in words):
        return None
    return " ".join(words)


def _find_names(text: str) -> list[Finding]:
    found = [
        *_context_names(text), *_intro_names(text), *_speaker_names(text), *_listed_names(text), *_email_names(text),
        *_lone_names(text),
    ]
    found.extend(_list_neighbours(text, found))

    out: list[Finding] = []
    for start, _end, run in found:
        name = _trim_name(run)
        if not name:
            continue
        at = text.find(name, start)
        if at < 0:
            continue
        out.append(Finding(at, at + len(name), "name", name))
    return out


def _context_names(text: str) -> list[Span]:
    """A name where the words before it say one comes: "Mr", "Name:", "Dear", "From:", a sign-off."""
    titled = compile_js(
        r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Sir|Dame|Adv|Rev|Mnr|Mev|Me|" + "|".join(RULES["words"]["titles"]) + r")\.?[ \t]+(" + NAME_RUN + ")"
    )
    labelled = compile_js(
        r"(?:^|[\n\t;|])[ \t]*" + NAME_LABELS + r"[ \t]*[:\-–][ \t]*([A-Z][A-Z'’-]+(?:,?[ \t]+[A-Z][A-Z'’-]+){0,3}(?![\p{Ll}])|"
        + NAME_RUN + ")"
    )
    dear = compile_js(
        r"\b(?:Dear|Hi|Hello|Beste|Geagte|" + "|".join(RULES["words"]["greetings"]).replace(" ", r"[ \t]+")
        + r")[ \t]+(" + NAME_RUN + ")"
    )
    header = compile_js(
        r"(?:^|\n)[ \t]*" + _label_group(["from", "to", "cc", "bcc", "van", "aan", *RULES["words"]["headers"]])
        + r"[ \t]*:[ \t]*(" + NAME_RUN + ")"
    )
    sign_off = compile_js(
        _label_group(SIGN_OFFS)
        + r"[,.!]?[ \t]*\r?\n(?:[ \t]*\r?\n)?[ \t]*(" + NAME_RUN + ")"
    )
    return [
        *_tail_spans(text, titled),
        *_tail_spans(text, labelled),
        *_tail_spans(text, dear),
        *[s for s in _tail_spans(text, header) if _looks_like_a_name(s[2])],
        *[s for s in _tail_spans(text, sign_off) if _looks_like_a_name(s[2])],
    ]


def _reversed_spans(text: str) -> list[Span]:
    """ "Smith, John", but not inside a list of full names: "Sipho Dlamini, Sipho Nkosi" has "Dlamini, Sipho" in it.

    Python's ``re`` has no look-behind of varying length, so the "no
    capitalised word just before" rule is checked here, one start at a time.
    """
    pattern = compile_js(r"(?<![\p{L}\p{N}])" + WORD + r",[ \t]+" + WORD + r"(?![\p{L}\p{N}])(?![ \t]+\p{Lu})")
    before = compile_js(r"\p{Lu}[\p{Ll}'’-]*[ \t]+$")
    out: list[Span] = []
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            return out
        if before.search(text, 0, m.start()):
            pos = m.start() + 1
            continue
        out.append((m.start(), m.end(), m.group()))
        pos = m.end()


def _listed_names(text: str) -> list[Span]:
    """Names with nothing around them to say so: "Thabo Mokoena", "J. Botha", "JOHN SMITH", "Smith, John"."""
    runs = compile_js(r"(?<![\p{L}\p{N}])" + WORD + r"(?:[ \t]+" + NAME_PART + "){1,3}")
    initials = compile_js(
        r"(?<![\p{L}\p{N}.])(?:" + UPPER + r"\.[ \t]?){1,3}[ \t]*(?:" + PARTICLE + r"[ \t]+){0,2}" + WORD
    )
    capitals = compile_js(
        r"(?<![\p{L}\p{N}])\p{Lu}{2,}(?:[’'-]\p{Lu}+)?(?:[ \t]+\p{Lu}{2,}(?:[’'-]\p{Lu}+)?){1,3}(?![\p{L}\p{N}])"
    )
    out: list[Span] = []
    for span in _spans(text, runs):
        out.extend(s for s in _without_titles(span) if _is_name_run(s[2]) and not _is_place(text, s))
    out.extend(s for s in _spans(text, initials) if _is_initialled_name(s[2]))
    out.extend(s for s in _spans(text, capitals) if _is_capitals_name(s[2]))
    out.extend(s for s in _reversed_spans(text) if _is_reversed_name(s[2]))
    return out


_NOT_SPACE = compile_js(r"\S+")


def _without_titles(span: Span) -> list[Span]:
    """A run cut where a word is no name ("Sales Director Chukwuemeka Adebayo" -> "Chukwuemeka Adebayo")."""
    start, _end, run = span
    out: list[Span] = []
    piece: list[tuple[int, str]] = []

    def flush() -> None:
        if len(piece) > 1:
            first_at = piece[0][0]
            last_at, last_word = piece[-1]
            out.append((start + first_at, start + last_at + len(last_word), run[first_at : last_at + len(last_word)]))
        piece.clear()

    for m in _NOT_SPACE.finditer(run):
        if _bare(m.group().lower()) in NOT_NAMES:
            flush()
        else:
            piece.append((m.start(), m.group()))
    flush()
    return out


def _name_words(run: str) -> list[str]:
    """The words of a name, without "van", "de" and initials."""
    return [w for w in split_ws(run) if len(_bare(w)) > 1 and not _PARTICLE_WORD.match(w)]


def _sure_first(word: Optional[str]) -> bool:
    """A first name that is not also an everyday word."""
    if word is None:
        return False
    k = name_kind(word)
    return k.first and not k.word


def _sure_surname(word: Optional[str]) -> bool:
    """A surname that is not also an everyday word."""
    if word is None:
        return False
    k = name_kind(word)
    return k.surname and not k.word


def _likely_surname(word: Optional[str]) -> bool:
    """A surname, or a word that looks like one."""
    if word is None:
        return False
    k = name_kind(word)
    return (k.surname or k.first) and name_likeness(word) >= 0.5


def _is_name_run(run: str) -> bool:
    """ "Thabo Mokoena", "Mark Botha", "Oyelaran Dlamini"."""
    words = _name_words(run)
    if len(words) < 2:
        return False
    first, last = words[0], words[-1]
    if first.lower() in NOT_NAMES:
        return False
    if _sure_first(first):
        return True
    if name_kind(first).first:
        return _sure_surname(last) or _likely_surname(last)
    return _sure_surname(last) and name_likeness(first) >= 0.7


def _is_initialled_name(run: str) -> bool:
    """ "J. Botha", "J.P. van der Merwe"."""
    words = _name_words(run)
    return _sure_surname(words[-1] if words else None) or any(_PARTICLE_WORD.match(w) for w in split_ws(run))


def _is_capitals_name(run: str) -> bool:
    """ "JOHN SMITH": only with a first name and a surname the lists know."""
    words = _name_words(run)
    return len(words) >= 2 and _sure_first(words[0]) and name_kind(words[-1]).surname


_COMMA_SPACE = compile_js(r",\s+")


def _is_reversed_name(run: str) -> bool:
    """ "Smith, John": a surname, a comma, a first name."""
    parts = _COMMA_SPACE.split(run)
    surname = parts[0]
    first = parts[1] if len(parts) > 1 else None
    return surname != first and name_kind(surname).surname and _sure_first(first)


def _known(word: str) -> bool:
    k = name_kind(word)
    return k.first or k.surname


def _has_sure_name(run: str) -> bool:
    """A name with a word the lists are sure of."""
    return any(_sure_first(w) or _sure_surname(w) for w in _name_words(run))


def _intro_names(text: str) -> list[Span]:
    """A name after words that introduce one.

    After "My name is" any capitalised words count; after weaker words
    ("this is", "by", "thanks") the lists must be sure of one of them, so
    "by Friday" stays; after "I am", two words that both look like
    names count too, and "I am Happy" stays.
    """
    words = RULES["words"]
    strong = compile_js(r"(?<![\p{L}])" + _label_group(words["name_intros_strong"]) + r"[ \t]+(" + NAME_RUN + ")")
    own = compile_js(r"(?<![\p{L}])" + _label_group(words["name_intros_self"]) + r"[ \t]+(" + NAME_RUN + ")")
    weak = compile_js(r"(?<![\p{L}])" + _label_group(words["name_intros"]) + r"[ \t]+(" + NAME_RUN + ")")

    def listed(run: str) -> bool:
        return _looks_like_a_name(run) and _has_sure_name(run)

    def full_name(run: str) -> bool:
        # Two or more words that all look like names are a full name, known to the lists or not: "I'm Abelardo Trevisano".
        parts = _name_words(run)
        return len(parts) >= 2 and all(w.lower() not in NOT_NAMES and name_likeness(w) >= 0.5 for w in parts)

    return [
        *_tail_spans(text, strong),
        *(s for s in _tail_spans(text, own) if listed(s[2]) or full_name(s[2])),
        *(s for s in _tail_spans(text, weak) if listed(s[2])),
    ]


_SPEAKER = compile_js(r"""(?:^|\n)[ \t>]*(\p{Lu}\p{Ll}+)(?=[ \t]*:[ \t]*["“']?\p{L})""")
_LONE = compile_js(r"(?<![\p{L}\p{N}'’-])\p{Lu}\p{Ll}{2,}(?![\p{L}\p{N}-])")
PLACES = frozenset(RULES["words"]["places"])
# "San Francisco", "Los Angeles": the word after one of these is part of a place.
_PLACE_START = compile_js(r"(?<![\p{L}])(?:" + "|".join(RULES["words"]["place_starts"]) + r")[ \t]+$")
_PLACE_FIRST = compile_js(r"^(?:" + "|".join(RULES["words"]["place_starts"]) + r")[ \t]")


def _is_place(text: str, span: Span) -> bool:
    """A place, not a person: the run starts with "San" or "Los", or comes straight after one."""
    return bool(_PLACE_FIRST.search(span[2]) or _PLACE_START.search(text[max(0, span[0] - 8):span[0]]))


def _speaker_names(text: str) -> list[Span]:
    """Who speaks, in a script or a chat: "Lisa: Remember me?".

    Only a first name the lists are sure of, so "Note:" and "Subject:" stay.
    """
    return [s for s in _tail_spans(text, _SPEAKER) if _sure_first(s[2])]


def _lone_names(text: str) -> list[Span]:
    """A first name on its own, with nothing around it to say so: "Remember me, Nathan?".

    Only one the lists are sure of: not also an everyday word ("Will",
    "Grace") and not also a place ("Georgia", "Florence").
    """
    return [
        s for s in _spans(text, _LONE)
        if _sure_first(s[2]) and s[2].lower() not in NOT_NAMES and s[2].lower() not in PLACES
        and not _is_place(text, s)
    ]


def _looks_like_a_name(run: str) -> bool:
    """Words after "From:" or a sign-off that look like a name, not "The Finance Team"."""
    words = _name_words(_trim_name(run) or "")
    if not words:
        return False
    known = [w for w in words if _known(w)]
    return len(known) > 0 and all(w in known or name_likeness(w) >= 0.6 for w in words)


def _list_neighbours(text: str, found: list[Span]) -> list[Span]:
    """A name in a list next to a name already found ("Grace Okonkwo, Will Smith")."""
    out: list[Span] = []
    after = compile_js(r"^(?:,|;|[ \t]+(?:and|&|en))[ \t]+(" + NAME_RUN + ")")
    for _start, end, _run in found:
        m = after.match(text[end : end + 120])
        run = m.group(1) if m else None
        if not m or not run or not all(_known(w) for w in _name_words(run)):
            continue
        start = end + len(m.group()) - len(run)
        out.append((start, start + len(run), run))
    return out


_EMAIL_NAME = compile_js(r"(?<![\w.+-])([A-Za-z]{2,})[._-]([A-Za-z]{2,})@[A-Za-z\d-]+\.")


def _email_names(text: str) -> list[Span]:
    """ "John Smith" wherever the text has it, when an email address in the text is john.smith@..."""
    out: list[Span] = []
    for m in _EMAIL_NAME.finditer(text):
        a, b = m.group(1), m.group(2)
        if not (_sure_first(a) or _sure_surname(b)):
            continue
        out.extend(_spans(text, compile_js(r"(?<![\p{L}])" + a + r"[ \t]+" + b + r"(?![\p{L}])", True)))
    return out


def _find_addresses(text: str) -> list[Finding]:
    """Street addresses, PO boxes, whatever follows an "Address:" label, and UK postcodes."""
    out: list[Finding] = []
    address = RULES["address"]

    def fill(pattern: str) -> str:
        return (
            pattern.replace("{WORD}", WORD)
            .replace("{STATES}", "|".join(RULES["words"]["us_states"]))
            .replace("{UKPC}", UK_POSTCODE)
        )

    tail = (
        r"(?:(?:,[ \t]*|[ \t]*\n[ \t]*)(?:(?:" + UK_POSTCODE + "|" + "|".join(fill(p) for p in address["tail_first"])
        + r"|\d{4}|" + WORD + r"(?:[ \t]+" + WORD + r"){0,3})(?=[ \t]*(?:,|\n|$|\.))|(?:"
        + "|".join(fill(p) for p in address["tail_codes"]) + r")(?![\p{L}\p{N}-])))*"
    )

    street = compile_js(
        r"(?:\b(?:Unit|Flat|Apartment|Apt|Suite|Woonstel)[ \t]+\w+,?[ \t]+)?\b\d{1,5}[A-Za-z]?(?:[ \t]*[-–][ \t]*\d{1,5})?,?[ \t]+(?:"
        + WORD + r"[ \t]+){0,4}" + STREET + r"(?![\p{L}\p{N}])\.?" + address["after_street"] + tail
    )
    out.extend(Finding(s, e, "address", v) for s, e, v in _spans(text, street))

    # Streets written the European way: "Hauptstraße 12", "12 rue de la Paix", "Calle Mayor 5".
    for pattern in address["streets"]:
        european = compile_js(fill(pattern).replace("{TAIL}", tail))
        out.extend(Finding(s, e, "address", v) for s, e, v in _spans(text, european))

    box = compile_js(r"\b(?:P\.?\s?O\.?\s?Box|Private\s+Bag|Posbus|Privaatsak)[ \t]+\d+" + tail)
    out.extend(Finding(s, e, "address", v) for s, e, v in _spans(text, box))

    # "Address: ..." to the end of the line, and up to three short lines after
    # it that look like more of the same (no label of their own).
    labelled = compile_js(
        r"(?:^|[\n\t;|])[ \t]*" + ADDRESS_LABELS + r"[ \t]*[:\-–][ \t]*([^\n:]{4,}(?:\n[ \t]*[^\n:]{2,40}(?=\n|$)){0,3})"
    )
    for start, _end, value in _tail_spans(text, labelled):
        trimmed = _SPACE_DOTS_END.sub("", _without_sign_off(value))
        out.append(Finding(start, start + len(trimmed), "address", trimmed))

    postcode = compile_js(r"\b" + UK_POSTCODE + r"\b")
    out.extend(Finding(s, e, "postcode", v) for s, e, v in _spans(text, postcode))
    return out


_SPACE_DOTS_END = compile_js(r"[\s.]+$")
_END_MARKS = re.compile(r"[,.!]+\Z")


def _without_sign_off(value: str) -> str:
    """The lines after "Address:" that are still the address.

    Not past a line that ends a sentence, and not a sign-off ("Kind regards")
    or what follows it.
    """
    lines = value.split("\n")
    keep = 1
    while keep < len(lines):
        before = trim_end(lines[keep - 1])
        line = _END_MARKS.sub("", trim(lines[keep]).lower())
        if before.endswith(".") or line in SIGN_OFFS:
            break
        keep += 1
    return "\n".join(lines[:keep])


def _after_label(text: str, labels: list[str], value: str, kind: str) -> list[Finding]:
    """A detail that only counts after its label ("Passport no: 123456789")."""
    pattern = compile_js(_label_group(labels) + r"[^\n\d]{0,30}?(" + value + r")(?![\p{L}\p{N}])")
    return [Finding(s, e, kind, v) for s, e, v in _tail_spans(text, pattern)]


DATE = (
    r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?,?\s+\d{4}"
)

_HAS_LETTER_OR_NUMBER = compile_js(r"[\p{L}\p{N}]")


def _card_ok(value: str) -> bool:
    d = _digits_of(value)
    return 13 <= len(d) <= 19 and luhn(d) and not is_sa_id(d)


def _phone_ok(value: str) -> bool:
    d = _digits_of(value)
    return value.startswith(("+", "0", "(0")) and 9 <= len(d) <= 15


# One ten-digit number in eleven passes the NHS check by chance, so that find is weak:
# "account number 4578396576" stays a bank account.
_WEAK_SHAPES = frozenset(["nhs"])

_SHAPES: list[tuple[str, str, Optional[Callable[[str], bool]]]] = [
    (r"(?<![\w.+-])[\w.+-]+@[A-Za-z\d-]+(?:\.[A-Za-z\d-]+)*\.[A-Za-z]{2,}\b", "email", None),
    (r"(?<![\d])\d{6}[ ]?\d{4}[ ]?\d{3}(?!\d)", "sa_id", lambda v: is_sa_id(_digits_of(v))),
    (r"(?<![\d])\d{3}[ -]?\d{3}[ -]?\d{4}(?!\d)", "nhs", lambda v: is_nhs_number(_digits_of(v))),
    (r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z\d]){11,30}\b", "iban", lambda v: is_iban(v.replace(" ", ""))),
    (r"(?<![\d])[3-6]\d{3}(?:[ -]?\d){9,15}(?!\d)", "card", _card_ok),
    (r"\b[A-Za-z]{2}[ ]?\d{2}[ ]?\d{2}[ ]?\d{2}[ ]?[A-Da-d]\b", "uk_ni", lambda v: is_uk_ni(v.replace(" ", "").upper())),
    (r"(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(0?\d{1,4}\)[ .-]?)?\d{2,4}(?:[ .-]?\d{2,4}){2,4}(?![\w])", "phone", _phone_ok),
    (r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b", "ip", None),
]


@dataclass(frozen=True)
class _Rule:
    """A rule of rules.json, ready to run."""

    type: str
    pattern: re.Pattern[str]
    group: bool  # its last group is the detail
    weak: bool
    option: Optional[str]  # only when the caller asks for it: "dates", "urls"
    check: Optional[Callable[[str], bool]]


def _rule(rule: dict) -> _Rule:
    name = rule.get("check")
    if name and name not in CHECKS:
        raise ValueError(f"rules.json names a check that does not exist: {name}")
    labels = _label_group(rule["labels"]) if rule.get("labels") else ""
    return _Rule(
        type=rule["type"],
        pattern=compile_js(rule["pattern"].replace("{labels}", labels)),
        group=rule.get("group") is True,
        weak=rule.get("weak") is True,
        option=rule.get("option"),
        check=CHECKS[name] if name else None,
    )


_RULES = [_rule(rule) for rule in RULES["shapes"]]

_AFTER_LABELS: list[tuple[list[str], str, str]] = [
    (["date of birth", "birth date", "birthdate", "dob", "d.o.b.", "born", "geboortedatum", *RULES["words"]["dob_labels"]], DATE, "dob"),
    (["passport number", "passport no", "passport", *RULES["words"]["passport_labels"]], r"[A-Z]{0,2}\d{6,9}", "passport"),
    (["income tax number", "tax reference number", "tax reference", "tax number", "tax ref", "utr", *RULES["words"]["tax_labels"]],
     r"\d[\d ]{8,12}\d", "tax_ref"),
    (["account number", "account no", "acc no", "bank account"], r"\d[\d -]{4,16}\d", "bank_account"),
    (["sort code"], r"\d{2}-\d{2}-\d{2}|\d{6}", "sort_code"),
    (["id number", "id no", "identity number", "national id", "id"], r"\d{6,13}", "id"),
]


def detect(text: str, hint: Optional[str] = None, *, dates: bool = False, urls: bool = False) -> list[Finding]:
    """Every personal detail found in `text`, without overlaps, in order.

    `hint` says what the whole text is, when the caller knows (a table cell
    under the header "Surname", say): the whole text is then one find.
    """
    if hint:
        value = trim(text)
        if 2 <= len(value) <= 200 and _HAS_LETTER_OR_NUMBER.search(value):
            start = text.find(value)
            # A finder with a check that takes the whole text knows better than
            # the hint: an "ID number" that is an SA ID is an SA ID.
            own = next(
                (f for f in detect(value) if f.start == 0 and f.end == len(value) and PRIORITY[f.type] <= PRIORITY["sort_code"]),
                None,
            )
            return [Finding(start, start + len(value), own.type if own else hint, value, cell=True)]

    found: list[Finding] = []
    for pattern, kind, ok in _SHAPES:
        found.extend(
            Finding(s, e, kind, v, weak=kind in _WEAK_SHAPES)
            for s, e, v in _spans(text, compile_js(pattern))
            if ok is None or ok(v)
        )
    wanted = {"dates": dates, "urls": urls}
    for rule in _RULES:
        if rule.option and not wanted[rule.option]:
            continue
        for s, e, v in (_tail_spans if rule.group else _spans)(text, rule.pattern):
            if rule.check is None or rule.check(v):
                found.append(Finding(s, e, rule.type, v, weak=rule.weak))
    for labels, value_pattern, kind in _AFTER_LABELS:
        found.extend(_after_label(text, labels, value_pattern, kind))
    found.extend(_find_addresses(text))
    found.extend(_find_names(text))
    return resolve_overlaps(found)


def resolve_overlaps(findings: list[Finding]) -> list[Finding]:
    """Keep one find where finds overlap: the one that comes first in PRIORITY, then the longer."""
    # A weak find ranks just after the kinds that are only found by their label.
    def rank(f: Finding) -> float:
        return PRIORITY["dob"] + 0.5 if f.weak else PRIORITY[f.type]

    ranked = sorted(findings, key=lambda f: (rank(f), -(f.end - f.start), f.start))
    kept: list[Finding] = []
    for f in ranked:
        if f.end <= f.start:
            continue
        if any(f.start < k.end and k.start < f.end for k in kept):
            continue
        kept.append(f)
    return [replace(f, weak=False) for f in sorted(kept, key=lambda f: f.start)]


# Header words for each kind of detail, checked in this order. A name comes
# last, after the words that rule a person out.
_HEADER_RULES: list[tuple[str, str]] = [
    (r"e-?mail", "email"),
    (r"\b(?:phone|mobile|cell|cellphone|tel|telephone|fax)\b|contact (?:number|no)", "phone"),
    (r"national insurance|\bnino?\b|\bni (?:number|no)\b", "uk_ni"),
    (r"\bnhs\b", "nhs"),
    (r"passport", "passport"),
    (r"\biban\b", "iban"),
    (r"sort ?code", "sort_code"),
    (r"account (?:number|no)|\bacc(?:ount)? no\b|bank account", "bank_account"),
    (r"income tax|tax (?:number|no|ref|reference)|\butr\b", "tax_ref"),
    (r"birth|\bdob\b|d o b", "dob"),
    (r"\b(?:rsa |sa )?id(?:entity)? ?(?:number|no)\b|^id$|identity", "id"),
    (r"post ?code|zip ?code|postal code", "postcode"),
    (r"address|street|^house", "address"),
]

_HEADER_NOT_A_PERSON = (
    r"company|product|file|bank|branch|business|trading|item|project|process|department|job|role|title|street name|town|city|"
    r"country|province|county|region|suburb|\b(?:number|no|num|code|id|ref|reference|date|count|amount|total|type|status|grade|level)\b"
)
_HEADER_PERSON = (
    r"\bnames?\b|surname|forename|initials|employee|client|customer|patient|applicant|tenant|spouse|next of kin|beneficiary|"
    r"policyholder|account holder|contact person|member"
)


def header_type(header: str) -> Optional[str]:
    """What a column holds, from its header: "Surname" -> name, "ID number" -> id. None when it does not say."""
    h = compile_js(r"\s+").sub(" ", re.sub(r"[_.]+", " ", trim(header).lower()))
    if not h:
        return None
    for pattern, kind in _HEADER_RULES:
        if compile_js(pattern).search(h):
            return kind
    if not compile_js(_HEADER_NOT_A_PERSON).search(h) and compile_js(_HEADER_PERSON).search(h):
        return "name"
    return None
