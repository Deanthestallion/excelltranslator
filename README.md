# Excel Translator

Translate the text cells of an Excel workbook into any language while keeping
**formulas, numbers and formatting untouched**. Ships as a reusable Python
package with three front ends: a **web UI**, an **HTTP API**, and a **CLI**.

## Features

- 🌍 Translate to/from ~130 languages (source auto-detected).
- 🎯 Only real text is translated — formulas (`=…`), numbers and styling are preserved.
- 🧠 Skips sheets already written in the target language (real language detection).
- ⚡ Concurrent, with retries/back-off and automatic splitting of long cells.
- 💾 Dedup + persistent cache → repeat runs are near-instant and cost nothing.
- 🛡️ **Protected terms** you never want translated (brand names, codes like `EN`).
- 📑 **Per-sheet selection** — translate all, only some, or all-except-some.
- 🔌 **Pluggable providers** — Google today; add DeepL/Microsoft with one class.

## Architecture

```
src/exceltranslator/         the engine (framework-agnostic)
├── config.py        TranslationOptions — one config object for every front end
├── providers.py     provider abstraction + registry (Google)
├── cache.py         in-memory + JSON persistent cache
├── predicates.py    pure rules: what to translate, language detection
├── service.py       cache-aware, concurrent, resilient string translation
├── workbook.py      orchestration: scan → translate → write back (files or bytes)
├── languages.py     language list with offline fallback
├── api.py           FastAPI app  (presentation)
└── cli.py           argparse CLI (presentation)
web/app.py           Streamlit UI (presentation)
tests/               pytest suite (engine + API, fully offline)
samples/             example workbook
```

The three front ends (`web/app.py`, `api.py`, `cli.py`) are thin — they only
build a `TranslationOptions` and call `translate_bytes`/`translate_file`. All
logic lives in the engine and is unit-tested independently of any framework.

## Install

```bash
pip install -e ".[web,api,dev]"      # editable install with all extras
# or just the runtime engine:
pip install -e .
```

## Use

### Web UI
```bash
streamlit run web/app.py
```
Upload a file, pick a language, tune options in the sidebar, download the result.

### HTTP API
```bash
uvicorn exceltranslator.api:app --reload
```
- `GET  /api/health` — status + providers
- `GET  /api/languages?provider=google` — `{name: code}`
- `POST /api/sheets` — sheet names of an uploaded file
- `POST /api/translate` — upload + options → translated `.xlsx` (summary in `X-Translation-Summary`)

Interactive docs at `http://localhost:8000/docs`. Example:
```bash
curl -X POST http://localhost:8000/api/translate \
  -F "file=@samples/drill.xlsx.xlsx" -F "target_lang=en" -F "protect=EN,Travefy" \
  -o drill_en.xlsx
```

### CLI
```bash
python -m exceltranslator -i samples/drill.xlsx.xlsx -t en
python -m exceltranslator -i book.xlsx -t fr --exclude-sheets "Summary,Notes" --protect "EN,ACME"
python -m exceltranslator -i book.xlsx -t es --dry-run
```

## Configurable options (all front ends)

| Option | Meaning |
|---|---|
| target / source language | where to translate to / from (source defaults to auto) |
| provider | translation backend (`google`) |
| skip target-language sheets | leave sheets already in the target untouched |
| include / exclude sheets | translate only, or all-except, chosen sheets |
| protected terms | exact, case-insensitive strings never to translate |
| translate formulas | also translate text inside `=…` cells (off by default) |
| workers | concurrency level |
| cache | reuse/persist translations between runs |

## Tests

```bash
pytest
```
The suite runs fully offline via a registered fake provider and covers the
engine, options and the HTTP API (including a thread-safety regression test).

## Deploy to Render (recommended — runs the whole app)

Render runs **persistent** services, so unlike Vercel it can host the Streamlit
UI *and* the API with no timeouts. `render.yaml` defines two web services:

| Service | What it serves |
|---|---|
| `excel-translator-ui` | the Streamlit app (rich interactive UI) |
| `excel-translator-api` | FastAPI: static UI at `/`, REST at `/api/*`, docs at `/docs` |

Deploy:

1. Push this repo to GitHub/GitLab (see below).
2. In Render: **New +** → **Blueprint** → pick the repo. Render reads
   `render.yaml` and creates both services.
3. Each gets its own URL. (Free plan services spin down when idle and cold-start
   on the next request.)

Both build from `pyproject` extras (`pip install -e '.[web]'` / `'.[api]'`) and
set `EXCELTRANSLATOR_CACHE_DIR=/tmp/...` so the cache works on the read-only-ish
filesystem. Run the exact production command locally with:

```bash
uvicorn exceltranslator.server:app --host 0.0.0.0 --port 8000   # API + UI + docs
```

### Push to GitHub first
```bash
git remote add origin https://github.com/<you>/excel-translator.git
git push -u origin main
```
The repo is already initialized and committed. `samples/*.xlsx` is git-ignored so
your real workbook is **not** published — drop a non-sensitive sample in
`samples/` if you want one in the repo.

## Deploy to Vercel (API + static frontend only)

Vercel is serverless, so the deployment is the **FastAPI API as a Python
function** plus a **static HTML/JS frontend** (in `public/`) that calls it —
`web/app.py` (Streamlit) needs a persistent WebSocket server and **cannot run on
Vercel**; host that on Streamlit Community Cloud, Render, Railway or Fly.io.

Files that make it Vercel-native:

```
api/index.py        serverless entry: serves the API + the frontend at /
public/index.html   static, self-contained UI that calls /api/*
vercel.json         routes all paths to the function; maxDuration 60s; cache→/tmp
requirements.txt    minimal runtime deps (no streamlit) for a small bundle
.vercelignore       keeps tests/web/samples out of the bundle
```

Deploy (from this folder, once you have a Vercel account):

```bash
npm i -g vercel      # install the CLI
vercel               # first run: log in + link the project (preview deploy)
vercel --prod        # promote to production
```

Or push the repo to GitHub and "Import Project" in the Vercel dashboard.

**Serverless caveats (important):**
- **Execution time** is capped (`maxDuration` 60s here; Hobby allows up to 60s,
  Pro up to 300s). Large workbooks that need hundreds of live translation calls
  can exceed this — fine for small/medium files. For big files, run the CLI
  locally or move to a container host / background-job design.
- **No persistent cache** across invocations (the cache uses `/tmp`, which is
  per-instance and ephemeral). Re-runs won't be free the way they are locally.
- The free Google Translate endpoint may rate-limit requests from cloud IPs.
