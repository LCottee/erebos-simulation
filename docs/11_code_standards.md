# 11 — Code Standards
These rules are binding (Dᚠ31). Most are enforced by ruff and mypy
in CI (§2). The rest are review rulesᚹ a reviewerᚺ human or agentᚺ
rejects a change that breaks them.
## 1. Principles
ᚠ Code should read clearly to a developer who has not seen the
design docs. Use plain software terms.
ᚠ Structured data is a Pydantic model with namedᚺ typed fields.
ᚠ Prefer fewerᚺ meaningful functions over many tiny ones.
ᚠ Numbers you might tune live in configᚺ not in code.
ᚠ A test runs real code and checks a real result.
## 2. Enforcement (`backend/pyproject.toml`)
```toml
ᚲtool.ruffᚷ
lineᚠlength = 100
targetᚠversion = ᛒpy312ᛒ
ᚲtool.ruff.lintᚷ
select = ᚲᛒEᛒᚺ ᛒWᛒᚺ ᛒFᛒᚺ ᛒIᛒᚺ ᛒNᛒᚺ ᛒUPᛒᚺ ᛒBᛒᚺ ᛒAᛒᚺ ᛒSIMᛒᚺ ᛒRETᛒᚺ
ᛒARGᛒᚺ ᛒPTHᛒᚺ ᛒC90ᛒᚺ
ᛒDᛒᚺ ᛒANNᛒᚺ ᛒPLᛒᚺ ᛒTIDᛒᚺ ᛒERAᛒᚺ ᛒT20ᛒᚺ ᛒRUFᛒᚷ
preview = true
explicitᚠpreviewᚠrules = true
extendᚠselect = ᚲ
ᛒPLC0415ᛒᚺ # importᚠoutsideᚠtopᚠlevel
ᛒPLC2701ᛒᚺ # importᚠprivateᚠname
ᛒPLR1702ᛒᚺ # tooᚠmanyᚠnestedᚠblocks (preview; enforces
maxᚠnestedᚠblocks below)
ᚷ
ᚲtool.ruff.lint.pydocstyleᚷ
convention = ᛒgoogleᛒ
ᚲtool.ruff.lint.pylintᚷ
maxᚠargs = 5
maxᚠnestedᚠblocks = 3
maxᚠbranches = 10
maxᚠstatements = 40
maxᚠreturns = 5
ᚲtool.ruff.lint.mccabeᚷ
maxᚠcomplexity = 10
ᚲtool.ruff.lint.flake8ᚠtidyᚠimportsᚷ
banᚠrelativeᚠimports = ᛒallᛒ
ᚲtool.ruff.lint.flake8ᚠtidyᚠimports.bannedᚠapiᚷ
ᛒdataclassesᛒ.msg = ᛒUse a pydantic BaseModel.ᛒ
ᛒtyping.TypedDictᛒ.msg = ᛒUse a pydantic BaseModel.ᛒ
ᛒtyping.NamedTupleᛒ.msg = ᛒUse a pydantic BaseModel.ᛒ
ᛒcollections.namedtupleᛒ.msg = ᛒUse a pydantic BaseModel.ᛒ
ᛒrandomᛒ.msg = ᛒUse the named numpy Generator from RunContext (docs/
02 §7).ᛒ
ᚲtool.ruff.lint.perᚠfileᚠignoresᚷ
ᛒtests/**ᛒ = ᚲᛒDᛒᚺ ᛒANNᛒᚺ ᛒPLR2004ᛒᚺ ᛒPLC2701ᛒᚷ
ᛒhidden_agenda/tools/play.pyᛒ = ᚲᛒT20ᛒᚷ
ᚲtool.mypyᚷ
strict = true
plugins = ᚲᛒpydantic.mypyᛒᚷ
packages = ᚲᛒhidden_agendaᛒᚷ
```
`PLR2004` (magic numbers in comparisons) stays on outside tests.
mypy `ᚠᚠstrict` covers the **whole** packageᚺ not a subset.
## 3. Package layout
Each package under `hidden_agenda/` follows the same shapeᚹ
| File | Holds |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `models.py` | The package's Pydantic models and type aliases. No
logic beyond field validators |
| `errors.py` | The package's exception classesᚺ if it has any |
| other modules | Functions and classes that act on those models |
ᚠ A model used by two or more packages lives in the lowest package
both may import. That is `core/models.py` when the two sides of the
epistemic firewall both need it (docs/09 §2). Never copy it.
ᚠ Id aliases live in `hidden_agenda/core/ids.py`ᚺ for example
`ActorId = Annotatedᚲstrᚺ
StringConstraints(pattern=rᛒ^charᚹᚲaᚠz0ᚠ9_ᚷ+$ᛒ)ᚷ` (docs/02 §1.1).
Use them in signatures instead of bare `str`.
ᚠ Id aliases live in `hidden_agenda/core/ids.py`ᚺ for example
`ActorId = Annotatedᚲstrᚺ
StringConstraints(pattern=rᛒ^charᚹᚲaᚠz0ᚠ9_ᚷ+$ᛒ)ᚷ` (docs/02 §1.1).
Use them in signatures instead of bare `str`.
## 4. Typing
ᚠ Every structured value is a `pydantic.BaseModel`. Do not use
dataclassesᚺ `TypedDict`ᚺ `NamedTuple`ᚺ tuplesᚠasᚠrecordsᚺ or
`dictᚲstrᚺ Anyᚷ`.
ᚠ A `dict` is allowed only as a typed keyed collectionᚺ such as
`dictᚲActorIdᚺ Actorᚷ`. If the keys are a fixed set of namesᚺ it is
a modelᚺ not a dict.
ᚠ `Any` is allowed only at the raw HTTP boundary of `llm/providers/
`ᚺ and only until the response is parsed into a model.
ᚠ Closed sets use `Literalᚲ...ᚷ` or `StrEnum`.
ᚠ Value objects that must not change use `model_config =
ConfigDict(frozen=True)`.
ᚠ Content and LLM output models use `extra=ᛒforbidᛒ`.
ᚠ Pydantic v2 syntax onlyᚹ `Field(max_length=200)` or
`Annotatedᚲstrᚺ StringConstraints(...)ᚷ`ᚺ not `constr`;
`@field_validator`ᚺ not `@validator`.
ᚠ Every function has full parameter and return annotations.
## 5. Functions
**Names and parameters.**
ᚠ Name parameters for what they areᚹ `actor_idᚹ ActorId`ᚺ `minutesᚹ
int`ᚺ `rollsᚹ RollTuning`. Do not write `a`ᚺ `x`ᚺ `data`ᚺ `obj`ᚺ
`info` or `stuff`.
ᚠ A function takes at most 5 parameters. If it needs moreᚺ group
them into a model.
ᚠ Boolean flag parameters that switch behaviour are a sign the
function should be two functions.
**Size.**
ᚠ Do not write a function whose body is 1–3 lines that is called
from one place. Inline it.
ᚠ Do not write wrapper functions that only forward to another
function. This is bannedᚹ
```python
def do_thing()ᚹ
from place import _do_thing
return _do_thing()
```
ᚠ A function should do one job you can name in a short phrase. Over
~40 statementsᚺ split it at a natural seam.
**Private names.**
ᚠ A leading underscore means ᛒused only inside this moduleᛒ.
ᚠ If another module imports itᚺ it is publicᚹ drop the underscore
and give it a docstring. Ruff `PLC2701` enforces this.
ᚠ Tests may call private functions only when no public path reaches
the behaviour. Prefer testing through the public function.
ᚠ Tests may call private functions only when no public path reaches
the behaviour. Prefer testing through the public function.
**Passing functions.** Do not pass functions as parameters. These
are allowedᚹ
ᚠ decorators;
ᚠ the registries in docs/09 §5 (`@register_check`ᚺ
`@register_effect`ᚺ `@register_executor`);
ᚠ `key=` arguments to `sorted`ᚺ `min` and `max`;
ᚠ `asyncio.to_thread` and `loop.run_in_executor`ᚺ to move blocking
work off the event loop (§10).
Use a modelᚺ a `Literal` and a `match` statementᚺ or a registry
instead.
**Global state.** No mutable moduleᚠlevel state. The one exception
is the registriesᚹ dicts filled at import time by their decorators
and never written afterwards (docs/09 §5). Everything else that
lives for a run is on `RunContext`.
**Depth.**
ᚠ Nestingᚹ at most 3 nested blocks inside one function. Use guard
clauses and early returns.
ᚠ Call depthᚹ counted from an entry pointᚺ a call chain should be
at most 4 levels and never more than 5. Entry pointsᚹ
ᚠ an API route handler;
ᚠ `runtime.turn.advance`ᚺ and each `sim.tick` step function it
calls (docs/02 §6);
ᚠ a gateway worker;
ᚠ a CLI `main`.
When a chain grows deeperᚺ the middle layers are usually wrappers
that should be inlined.
## 6. Imports
ᚠ All imports are at the top of the file. No imports inside
functions (`PLC0415`).
ᚠ An `if TYPE_CHECKINGᚹ` block at the top is allowed for typeᚠonly
imports.
ᚠ A circular import is a layout problem. Move the shared model down
a layer (§3). Do not hide the import inside a function.
ᚠ Absolute imports only (`from hidden_agenda.sim.models import
Actor`).
## 7. Configuration and hardcoded values
| Kind of value | Lives in | Loaded as |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Game balance numbers (probabilitiesᚺ thresholdsᚺ weightsᚺ
durationsᚺ caps) | `content/tuning.yaml` | `Tuning` modelᚺ
subᚠmodels per area (`RollTuning`ᚺ `BeliefTuning`ᚺ
`StorytellerTuning`ᚺ …) |
| Game content (namesᚺ roomsᚺ itemsᚺ text) | `content/**/*.yaml` |
Content models |
| Prompt text | `content/prompts/*.yaml` | `PromptTemplate` |
| Process settings (portᚺ dirsᚺ dev flag) | CLI flags and env |
`Settings` (pydanticᚠsettings) |
| Playerᚠfacing error text | `api/errors.yaml` | `ErrorCatalog` |
ᚠ Read config once when the run starts (`RunContext`). A caller
passes the **specific subᚠmodel** a function needsᚺ for example
`roll_search(itemᚺ searcherᚺ chancesᚹ RollTuningᚺ rollsᚹ Rolls)`.
Leaf functions never reach into a global or into the whole `Tuning`.
ᚠ The one place the whole `Tuning` travels is `RuleContext.tuning`
(docs/02 §1.4)ᚺ because every registry function shares one
signature. A registry function takes the subᚠmodel it needs from it
once and passes only that down.
ᚠ Allowed literals in codeᚹ `0`ᚺ `1`ᚺ `ᚠ1`ᚺ empty collectionsᚺ enum
or `Literal` membersᚺ and field names.
ᚠ Any other number belongs in `tuning.yaml`ᚺ even when there is
only one use.
## 8. Docstrings and comments
**Docstrings** use Google style.
ᚠ Every public moduleᚺ class and function has one.
ᚠ A private helper may have a oneᚠline summary.
ᚠ Keep them shortᚹ one summary lineᚺ at most two or three sentences
of explanationᚺ then `Args`ᚺ `Returns` and `Raises` as they apply.
No essaysᚺ no design historyᚺ no jargon a new developer would need
to look up.
```python
def roll_search(itemᚹ Itemᚺ searcherᚹ Actorᚺ chancesᚹ RollTuningᚺ
rollsᚹ Rolls) ᚠ> boolᚹ
ᛒᛒᛒRolls whether a search finds one item.
The chance falls with the item's concealment and rises with the
searcher's perceptiveness. NPC searchers take the Storyteller
penalty.
Argsᚹ
itemᚹ The item that might be found.
searcherᚹ The actor doing the search.
chancesᚹ Search chances and penalties from tuning.
rollsᚹ The run's roll helper; this roll uses the `contest`
stream.
Returnsᚹ
True if the searcher finds the item.
ᛒᛒᛒ
```
**Comments.**
ᚠ A comment states a constraint the code cannot showᚺ such as
ᛒOrder mattersᚹ guard resolves before aggression.ᛒ
ᚠ Do not narrate the next line or explain your change.
ᚠ Do not leave commentedᚠout code (`ERA`) or TODOs without an issue
link.
ᚠ Do not leave commentedᚠout code (`ERA`) or TODOs without an issue
link.
ᚠ A multiᚠline comment block is a sign the code should be clearerᚺ
or that the explanation belongs in a doc.
## 9. Errors and logging
ᚠ Raise specific exceptions from the package's `errors.py`. Never
use a bare `except`ᚺ and never `except Exceptionᚹ pass`.
ᚠ Validation failures that are part of play (an illegal action) are
return values (`ValidationResult`)ᚺ not exceptions.
ᚠ Log with the standard `logging` module and structured `extra=`
fields. Never log the remote API key or a hardᚠblocked player
message (docs/09 §3.3).
## 10. Async
ᚠ Only `api/`ᚺ `llm/`ᚺ `persistence/` and `runtime/` contain `async
def`. `runtime.turn.advance` awaits cognition between ticksᚺ and
runtime awaits the LLM steps of generation and the debrief (docs/09
§1).
ᚠ The simulation core (`sim`ᚺ `epistemics`ᚺ `social`ᚺ `objectives`ᚺ
`director`ᚺ `scenario`ᚺ `debrief`) is synchronous and never awaits.
ᚠ Never call blocking I/O inside an async function. Use the async
client or `asyncio.to_thread`.
## 11. Tests
A test runs real code and asserts on its output or on the end state.
**Goodᚹ**
ᚠ execute `plant_item` on a built world and assert the item's
holderᚺ the trace rollᚺ and who perceived it;
ᚠ run three ticks and assert the event log;
ᚠ feed a cassette and assert the replay hash.
**Bannedᚹ**
ᚠ constructing a model and asserting it holds what you passed in;
ᚠ asserting a constant equals itself;
ᚠ mocking the function under test;
ᚠ asserting only that ᛒno exception was raisedᛒ when there is an
output to check;
ᚠ snapshot tests of large blobs nobody reads.
Rulesᚹ
ᚠ Arrangeᚺ actᚺ assert. One behaviour per testᚺ named for the
behaviourᚺ for example `test_guarded_target_blocks_incapacitate`.
ᚠ Build worlds with the helpers in `tests/builders.py`
(`WorldBuilder().actor(ᛒcharᚹreyesᛒᚺ at=ᛒlocᚹlab_bᛒ).item(...)`). Do
not handᚠwrite long JSON in each test.
ᚠ Use `MockProvider` or a cassette for model calls. Do not use
`unittest.mock` on the gateway.
ᚠ Randomnessᚹ seed the run. When a test needs a specific rollᚺ
build that test's `Tuning` with `rolls.min_pᚹ 0` and `rolls.max_pᚹ
1` (the normal clamp would stop a roll being certain)ᚺ then set the
probability to 0 or 1. Do not patch the RNG.
ᚠ Randomnessᚹ seed the run. When a test needs a specific rollᚺ
build that test's `Tuning` with `rolls.min_pᚹ 0` and `rolls.max_pᚹ
1` (the normal clamp would stop a roll being certain)ᚺ then set the
probability to 0 or 1. Do not patch the RNG.
ᚠ Table tests (`pytest.mark.parametrize`) for formulasᚹ belief
updateᚺ vote scoreᚺ search chance.
## 12. C# (Unity client)
ᚠ Namespaces match assemblies (`HA.Net`ᚺ `HA.UI`ᚺ …). One public
type per file.
ᚠ MonoBehaviours wire scene objects to plain C# classes. Logic that
can run without a scene lives in a plain class with an editᚠmode
test.
ᚠ No magic numbers. Use a `ClientConfig` ScriptableObject
(timeoutsᚺ frame capsᚺ playback pacing from docs/07).
ᚠ `async`/`await` for all I/O. Results reach Unity objects only
through `MainThreadDispatcher`.
ᚠ `/// <summary>` XML docs on public membersᚺ one or two lines.
ᚠ The same nesting and parameter limits as Python apply.
ᚠ Never handᚠedit `HA.Core/Generated/`.
## 13. Review checklist
ᚠ ᚲ ᚷ ruffᚺ mypy and importᚠlinter pass.
ᚠ ᚲ ᚷ No dataclassᚺ `TypedDict`ᚺ `dictᚲstrᚺ Anyᚷ` or untyped
parameter.
ᚠ ᚲ ᚷ No import inside a function. No underscore name imported from
another module.
ᚠ ᚲ ᚷ No 1–3 line singleᚠuse helperᚺ and no forwarding wrapper.
ᚠ ᚲ ᚷ Nesting ≤ 3 blocks; call chain from the entry point ≤ 5
levels.
ᚠ ᚲ ᚷ New numbers are in `tuning.yaml`ᚺ and the subᚠmodel is passed
down as a parameter.
ᚠ ᚲ ᚷ Google docstringsᚺ shortᚺ without jargon.
ᚠ ᚲ ᚷ Tests exercise behaviour and assert on results.
