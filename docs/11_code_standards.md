# 11 — Code Standards
These rules are binding (D-31). Most are enforced by ruff and mypy
in CI (§2). The rest are review rules: a reviewer, human or agent,
rejects a change that breaks them.
## 1. Principles
- Code should read clearly to a developer who has not seen the
design docs. Use plain software terms.
- Structured data is a Pydantic model with named, typed fields.
- Prefer fewer, meaningful functions over many tiny ones.
- Numbers you might tune live in config, not in code.
- A test runs real code and checks a real result.
## 2. Enforcement (`backend/pyproject.toml`)
```toml
[tool.ruff]
line-length = 100
target-version = "py312"
[tool.ruff.lint]
select = ["E", "W", "F", "I", "N", "UP", "B", "A", "SIM", "RET",
"ARG", "PTH", "C90",
"D", "ANN", "PL", "TID", "ERA", "T20", "RUF"]
preview = true
explicit-preview-rules = true
extend-select = [
"PLC0415", # import-outside-top-level
"PLC2701", # import-private-name
"PLR1702", # too-many-nested-blocks (preview; enforces
max-nested-blocks below)
]
[tool.ruff.lint.pydocstyle]
convention = "google"
[tool.ruff.lint.pylint]
max-args = 5
max-nested-blocks = 3
max-branches = 10
max-statements = 40
max-returns = 5
[tool.ruff.lint.mccabe]
max-complexity = 10
[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"
[tool.ruff.lint.flake8-tidy-imports.banned-api]
"dataclasses".msg = "Use a pydantic BaseModel."
"typing.TypedDict".msg = "Use a pydantic BaseModel."
"typing.NamedTuple".msg = "Use a pydantic BaseModel."
"collections.namedtuple".msg = "Use a pydantic BaseModel."
"random".msg = "Use the named numpy Generator from RunContext (docs/
02 §7)."
[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "ANN", "PLR2004", "PLC2701"]
"hidden_agenda/tools/play.py" = ["T20"]
[tool.mypy]
strict = true
plugins = ["pydantic.mypy"]
packages = ["hidden_agenda"]
```
`PLR2004` (magic numbers in comparisons) stays on outside tests.
mypy `--strict` covers the **whole** package, not a subset.
## 3. Package layout
Each package under `hidden_agenda/` follows the same shape:
| File | Holds |
|---|---|
| `models.py` | The package's Pydantic models and type aliases. No
logic beyond field validators |
| `errors.py` | The package's exception classes, if it has any |
| other modules | Functions and classes that act on those models |
- A model used by two or more packages lives in the lowest package
both may import. That is `core/models.py` when the two sides of the
epistemic firewall both need it (docs/09 §2). Never copy it.
- Id aliases live in `hidden_agenda/core/ids.py`, for example
`ActorId = Annotated[str,
StringConstraints(pattern=r"^char:[a-z0-9_]+$")]` (docs/02 §1.1).
Use them in signatures instead of bare `str`.
- Id aliases live in `hidden_agenda/core/ids.py`, for example
`ActorId = Annotated[str,
StringConstraints(pattern=r"^char:[a-z0-9_]+$")]` (docs/02 §1.1).
Use them in signatures instead of bare `str`.
## 4. Typing
- Every structured value is a `pydantic.BaseModel`. Do not use
dataclasses, `TypedDict`, `NamedTuple`, tuples-as-records, or
`dict[str, Any]`.
- A `dict` is allowed only as a typed keyed collection, such as
`dict[ActorId, Actor]`. If the keys are a fixed set of names, it is
a model, not a dict.
- `Any` is allowed only at the raw HTTP boundary of `llm/providers/
`, and only until the response is parsed into a model.
- Closed sets use `Literal[...]` or `StrEnum`.
- Value objects that must not change use `model_config =
ConfigDict(frozen=True)`.
- Content and LLM output models use `extra="forbid"`.
- Pydantic v2 syntax only: `Field(max_length=200)` or
`Annotated[str, StringConstraints(...)]`, not `constr`;
`@field_validator`, not `@validator`.
- Every function has full parameter and return annotations.
## 5. Functions
**Names and parameters.**
- Name parameters for what they are: `actor_id: ActorId`, `minutes:
int`, `rolls: RollTuning`. Do not write `a`, `x`, `data`, `obj`,
`info` or `stuff`.
- A function takes at most 5 parameters. If it needs more, group
them into a model.
- Boolean flag parameters that switch behaviour are a sign the
function should be two functions.
**Size.**
- Do not write a function whose body is 1–3 lines that is called
from one place. Inline it.
- Do not write wrapper functions that only forward to another
function. This is banned:
```python
def do_thing():
from place import _do_thing
return _do_thing()
```
- A function should do one job you can name in a short phrase. Over
~40 statements, split it at a natural seam.
**Private names.**
- A leading underscore means "used only inside this module".
- If another module imports it, it is public: drop the underscore
and give it a docstring. Ruff `PLC2701` enforces this.
- Tests may call private functions only when no public path reaches
the behaviour. Prefer testing through the public function.
- Tests may call private functions only when no public path reaches
the behaviour. Prefer testing through the public function.
**Passing functions.** Do not pass functions as parameters. These
are allowed:
- decorators;
- the registries in docs/09 §5 (`@register_check`,
`@register_effect`, `@register_executor`);
- `key=` arguments to `sorted`, `min` and `max`;
- `asyncio.to_thread` and `loop.run_in_executor`, to move blocking
work off the event loop (§10).
Use a model, a `Literal` and a `match` statement, or a registry
instead.
**Global state.** No mutable module-level state. The one exception
is the registries: dicts filled at import time by their decorators
and never written afterwards (docs/09 §5). Everything else that
lives for a run is on `RunContext`.
**Depth.**
- Nesting: at most 3 nested blocks inside one function. Use guard
clauses and early returns.
- Call depth: counted from an entry point, a call chain should be
at most 4 levels and never more than 5. Entry points:
- an API route handler;
- `runtime.turn.advance`, and each `sim.tick` step function it
calls (docs/02 §6);
- a gateway worker;
- a CLI `main`.
When a chain grows deeper, the middle layers are usually wrappers
that should be inlined.
## 6. Imports
- All imports are at the top of the file. No imports inside
functions (`PLC0415`).
- An `if TYPE_CHECKING:` block at the top is allowed for type-only
imports.
- A circular import is a layout problem. Move the shared model down
a layer (§3). Do not hide the import inside a function.
- Absolute imports only (`from hidden_agenda.sim.models import
Actor`).
## 7. Configuration and hardcoded values
| Kind of value | Lives in | Loaded as |
|---|---|---|
| Game balance numbers (probabilities, thresholds, weights,
durations, caps) | `content/tuning.yaml` | `Tuning` model,
sub-models per area (`RollTuning`, `BeliefTuning`,
`StorytellerTuning`, …) |
| Game content (names, rooms, items, text) | `content/**/*.yaml` |
Content models |
| Prompt text | `content/prompts/*.yaml` | `PromptTemplate` |
| Process settings (port, dirs, dev flag) | CLI flags and env |
`Settings` (pydantic-settings) |
| Player-facing error text | `api/errors.yaml` | `ErrorCatalog` |
- Read config once when the run starts (`RunContext`). A caller
passes the **specific sub-model** a function needs, for example
`roll_search(item, searcher, chances: RollTuning, rolls: Rolls)`.
Leaf functions never reach into a global or into the whole `Tuning`.
- The one place the whole `Tuning` travels is `RuleContext.tuning`
(docs/02 §1.4), because every registry function shares one
signature. A registry function takes the sub-model it needs from it
once and passes only that down.
- Allowed literals in code: `0`, `1`, `-1`, empty collections, enum
or `Literal` members, and field names.
- Any other number belongs in `tuning.yaml`, even when there is
only one use.
## 8. Docstrings and comments
**Docstrings** use Google style.
- Every public module, class and function has one.
- A private helper may have a one-line summary.
- Keep them short: one summary line, at most two or three sentences
of explanation, then `Args`, `Returns` and `Raises` as they apply.
No essays, no design history, no jargon a new developer would need
to look up.
```python
def roll_search(item: Item, searcher: Actor, chances: RollTuning,
rolls: Rolls) -> bool:
"""Rolls whether a search finds one item.
The chance falls with the item's concealment and rises with the
searcher's perceptiveness. NPC searchers take the Storyteller
penalty.
Args:
item: The item that might be found.
searcher: The actor doing the search.
chances: Search chances and penalties from tuning.
rolls: The run's roll helper; this roll uses the `contest`
stream.
Returns:
True if the searcher finds the item.
"""
```
**Comments.**
- A comment states a constraint the code cannot show, such as
"Order matters: guard resolves before aggression."
- Do not narrate the next line or explain your change.
- Do not leave commented-out code (`ERA`) or TODOs without an issue
link.
- Do not leave commented-out code (`ERA`) or TODOs without an issue
link.
- A multi-line comment block is a sign the code should be clearer,
or that the explanation belongs in a doc.
## 9. Errors and logging
- Raise specific exceptions from the package's `errors.py`. Never
use a bare `except`, and never `except Exception: pass`.
- Validation failures that are part of play (an illegal action) are
return values (`ValidationResult`), not exceptions.
- Log with the standard `logging` module and structured `extra=`
fields. Never log the remote API key or a hard-blocked player
message (docs/09 §3.3).
## 10. Async
- Only `api/`, `llm/`, `persistence/` and `runtime/` contain `async
def`. `runtime.turn.advance` awaits cognition between ticks, and
runtime awaits the LLM steps of generation and the debrief (docs/09
§1).
- The simulation core (`sim`, `epistemics`, `social`, `objectives`,
`director`, `scenario`, `debrief`) is synchronous and never awaits.
- Never call blocking I/O inside an async function. Use the async
client or `asyncio.to_thread`.
## 11. Tests
A test runs real code and asserts on its output or on the end state.
**Good:**
- execute `plant_item` on a built world and assert the item's
holder, the trace roll, and who perceived it;
- run three ticks and assert the event log;
- feed a cassette and assert the replay hash.
**Banned:**
- constructing a model and asserting it holds what you passed in;
- asserting a constant equals itself;
- mocking the function under test;
- asserting only that "no exception was raised" when there is an
output to check;
- snapshot tests of large blobs nobody reads.
Rules:
- Arrange, act, assert. One behaviour per test, named for the
behaviour, for example `test_guarded_target_blocks_incapacitate`.
- Build worlds with the helpers in `tests/builders.py`
(`WorldBuilder().actor("char:reyes", at="loc:lab_b").item(...)`). Do
not hand-write long JSON in each test.
- Use `MockProvider` or a cassette for model calls. Do not use
`unittest.mock` on the gateway.
- Randomness: seed the run. When a test needs a specific roll,
build that test's `Tuning` with `rolls.min_p: 0` and `rolls.max_p:
1` (the normal clamp would stop a roll being certain), then set the
probability to 0 or 1. Do not patch the RNG.
- Randomness: seed the run. When a test needs a specific roll,
build that test's `Tuning` with `rolls.min_p: 0` and `rolls.max_p:
1` (the normal clamp would stop a roll being certain), then set the
probability to 0 or 1. Do not patch the RNG.
- Table tests (`pytest.mark.parametrize`) for formulas: belief
update, vote score, search chance.
## 12. C# (Unity client)
- Namespaces match assemblies (`HA.Net`, `HA.UI`, …). One public
type per file.
- MonoBehaviours wire scene objects to plain C# classes. Logic that
can run without a scene lives in a plain class with an edit-mode
test.
- No magic numbers. Use a `ClientConfig` ScriptableObject
(timeouts, frame caps, playback pacing from docs/07).
- `async`/`await` for all I/O. Results reach Unity objects only
through `MainThreadDispatcher`.
- `/// <summary>` XML docs on public members, one or two lines.
- The same nesting and parameter limits as Python apply.
- Never hand-edit `HA.Core/Generated/`.
## 13. Review checklist
- [ ] ruff, mypy and import-linter pass.
- [ ] No dataclass, `TypedDict`, `dict[str, Any]` or untyped
parameter.
- [ ] No import inside a function. No underscore name imported from
another module.
- [ ] No 1–3 line single-use helper, and no forwarding wrapper.
- [ ] Nesting ≤ 3 blocks; call chain from the entry point ≤ 5
levels.
- [ ] New numbers are in `tuning.yaml`, and the sub-model is passed
down as a parameter.
- [ ] Google docstrings, short, without jargon.
- [ ] Tests exercise behaviour and assert on results.
