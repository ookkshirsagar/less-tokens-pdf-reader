# less-tokens-pdf-reader: PDF to Markdown for Claude, using ~56% fewer tokens

**Convert PDFs to clean, compact Markdown so Claude (or any LLM) reads them with about
half the tokens.** A Claude Code skill and plugin, plus a standalone command-line tool.
OCR runs only on scanned pages, so it is fast.

When Claude reads a PDF directly, every page is sent as extracted text **and** as a page
image. For text-heavy documents such as research papers, the image is mostly wasted
context. This tool keeps the text, headings, tables and page numbers and drops the rest.

## Results

Seven robotics research papers (71 pages), on a 32-core Linux desktop:

| | Raw PDF to Claude (est.) | less-tokens-pdf-reader |
|---|---:|---:|
| Tokens, all 7 papers | ~191,000 | ~83,800 (**56% fewer**) |
| Tokens per page | ~2,690 | ~1,180 |
| Conversion time, all 7 | n/a | **4.3 s** (vs 12.9 s with OCR on every flagged page) |
| Re-run on unchanged files | n/a | 0.03 s (skipped) |

Token counts are estimates: text at ~4 characters per token, page images by Anthropic's
published formula (width × height / 750 after resizing). Run
`scripts/benchmark.py` on your own PDFs to see your numbers.

## How it works

1. **Triage each page** with LiteParse's complexity check.
2. **Text layer first:** every page is converted from the PDF's own text, which takes
   milliseconds per page.
3. **OCR only when needed:** pages that are scans (a large image with little or no text)
   or garbled go through OCR and are spliced back in. Figure pages are not OCR'd, because
   that mostly adds axis-label noise.
4. **Clean up:** removes layout debris (sentence-long bold or italics, link URLs, image
   placeholders, paragraphs broken mid-sentence) and adds a YAML header with title, page
   count, DOI and arXiv ID, plus `<!-- page N -->` markers for citing pages.
5. **Batch and cache:** converts several PDFs in parallel and skips ones already done.

Without LiteParse it falls back to Poppler's `pdftotext`.

## Install

You need Python 3.9+ and LiteParse:

```bash
pip install liteparse
```

**As a Claude Code plugin:**

```
/plugin marketplace add ookkshirsagar/less-tokens-pdf-reader
/plugin install less-tokens-pdf-reader@less-tokens-pdf-reader
```

**As a plain skill:** copy `skills/less-tokens-pdf-reader/` into `~/.claude/skills/`.

Then just ask Claude, for example: *"Summarize the PDFs in ~/papers"*. Claude converts them
first and reads the Markdown.

## Use it from the command line

```bash
python3 skills/less-tokens-pdf-reader/scripts/convert.py ~/papers -o ~/papers/md
```

| Option | Effect |
|---|---|
| `-r` | Search folders recursively |
| `-j N` | Convert N PDFs in parallel |
| `--ocr auto\|never\|always` | OCR only scans (default), never, or every page |
| `-f` | Reconvert files that are already up to date |
| `--keep-links` | Keep `[text](url)` links |
| `--no-page-markers` | Leave out `<!-- page N -->` |
| `--json` | Print the report as JSON |

Measure the savings on your own files:

```bash
python3 skills/less-tokens-pdf-reader/scripts/benchmark.py ~/papers ~/papers/md
```

## FAQ

**How do I convert a PDF to Markdown for Claude?**
Install this plugin and ask Claude to read the PDF, or run `convert.py your.pdf -o out/`
and give Claude the `.md` file.

**How many tokens does a PDF page cost in Claude?**
Roughly 1,500 tokens for the page image plus the page's text, about 2,500 to 3,000 tokens for
a dense paper page. As Markdown the same page is about 1,000 to 1,300 tokens.

**Does it work on scanned PDFs?**
Yes. Pages without a text layer are OCR'd automatically (LiteParse with OCRia-nano or
Tesseract).

**What do I lose?**
Images, figures and exact visual layout. When a question is about a figure, read that page
of the original PDF.

**Does it work with ChatGPT, Gemini or local LLMs?**
Yes. The output is plain Markdown. Only the skill part is specific to Claude.

**Is it free?**
Yes, MIT licensed. Everything runs locally and no API key is needed.

## Credits

Built on [LiteParse](https://github.com/run-llama/liteparse) by LlamaIndex (Apache-2.0),
used as an installed dependency. Optional fallback: Poppler `pdftotext`. See `NOTICE`.

## License

MIT, see `LICENSE`.
