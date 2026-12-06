# Q01 — Run ruff and import-linter, fix what they find

**Area:** whole backend · **Depends on:** — · **Size:** M (mechanical, but many files) · **Needs:** network to install the dev tools

## Goal

The tools work in the Python 3.12 environment. Import-linter currently keeps
all seven contracts, but Ruff is not clean. On the current checkout,
`ruff check hidden_agenda tests --statistics` reports 213 findings and
`ruff format --check hidden_agenda tests` reports 146 files needing formatting.
Counts may change as the code changes; rerun the commands before working.

Fix the remaining findings without changing behaviour. Prompt-facing model
docstrings affect schemas and cassette hashes; preserve them unless a deliberate
prompt change and cassette re-recording are separately authorized.

## Read first

- `docs/11_code_standards.md` lines 13–64 (§2 config) and 232–end (§13 checklist).
- `backend/pyproject.toml` (`[tool.ruff*]`, `[tool.importlinter]`).

## Remaining work

1. Use the existing dev environment; install missing tools only if necessary.
2. Fix and review formatting and lint findings in small batches. Move balance
   numbers to tuning; fix complexity and cross-module private imports without
   changing behaviour. Do not blanket-suppress rules.
3. Keep all import-linter contracts passing. A broken contract is a real bug:
   move shared types into `core/` rather than bypassing the firewall.
4. Run the golden replay and relevant tests after each batch, then the full
   suite, strict mypy and all checks below. Do not regenerate the golden hash
   to hide an unintended change.

## Don't

- Don't add `# noqa` to make a rule go away unless the rule is wrong for that line, and then add the reason.
- Don't change behaviour; the golden-hash test (`tests/test_golden.py`) and the full suite must still pass.

## Done when

```
.venv/bin/ruff format --check hidden_agenda tests && .venv/bin/ruff check hidden_agenda tests && .venv/bin/lint-imports && .venv/bin/python -m pytest -q && .venv/bin/python -m mypy hidden_agenda tests
```

