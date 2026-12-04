# Contributing

Thanks for helping make PDFs cheaper to read. Bug reports, conversion problems and pull
requests are all welcome.

## Reporting a conversion problem

Open an issue with the **Conversion problem** template. Describe what went wrong and paste
the relevant part of the output.

**Never attach or paste copyrighted documents.** Most research papers and reports belong to
their publishers. If you can, reproduce the problem with a PDF you made yourself or one in
the public domain, or describe the layout (two columns, scanned, tables, equations).

## Development setup

```bash
git clone https://github.com/ookkshirsagar/less-tokens-pdf-reader
cd less-tokens-pdf-reader
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest
```

The tests generate their own small PDFs, so no documents are needed.

## Guidelines

- `convert.py` and `benchmark.py` use only the Python standard library at runtime (the
  Anthropic SDK is loaded only for `benchmark.py --exact`). Keep it that way. External
  tools are called as separate programs.
- Add or update a test for every behavior change.
- Do not add dependencies under the AGPL or GPL as Python imports. The project is MIT licensed.
- Keep `SKILL.md` short: Claude reads it every time the skill is used.
- Add a line under `## [Unreleased]` in `CHANGELOG.md`.
- Never commit PDFs or converted documents. `.gitignore` blocks them; don't override it.

## Releasing (maintainers)

1. Move the `Unreleased` entries in `CHANGELOG.md` under a new version heading.
2. Update `version` in `.claude-plugin/plugin.json` and `VERSION` in `convert.py`.
3. Tag and push: `git tag v0.2.0 && git push origin v0.2.0`. The release workflow creates
   the GitHub release from the changelog.
