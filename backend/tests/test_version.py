"""One version everywhere (since v1.1.0): VERSION file, backend, dashboard package, CHANGELOG."""

from __future__ import annotations

import json
from pathlib import Path

from core.version import VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_version_is_the_same_everywhere() -> None:
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == VERSION == "1.2.0"
    pkg = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    assert pkg["version"] == VERSION
    assert lock["version"] == VERSION and lock["packages"][""]["version"] == VERSION
    assert f"## [{VERSION}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_env_example_mentions_the_current_image_tag() -> None:
    env = (ROOT / ".env.example").read_text()
    assert f"TULIPA_IMAGE_TAG={VERSION}" in env


def test_env_example_and_settings_agree() -> None:
    """Every active TULIPA_* line in .env.example is a real setting or a script-only key."""
    from core.config import Settings

    script_only = {"TULIPA_MODE", "TULIPA_DOMAIN", "TULIPA_SITE_ADDRESS", "TULIPA_IMAGE_TAG"}
    fields = {f"TULIPA_{name.upper()}" for name in Settings.model_fields}
    for line in (ROOT / ".env.example").read_text().splitlines():
        if line.startswith("TULIPA_"):
            key, value = line.split("=", 1)
            assert key in fields or key in script_only, key
            if key in fields:
                Settings(**{key.removeprefix("TULIPA_").lower(): value})  # valid value
