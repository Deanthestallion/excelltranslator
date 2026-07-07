"""Test fixtures: make the package importable and register an offline provider."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from exceltranslator import providers  # noqa: E402


class FakeClient:
    """Deterministic, thread-checked stand-in for a real translator client."""

    def __init__(self, target: str) -> None:
        self.target = target
        self.owner = threading.get_ident()

    def translate(self, text: str) -> str:
        assert threading.get_ident() == self.owner, "client shared across threads!"
        return f"[{self.target}]{text}"


class FakeProvider:
    name = "fake"

    def create_client(self, source_lang: str, target_lang: str) -> FakeClient:
        return FakeClient(target_lang)

    def supported_languages(self) -> dict[str, str]:
        return {"English": "en", "Spanish": "es"}


@pytest.fixture(autouse=True)
def _register_fake_provider():
    providers.register_provider(FakeProvider())
    yield


@pytest.fixture
def spanish_workbook_bytes() -> bytes:
    import io
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Datos"
    ws["A1"] = "El camino hacia el destino turistico y el precio total del paquete"
    ws["A2"] = "Comision de ventas y utilidad por persona"
    ws["A3"] = "hola mundo"
    ws["A4"] = "hola mundo"        # duplicate
    ws["A5"] = "=SUM(B1:B2)"       # formula
    ws["A6"] = "12345"             # numeric string
    ws["A7"] = 42                   # real number
    ws["A8"] = "Travefy"            # candidate protected term
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
