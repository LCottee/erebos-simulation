# Q01 — Run ruff and import-linter, fix what they find

**Area:** whole backend · **Depends on:** — · **Size:** M (mechanical, but many files) · **Needs:** network to install the dev tools

## Goal

The build machine had no ruff or import-linter, so the code was only checked with mypy `--strict`, pytest, and `tests/test_import_contracts.py` (a stand-in). Install the real tools and make them pass with the config already in `backend/pyproject.toml`.

On the build machine, pip could install ruff but local security policy killed its binary, and import-linter's `grimp` dependency had no build for that Python 3.14 environment. If `grimp` will not install for you either, make the venv with Python 3.12 (the version `pyproject.toml` targets). pyflakes was used as a partial stand-in and is clean.

## Read first

- `docs/11_code_standards.md` lines 13–64 (§2 config) and 232–end (§13 checklist).
- `backend/pyproject.toml` (`[tool.ruff*]`, `[tool.importlinter]`).

## Steps

1. `cd backend && uv sync --all-extras` (or `.venv/bin/pip install ruff import-linter`).
2. `.venv/bin/ruff format hidden_agenda tests` — commit formatting on its own, with no logic changes.
3. `.venv/bin/ruff check hidden_agenda tests --statistics`. Fix in this order, one rule family per commit: `I` (imports, `--fix`), `UP`, `D` (docstrings), `ANN`, `PLR2004` (magic numbers: move each to `content/tuning.yaml` and the matching model in `content_schemas/`, never just a module constant if it is a balance number), `PLR1702`/`C90`/`PLR0912`/`PLR0915` (nesting, complexity: split functions, but no single-use 1–3 line helpers), `PLC0415`, `PLC2701` (drop the leading underscore if another module imports it).
4. `.venv/bin/lint-imports`. A broken contract is a real bug: move the shared type into `core/`, do not add an `ignore_imports` line unless docs/09 §2 allows that import.
5. After each step: `.venv/bin/python -m pytest -q && .venv/bin/python -m mypy hidden_agenda`.

## Don't

- Don't add `# noqa` to make a rule go away unless the rule is wrong for that line, and then add the reason.
- Don't change behaviour; the golden-hash test (`tests/test_golden.py`) and the full suite must still pass.

## Done when

```
.venv/bin/ruff format --check hidden_agenda tests && .venv/bin/ruff check hidden_agenda tests && .venv/bin/lint-imports && .venv/bin/python -m pytest -q && .venv/bin/python -m mypy hidden_agenda
```

