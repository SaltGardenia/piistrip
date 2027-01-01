"""The shared cases: the Python version must give the answers the browser version gives.

cases/cases.json is written by web/scripts/update-cases.mjs from the browser
version. web/test/cases.test.mjs holds the browser version to the same file.
"""

import json
from pathlib import Path

import pytest

from piistrip import detect, strip_text

CASES = json.loads((Path(__file__).parent.parent / "cases" / "cases.json").read_text(encoding="utf-8"))


def test_there_are_cases():
    assert len(CASES) > 100


@pytest.mark.parametrize("case", CASES, ids=[c["text"][:40] for c in CASES])
def test_same_answer_as_the_browser_version(case):
    options = case.get("options", {})
    assert [[f.type, f.value] for f in detect(case["text"], **options)] == case["findings"]
    assert strip_text(case["text"], **options).text == case["stripped"]
