"""Fast unit tests: no PDFs, no external programs."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import benchmark
import convert


# ---------------------------------------------------------------- cleaning

def test_long_bold_debris_is_removed_short_emphasis_kept():
    md = "**" + "word " * 20 + "end** and *short* stays"
    out = convert.clean_page(md, keep_links=False)
    assert not out.startswith("**")
    assert "*short*" in out


def test_bold_italic_is_always_removed():
    assert convert.clean_page("***Abstract-Short*** text", False) == "Abstract-Short text"


def test_links_are_reduced_to_text_unless_kept():
    md = "See [Jane Doe](https://example.org/people/1) here"
    assert convert.clean_page(md, False) == "See Jane Doe here"
    assert "https://example.org" in convert.clean_page(md, True)


def test_image_placeholders_removed():
    assert convert.clean_page("before\n![](img_p3_1.png)\nafter", False) == "before\nafter"


def test_promoted_paragraph_heading_is_demoted():
    md = "### Abstract- Bin picking is hard"
    assert convert.clean_page(md, False) == "Abstract- Bin picking is hard"
    assert convert.clean_page("## 2. Methods", False) == "## 2. Methods"


def test_broken_paragraph_is_rejoined_but_sentences_are_not():
    assert convert.clean_page("the robot can\n\nlearn to push", False) == "the robot can learn to push"
    assert convert.clean_page("It works.\n\nnext part", False) == "It works.\n\nnext part"


def test_compound_hyphen_at_line_end_is_kept():
    assert "hand-object-\nenvironment" in convert.clean_page("hand-object-\nenvironment", False)


# ---------------------------------------------------------------- metadata

def test_detect_meta_finds_title_doi_arxiv():
    pages = ["# A Real Paper Title Here\n\nIEEE stuff\n\ndoi: 10.3389/frobt.2019.00135*\n\narXiv:2403.00049v2"]
    meta = convert.detect_meta(pages, Path("x.pdf"))
    assert meta["title"] == "A Real Paper Title Here"
    assert meta["doi"] == "10.3389/frobt.2019.00135"
    assert meta["arxiv"] == "2403.00049v2"


def test_detect_meta_falls_back_to_file_name():
    assert convert.detect_meta(["short"], Path("my_paper_name.pdf"))["title"] == "my paper name"


def test_yaml_line_quotes_strings():
    assert convert.yaml_line("title", 'Say "hi": now') == 'title: "Say \\"hi\\": now"'
    assert convert.yaml_line("ocr_pages", [1, 3]) == "ocr_pages: [1, 3]"


# ---------------------------------------------------------------- collecting files

def test_collect_keeps_subfolders_so_same_names_do_not_collide(tmp_path):
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "paper.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "TOP.PDF").write_bytes(b"%PDF-1.4")
    (tmp_path / "notes.txt").write_text("x")

    rels = sorted(rel.as_posix() for _, rel in convert.collect([str(tmp_path)], recursive=True))
    assert rels == ["TOP.md", "a/paper.md", "b/paper.md"]
    assert [r.as_posix() for _, r in convert.collect([str(tmp_path)], recursive=False)] == ["TOP.md"]


def test_collect_renames_same_named_file_arguments(tmp_path):
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "paper.pdf").write_bytes(b"%PDF-1.4")
    rels = [r.as_posix() for _, r in convert.collect([str(tmp_path / "a/paper.pdf"), str(tmp_path / "b/paper.pdf")], False)]
    assert rels == ["paper.md", "paper-2.md"]


# ---------------------------------------------------------------- OCR triage

def _fake_is_complex(pages):
    return "[liteparse] extract: 1ms\n" + json.dumps(pages, indent=2) + "\nCOMPLEX\n"


def test_triage_ocrs_only_scans_and_garbled_pages(monkeypatch):
    pages = [
        {"page_number": 1, "needs_ocr": False, "text_length": 5000},
        {"page_number": 2, "needs_ocr": True, "text_length": 3000, "largest_image_coverage": 0.4},  # figure
        {"page_number": 3, "needs_ocr": True, "text_length": 0, "full_page_image": True},           # scan
        {"page_number": 4, "needs_ocr": True, "text_length": 120, "largest_image_coverage": 0.0},  # sparse text
        {"page_number": 5, "needs_ocr": True, "text_length": 4000, "is_garbled": True},             # garbled
    ]
    monkeypatch.setattr(convert, "run", lambda cmd, check=True: _fake_is_complex(pages))
    assert convert.triage("lit", Path("x.pdf"), min_chars=200) == (5, [3, 5])


# ---------------------------------------------------------------- benchmark

def test_page_image_tokens_for_us_letter_and_a4():
    assert benchmark.page_image_tokens(612, 792) == 1533
    assert 1500 < benchmark.page_image_tokens(595, 842) < 1540


def test_exact_counter_sends_pdf_as_document_and_markdown_as_text(tmp_path):
    sent = []

    def count_tokens(model, messages):
        sent.append((model, messages[0]["content"][0]["type"]))
        return SimpleNamespace(input_tokens=42)

    counter = benchmark.ExactCounter.__new__(benchmark.ExactCounter)
    counter.model = "claude-opus-5-5"
    counter.client = SimpleNamespace(messages=SimpleNamespace(count_tokens=count_tokens))
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 tiny")

    assert counter.pdf(pdf) == 42 and counter.text("# md") == 42
    assert sent == [("claude-opus-5-5", "document"), ("claude-opus-5-5", "text")]
