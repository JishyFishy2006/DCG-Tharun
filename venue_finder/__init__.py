"""Local shim so `python -m venue_finder` works from the repo root."""

from __future__ import annotations

from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent
_SRC_DIR = _PACKAGE_DIR.parent / "src" / "venue_finder"

__path__ = [str(_PACKAGE_DIR), str(_SRC_DIR)]
__version__ = "0.1.0"
