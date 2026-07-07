"""Workbook orchestration: scan -> translate uniques -> write back.

This is the public entry point used by the CLI, API and UI. It works on file
paths or in-memory bytes and returns a small :class:`TranslationResult` summary.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import openpyxl

from .cache import TranslationCache
from .config import TranslationOptions
from .predicates import select_sheets, sheet_is_target_language, should_translate
from .providers import get_provider
from .service import ProgressCallback, TranslationService

log = logging.getLogger(__name__)


@dataclass
class TranslationResult:
    sheets_total: int = 0
    sheets_translated: list[str] = field(default_factory=list)
    sheets_skipped_language: list[str] = field(default_factory=list)
    sheets_skipped_selection: list[str] = field(default_factory=list)
    unique_strings: int = 0
    cells_changed: int = 0
    cache_hits: int = 0


def _plan(wb, options: TranslationOptions) -> tuple[dict[str, None], TranslationResult]:
    """Decide which sheets/strings to translate; return (unique strings, result)."""
    result = TranslationResult(sheets_total=len(wb.sheetnames))
    protected = options.normalized_protected()
    selected = set(select_sheets(wb.sheetnames, options))
    unique: dict[str, None] = {}

    for name in wb.sheetnames:
        if name not in selected:
            result.sheets_skipped_selection.append(name)
            continue
        ws = wb[name]
        if options.skip_target_language_sheets and \
                sheet_is_target_language(ws, options.target_lang):
            result.sheets_skipped_language.append(name)
            continue
        result.sheets_translated.append(name)
        for row in ws.iter_rows():
            for cell in row:
                if should_translate(cell.value, options, protected):
                    unique.setdefault(cell.value, None)

    result.unique_strings = len(unique)
    return unique, result


def _write_back(wb, service: TranslationService, options: TranslationOptions,
                translated_sheets: set[str], result: TranslationResult) -> None:
    protected = options.normalized_protected()
    changed = 0
    for name in translated_sheets:
        ws = wb[name]
        for row in ws.iter_rows():
            for cell in row:
                if should_translate(cell.value, options, protected):
                    new_value = service.translate(cell.value)
                    if new_value != cell.value:
                        cell.value = new_value
                        changed += 1
    result.cells_changed = changed


def translate_workbook_obj(
    wb,
    options: TranslationOptions,
    progress_callback: Optional[ProgressCallback] = None,
    dry_run: bool = False,
) -> TranslationResult:
    """Translate an already-loaded openpyxl workbook in place."""
    unique, result = _plan(wb, options)
    if result.sheets_skipped_language:
        log.info("Skipping %d sheet(s) already in '%s': %s",
                 len(result.sheets_skipped_language), options.target_lang,
                 ", ".join(result.sheets_skipped_language))
    log.info("Found %d unique translatable strings across %d sheet(s).",
             result.unique_strings, len(result.sheets_translated))

    if dry_run:
        return result

    cache = TranslationCache(options.resolved_cache_path())
    before = len(cache)
    service = TranslationService(
        provider=get_provider(options.provider),
        source_lang=options.source_lang,
        target_lang=options.target_lang,
        cache=cache,
    )
    service.warm(unique.keys(), options.max_workers, progress_callback)
    cache.save()
    result.cache_hits = max(0, len(unique) - (len(cache) - before))

    _write_back(wb, service, options, set(result.sheets_translated), result)
    return result


# -- convenience wrappers ----------------------------------------------------
def translate_bytes(
    data: bytes,
    options: TranslationOptions,
    progress_callback: Optional[ProgressCallback] = None,
) -> tuple[bytes, TranslationResult]:
    """Translate a workbook given as bytes; return (translated bytes, summary)."""
    wb = openpyxl.load_workbook(io.BytesIO(data))
    result = translate_workbook_obj(wb, options, progress_callback)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue(), result


def translate_file(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    options: TranslationOptions,
    progress_callback: Optional[ProgressCallback] = None,
    dry_run: bool = False,
) -> TranslationResult:
    """Translate a workbook on disk and save the result."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input workbook not found: {input_path}")

    log.info("Loading workbook: %s", input_path)
    wb = openpyxl.load_workbook(input_path)
    result = translate_workbook_obj(wb, options, progress_callback, dry_run=dry_run)
    if not dry_run:
        wb.save(output_path)
        log.info("Saved translated workbook to %s", output_path)
    return result


def list_sheets(data: bytes) -> list[str]:
    """Sheet names for a workbook given as bytes (used by the UI to offer choices)."""
    return openpyxl.load_workbook(io.BytesIO(data), read_only=True).sheetnames
