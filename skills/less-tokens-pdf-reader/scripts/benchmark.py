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

--exact replaces both estimates with real counts from Anthropic's token-counting
endpoint (free, rate-limited): the PDF is sent as a document block, the Markdown as
text, to the same model. Needs `pip install anthropic` and an API key
(ANTHROPIC_API_KEY or `ant auth login`). PDFs over 600 pages or ~23 MB are skipped.

Usage:
  benchmark.py PDF_DIR MD_DIR [--summary] [--names] [--json FILE] [--lit PATH]
PDF_DIR is searched recursively; identical files stored twice are counted once.
By default papers are listed as "Paper 1..N" so the table can be shared publicly.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert import find_lit  # noqa: E402

MAX_EDGE, MAX_PIXELS, PX_PER_TOKEN, CHARS_PER_TOKEN = 1568, 1_150_000, 750, 4


MAX_PDF_BYTES = 23 * 1024 * 1024  # 32 MB request limit after base64 (+33%)


class ExactCounter:
    """Exact token counts via the Anthropic SDK's messages.count_tokens."""

    def __init__(self, model: str):
        try:
            import anthropic
        except ImportError:
            sys.exit("--exact needs the Anthropic SDK: pip install anthropic")
        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model = model

    def _count(self, content) -> int:
        return self.client.messages.count_tokens(
            model=self.model, messages=[{"role": "user", "content": content}]
        ).input_tokens

    def pdf(self, path: Path) -> int:
        data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
        return self._count([{"type": "document",
                             "source": {"type": "base64", "media_type": "application/pdf", "data": data}}])

    def text(self, text: str) -> int:
        return self._count([{"type": "text", "text": text}])

    def describe(self, err: Exception) -> str:
        a = self.anthropic
        if isinstance(err, a.AuthenticationError):
            sys.exit("--exact: no valid Anthropic credentials (set ANTHROPIC_API_KEY or run `ant auth login`)")
        if isinstance(err, a.BadRequestError):
            return f"rejected by the API: {err.message}"
        if isinstance(err, a.RateLimitError):
            return "rate limited after retries"
        if isinstance(err, a.APIStatusError):
            return f"API error {err.status_code}"
        if isinstance(err, a.APIConnectionError):
            return "could not reach the API"
        raise err


def page_image_tokens(w_pt: float, h_pt: float) -> int:
    scale = MAX_EDGE / max(w_pt, h_pt)
    w, h = w_pt * scale, h_pt * scale
    if w * h > MAX_PIXELS:
        s = math.sqrt(MAX_PIXELS / (w * h))
        w, h = w * s, h * s
    return round(w * h / PX_PER_TOKEN)


def native_tokens(lit: str, pdf: Path) -> tuple[int, int, int]:
    out = subprocess.run([lit, "parse", "--format", "json", "-q", "--no-ocr", str(pdf)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    pages = json.loads(out)["pages"]
    text = sum(len(" ".join(p.get("text", "").split())) for p in pages)  # whitespace-collapsed
    image = sum(page_image_tokens(p["width"], p["height"]) for p in pages)
    return len(pages), round(text / CHARS_PER_TOKEN), image


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pdf_dir")
    ap.add_argument("md_dir", help="output folder used with convert.py (same subfolder layout)")
    ap.add_argument("--names", action="store_true", help="show file names instead of Paper 1..N")
    ap.add_argument("--summary", action="store_true", help="print only the summary, not one row per PDF")
    ap.add_argument("--json", help="also write per-PDF results to this JSON file")
    ap.add_argument("--exact", action="store_true",
                    help="exact counts from Anthropic's token-counting API instead of estimates")
    ap.add_argument("--model", default="claude-opus-5-5", help="model for --exact (default claude-opus-5-5)")
    ap.add_argument("--lit", help="path to the LiteParse `lit` binary")
    args = ap.parse_args()
    exact = ExactCounter(args.model) if args.exact else None

    lit = find_lit(args.lit)
    if not lit:
        sys.exit("LiteParse (`pip install liteparse`) is needed for the benchmark")

    root, md_root = Path(args.pdf_dir), Path(args.md_dir)
    seen: set[str] = set()
    rows, dupes = [], 0
    for pdf in sorted(f for f in root.rglob("*") if f.is_file() and f.suffix.lower() == ".pdf"):
        digest = hashlib.sha1(pdf.read_bytes()).hexdigest()
        if digest in seen:  # the same file stored twice: count it once
            dupes += 1
            continue
        seen.add(digest)
        md = md_root / pdf.relative_to(root).with_suffix(".md")
        if not md.exists():
            print(f"skip {pdf.relative_to(root)}: not converted", file=sys.stderr)
            continue
        n, txt, img = native_tokens(lit, pdf)
        md_text = md.read_text(encoding="utf-8")
        ours = round(len(md_text) / CHARS_PER_TOKEN)
        if exact:
            if pdf.stat().st_size > MAX_PDF_BYTES or n > 600:
                print(f"skip {pdf.relative_to(root)}: too large for one API request", file=sys.stderr)
                continue
            try:
                native_exact, ours = exact.pdf(pdf), exact.text(md_text)
            except Exception as e:
                print(f"skip {pdf.relative_to(root)}: {exact.describe(e)}", file=sys.stderr)
                continue
            # keep the estimated text/image split, scaled to the exact total
            k = native_exact / max(1, txt + img)
            txt, img = round(txt * k), native_exact - round(txt * k)
        name = str(pdf.relative_to(root)) if args.names else f"Paper {len(rows) + 1}"
        rows.append({"name": name, "pages": n, "native": txt + img, "text": txt, "image": img, "markdown": ours})

    if not rows:
        sys.exit("no PDF/.md pairs found")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1))

    kind = f"exact, {args.model}" if exact else "est."
    if not args.summary:
        print(f"| PDF | Pages | Raw PDF to Claude ({kind}) | Markdown | Saved |")
        print("|---|---:|---:|---:|---:|")
        for r in rows:
            print(f"| {r['name']} | {r['pages']} | {r['native']:,} | {r['markdown']:,} | {1 - r['markdown'] / r['native']:.0%} |")
        print()

    pages = sum(r["pages"] for r in rows)
    native = sum(r["native"] for r in rows)
    ours = sum(r["markdown"] for r in rows)
    image = sum(r["image"] for r in rows)
    text = sum(r["text"] for r in rows)
    saved = sorted(1 - r["markdown"] / r["native"] for r in rows)
    print(f"PDFs: {len(rows)} ({dupes} duplicate files skipped), pages: {pages:,}")
    print(f"Counts: {kind}")
    print(f"Tokens, raw PDF:        {native:,}  (text ~{text:,} + page images ~{image:,})")
    print(f"Tokens, Markdown:       {ours:,}")
    print(f"Saved overall: {1 - ours / native:.1%}")
    print(f"Saved per PDF: median {statistics.median(saved):.0%}, "
          f"range {saved[0]:.0%} to {saved[-1]:.0%}, "
          f"10th-90th percentile {saved[len(saved) // 10]:.0%} to {saved[(len(saved) * 9) // 10]:.0%}")
    print(f"Per page: raw PDF ~{native // pages:,} (text ~{text // pages:,}, image ~{image // pages:,}), "
          f"Markdown ~{ours // pages:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
