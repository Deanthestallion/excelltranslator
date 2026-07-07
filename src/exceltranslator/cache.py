"""Translation cache: in-memory dedup plus optional JSON persistence.

Keeps identical strings from being translated twice within a run and lets
re-runs reuse prior results (idempotent, near-zero-cost repeats).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from threading import Lock
from typing import Optional

log = logging.getLogger(__name__)


class TranslationCache:
    """Thread-safe cache backed by a dict, optionally persisted to a JSON file."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path else None
        self._data: dict[str, str] = {}
        self._lock = Lock()
        self._load()

    # -- lookups -----------------------------------------------------------
    def get(self, text: str) -> Optional[str]:
        with self._lock:
            return self._data.get(text)

    def set(self, text: str, translation: str) -> None:
        with self._lock:
            self._data[text] = translation

    def __contains__(self, text: str) -> bool:
        with self._lock:
            return text in self._data

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def snapshot(self) -> dict[str, str]:
        with self._lock:
            return dict(self._data)

    # -- persistence -------------------------------------------------------
    def _load(self) -> None:
        if not self._path or not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._data.update({str(k): str(v) for k, v in data.items()})
                log.info("Loaded %d cached translations from %s",
                         len(self._data), self._path)
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("Could not read cache %s: %s", self._path, exc)

    def save(self) -> None:
        if not self._path:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(
                json.dumps(self.snapshot(), ensure_ascii=False, indent=0),
                encoding="utf-8",
            )
            log.info("Saved %d translations to cache %s", len(self), self._path)
        except OSError as exc:
            log.warning("Could not write cache %s: %s", self._path, exc)
