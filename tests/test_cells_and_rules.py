"""A table cell taken whole because of its header, and the rules file's own mistakes."""

import pytest

from piistrip import detect, header_type
from piistrip._base import fill, pattern
from piistrip.detect import _shape


def test_a_header_says_what_its_column_holds():
    assert header_type("Surname") == "name"
    assert header_type("ID_number") == "id"
    assert header_type("E-mail address") == "email"
    assert header_type("Company name") is None  # a name, but not a person's
    assert header_type("Notes") is None
    assert header_type("  ") is None


def test_a_cell_is_taken_whole_under_its_header():
    found = detect("  Blue Heron  ", "name")
    assert [(f.start, f.end, f.type, f.value, f.cell) for f in found] == [(2, 12, "name", "Blue Heron", True)]
    # Without the header, nothing says those two words are a name.
    assert detect("  Blue Heron  ") == []


def test_a_number_with_a_check_keeps_its_own_kind_in_a_cell():
    assert [f.type for f in detect("8001015009087", "id")] == ["sa_id"]
    assert [f.type for f in detect("12345678", "id")] == ["id"]


def test_an_empty_or_very_long_cell_is_read_as_plain_text():
    assert detect("-", "name") == []
    long_cell = "Dear Thabo Mokoena, " * 12
    assert {f.value for f in detect(long_cell, "address")} == {"Thabo Mokoena"}


def test_a_mistake_in_the_rules_file_is_named():
    assert fill(r"{UPPER}\p{L}{2,3}") == r"\p{Lu}\p{L}{2,3}"  # \p{L} and {2,3} are not placeholders
    with pytest.raises(ValueError, match="no fragment NOPE"):
        fill("{NOPE}")
    with pytest.raises(ValueError, match="no word list nope"):
        fill("{words:nope}")
    with pytest.raises(ValueError, match="no pattern nope"):
        pattern("nope")
    with pytest.raises(ValueError, match="check that does not exist: nope"):
        _shape({"type": "id", "pattern": "x", "check": "nope"})
