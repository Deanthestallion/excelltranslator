"""Pure rules for deciding what to translate and detecting sheet language.

These functions are side-effect free and fully unit-tested; the workbook layer
composes them.
"""
from __future__ import annotations

from typing import Optional

from openpyxl.worksheet.worksheet import Worksheet

# langdetect is deterministic only with a fixed seed.
from langdetect import DetectorFactory, LangDetectException, detect

from .config import LANG_MIN_CHARS, LANG_SAMPLE_CELLS, TranslationOptions

DetectorFactory.seed = 0


def is_text_cell(value: object) -> bool:
    """True for a non-empty, non-numeric string (formulas included)."""
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if not stripped:
        return False
    if value.replace(".", "", 1).isdigit():  # purely numeric string
        return False
    return True


def is_formula(value: object) -> bool:
    return isinstance(value, str) and value.strip().startswith("=")


def should_translate(value: object, options: TranslationOptions,
                     protected: Optional[set[str]] = None) -> bool:
    """Whether a single cell value should be sent to the translator."""
    if not is_text_cell(value):
        return False
    if is_formula(value) and not options.translate_formulas:
        return False
    protected = protected if protected is not None else options.normalized_protected()
    if value.strip().lower() in protected:
        return False
    return True


def detect_sheet_language(ws: Worksheet, sample_cells: int = LANG_SAMPLE_CELLS) -> Optional[str]:
    """Best-effort language code for a sheet, or None if undetermined."""
    parts: list[str] = []
    for row in ws.iter_rows():
        for cell in row:
            v = cell.value
            if is_text_cell(v) and not is_formula(v):
                parts.append(v.strip())
                if len(parts) >= sample_cells:
                    break
        if len(parts) >= sample_cells:
            break

    sample = " ".join(parts)
    if len(sample) < LANG_MIN_CHARS:
        return None
    try:
        return detect(sample)
    except LangDetectException:
        return None


def sheet_is_target_language(ws: Worksheet, target_lang: str) -> bool:
    detected = detect_sheet_language(ws)
    return detected is not None and detected == target_lang


def select_sheets(sheet_names: list[str], options: TranslationOptions) -> list[str]:
    """Apply include/exclude rules (language-based skipping happens later)."""
    names = sheet_names
    if options.include_sheets:
        include = set(options.include_sheets)
        names = [n for n in names if n in include]
    if options.exclude_sheets:
        exclude = set(options.exclude_sheets)
        names = [n for n in names if n not in exclude]
    return names
