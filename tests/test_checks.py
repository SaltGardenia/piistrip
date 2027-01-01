"""The checks are written twice, here and in JavaScript.

cases/checks.json holds values each check takes and refuses, written by
web/scripts/update-checks.mjs from the browser version.
web/test/checks.test.mjs holds the browser version to the same file.
"""

import json
from pathlib import Path

import pytest

from piistrip.checks import CHECKS

VALUES = json.loads((Path(__file__).parent.parent / "cases" / "checks.json").read_text(encoding="utf-8"))


def _all(name: str, which: str) -> list[str]:
    """The values of one check: those found in the shared cases and those added by hand."""
    return [*VALUES[name][which], *VALUES[name].get("by_hand", {}).get(which, [])]


def test_there_is_a_taken_and_a_refused_value_for_every_check():
    assert sorted(VALUES) == sorted(CHECKS)
    for name in VALUES:
        assert _all(name, "good") and _all(name, "bad"), name


@pytest.mark.parametrize("name", sorted(VALUES))
def test_same_answers_as_the_browser_version(name):
    for value in _all(name, "good"):
        assert CHECKS[name](value), value
    for value in _all(name, "bad"):
        assert not CHECKS[name](value), value
