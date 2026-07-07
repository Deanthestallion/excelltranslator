"""Combined ASGI app: REST API + the static frontend on one URL.

Run it with any ASGI server, e.g.::

    uvicorn exceltranslator.server:app --host 0.0.0.0 --port 8000

Serves the browser UI at ``/``, the JSON API under ``/api/*`` and Swagger docs
at ``/docs``. Used by the Render deployment and reused by the Vercel entry.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi.responses import HTMLResponse

from .api import app

_FALLBACK = (
    "<h1>Excel Translator API</h1>"
    "<p>Frontend asset not bundled. See <a href='/docs'>/docs</a>.</p>"
)


def _load_frontend() -> str:
    candidates = []
    env = os.environ.get("EXCELTRANSLATOR_FRONTEND")
    if env:
        candidates.append(Path(env))
    # src/exceltranslator/server.py -> parents[2] is the repo root (public/ lives there)
    candidates.append(Path(__file__).resolve().parents[2] / "public" / "index.html")
    candidates.append(Path.cwd() / "public" / "index.html")
    for path in candidates:
        try:
            if path and path.exists():
                return path.read_text(encoding="utf-8")
        except OSError:
            continue
    return _FALLBACK


_FRONTEND_HTML = _load_frontend()


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> str:
    return _FRONTEND_HTML
