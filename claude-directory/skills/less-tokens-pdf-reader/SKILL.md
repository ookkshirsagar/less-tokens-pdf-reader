---
name: less-tokens-pdf-reader
description: Convert PDFs to clean, compact Markdown before reading them, using about half the tokens of reading the PDF directly. Use when the user asks to read, summarize, analyze, search, cite, or convert PDF files, research papers, scientific articles, reports, or scanned documents; to convert PDF to Markdown or text; to batch-convert a folder of PDFs; to OCR a scanned PDF; or to save tokens or context when working with PDFs.
---

# less-tokens-pdf-reader

Read PDFs as Markdown instead of as raw PDFs. A raw PDF costs its text tokens **plus a page
image for every page** (about 1,500 tokens per page for the image alone). Markdown keeps the
text, headings and tables and drops the page images. Across 95 research papers this used
55.8% fewer tokens.

## When to convert, and when not to

- Convert: text-heavy PDFs (papers, reports, theses, manuals), several PDFs at once, or any
  PDF you will read more than once.
- Read the PDF directly instead when the question is about a figure, chart, photo or page
  layout, because Markdown has no images. You can convert first and then look at only the
  relevant page of the PDF.

## Requirement: the LiteParse command-line tool

The conversion uses `lit`, the free, open-source LiteParse CLI from LlamaIndex. Check it once
per session:

```bash
lit --help
```

The output must list an `is-complex` command (another program called `lit` exists and will
not work). If `lit` is missing, tell the user that this skill needs LiteParse and point them
to its installation instructions at https://github.com/run-llama/liteparse. Do not install
software on your own. Until it is installed, read the PDF directly as usual.

## Steps for each PDF

Write output next to the PDFs in a `converted/` folder unless the user names another one.
Keep subfolders, so files with the same name never overwrite each other. Skip a PDF whose
`.md` already exists and is newer than the PDF, unless the user asks to redo it.

1. **Find pages that need OCR.** Run:

   ```bash
   lit is-complex "paper.pdf"
   ```

   It prints a JSON array with one object per page; a nonzero exit code is normal here. A
   page needs OCR only when `needs_ocr` is true **and** either `is_garbled` is true, or the
   page is mostly an image (`full_page_image` is true or `largest_image_coverage` is 0.3 or
   more) with `text_length` under 200. Ignore the other `needs_ocr` pages: they are figure
   pages that already have a text layer, and OCR there only adds axis-label noise.

2. **Convert the text layer, without OCR:**

   ```bash
   lit parse --format markdown --no-ocr --image-mode off -q "paper.pdf" -o "converted/paper.md"
   ```

   Pages are separated by a line that contains only `-----`.

3. **Only if step 1 found pages, OCR just those pages**, for example pages 3 and 7:

   ```bash
   lit parse --format markdown --image-mode off -q --target-pages 3,7 "paper.pdf" -o "converted/paper.ocr.md"
   ```

   Replace each of those pages in `paper.md` with its OCR text, in order, then delete
   `paper.ocr.md`. If every page needs OCR, run step 2 without `--no-ocr` instead.

4. **Add a short header** at the top of the `.md`, so the file explains itself:

   ```yaml
   ---
   title: "Title from the first page"
   source: "paper.pdf"
   pages: 12
   ocr_pages: [3, 7]
   ---
   ```

   Add `doi:` or `arxiv:` when the first page shows one.

5. **Read the `.md`, not the PDF.** For long files, read the header and search for the
   section you need before reading everything. Page breaks are the `-----` lines, so count
   them when you cite a page number.

For a folder of PDFs, run the steps for each file; several can run at the same time.

## Checking quality

- A page that comes out empty had no text layer: OCR it with step 3.
- Equations come out as plain text or inline LaTeX; check the PDF page when an exact formula
  matters.

## Report to the user

Say how many PDFs were converted, which pages were OCR'd, anything that failed, and where the
Markdown files are.
