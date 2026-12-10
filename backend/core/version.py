"""The one place the version comes from: the ``VERSION`` file in the repository root.

Backend (API title, /api/public/info), dashboard footer (read at build time by Vite),
``./tulipa version`` and the Docker image all read the same file.
"""

from __future__ import annotations

from pathlib import Path

_CANDIDATES = (
    Path(__file__).resolve().parents[2] / "VERSION",  # repository / image: /app/VERSION
    Path("/app/VERSION"),
)


def _read() -> str:
    for path in _CANDIDATES:
        if path.is_file():
            text = path.read_text(encoding="utf-8").strip()
            if text:
                return text
    return "0.0.0"


VERSION = _read()
