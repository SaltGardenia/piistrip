# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""The rules both versions of piistrip read (rules.json), loaded once."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

RULES: dict[str, Any] = json.loads(resources.files("piistrip").joinpath("rules.json").read_text(encoding="utf-8"))
