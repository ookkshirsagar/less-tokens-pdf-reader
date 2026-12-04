# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-04

First public release.

### Added
- `less-tokens-pdf-reader` skill for Claude Code, installable as a plugin or a plain skill,
  and usable from Codex, Gemini CLI, Cursor, GitHub Copilot and other Agent Skills tools.
- `convert.py`: converts PDFs to compact Markdown. Each page is checked first, pages with a
  text layer are converted directly, and only scanned or garbled pages go through OCR.
  Cleans layout debris, adds a YAML header (title, pages, OCR'd pages, DOI, arXiv ID) and
  `<!-- page N -->` markers. Converts several PDFs in parallel, skips unchanged files,
  keeps subfolder structure, and falls back to `pdftotext` without LiteParse.
- `benchmark.py`: estimates tokens saved compared with sending the raw PDF to Claude;
  `--exact` uses Anthropic's token-counting API for real counts.
- `claude-directory/`: a code-free edition of the skill for Anthropic's plugin directory.
  It runs the LiteParse CLI directly and contains no scripts, install steps or API keys.
- Tests on Linux, macOS and Windows, and CI.

[Unreleased]: https://github.com/ookkshirsagar/less-tokens-pdf-reader/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ookkshirsagar/less-tokens-pdf-reader/releases/tag/v0.1.0
