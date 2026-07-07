"""Configuration objects shared by the engine, API and UI.

A single :class:`TranslationOptions` describes *what* a translation job should
do, so the CLI, web UI and HTTP API all speak the same language and nothing has
to be threaded through as loose keyword arguments.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# -- engine tunables ---------------------------------------------------------
MAX_WORKERS = 8                # default concurrent translation requests
MAX_CHARS_PER_REQUEST = 4500   # most providers hard-limit around 5000 chars
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1.0

# language detection sampling
LANG_SAMPLE_CELLS = 40
LANG_MIN_CHARS = 20

DEFAULT_CACHE_DIR = Path(".cache")


@dataclass
class TranslationOptions:
    """Everything a translation job needs, with sensible defaults.

    All fields are user-configurable from the UI / API / CLI.
    """

    target_lang: str = "en"
    source_lang: str = "auto"

    # Sheet selection
    skip_target_language_sheets: bool = True      # skip sheets already in target
    include_sheets: Optional[list[str]] = None    # if set, ONLY these sheets
    exclude_sheets: list[str] = field(default_factory=list)

    # Content rules
    translate_formulas: bool = False              # keep formulas untouched by default
    protected_terms: list[str] = field(default_factory=list)  # never translate these

    # Execution
    max_workers: int = MAX_WORKERS
    provider: str = "google"

    # Caching
    use_cache: bool = True
    cache_dir: Optional[Path] = None              # None -> DEFAULT_CACHE_DIR when caching

    def normalized_protected(self) -> set[str]:
        """Protected terms as a lower-cased set for fast, case-insensitive lookup."""
        return {t.strip().lower() for t in self.protected_terms if t.strip()}

    def resolved_cache_path(self) -> Optional[Path]:
        """Where the on-disk cache for this job lives, or None if caching is off.

        The base directory may be overridden with the ``EXCELTRANSLATOR_CACHE_DIR``
        environment variable (set to ``/tmp/...`` on read-only hosts like Vercel).
        """
        if not self.use_cache:
            return None
        base = self.cache_dir or Path(
            os.environ.get("EXCELTRANSLATOR_CACHE_DIR", str(DEFAULT_CACHE_DIR))
        )
        return base / f"{self.provider}.{self.source_lang}.{self.target_lang}.json"
