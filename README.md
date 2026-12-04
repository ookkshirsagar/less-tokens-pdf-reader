<p align="center">
  <img src="assets/banner.svg" alt="less-tokens-pdf-reader: PDF to clean Markdown for Claude and other LLMs, with half the tokens" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2563eb?style=flat-square"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-2563eb?style=flat-square&logo=python&logoColor=white">
  <img alt="Claude Code plugin" src="https://img.shields.io/badge/Claude_Code-plugin-d97757?style=flat-square">
  <img alt="Runs locally" src="https://img.shields.io/badge/runs-100%25_local-16a34a?style=flat-square">
  <img alt="No API key" src="https://img.shields.io/badge/API_key-not_needed-16a34a?style=flat-square">
</p>

<p align="center">
  <b>Convert PDFs to clean, compact Markdown so Claude reads them with about half the tokens.</b><br>
  A Claude Code skill and plugin that also works as a standalone CLI. OCR runs only on scanned pages.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#command-line">Command line</a> ·
  <a href="#faq">FAQ</a>
</p>

---

## Why

When Claude reads a PDF directly, every page is sent twice: once as extracted text and once
as a **page image**. On text-heavy documents such as papers, reports and manuals, the image
is mostly wasted context, at about 1,500 tokens per page.

**less-tokens-pdf-reader** converts the PDF first. Claude then reads only the text, headings,
tables and page numbers, so you can fit about **twice as many documents** in the same context
window and spend about half as much on input tokens.

<table>
  <tr>
    <th align="left">Without</th>
    <th align="left">With less-tokens-pdf-reader</th>
  </tr>
  <tr>
    <td valign="top">
      ~2,690 tokens per page<br>
      Page images in context<br>
      Scanned pages need manual OCR<br>
      Each PDF converted on every read
    </td>
    <td valign="top">
      <b>~1,180 tokens per page (56% fewer)</b><br>
      Text, headings, tables and page markers only<br>
      <b>OCR applied automatically to scanned pages only</b><br>
      <b>Converted once, then cached</b>
    </td>
  </tr>
</table>

## Benchmarks

Measured on 7 robotics research papers (71 pages) on one machine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/tokens-dark.svg">
  <img alt="Tokens per page: raw PDF about 2,690 (1,157 text plus 1,533 page image) versus about 1,180 as Markdown, 56% fewer" src="assets/tokens-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/speed-dark.svg">
  <img alt="Conversion time for 7 papers: 12.9 seconds with OCR on every flagged page versus 4.3 seconds" src="assets/speed-light.svg" width="100%">
</picture>

| | Raw PDF read by Claude | less-tokens-pdf-reader |
|---|---:|---:|
| Tokens, all 7 papers | ~191,000 | **~83,800** |
| Tokens per page | ~2,690 | **~1,180** |
| Conversion time, all 7 | n/a | **4.3 s** (12.9 s with OCR on every flagged page) |
| Re-run on unchanged files | n/a | **0.03 s** (skipped) |

<sub>Token counts are estimates: text at ~4 characters per token; page images by Anthropic's published
formula (width × height / 750, after resizing to a 1568 px long edge and ~1.15 MP). Run
<code>benchmark.py</code> to measure your own PDFs.</sub>

## Quick start

**1. Install the converter engine**

```bash
pip install liteparse
```

**2. Add the skill to Claude Code**

```text
/plugin marketplace add ookkshirsagar/less-tokens-pdf-reader
/plugin install less-tokens-pdf-reader@less-tokens-pdf-reader
```

<details>
<summary>Prefer a plain skill without the plugin system?</summary>

```bash
git clone https://github.com/ookkshirsagar/less-tokens-pdf-reader
cp -r less-tokens-pdf-reader/skills/less-tokens-pdf-reader ~/.claude/skills/
```

</details>

**3. Ask Claude about your PDFs**

```text
Summarize the papers in ~/papers and compare their methods.
```

Claude converts the PDFs, reads the Markdown and cites page numbers. You don't need to
do anything else.

## What you get

Each PDF becomes one `.md` file with a small metadata header and page markers:

```markdown
---
title: "An Example Paper Title"
source: "example-paper.pdf"
doi: "10.1234/example.5678"
pages: 8
ocr_pages: []
converter: "less-tokens-pdf-reader 0.1.0 (liteparse)"
---

<!-- page 1 -->
# An Example Paper Title

Abstract. The full text of the paper, with headings, lists and tables kept...

<!-- page 2 -->
## II. Related Work
...
```

## How it works

```mermaid
flowchart LR
    A[PDF] --> B{Triage<br>every page}
    B -->|has a text layer| C[Fast text extraction]
    B -->|scanned or garbled| D[OCR<br>only these pages]
    C --> E[Splice pages<br>in order]
    D --> E
    E --> F[Clean up<br>+ metadata header]
    F --> G[Compact .md]
```

