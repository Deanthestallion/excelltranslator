"""TranslationService: cache-aware, concurrent, resilient string translation.

Wraps a :class:`~exceltranslator.providers.TranslationProvider` with a dedup
cache, per-thread clients (translation libraries are typically not thread-safe),
retries with back-off, and splitting of over-long text.
"""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from threading import local
from typing import Callable, Iterable, Optional

from .cache import TranslationCache
from .config import (
    BACKOFF_BASE_SECONDS,
    MAX_CHARS_PER_REQUEST,
    MAX_RETRIES,
)
from .providers import TranslationProvider

log = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]


class TranslationService:
    def __init__(
        self,
        provider: TranslationProvider,
        source_lang: str,
        target_lang: str,
        cache: Optional[TranslationCache] = None,
    ) -> None:
        self._provider = provider
        self._source_lang = source_lang
        self._target_lang = target_lang
        self._cache = cache if cache is not None else TranslationCache()
        self._tl = local()

    @property
    def _client(self):
        c = getattr(self._tl, "client", None)
        if c is None:
            c = self._provider.create_client(self._source_lang, self._target_lang)
            self._tl.client = c
        return c

    # -- public API --------------------------------------------------------
    def translate(self, text: str) -> str:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        result = self._translate_uncached(text)
        self._cache.set(text, result)
        return result

    def warm(
        self,
        texts: Iterable[str],
        max_workers: int,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> None:
        """Pre-translate unique, not-yet-cached strings concurrently."""
        pending = [t for t in dict.fromkeys(texts) if t not in self._cache]
        if not pending:
            log.info("All strings already cached; no API calls needed.")
            if progress_callback:
                progress_callback(0, 0)
            return
        log.info("Translating %d uncached strings with %d workers...",
                 len(pending), max_workers)
        done = 0
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for _ in pool.map(self.translate, pending):
                done += 1
                if progress_callback:
                    progress_callback(done, len(pending))
                if done % 250 == 0 or done == len(pending):
                    log.info("  ...%d/%d", done, len(pending))

    @property
    def cache(self) -> TranslationCache:
        return self._cache

    # -- internals ---------------------------------------------------------
    def _translate_uncached(self, text: str) -> str:
        try:
            if len(text) <= MAX_CHARS_PER_REQUEST:
                return self._with_retries(text)
            return "".join(self._with_retries(chunk) for chunk in split_text(text))
        except Exception as exc:  # noqa: BLE001 - preserve original on any failure
            log.warning("Translation failed, keeping original (%.40r...): %s", text, exc)
            return text

    def _with_retries(self, text: str) -> str:
        last_exc: Optional[Exception] = None
        for attempt in range(MAX_RETRIES):
            try:
                translated = self._client.translate(text)
                return translated if translated is not None else text
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                time.sleep(BACKOFF_BASE_SECONDS * (2 ** attempt))
                log.debug("retry %d/%d after error: %s", attempt + 1, MAX_RETRIES, exc)
        raise last_exc if last_exc else RuntimeError("translation failed")


def split_text(text: str, limit: int = MAX_CHARS_PER_REQUEST) -> list[str]:
    """Split long text into <=limit chunks, preferring whitespace boundaries."""
    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        window = remaining[:limit]
        cut = window.rfind(" ")
        cut = cut if cut > 0 else limit  # no space -> hard cut
        chunks.append(remaining[:cut])
        remaining = remaining[cut:]
    chunks.append(remaining)
    return chunks
