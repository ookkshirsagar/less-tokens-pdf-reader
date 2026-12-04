#!/usr/bin/env python3
"""less-tokens-pdf-reader: convert PDFs to compact, clean Markdown for LLMs.

Pipeline per PDF:
  1. Triage every page with `lit is-complex` (LiteParse).
  2. Convert all pages from the PDF's own text layer (`lit parse --no-ocr`), fast.
  3. Re-run only the pages that have no usable text (scanned, garbled, near-empty)
     through OCR, and splice them back in.
  4. Clean the Markdown (formatting debris, link URLs, image placeholders,
     broken paragraphs) and add a small YAML header (title, pages, DOI, arXiv).

Falls back to Poppler's `pdftotext` when LiteParse is not installed.
Standard library only; LiteParse and Poppler are called as external programs.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.1.0"
PAGE_SEP = re.compile(r"\n?^-{5,}[ \t]*$\n?", re.M)


# ---------------------------------------------------------------- tools

def find_lit(explicit: str | None) -> str | None:
    """Locate the LiteParse CLI. Another program called `lit` (LLVM's) is rejected."""
    for cand in (explicit, os.environ.get("LIT_BIN"), shutil.which("lit")):
        if not cand:
            continue
        try:
            out = subprocess.run([cand, "--help"], capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if "is-complex" in out:
            return cand
    return None


def run(cmd: list[str], check: bool = True, timeout: int = 900) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{Path(cmd[0]).name} {cmd[1]} failed: {r.stderr.strip()[-400:]}")
    return r.stdout


# ---------------------------------------------------------------- triage + parse

def triage(lit: str, pdf: Path, min_chars: int) -> tuple[int, list[int]]:
    """Return (page count, pages that need OCR).

    LiteParse flags any page with an embedded figure as needing OCR; OCR on those
    mostly adds axis-label noise. We only OCR pages whose text layer is garbled, or
    that are a scan: an image covering much of the page with little or no text.
    """
    out = run([lit, "is-complex", str(pdf)], check=False)  # exits 1 for "complex"
    m = re.search(r"^\[\s*$", out, re.M)
    if not m:
        raise RuntimeError("could not read `lit is-complex` output")
    pages = json.loads(out[m.start(): out.rindex("]") + 1])
    ocr = [
        p["page_number"]
        for p in pages
        if p.get("needs_ocr")
        and (
            p.get("is_garbled")
            or (
                (p.get("full_page_image") or p.get("largest_image_coverage", 0) >= 0.3)
                and p.get("text_length", 0) < min_chars
            )
        )
    ]
    return len(pages), ocr


def lit_markdown(lit: str, pdf: Path, ocr: bool, pages: list[int] | None = None) -> list[str]:
    cmd = [lit, "parse", "--format", "markdown", "-q", "--image-mode", "off"]
    if not ocr:
        cmd.append("--no-ocr")
    if pages:
        cmd += ["--target-pages", ",".join(map(str, pages))]
    return PAGE_SEP.split(run(cmd + [str(pdf)]))


def convert_with_lit(lit: str, pdf: Path, min_chars: int, ocr_mode: str) -> tuple[list[str], list[int], str]:
    n, ocr_pages = triage(lit, pdf, min_chars)
    if ocr_mode == "never":
        ocr_pages = []
    elif ocr_mode == "always":
        ocr_pages = list(range(1, n + 1))

    if len(ocr_pages) == n:
        return lit_markdown(lit, pdf, ocr=True), ocr_pages, "liteparse+ocr"

    parts = lit_markdown(lit, pdf, ocr=False)
    if len(parts) != n:  # page split mismatch: keep the text, lose page markers
        parts = ["\n\n".join(parts)]
    if ocr_pages:
        ocr_parts = lit_markdown(lit, pdf, ocr=True, pages=ocr_pages)
        if len(parts) == n and len(ocr_parts) == len(ocr_pages):
            for page, text in zip(ocr_pages, ocr_parts):
                parts[page - 1] = text
        else:  # cannot splice safely: OCR the whole document instead
            parts = lit_markdown(lit, pdf, ocr=True)
    return parts, ocr_pages, "liteparse" + ("+ocr" if ocr_pages else "")


def convert_with_pdftotext(pdf: Path) -> tuple[list[str], list[int], str]:
    if not shutil.which("pdftotext"):
        raise RuntimeError("neither LiteParse (`pip install liteparse`) nor pdftotext (poppler) is installed")
    text = run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"])
    parts = text.split("\f")
    if parts and not parts[-1].strip():
        parts.pop()
    return parts, [], "pdftotext"


# ---------------------------------------------------------------- cleaning

_EMPH = re.compile(r"(?<!\*)(\*{1,3})(?=\S)([^*\n]+?)(?<=\S)\1(?!\*)")
_LINK = re.compile(r"\[([^\]\n]+)\]\((?:https?|mailto|ftp):[^)\s]*\)")
_IMG = re.compile(r"!\[[^\]\n]*\]\([^)\n]*\)[ \t]*\n?")
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+)$", re.M)


def clean_page(md: str, keep_links: bool) -> str:
    md = md.replace("\r\n", "\n")
    md = _IMG.sub("", md)
    if not keep_links:
        md = _LINK.sub(r"\1", md)
    # Bold-italic and bold/italic spanning whole sentences is layout debris
    # (abstracts, keywords); short emphasis is kept.
    md = _EMPH.sub(lambda m: m.group(2) if len(m.group(1)) == 3 or len(m.group(2)) > 60 else m.group(0), md)
    # A "heading" longer than a sentence is a paragraph the parser promoted.
    md = _HEADING.sub(lambda m: m.group(2) if len(m.group(2)) > 120 or m.group(2).lower().startswith("abstract") else m.group(0), md)
    md = re.sub(r"[ \t]+$", "", md, flags=re.M)
    # Re-join a paragraph split mid-sentence by a blank line.
    md = re.sub(r"([a-z,;])\n\n(?=[a-z])", r"\1 ", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


def detect_meta(pages: list[str], pdf: Path) -> dict:
    head = "\n".join(pages[:2])
    title = None
    for line in pages[0].splitlines() if pages else []:
        line = line.strip().lstrip("#").strip()
        if len(line) > 15 and not re.match(r"^(\d{4} |IEEE|Proceedings|arXiv|Received|ORIGINAL|doi|http)", line, re.I):
            title = line
            break
    meta: dict = {"title": title or pdf.stem.replace("_", " "), "source": pdf.name}
    doi = re.search(r"\b10\.\d{4,9}/[^\s\"<>\]\[)(,;]+", head)
    if doi:
        meta["doi"] = doi.group(0).rstrip(".*'")
    arx = re.search(r"arXiv:\s?(\d{4}\.\d{4,5}(?:v\d+)?)", head, re.I)
    if arx:
        meta["arxiv"] = arx.group(1)
    return meta


def yaml_line(key: str, val) -> str:
    if isinstance(val, list):
        return f"{key}: [{', '.join(map(str, val))}]"
    if isinstance(val, str):
        return f"{key}: {json.dumps(val, ensure_ascii=False)}"
    return f"{key}: {val}"


# ---------------------------------------------------------------- one file

def convert_one(pdf: Path, out: Path, args, lit: str | None) -> dict:
    t0 = time.perf_counter()
    if lit:
        raw, ocr_pages, engine = convert_with_lit(lit, pdf, args.ocr_min_chars, args.ocr)
    else:
        raw, ocr_pages, engine = convert_with_pdftotext(pdf)
    pages = [clean_page(p, args.keep_links) for p in raw]

    meta = detect_meta(pages, pdf)
    meta.update(pages=len(raw), ocr_pages=ocr_pages, converter=f"less-tokens-pdf-reader {VERSION} ({engine})")
    header = "---\n" + "\n".join(yaml_line(k, v) for k, v in meta.items()) + "\n---\n\n"

    if args.no_page_markers or len(pages) == 1:
        body = "\n\n".join(p for p in pages if p)
    else:
        body = "\n\n".join(f"<!-- page {i} -->\n{p}".rstrip() for i, p in enumerate(pages, 1))
    text = header + body + "\n"

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return {
        "file": pdf.name, "pages": len(raw), "ocr_pages": len(ocr_pages), "engine": engine,
        "words": len(body.split()), "tokens_est": round(len(text) / 4), "seconds": round(time.perf_counter() - t0, 2),
    }


# ---------------------------------------------------------------- CLI

def collect(inputs: list[str], recursive: bool) -> list[tuple[Path, Path]]:
    """Return (pdf, output path relative to the output folder).

    PDFs found inside a folder keep their subfolder path, so two papers with the
    same file name in different subfolders never overwrite each other.
    """
    found: dict[Path, Path] = {}
    for item in inputs:
        p = Path(item).expanduser()
        if p.is_dir():
            pattern = "**/*" if recursive else "*"
            for f in sorted(p.glob(pattern)):
                if f.is_file() and f.suffix.lower() == ".pdf":
                    found.setdefault(f.resolve(), f.relative_to(p).with_suffix(".md"))
        elif p.is_file():
            found.setdefault(p.resolve(), Path(p.stem + ".md"))
        else:
            print(f"skip (not found): {item}", file=sys.stderr)
    used: set[Path] = set()
    jobs = []
    for pdf, rel in found.items():
        base, n = rel, 2
        while rel in used:  # same name from two separate file arguments
            rel = base.with_name(f"{base.stem}-{n}.md")
            n += 1
        used.add(rel)
        jobs.append((pdf, rel))
    return jobs


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert PDFs to compact Markdown for Claude and other LLMs.")
    ap.add_argument("inputs", nargs="+", help="PDF files and/or folders")
    ap.add_argument("-o", "--out", required=True, help="output folder for .md files")
    ap.add_argument("-r", "--recursive", action="store_true", help="search folders recursively")
    ap.add_argument("-j", "--workers", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 4)),
                    help="PDFs converted in parallel (default: CPU-based, max 4)")
    ap.add_argument("--ocr", choices=["auto", "never", "always"], default="auto",
                    help="auto: OCR only pages without a usable text layer (default)")
    ap.add_argument("--ocr-min-chars", type=int, default=200,
                    help="a page with less text than this is treated as scanned (default 200)")
    ap.add_argument("--keep-links", action="store_true", help="keep [text](url) links (default: text only)")
    ap.add_argument("--no-page-markers", action="store_true", help="omit <!-- page N --> markers")
    ap.add_argument("-f", "--force", action="store_true", help="reconvert even if the .md is up to date")
    ap.add_argument("--lit", help="path to the LiteParse `lit` binary (default: $LIT_BIN or PATH)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()

    lit = find_lit(args.lit)
    if not lit:
        print("note: LiteParse not found, falling back to pdftotext (plain text, no OCR)", file=sys.stderr)

    out_dir = Path(args.out).expanduser()
    jobs, report = [], []
    for pdf, rel in collect(args.inputs, args.recursive):
        out = out_dir / rel
        if not args.force and out.exists() and out.stat().st_mtime >= pdf.stat().st_mtime:
            report.append({"file": str(rel.with_suffix(".pdf")), "skipped": "up to date"})
            continue
        jobs.append((pdf, out, rel))

    failed = 0
    with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(convert_one, pdf, out, args, lit): rel for pdf, out, rel in jobs}
        for fut in cf.as_completed(futs):
            name = str(futs[fut].with_suffix(".pdf"))
            try:
                report.append({**fut.result(), "file": name})
            except Exception as e:  # report and keep going
                failed += 1
                report.append({"file": name, "error": str(e)})

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for r in sorted(report, key=lambda r: r["file"]):
            if "error" in r:
                print(f"FAIL  {r['file']}: {r['error']}")
            elif "skipped" in r:
                print(f"skip  {r['file']} ({r['skipped']})")
            else:
                print(f"ok    {r['file']}: {r['pages']} pages, {r['ocr_pages']} OCR, "
                      f"{r['words']} words, ~{r['tokens_est']} tokens, {r['seconds']}s [{r['engine']}]")
        print(f"\n{len(report) - failed} done, {failed} failed -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