| Step | What happens |
|---|---|
| **Triage** | Every page is checked for a usable text layer, using LiteParse's complexity analysis. |
| **Text first** | Pages with real text are converted straight from the PDF, in milliseconds per page. |
| **OCR only when needed** | Only scans (a large image with little or no text) and garbled pages are OCR'd. Figure pages are skipped, because OCR there mostly adds axis-label noise. |
| **Clean up** | Removes layout debris: sentence-long bold or italics, link URLs, image placeholders and paragraphs broken mid-sentence. |
| **Metadata** | Adds a YAML header with title, page count, OCR'd pages, DOI and arXiv ID, plus `<!-- page N -->` markers for citing pages. |
| **Batch and cache** | Converts several PDFs in parallel and skips any whose Markdown is already up to date. |

Without LiteParse installed, it falls back to Poppler's `pdftotext`, which gives plain text with no OCR.

## Command line

The converter works without Claude, so you can use it in scripts, RAG pipelines or with any other LLM.

```bash
python3 skills/less-tokens-pdf-reader/scripts/convert.py ~/papers -o ~/papers/md
```

```text
ok    paper-a.pdf: 8 pages, 0 OCR, 6747 words, ~10190 tokens, 0.81s [liteparse]
ok    paper-b.pdf: 13 pages, 0 OCR, 7638 words, ~11815 tokens, 4.26s [liteparse]
ok    scanned.pdf: 3 pages, 1 OCR, 2726 words, ~4332 tokens, 1.02s [liteparse+ocr]

3 done, 0 failed -> ~/papers/md
```

| Option | Effect |
|---|---|
| `-o DIR` | Output folder (required) |
| `-r` | Search folders recursively |
| `-j N` | Convert N PDFs in parallel |
| `--ocr auto\|never\|always` | OCR only scanned pages (default), never, or every page |
| `--ocr-min-chars N` | Text threshold below which an image page counts as scanned (default 200) |
| `-f` | Reconvert files that are already up to date |
| `--keep-links` | Keep `[text](url)` links |
| `--no-page-markers` | Leave out `<!-- page N -->` markers |
| `--json` | Print the report as JSON |
| `--lit PATH` | Path to the LiteParse binary (or set `LIT_BIN`) |

**Measure the savings on your own PDFs:**

```bash
python3 skills/less-tokens-pdf-reader/scripts/benchmark.py ~/papers ~/papers/md
```

## FAQ

<details>
<summary><b>How do I convert a PDF to Markdown for Claude?</b></summary>

Install the plugin and ask Claude to read the PDF. It converts the PDF automatically. Or run
`convert.py your.pdf -o out/` and give Claude the `.md` file.
</details>

<details>
<summary><b>How many tokens does a PDF page cost in Claude?</b></summary>

About 1,500 tokens for the page image plus the page's text. A dense paper page comes to roughly
2,500 to 3,000 tokens. As Markdown, the same page is about 1,000 to 1,300 tokens.
</details>

<details>
<summary><b>Does it work on scanned PDFs?</b></summary>

Yes. Pages without a text layer are detected and OCR'd automatically, using LiteParse with
OCRia-nano or Tesseract. Pages that already have text are never OCR'd.
</details>

<details>
<summary><b>What do I lose compared with reading the PDF?</b></summary>

Images, figures and the exact visual layout. When a question is about a figure, have Claude
look at that page of the original PDF. The skill tells Claude to do this.
</details>

<details>
<summary><b>Does it work with ChatGPT, Gemini or local LLMs?</b></summary>

Yes. The output is plain Markdown. Only the skill is specific to Claude, and the CLI works with any tool.
</details>

<details>
<summary><b>Is anything uploaded? Do I need an API key?</b></summary>

No. Everything runs locally, and no API key or account is needed.
</details>

## Project layout

```text
less-tokens-pdf-reader/
├── .claude-plugin/          plugin + marketplace manifests
├── skills/less-tokens-pdf-reader/
│   ├── SKILL.md             instructions Claude follows
│   └── scripts/
│       ├── convert.py       the converter (standard library only)
│       └── benchmark.py     token savings estimate
├── assets/                  README images
├── requirements.txt
├── LICENSE                  MIT
└── NOTICE                   third-party credits
```

## Credits

Built on [**LiteParse**](https://github.com/run-llama/liteparse) by LlamaIndex (Apache-2.0),
used as an installed dependency. Optional fallback: Poppler `pdftotext`. See [NOTICE](NOTICE).

## License

[MIT](LICENSE). Free for personal and commercial use.

<p align="center"><sub>If this saved you tokens, a ⭐ helps others find it.</sub></p>
