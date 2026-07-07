"""Language listing with a safe offline fallback."""
from __future__ import annotations

import logging

from .providers import FALLBACK_LANGUAGES, get_provider

log = logging.getLogger(__name__)


def supported_languages(provider: str = "google") -> dict[str, str]:
    """{Display name: code}. Falls back to a built-in shortlist if offline."""
    try:
        return get_provider(provider).supported_languages()
    except Exception as exc:  # noqa: BLE001
        log.warning("Falling back to built-in language list: %s", exc)
        return dict(FALLBACK_LANGUAGES)
