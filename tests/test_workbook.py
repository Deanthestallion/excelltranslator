import io

import openpyxl

from exceltranslator import TranslationOptions, translate_bytes


def _load(data):
    return openpyxl.load_workbook(io.BytesIO(data))["Datos"]


def test_endtoend_preserves_formulas_numbers_and_dedups(spanish_workbook_bytes):
    opts = TranslationOptions(target_lang="en", provider="fake", use_cache=False)
    out, result = translate_bytes(spanish_workbook_bytes, opts)
    ws = _load(out)

    assert ws["A3"].value == "[en]hola mundo"
    assert ws["A4"].value == "[en]hola mundo"      # duplicate translated identically
    assert ws["A5"].value == "=SUM(B1:B2)"         # formula untouched
    assert ws["A6"].value == "12345"               # numeric string untouched
    assert ws["A7"].value == 42                    # number untouched
    assert result.cells_changed >= 3
    assert "Datos" in result.sheets_translated


def test_protected_terms_are_left_untouched(spanish_workbook_bytes):
    opts = TranslationOptions(target_lang="en", provider="fake", use_cache=False,
                              protected_terms=["Travefy"])
    out, _ = translate_bytes(spanish_workbook_bytes, opts)
    ws = _load(out)
    assert ws["A8"].value == "Travefy"             # not "[en]Travefy"


def test_translate_formulas_option(spanish_workbook_bytes):
    opts = TranslationOptions(target_lang="en", provider="fake", use_cache=False,
                              translate_formulas=True)
    out, _ = translate_bytes(spanish_workbook_bytes, opts)
    ws = _load(out)
    assert ws["A5"].value == "[en]=SUM(B1:B2)"     # formula now translated


def test_exclude_sheet_is_not_translated(spanish_workbook_bytes):
    opts = TranslationOptions(target_lang="en", provider="fake", use_cache=False,
                              exclude_sheets=["Datos"])
    out, result = translate_bytes(spanish_workbook_bytes, opts)
    ws = _load(out)
    assert ws["A3"].value == "hola mundo"          # unchanged
    assert "Datos" in result.sheets_skipped_selection
    assert result.cells_changed == 0


def test_include_only_a_missing_sheet_translates_nothing(spanish_workbook_bytes):
    opts = TranslationOptions(target_lang="en", provider="fake", use_cache=False,
                              include_sheets=["DoesNotExist"])
    out, result = translate_bytes(spanish_workbook_bytes, opts)
    assert result.cells_changed == 0
    assert _load(out)["A3"].value == "hola mundo"
