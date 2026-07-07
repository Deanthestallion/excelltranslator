"""Vercel serverless entry point.

Vercel's Python runtime serves the ASGI object named ``app`` found here. We add
the bundled ``src`` directory to the path and reuse the shared combined app
(REST API + static frontend) from ``exceltranslator.server``.

``vercel.json`` rewrites every path to this function, so FastAPI's own router
sees the real request paths (``/``, ``/api/health``, ``/api/translate`` …).
"""
from __future__ import annotations

import sys
from pathlib import Path

# The engine lives under ../src; make it importable in the serverless bundle.
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.exists():
    sys.path.insert(0, str(_SRC))

from exceltranslator.server import app  # noqa: E402,F401  (Vercel serves `app`)
