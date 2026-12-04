"""End-to-end tests: run the CLI on generated PDFs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SCRIPTS, write_scanned_pdf, write_text_pdf

CONVERT = SCRIPTS / "convert.py"
BENCHMARK = SCRIPTS / "benchmark.py"


def run_cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(CONVERT), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)


def test_converts_text_pdf_with_header_and_page_markers(lit, text_pdf, tmp_path):
    out = tmp_path / "out"
    r = run_cli(str(text_pdf), "-o", str(out), "--lit", lit, "--json")
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)[0]
    assert report["pages"] == 2 and report["ocr_pages"] == 0 and report["engine"] == "liteparse"

    md = (out / "sample.md").read_text(encoding="utf-8")
    assert md.startswith("---\ntitle: \"A Study of Example Documents\"")
    assert 'doi: "10.1234/example.5678"' in md
    assert md.index("<!-- page 1 -->") < md.index("Abstract") < md.index("<!-- page 2 -->") < md.index("Introduction")


def test_unchanged_files_are_skipped_and_force_redoes_them(lit, text_pdf, tmp_path):
    out = tmp_path / "out"
    assert run_cli(str(text_pdf), "-o", str(out), "--lit", lit).returncode == 0
    again = run_cli(str(text_pdf), "-o", str(out), "--lit", lit, "--json")
    assert json.loads(again.stdout)[0]["skipped"] == "up to date"
    forced = run_cli(str(text_pdf), "-o", str(out), "--lit", lit, "--json", "-f")
    assert "engine" in json.loads(forced.stdout)[0]


def test_only_the_scanned_page_is_ocrd(lit, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    text = write_text_pdf(tmp_path / "t.pdf")
    scan = write_scanned_pdf(tmp_path / "s.pdf")
    writer = pypdf.PdfWriter()
    for part in (text, scan):
        writer.append(str(part))
    mixed = tmp_path / "mixed.pdf"
    with open(mixed, "wb") as f:
        writer.write(f)

    out = tmp_path / "out"
    r = run_cli(str(mixed), "-o", str(out), "--lit", lit, "--json")
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)[0]
    assert report["pages"] == 3 and report["ocr_pages"] == 1

    md = (out / "mixed.md").read_text(encoding="utf-8")
    assert "ocr_pages: [3]" in md
    page3 = md.split("<!-- page 3 -->")[1].upper()
    # OCR engines differ (Tesseract in CI, OCRia-nano locally); both read these words.
    assert "SCANNE" in page3 and "PAGE" in page3


def test_pdftotext_fallback_without_liteparse(has_pdftotext, text_pdf, tmp_path):
    # PATH holds only pdftotext's own folder, so LiteParse cannot be found
    env = {**os.environ, "PATH": os.path.dirname(shutil.which("pdftotext")), "LIT_BIN": ""}
    r = run_cli(str(text_pdf), "-o", str(tmp_path / "out"), "--json", env=env)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)[0]["engine"] == "pdftotext"
    assert "Introduction" in (tmp_path / "out" / "sample.md").read_text(encoding="utf-8")


def test_benchmark_reports_savings(lit, text_pdf, tmp_path):
    out = tmp_path / "out"
    assert run_cli(str(text_pdf), "-o", str(out), "--lit", lit).returncode == 0
    r = subprocess.run([sys.executable, "-I", str(BENCHMARK), str(text_pdf.parent), str(out), "--lit", lit],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stderr
    assert "Saved overall:" in r.stdout and "| Paper 1 | 2 |" in r.stdout
