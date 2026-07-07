"""Translation provider abstraction.

The engine talks to a :class:`TranslationProvider`, never to a concrete
translation library.  Adding DeepL, Microsoft, an offline model, etc. later is
just a new provider class + a registry entry -- no engine changes.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from deep_translator import GoogleTranslator


@runtime_checkable
class TranslationClient(Protocol):
    """A per-thread, single-(source,target) translator handle."""

    def translate(self, text: str) -> str: ...


class TranslationProvider(Protocol):
    """A factory for translation clients plus language metadata."""

    name: str

    def create_client(self, source_lang: str, target_lang: str) -> TranslationClient: ...

    def supported_languages(self) -> dict[str, str]:
        """Mapping of {display name: language code}."""


class GoogleProvider:
    """Google Translate via ``deep_translator`` (free, unofficial endpoint)."""

    name = "google"

    def create_client(self, source_lang: str, target_lang: str) -> TranslationClient:
        # NOTE: GoogleTranslator is NOT thread-safe; callers create one per thread.
        return GoogleTranslator(source=source_lang, target=target_lang)

    def supported_languages(self) -> dict[str, str]:
        langs = GoogleTranslator().get_supported_languages(as_dict=True)  # {name: code}
        return {name.title(): code for name, code in langs.items()}


# Small built-in list used as a fallback when the network is unavailable.
FALLBACK_LANGUAGES: dict[str, str] = {
    "English": "en", "Spanish": "es", "French": "fr", "German": "de",
    "Italian": "it", "Portuguese": "pt", "Dutch": "nl", "Russian": "ru",
    "Chinese (Simplified)": "zh-CN", "Japanese": "ja", "Korean": "ko",
    "Arabic": "ar", "Hindi": "hi", "Turkish": "tr", "Polish": "pl",
}

_REGISTRY: dict[str, TranslationProvider] = {
    GoogleProvider.name: GoogleProvider(),
}


def get_provider(name: str) -> TranslationProvider:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise ValueError(
            f"Unknown provider {name!r}. Available: {', '.join(_REGISTRY)}"
        ) from None


def available_providers() -> list[str]:
    return list(_REGISTRY)


def register_provider(provider: TranslationProvider) -> None:
    """Extension hook: plug in a new backend at runtime."""
    _REGISTRY[provider.name] = provider
