"""Command-line interface: ``python -m exceltranslator``."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .config import MAX_WORKERS, TranslationOptions
from .providers import available_providers
from .workbook import translate_file

log = logging.getLogger("exceltranslator")


def _split_csv(value: Optional[str]) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()] if value else []


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="exceltranslator",
        description="Translate the text cells of an Excel workbook, keeping formatting.",
    )
    p.add_argument("-i", "--input", default="drill.xlsx.xlsx", help="input .xlsx")
    p.add_argument("-o", "--output", default=None,
                   help="output .xlsx (default: <input>_<lang>.xlsx)")
    p.add_argument("-t", "--target-lang", default="en", help="target language code")
    p.add_argument("-s", "--source-lang", default="auto", help="source language code")
    p.add_argument("-w", "--workers", type=int, default=MAX_WORKERS)
    p.add_argument("--provider", default="google", choices=available_providers())
    p.add_argument("--include-sheets", default=None,
                   help="comma-separated: translate ONLY these sheets")
    p.add_argument("--exclude-sheets", default=None,
                   help="comma-separated: never translate these sheets")
    p.add_argument("--protect", default=None,
                   help="comma-separated terms to leave untranslated (e.g. brand names)")
    p.add_argument("--translate-formulas", action="store_true",
                   help="also translate cells that are formulas")
    p.add_argument("--no-skip-target", action="store_true",
                   help="do not skip sheets already in the target language")
    p.add_argument("--no-cache", action="store_true", help="disable the on-disk cache")
    p.add_argument("--dry-run", action="store_true",
                   help="report the plan without calling the API or writing")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def options_from_args(args: argparse.Namespace) -> TranslationOptions:
    return TranslationOptions(
        target_lang=args.target_lang,
        source_lang=args.source_lang,
        max_workers=args.workers,
        provider=args.provider,
        include_sheets=_split_csv(args.include_sheets) or None,
        exclude_sheets=_split_csv(args.exclude_sheets),
        protected_terms=_split_csv(args.protect),
        translate_formulas=args.translate_formulas,
        skip_target_language_sheets=not args.no_skip_target,
        use_cache=not args.no_cache,
    )


def main(argv: Optional[list[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    options = options_from_args(args)
    output = args.output or f"{Path(args.input).stem}_{args.target_lang}.xlsx"

    try:
        result = translate_file(args.input, output, options, dry_run=args.dry_run)
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 2
    except KeyboardInterrupt:
        log.error("Interrupted.")
        return 130

    log.info("Sheets translated: %d | skipped(lang): %d | skipped(selection): %d",
             len(result.sheets_translated), len(result.sheets_skipped_language),
             len(result.sheets_skipped_selection))
    log.info("Unique strings: %d | cells changed: %d",
             result.unique_strings, result.cells_changed)
    if not args.dry_run:
        log.info("Saved to %s", output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
