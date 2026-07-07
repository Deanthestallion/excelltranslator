"""HTTP API for the Excel translator (FastAPI).

Run it with::

    uvicorn exceltranslator.api:app --reload

Interactive docs are served at ``/docs``.
"""
from __future__ import annotations

import io
import json
import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from . import __version__
from .config import MAX_WORKERS, TranslationOptions
from .languages import supported_languages
from .providers import available_providers
from .workbook import list_sheets, translate_bytes

log = logging.getLogger(__name__)

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

app = FastAPI(
    title="Excel Translator API",
    version=__version__,
    description="Translate the text cells of Excel workbooks while preserving formatting.",
)

# Permissive CORS so a browser front-end (or the Streamlit app) can call it.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _csv(value: str | None) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()] if value else []


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "providers": available_providers()}


@app.get("/api/providers")
def providers() -> dict:
    return {"providers": available_providers()}


@app.get("/api/languages")
def languages(provider: str = "google") -> dict:
    return {"provider": provider, "languages": supported_languages(provider)}


@app.post("/api/sheets")
async def sheets(file: UploadFile = File(...)) -> dict:
    """Return the sheet names of an uploaded workbook (to build a UI selection)."""
    data = await file.read()
    try:
        return {"sheets": list_sheets(data)}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read workbook: {exc}")


@app.post("/api/translate")
async def translate(
    file: UploadFile = File(...),
    target_lang: str = Form("en"),
    source_lang: str = Form("auto"),
    provider: str = Form("google"),
    workers: int = Form(MAX_WORKERS),
    include_sheets: str | None = Form(None),
    exclude_sheets: str | None = Form(None),
    protect: str | None = Form(None),
    translate_formulas: bool = Form(False),
    skip_target_language_sheets: bool = Form(True),
    use_cache: bool = Form(True),
) -> StreamingResponse:
    """Translate an uploaded workbook and stream back the result as .xlsx.

    A JSON summary of the job is returned in the ``X-Translation-Summary`` header.
    """
    data = await file.read()
    options = TranslationOptions(
        target_lang=target_lang,
        source_lang=source_lang,
        provider=provider,
        max_workers=workers,
        include_sheets=_csv(include_sheets) or None,
        exclude_sheets=_csv(exclude_sheets),
        protected_terms=_csv(protect),
        translate_formulas=translate_formulas,
        skip_target_language_sheets=skip_target_language_sheets,
        use_cache=use_cache,
    )
    try:
        translated, result = translate_bytes(data, options)
    except ValueError as exc:  # unknown provider etc.
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("Translation failed")
        raise HTTPException(status_code=500, detail=f"Translation failed: {exc}")

    summary = {
        "sheets_translated": result.sheets_translated,
        "sheets_skipped_language": result.sheets_skipped_language,
        "sheets_skipped_selection": result.sheets_skipped_selection,
        "unique_strings": result.unique_strings,
        "cells_changed": result.cells_changed,
    }
    stem = (file.filename or "workbook").rsplit(".", 1)[0]
    if stem.endswith(".xlsx"):
        stem = stem[: -len(".xlsx")]
    out_name = f"{stem}_{target_lang}.xlsx"

    return StreamingResponse(
        io.BytesIO(translated),
        media_type=XLSX_MIME,
        headers={
            "Content-Disposition": f'attachment; filename="{out_name}"',
            "X-Translation-Summary": json.dumps(summary),
        },
    )
