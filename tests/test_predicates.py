import openpyxl
import pytest

from exceltranslator.config import TranslationOptions
from exceltranslator import predicates as P


@pytest.mark.parametrize("value,expected", [
    ("Hola mundo", True), ("  spaced  ", True), ("=A1", True),  # formula is still text
    ("", False), ("   ", False), ("12345", False), ("3.14", False),
    ("3.1.4", True), (42, False), (3.14, False), (None, False),
])
def test_is_text_cell(value, expected):
    assert P.is_text_cell(value) is expected


def test_is_formula():
    assert P.is_formula("=SUM(A1:A2)") is True
    assert P.is_formula("  =A1") is True
    assert P.is_formula("hola") is False
    assert P.is_formula(42) is False


def test_should_translate_skips_formulas_by_default():
    opts = TranslationOptions()
    assert P.should_translate("hola", opts) is True
    assert P.should_translate("=A1", opts) is False


def test_should_translate_can_include_formulas():
    opts = TranslationOptions(translate_formulas=True)
    assert P.should_translate("=A1", opts) is True


def test_should_translate_respects_protected_terms_case_insensitively():
    opts = TranslationOptions(protected_terms=["Travefy", "EN"])
    assert P.should_translate("Travefy", opts) is False
    assert P.should_translate("travefy", opts) is False   # case-insensitive
    assert P.should_translate("en", opts) is False
    assert P.should_translate("Hola", opts) is True


def test_select_sheets_include_and_exclude():
    names = ["A", "B", "C", "D"]
    assert P.select_sheets(names, TranslationOptions(include_sheets=["B", "C"])) == ["B", "C"]
    assert P.select_sheets(names, TranslationOptions(exclude_sheets=["A", "D"])) == ["B", "C"]
    # include takes precedence, exclude further narrows
    opts = TranslationOptions(include_sheets=["A", "B", "C"], exclude_sheets=["B"])
    assert P.select_sheets(names, opts) == ["A", "C"]


def _sheet(values):
    wb = openpyxl.Workbook()
    ws = wb.active
    for i, v in enumerate(values, 1):
        ws.cell(row=i, column=1, value=v)
    return ws


def test_detects_english_and_not_spanish():
    en = _sheet(["This is the first version used to create the proposal and margin"])
    es = _sheet(["El camino hacia el destino turistico y el precio total del paquete completo"])
    assert P.sheet_is_target_language(en, "en") is True
    assert P.sheet_is_target_language(es, "en") is False


def test_short_sheet_not_flagged():
    assert P.sheet_is_target_language(_sheet(["ok"]), "en") is False
