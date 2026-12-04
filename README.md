<p align="center">
  <img src="assets/banner.svg" alt="less-tokens-pdf-reader: PDF to clean Markdown for Claude and other LLMs, with half the tokens" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ookkshirsagar/less-tokens-pdf-reader/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/ookkshirsagar/less-tokens-pdf-reader/tests.yml?branch=main&style=flat-square&label=tests"></a>
  <a href="https://github.com/ookkshirsagar/less-tokens-pdf-reader/releases"><img alt="Release" src="https://img.shields.io/github/v/release/ookkshirsagar/less-tokens-pdf-reader?style=flat-square&color=2563eb"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2563eb?style=flat-square"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-2563eb?style=flat-square&logo=python&logoColor=white">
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
      ~2,670 tokens per page<br>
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

Measured on **95 robotics research papers (1,270 pages)**: journal and conference papers
from IEEE, Elsevier, Frontiers, arXiv and others, with two-column layouts, tables,
equations, figures and some scanned pages.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/tokens-dark.svg">
  <img alt="Tokens per page: raw PDF about 2,669 (1,136 text plus 1,533 page image) versus about 1,179 as Markdown, 56% fewer" src="assets/tokens-light.svg" width="100%">
</picture>

| | Raw PDF read by Claude | less-tokens-pdf-reader |
|---|---:|---:|
| Tokens, all 95 papers | ~3,390,000 | **~1,498,000** |
| Tokens per page | ~2,669 | **~1,179** |
| Saved, all papers together | | **55.8%** |
| Saved per paper | | median **54%**, range 41% to 74% |

The saving is mostly the page image that Claude receives with every PDF page. Text-dense
pages save a little less and figure-heavy pages save more, because Markdown keeps only the
text. Figures are not included in the output; see the [FAQ](#faq).

<sub>Token counts are estimates: text at ~4 characters per token; page images by Anthropic's published
formula (width × height / 750, after resizing to a 1568 px long edge and ~1.15 MP). For exact
counts on your own PDFs, run <code>benchmark.py --exact</code>, which uses Anthropic's
token-counting API.</sub>

### Conversion speed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/speed-dark.svg">
  <img alt="Conversion time for 96 PDF files: full OCR 175.1 s vs 151.5 s one at a time, and 73.6 s vs 54.0 s four at a time" src="assets/speed-light.svg" width="100%">
</picture>

Only 27 of 1,294 pages needed OCR (scans and image-only pages), so skipping OCR on everything else
saves 13 to 27% of the time compared with LiteParse's default settings, and it also keeps
OCR'd axis labels and other figure noise out of the text. A second run over unchanged files
takes **0.04 s**, because finished files are skipped. Timed on a 32-core Linux desktop.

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

<details>
<summary><b>Using Codex, Gemini CLI, Cursor, GitHub Copilot or another agent?</b></summary>

The skill follows the open [Agent Skills](https://agentskills.io) format, so it works in any
agent that reads `SKILL.md` files. The quickest way is the [`skills`](https://skills.sh) installer,
which detects your agents and asks where to install (Node.js 22.20+):

```bash
npx skills add ookkshirsagar/less-tokens-pdf-reader
```

Or copy the folder by hand to your agent's skills directory (all users: global path):

| Agent | Global skills folder | Per-project folder |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenAI Codex | `~/.agents/skills/` | `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `.agents/skills/` |
| Cursor | `~/.cursor/skills/` | `.agents/skills/` |
| GitHub Copilot | `~/.copilot/skills/` | `.agents/skills/` |

```bash
git clone https://github.com/ookkshirsagar/less-tokens-pdf-reader
cp -r less-tokens-pdf-reader/skills/less-tokens-pdf-reader ~/.agents/skills/   # e.g. Codex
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

<p align="center">
  <img src="assets/how-it-works.gif" width="100%" alt="Animation: each PDF page is checked; pages with a text layer are converted directly, only the scanned page goes through OCR, and all pages are merged into one Markdown file that uses 56% fewer tokens per page.">
</p>

1. **Check** every page with `lit is-complex`.
2. **Convert** pages that have a text layer directly; send only scanned or garbled pages to OCR.
3. **Merge** the pages back in order, clean up layout debris and add a YAML header.
4. **Read** the compact `.md` instead of the PDF.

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
├── claude-directory/        code-free edition for Anthropic's plugin directory
├── skills/less-tokens-pdf-reader/
│   ├── SKILL.md             instructions the agent follows
│   └── scripts/
│       ├── convert.py       the converter (standard library only)
│       └── benchmark.py     token savings, estimated or exact
├── tests/                   pytest suite, generates its own PDFs
├── evals/                   skill trigger evals (claude plugin eval format)
├── assets/                  README images
├── CHANGELOG.md
├── CONTRIBUTING.md
├── CITATION.cff
├── llms.txt                 summary for AI crawlers
├── LICENSE                  MIT
└── NOTICE                   third-party credits
```

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest                      # unit and end-to-end tests
python3 evals/run_local.py            # does the skill trigger? (runs Claude Code, uses tokens)
```

Tests run on Linux, macOS and Windows for every push. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Citing

If you use this tool in research, GitHub's **Cite this repository** button (from
[CITATION.cff](CITATION.cff)) gives APA and BibTeX entries.

## Credits

Built on [**LiteParse**](https://github.com/run-llama/liteparse) by LlamaIndex (Apache-2.0),
used as an installed dependency. Optional fallback: Poppler `pdftotext`. See [NOTICE](NOTICE).

## License

[MIT](LICENSE). Free for personal and commercial use.

<p align="center"><sub>If this saved you tokens, a ⭐ helps others find it.</sub></p>
