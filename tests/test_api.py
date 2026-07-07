import io
import json

import openpyxl
from fastapi.testclient import TestClient

from exceltranslator.api import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "google" in body["providers"]


def test_languages_offline_fallback_or_live():
    r = client.get("/api/languages")
    assert r.status_code == 200
    langs = r.json()["languages"]
    assert "English" in langs and langs["English"] == "en"


def test_sheets_endpoint(spanish_workbook_bytes):
    r = client.post("/api/sheets",
                    files={"file": ("book.xlsx", spanish_workbook_bytes)})
    assert r.status_code == 200
    assert r.json()["sheets"] == ["Datos"]


def test_translate_endpoint_roundtrip(spanish_workbook_bytes):
    r = client.post(
        "/api/translate",
        files={"file": ("book.xlsx", spanish_workbook_bytes)},
        data={"target_lang": "en", "provider": "fake", "use_cache": "false"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    summary = json.loads(r.headers["x-translation-summary"])
    assert summary["cells_changed"] >= 3

    ws = openpyxl.load_workbook(io.BytesIO(r.content))["Datos"]
    assert ws["A3"].value == "[en]hola mundo"
    assert ws["A5"].value == "=SUM(B1:B2)"       # formula preserved through API


def test_translate_unknown_provider_is_400(spanish_workbook_bytes):
    r = client.post(
        "/api/translate",
        files={"file": ("book.xlsx", spanish_workbook_bytes)},
        data={"target_lang": "en", "provider": "nope"},
    )
    assert r.status_code == 400
