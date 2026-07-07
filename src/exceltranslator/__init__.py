"""exceltranslator -- translate Excel workbooks while preserving formatting.

Public API::

    from exceltranslator import TranslationOptions, translate_file, translate_bytes

The engine is provider-agnostic, caches aggressively, runs concurrently, and
never touches formulas, numbers or formatting unless you ask it to.
"""
from __future__ import annotations

from .config import TranslationOptions
from .languages import supported_languages
from .providers import available_providers, get_provider, register_provider
from .service import TranslationService
from .workbook import (
    TranslationResult,
    list_sheets,
    translate_bytes,
    translate_file,
    translate_workbook_obj,
)

__version__ = "1.0.0"

__all__ = [
    "TranslationOptions",
    "TranslationResult",
    "TranslationService",
    "translate_file",
    "translate_bytes",
    "translate_workbook_obj",
    "list_sheets",
    "supported_languages",
    "available_providers",
    "get_provider",
    "register_provider",
    "__version__",
]
