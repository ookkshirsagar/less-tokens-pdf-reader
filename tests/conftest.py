"""Shared fixtures: small PDFs generated at test time (no third-party documents)."""

from __future__ import annotations

import shutil
import sys
import zlib
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "less-tokens-pdf-reader" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import convert  # noqa: E402

PAGES = [
    ["A Study of Example Documents", "",
     "Abstract. This synthetic paper tests the converter end to end.",
     "It has a title, an abstract and a DOI: 10.1234/example.5678.",
     "The quick brown fox jumps over the lazy dog, again and again."],
    ["1. Introduction", "",
     "Converting PDF files to Markdown saves tokens for language models.",
     "This second page checks that page markers stay in order."],
]


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_text_pdf(path: Path, pages: list[list[str]] = PAGES) -> Path:
    """Write a minimal, valid PDF with a real text layer (Helvetica, US Letter)."""
    objs: list[bytes] = []
    n_pages = len(pages)
    page_ids = [3 + 2 * i for i in range(n_pages)]
    font_id = 3 + 2 * n_pages
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    for i, lines in enumerate(pages):
        ops = ["BT", "/F1 12 Tf", "16 TL", "72 720 Td"]
        for j, line in enumerate(lines):
            size = 20 if j == 0 else 12
            ops += [f"/F1 {size} Tf", f"({_escape(line)}) Tj", "T*"]
        ops.append("ET")
        stream = zlib.compress("\n".join(ops).encode("latin-1"))
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {page_ids[i] + 1} 0 R >>".encode())
        objs.append(f"<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n".encode() + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))
    return path


def write_scanned_pdf(path: Path, text: str = "SCANNED PAGE HELLO WORLD") -> Path:
    """Write a one-page PDF that is only an image of text (no text layer)."""
    PIL = pytest.importorskip("PIL")
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("L", (1275, 1650), 255)  # US Letter at 150 dpi
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=56)
    except TypeError:  # Pillow < 10.1
        pytest.skip("Pillow too old to draw large text")
    for i in range(6):
        draw.text((120, 200 + i * 120), text, fill=0, font=font)
    img.save(path, "PDF", resolution=150)
    return path


@pytest.fixture
def text_pdf(tmp_path: Path) -> Path:
    return write_text_pdf(tmp_path / "sample.pdf")


@pytest.fixture
def lit() -> str:
    found = convert.find_lit(None)
    if not found:
        pytest.skip("LiteParse not installed")
    return found


@pytest.fixture
def has_pdftotext() -> None:
    if not shutil.which("pdftotext"):
        pytest.skip("pdftotext not installed")
