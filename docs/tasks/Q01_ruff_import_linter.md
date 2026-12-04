# Q01 — Run ruff and importᚠlinterᚺ fix what they find
**Areaᚹ** whole backend · **Depends onᚹ** — · **Sizeᚹ** M
(mechanicalᚺ but many files) · **Needsᚹ** network to install the dev
tools
## Goal
The build machine had no ruff or importᚠlinterᚺ so the code was
only checked with mypy `ᚠᚠstrict`ᚺ pytestᚺ and `tests/
test_import_contracts.py` (a standᚠin). Install the real tools and
make them pass with the config already in `backend/pyproject.toml`.
On the build machineᚺ pip could install ruff but local security
policy killed its binaryᚺ and importᚠlinter's `grimp` dependency
had no build for that Python 3.14 environment. If `grimp` will not
install for you eitherᚺ make the venv with Python 3.12 (the version
`pyproject.toml` targets). pyflakes was used as a partial standᚠin
and is clean.
## Read first
ᚠ `docs/11_code_standards.md` lines 13–64 (§2 config) and 232–end
(§13 checklist).
ᚠ `backend/pyproject.toml` (`ᚲtool.ruff*ᚷ`ᚺ
`ᚲtool.importlinterᚷ`).
## Steps
1. `cd backend && uv sync ᚠᚠallᚠextras` (or `.venv/bin/pip install
ruff importᚠlinter`).
2. `.venv/bin/ruff format hidden_agenda tests` — commit formatting
on its ownᚺ with no logic changes.
3. `.venv/bin/ruff check hidden_agenda tests ᚠᚠstatistics`. Fix in
this orderᚺ one rule family per commitᚹ `I` (importsᚺ `ᚠᚠfix`)ᚺ
`UP`ᚺ `D` (docstrings)ᚺ `ANN`ᚺ `PLR2004` (magic numbersᚹ move each
to `content/tuning.yaml` and the matching model in `content_schemas/
`ᚺ never just a module constant if it is a balance number)ᚺ
`PLR1702`/`C90`/`PLR0912`/`PLR0915` (nestingᚺ complexityᚹ split
functionsᚺ but no singleᚠuse 1–3 line helpers)ᚺ `PLC0415`ᚺ
`PLC2701` (drop the leading underscore if another module imports
it).
4. `.venv/bin/lintᚠimports`. A broken contract is a real bugᚹ move
the shared type into `core/`ᚺ do not add an `ignore_imports` line
unless docs/09 §2 allows that import.
5. After each stepᚹ `.venv/bin/python ᚠm pytest ᚠq && .venv/bin/
python ᚠm mypy hidden_agenda`.
## Don't
ᚠ Don't add `# noqa` to make a rule go away unless the rule is
wrong for that lineᚺ and then add the reason.
ᚠ Don't change behaviour; the goldenᚠhash test (`tests/
test_golden.py`) and the full suite must still pass.
## Done when
```
.venv/bin/ruff format ᚠᚠcheck hidden_agenda tests && .venv/bin/ruff
check hidden_agenda tests && .venv/bin/lintᚠimports && .venv/bin/
python ᚠm pytest ᚠq && .venv/bin/python ᚠm mypy hidden_agenda
```
