"""Streamlit web UI for the Excel translator.

    streamlit run web/app.py

Thin presentation layer over the ``exceltranslator`` package: upload a file,
configure a job, translate, download. All real work lives in the package.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Make the package importable when run via `streamlit run web/app.py`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import streamlit as st

from exceltranslator import (
    TranslationOptions,
    __version__,
    available_providers,
    list_sheets,
    supported_languages,
    translate_bytes,
)

st.set_page_config(page_title="Excel Translator", page_icon="🌍", layout="wide")


@st.cache_data(show_spinner=False)
def _languages(provider: str) -> dict[str, str]:
    return supported_languages(provider)


def _output_name(input_name: str, lang: str) -> str:
    stem = input_name.rsplit(".", 1)[0]
    if stem.endswith(".xlsx"):
        stem = stem[: -len(".xlsx")]
    return f"{stem}_{lang}.xlsx"


# --------------------------------------------------------------------------- #
#  Header
# --------------------------------------------------------------------------- #
st.title("🌍 Excel Translator")
st.caption(
    "Upload a spreadsheet in any language and translate its text into the "
    "language of your choice. Formulas, numbers and formatting stay intact."
)

# --------------------------------------------------------------------------- #
#  Sidebar: configuration
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("⚙️ Settings")
    provider = st.selectbox("Translation provider", available_providers(), index=0)
    languages = _languages(provider)
    names = sorted(languages)

    default_idx = names.index("English") if "English" in names else 0
    target_name = st.selectbox("Translate into", names, index=default_idx)
    target_code = languages[target_name]

    source_choice = st.selectbox(
        "Source language", ["Auto-detect"] + names, index=0,
        help="Leave on Auto-detect unless the file confuses the detector.",
    )
    source_code = "auto" if source_choice == "Auto-detect" else languages[source_choice]

    st.divider()
    st.subheader("Advanced")
    skip_target = st.checkbox("Skip sheets already in the target language", value=True)
    translate_formulas = st.checkbox("Translate text inside formulas", value=False)
    use_cache = st.checkbox("Reuse cached translations", value=True)
    workers = st.slider("Concurrent requests", 1, 16, 8)
    protect_raw = st.text_area(
        "Protected terms (never translate)",
        placeholder="One per line, e.g.\nEN\nSunat\nTravefy",
        help="Exact, case-insensitive matches are left untouched. Fixes short "
             "codes/brand names being mistranslated.",
    )
    protected_terms = [t.strip() for t in protect_raw.splitlines() if t.strip()]

# --------------------------------------------------------------------------- #
#  Main: upload + sheet selection + run
# --------------------------------------------------------------------------- #
uploaded = st.file_uploader("Choose an Excel file", type=["xlsx"])

include_sheets: list[str] | None = None
exclude_sheets: list[str] = []

if uploaded is not None:
    data = uploaded.getvalue()
    try:
        sheet_names = list_sheets(data)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not read that file: {exc}")
        st.stop()

    with st.expander(f"📑 Sheets ({len(sheet_names)}) — choose which to translate",
                     expanded=False):
        mode = st.radio("Scope", ["All sheets", "Only selected", "All except selected"],
                        horizontal=True)
        if mode == "Only selected":
            include_sheets = st.multiselect("Sheets to translate", sheet_names,
                                            default=sheet_names)
        elif mode == "All except selected":
            exclude_sheets = st.multiselect("Sheets to exclude", sheet_names)

    st.info(f"Ready to translate **{uploaded.name}** → **{target_name}** "
            f"using **{provider}**.")

    if st.button("Translate", type="primary"):
        options = TranslationOptions(
            target_lang=target_code,
            source_lang=source_code,
            provider=provider,
            max_workers=workers,
            include_sheets=include_sheets,
            exclude_sheets=exclude_sheets,
            protected_terms=protected_terms,
            translate_formulas=translate_formulas,
            skip_target_language_sheets=skip_target,
            use_cache=use_cache,
        )

        bar = st.progress(0.0, text="Starting…")

        def on_progress(done: int, total: int) -> None:
            frac = 1.0 if total == 0 else done / total
            bar.progress(frac, text=f"Translating… {done}/{total}")

        with st.spinner("Translating…"):
            translated, result = translate_bytes(data, options, progress_callback=on_progress)
        bar.progress(1.0, text="Done")

        c1, c2, c3 = st.columns(3)
        c1.metric("Sheets translated", len(result.sheets_translated))
        c2.metric("Unique strings", result.unique_strings)
        c3.metric("Cells changed", result.cells_changed)

        if result.sheets_skipped_language:
            st.caption("Skipped (already in target): "
                       + ", ".join(result.sheets_skipped_language))
        if result.sheets_skipped_selection:
            st.caption("Skipped (by your selection): "
                       + ", ".join(result.sheets_skipped_selection))

        st.success("Translation complete.")
        st.download_button(
            "⬇️ Download translated file",
            data=translated,
            file_name=_output_name(uploaded.name, target_code),
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )
else:
    st.info("⬆️ Upload an .xlsx file to begin. Configure options in the sidebar.")

st.divider()
st.caption(f"Excel Translator v{__version__} · source auto-detected · powered by "
           "Google Translate")
