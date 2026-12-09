"""One version everywhere (v1.1.0): VERSION file, backend, dashboard package, CHANGELOG."""

from __future__ import annotations

import json
from pathlib import Path

from core.version import VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_version_is_the_same_everywhere() -> None:
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == VERSION == "1.1.0"
    pkg = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    assert pkg["version"] == VERSION
    assert lock["version"] == VERSION and lock["packages"][""]["version"] == VERSION
    assert f"## [{VERSION}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
