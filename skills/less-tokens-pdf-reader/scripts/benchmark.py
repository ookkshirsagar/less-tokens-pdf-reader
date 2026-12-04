#!/usr/bin/env python3
"""Estimate tokens saved by reading converted Markdown instead of the raw PDF.

When Claude reads a PDF directly, each page is sent twice: as extracted text and
as a page image. This script estimates both parts per page and compares them with
the size of the converted .md file.

Estimates, not exact counts:
  * text: ~4 characters per token (the same rule is used for both sides);
  * page image: Anthropic's published rule, tokens ~= width_px * height_px / 750,
    with the image scaled to fit a 1568 px long edge and ~1.15 megapixels.
Real numbers vary with the model's tokenizer and how densely a page is printed.

Usage:
  benchmark.py PDF_DIR MD_DIR [--names] [--lit PATH]
By default papers are listed as "Paper 1..N" so the table can be shared publicly.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert import find_lit  # noqa: E402

MAX_EDGE, MAX_PIXELS, PX_PER_TOKEN, CHARS_PER_TOKEN = 1568, 1_150_000, 750, 4


def page_image_tokens(w_pt: float, h_pt: float) -> int:
    scale = MAX_EDGE / max(w_pt, h_pt)
    w, h = w_pt * scale, h_pt * scale
    if w * h > MAX_PIXELS:
        s = math.sqrt(MAX_PIXELS / (w * h))
        w, h = w * s, h * s
    return round(w * h / PX_PER_TOKEN)


def native_tokens(lit: str, pdf: Path) -> tuple[int, int, int]:
    out = subprocess.run([lit, "parse", "--format", "json", "-q", "--no-ocr", str(pdf)],
                         capture_output=True, text=True, check=True).stdout
    pages = json.loads(out)["pages"]
    text = sum(len(" ".join(p.get("text", "").split())) for p in pages)  # whitespace-collapsed
    image = sum(page_image_tokens(p["width"], p["height"]) for p in pages)
    return len(pages), round(text / CHARS_PER_TOKEN), image


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pdf_dir")
    ap.add_argument("md_dir")
    ap.add_argument("--names", action="store_true", help="show file names instead of Paper 1..N")
    ap.add_argument("--lit", help="path to the LiteParse `lit` binary")
    args = ap.parse_args()

    lit = find_lit(args.lit)
    if not lit:
        sys.exit("LiteParse (`pip install liteparse`) is needed for the benchmark")

    rows, tot = [], [0, 0, 0, 0]
    for i, pdf in enumerate(sorted(Path(args.pdf_dir).glob("*.pdf")), 1):
        md = Path(args.md_dir) / (pdf.stem + ".md")
        if not md.exists():
            print(f"skip {pdf.name}: no {md.name}", file=sys.stderr)
            continue
        n, txt, img = native_tokens(lit, pdf)
        ours = round(len(md.read_text(encoding="utf-8")) / CHARS_PER_TOKEN)
        native = txt + img
        rows.append((pdf.name if args.names else f"Paper {i}", n, native, ours))
        for k, v in enumerate((n, native, ours, img)):
            tot[k] += v

    if not rows:
        sys.exit("no PDF/.md pairs found")
    print("| PDF | Pages | Raw PDF to Claude (est.) | Markdown | Saved |")
    print("|---|---:|---:|---:|---:|")
    for name, n, native, ours in rows:
        print(f"| {name} | {n} | {native:,} | {ours:,} | {1 - ours / native:.0%} |")
    n, native, ours, img = tot
    print(f"| **Total** | **{n}** | **{native:,}** | **{ours:,}** | **{1 - ours / native:.0%}** |")
    print(f"\nPer page: raw PDF ~{native // n:,} tokens (of which page image ~{img // n:,}), "
          f"Markdown ~{ours // n:,} tokens.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
