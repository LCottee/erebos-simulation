# 00 — Decision Log & Open Questions
Status keysᚹ **LOCKED** (agreed with project owner)ᚺ **PROPOSED**
(designer defaultᚺ build to it unless overturned)ᚺ **OPEN** (needs
owner decision; build behind a flag).
## Locked decisions
| ID | Decision | Rationale / notes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Dᚠ01 | Engineᚹ **Unity 6 LTSᚺ URPᚺ C#** | Owner preference;
strong 3D lightingᚺ render texturesᚺ Cinemachine for cinematic
scenes. |
| Dᚠ02 | Backendᚹ **Python 3.12ᚺ FastAPIᚺ Pydantic v2ᚺ asyncio**ᚺ
authoritative simulation | Owner's strongest language; clean
separation from rendering. |
| Dᚠ03 | Presentationᚹ **hybrid** — diegetic controlᚠroom hub +
fixedᚠcamera cinematic scenes | Distinctive visual identityᚺ low
perᚠroom art costᚺ avoids WASD. |
| Dᚠ04 | Player roleᚹ **Communications & Systems Officer**ᚺ
ordinary crew member with own secret and objective | Justifies hub
access; access can be revoked by NPC actions. |
| Dᚠ05 | Timeᚹ **actionᚠcosted clock** — time advances only when
the player commits an action | Hides LLM latency; no realᚠtime
waiting. |
| Dᚠ06 | Toneᚹ **psychological thriller + exactly one uncanny
element per run**ᚺ chosen randomly from anomaly modules (synthetic /
sample / signal) | Grounded and legible simulationᚺ with paranoia
hook and replay variety. |
| Dᚠ07 | Visibilityᚹ player sees **only what is legitimately
observable**; all else revealed in debrief | Preserves deduction
tension; makes the debrief the payoff. |
| Dᚠ08 | Run endᚹ **fixed deadline (relief aircraft 18ᚹ00 Day 1) OR
early collapse states** | Builtᚠin pacing; NPC actions can move or
kill the deadline. |
| Dᚠ09 | **Local play is the default and works offline.** The
player may instead attach their own API key for a provider they pay.
The game itself has no perᚠcall cost | Owner added an optional
remote path (Dᚠ27). |
| Dᚠ10 | Local inference runtimeᚹ **llama.cpp (`llamaᚠserver`)** |
Crossᚠplatform (CUDA/Vulkan/Metal)ᚺ bundleableᚺ JSONᚠschema
constrained outputᚺ parallel slotsᚺ prompt cache. Used whenever the
selected model is one of the packaged GGUFs. |
| Dᚠ11 | Hardwareᚹ **dev 24 GB GPU; players 12 GB min / 16 GB
recommended** | Design is tuned for ~4B–9B Q4 modelsᚺ the band that
fits 12 GB beside the client (Pᚠ10); 24 GB rig runs a larger
ᛒceilingᛒ model for comparison evals. |
| Dᚠ12 | Persistenceᚹ **SQLite via SQLAlchemy 2 (+ Alembic)**ᚺ one
DB file per run | Nothing for players to install; Postgres remains
possible for hosted/multiplayer. |
| Dᚠ13 | Player inputᚹ **typed free text**. Architecture keeps a
**voice seam** (`IVoiceProvider`ᚺ `voice_id` + `emotion` on every
dialogue line) for later local TTS | Reliability with local models;
TTS later. |
| Dᚠ13 | Player inputᚹ **typed free text**. Architecture keeps a
**voice seam** (`IVoiceProvider`ᚺ `voice_id` + `emotion` on every
dialogue line) for later local TTS | Reliability with local models;
TTS later. |
| Dᚠ14 | Custom Python agent runtime (no LangGraph) | Full control
over schedulingᚺ budgetsᚺ epistemics. |
| Dᚠ15 | Serverᚠauthoritativeᚺ multiplayerᚠcompatible actor model;
prototype is singleᚠplayer | Player = actor with `controllerᚹ
human`. |
| Dᚠ16 | Player is **playerᚠnamed**. Secret and core objective are
**dealt** and shown as Sealed Orders. The player does not choose the
objective | Closed Qᚠ01. |
| Dᚠ17 | Saves are **continueᚠonly** (one slotᚺ no reload of an
earlier point). The event log **commits every tick** (5
gameᚠminutes). A snapshot is written on that same cadenceᚺ on
shutdownᚺ and when the run ends | Ownerᚹ hourly autosave is too
coarse. A crash loses at most the tick in progress. Closed Qᚠ02. |
| Dᚠ18 | **Violence is in. The player can die.** Lethal outcomes
use one gate for every actorᚹ meansᚺ motiveᚺ opportunityᚺ trait.
Rare (target ≤ 1 death in ~30% of runs). A death is shown on the
channel that perceives it (scene or feed); an unperceived death is
found afterwards. A scenario may instead stage a specific death as
aftermath only. Explicitness is per scenario. Player death ends the
run and opens the debrief | Closed Qᚠ03. Overturns the old ᛒplayer
cannot die / deaths are offᚠscreenᛒ default. |
| Dᚠ19 | Player textᚹ NPCs react in character (abuse costs
relationship). A local classifier hardᚠblocks sexual content
involving minors and realᚠworld extremist content; that text is not
delivered and does not advance time | Closed Qᚠ04. |
| Dᚠ20 | Prototype cast is **6**. The engine refuses more than
**10**. A larger cast needs a new latency budget | Closed Qᚠ05. |
| Dᚠ21 | **No crossᚠrun memory.** Characters are recognisable by
personality only | Closed Qᚠ06. |
| Dᚠ22 | **Multiplayer is out of scope.** The actor model stays
compatible | Closed Qᚠ07. |
| Dᚠ23 | Replay variety is **authored scenario templates plus
procedural assignment**. Userᚠgenerated scenarios come later |
Closed Qᚠ08. |
| Dᚠ24 | NPC↔NPC romance is allowed. NPC↔player stays
**attachment / devotion**ᚺ without explicit content | Closed Qᚠ09.
|
| Dᚠ25 | An **effectsᚠintensity slider** is required. Prototype
copy is **English only** | Closed Qᚠ10. |
| Dᚠ26 | The install **packages a small allowlist of GGUFs**ᚺ each
checksummed. The player picks one of those. They cannot point the
game at an arbitrary local fileᚺ and the game does not download
weights. Adding or removing a packaged model is a release | Revises
the singleᚠfile pin. The weights that ship are still fixed by the
build. |
| Dᚠ27 | All model calls go through one **provider interface**. A
run uses either a packaged local model or an OpenAIᚠcompatible
endpoint with the player's key. The choice is fixed for that run.
Prompts and JSON schemas are shared; the manifest may override
sampling per local model | Ownerᚹ players choose a small local model
or bring a key for a stronger one. |
| Dᚠ28 | The model never calls a narrative verb. Its executable
choices are **primitive actions** with a written state changeᚺ plus
free text (dialogueᚺ notesᚺ a private intention). Schemes such as a
coup or a frame are sequences of those actions and of things the
character says | Ownerᚹ `take_control` and its relatives are not
tools. |
| Dᚠ28 | The model never calls a narrative verb. Its executable
choices are **primitive actions** with a written state changeᚺ plus
free text (dialogueᚺ notesᚺ a private intention). Schemes such as a
coup or a frame are sequences of those actions and of things the
character says | Ownerᚹ `take_control` and its relatives are not
tools. |
| Dᚠ29 | **Boardᚠgame rules layer** (docs/04)ᚹ character ability
cards with limited usesᚺ item limitsᚺ a public suspicion track
(clear / suspect / guilty)ᚺ leverage and favour cardsᚺ meetings
with one nomination each and a vote thresholdᚺ one resolution per
meetingᚺ a sixᚠseat manifestᚺ and a fixed resolution order inside
each tick | Ownerᚹ actions should feel like Stationfall and Blood on
the Clocktowerᚺ concrete and readable |
| Dᚠ30 | **The game is tilted toward the playerᚺ not fair to
NPCs.** The director becomes a Storyteller (docs/06) that may
handicap and steer NPCs for the player's drama. It may not edit
truth retroactivelyᚺ and it may not cheat the playerᚹ no false
system UI without an inᚠworld forgeryᚺ and no death or detention
without a prior perceivable warning plus a reaction window | Ownerᚹ
unlike a table of humansᚺ NPCs can be unbalanced in the player's
favour |
| Dᚠ31 | **Code standards in docs/11 are binding** and enforced in
CI where a tool can check them. Highlightsᚹ Pydantic models for all
structured dataᚺ imports at the top onlyᚺ underscore names are
moduleᚠprivateᚺ at most 3 nested blocksᚺ call depth of 5 or lessᚺ
every tunable number in `content/tuning.yaml`ᚺ Google docstringsᚺ
behaviourᚠlevel tests | Ownerᚹ the prototype will be built by
smaller coding modelsᚺ so the rules must be explicit and checkable |
| Dᚠ32 | **Detention and incapacitation do not end the run.** A
detained player plays on from isolationᚹ talk to visitorsᚺ bargainᚺ
lobby for a `clear` voteᚺ or escape (docs/04 §7.3). Incapacitation
is a time skip. Only deathᚺ a decisive objectiveᚺ the player's own
snowcat escape (act 3 only)ᚺ being strandedᚺ or the station
emptying out end the run early (docs/01 §3) | Ownerᚹ an early game
over at 10ᚹ00 is unfairᚺ and the scenario deliberately makes the
player a suspect. |
| Dᚠ33 | **Live runs vary; recorded runs replay.** NPC choices come
from a sampled LLM and the player is freeᚺ so the same seed plays
differently. Seed + player commands + recorded LLM responses must
reproduce the event log exactly (docs/09 §3.5) | Ownerᚹ the
simulation cannot be deterministic with temperature > 0ᚺ and that's
fine. |
| Dᚠ34 | **Conversation timeᚹ 5 gameᚠminutes per exchange**
(`rules.conversation_exchange_min`). Gameᚠminutes per real minute
is a tracked metric from M2ᚺ target 16–24 | A day must fit 30–45
real minutes; 2 minutes per message made talking stall the clock. |
| Dᚠ35 | **Recordings are overwritten after 6 hoursᚺ and the
station shows it.** The CAMNET terminal app shows each reel's
overwrite time and the PA announces the night reels' overwrite 30
minutes ahead | Ownerᚹ keep the opening dilemma (watch footage or
interview people)ᚺ but never as a hidden trap. |
| Dᚠ36 | **Rules gate what NPCs disclose; the model only phrases
it.** Before each talker callᚺ code picks concealᚺ coverᚺ evade or
reveal for each secret the topic touches (docs/03 §6.1). The talker
sees only the cover story or a ᛒkeep this privateᛒ note unless the
mode is reveal. Each NPC's own recent timeline is in its prompt so
innocent NPCs answer instead of inventing | Ownerᚹ a 4–9B model
given a secret leaks it; one given no timeline confabulates. |
| Dᚠ36 | **Rules gate what NPCs disclose; the model only phrases
it.** Before each talker callᚺ code picks concealᚺ coverᚺ evade or
reveal for each secret the topic touches (docs/03 §6.1). The talker
sees only the cover story or a ᛒkeep this privateᛒ note unless the
mode is reveal. Each NPC's own recent timeline is in its prompt so
innocent NPCs answer instead of inventing | Ownerᚹ a 4–9B model
given a secret leaks it; one given no timeline confabulates. |
| Dᚠ37 | **Pleasᚹ the formula sets the dispositionᚺ the model
decides.** The plea formula (docs/04 §16) picks how the attacker is
prompted (inclinedᚺ tornᚺ set on it). The model reads the player's
freeᚠtext plea and returns `relent`. Recorded like any LLM call |
Ownerᚹ lets the words of a plea matter and allows creative pleasᚺ
with temperature adding variation. |
| Dᚠ38 | **What the player heard wins.** If an NPC's spoken line
and its structured decision disagree after one repairᚺ the decision
is set to match the line. An accepted request the NPC can do now is
executed next tick by a reactive rule | Ownerᚹ an NPC saying ᛒsureᚺ
hereᛒ and then not doing it reads as a bugᚺ not a lie. |
| Dᚠ39 | **Fewerᚺ meaningful attributes.** Stored affect is
`stress` only. Relationships are trustᚺ affinityᚺ fear and labels;
obligation and the player record are computed. Every trait and skill
has at least one rule that reads it (docs/02 trait table) | Ownerᚹ
every attribute must do something distinct in rules or promptsᚺ or
be removed. |
| Dᚠ40 | **A helpless player is never attacked.** No `kill`ᚺ
`incapacitate`ᚺ `restrain` or `detain` is legal against an
`incapacitated` or `critical` player. A restrained player's reaction
window offers only `call_for_help` and `plead` (docs/04 §5.1ᚺ §16) |
Ownerᚹ the player must always be able to respond to a reaction
window. |
| Dᚠ41 | **`critical` is gated like a kill.** A wounding blow
becomes `critical` only if the attacker would pass every lethal gate
against the target and the death cap (dead plus critical) has room
(docs/04 §5.1) | Ownerᚹ no back door to deaths the kill rules
forbid. |
| Dᚠ42 | **Beliefs go down as well as up.** A believed
contradicting claim or contradicting knowledge lowers the
contradicted beliefᚺ and inferred beliefs built on it are
recomputed. A caught lie costs trust onceᚺ through
`relationship_rules.yaml` only (docs/02 §2.3–2.4) | Ownerᚹ defencesᚺ
alibis and `clear` votes need a way to work. |
| Dᚠ43 | **Only credible threats pry out secretsᚺ and never
crimes.** Fear opens `reveal` only after a threat backed by a
visible lethal item or leverage on that NPCᚺ and never for a
crimeᚠtagged secret. Repeated threats count less (docs/03 §6.1ᚺ
docs/02 §3) | Ownerᚹ stops ᛒthreaten until it confessesᛒ as a cheap
win. |
| Dᚠ44 | **Clarify fixes the player's own record; the NPC heard
what it heard.** The secret guard works on a short stream holdback
and cuts the line to a deflectionᚺ with no retry (docs/03 §6.3) |
Ownerᚹ the player never sees words the simulation then contradicts.
|
| Dᚠ45 | **No cheap early endings.** Boarding is automatic at the
deadline tick for those at the airstrip (nobody boards early); the
snowcat works only in act 3; an attendee locked out of a meeting
votes by intercom; alarms have a stationᚠwide cooldown (docs/04 §5ᚺ
§7.2) | Ownerᚹ ᛒearly endings only if they serve fun gameplayᛒ. |
| Dᚠ46 | **What the player is watching is world state.**
`World.player_channels` (cameras and audio) is written by
`watch_feed` / `monitor_feeds` and read by perception (docs/02 §1.2)
| Ownerᚹ perception depends on itᚺ so replay must see it. |
| Dᚠ46 | **What the player is watching is world state.**
`World.player_channels` (cameras and audio) is written by
`watch_feed` / `monitor_feeds` and read by perception (docs/02 §1.2)
| Ownerᚹ perception depends on itᚺ so replay must see it. |
| Dᚠ47 | **A locked door is learned by trying it.** A move that
fails `door_state` gives only the mover a `door_seen <door> locked`
fact; `KnownWorld.door_locked` is built from itᚺ so the move is no
longer offered unless the actor holds the door's tag. The reading
stays until the actor learns otherwise (closes Qᚠ12) | Ownerᚹ ᛒthey
learn it's locked when they try to open itᛒ. |
| Dᚠ48 | **No doorᚠlog trace without a keycard.** A player with no
keycard writes no doorᚠlog line (closes Qᚠ13ᚺ keeps Iᚠ07) | Owner.
|
| Dᚠ49 | **The player can enter the cold store.** `doorᚹcold_store`
needs its own `cold_store` tagᚺ held by the player and the science
staff (Okaforᚺ Haleᚺ Vahl). The door stays `restricted`ᚺ so the
`systems` tag still cannot open it remotely. docs/05 §5's noᚠNPC
path ᚦe3ᚺ e5ᚱ is reachable again (closes Qᚠ14) | Ownerᚹ ᛒgive
player cold store accessᛒ. |
## Proposed designer defaults (build to these unless overturned)
| ID | Proposal | Why |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Pᚠ01 | Settingᚹ **Erebus Deep Field Station**ᚺ Antarctic plateauᚺ
altᚠ1987ᚺ corporateᚠfunded (ᛒHalvorsenᚠTieu Applied Sciencesᛒ) |
Retroᚠfuturist hardware is diegetically justified; isolation is
natural. |
| Pᚠ02 | Castᚹ **6 authored NPCs + player** for prototype;
personalities fixedᚺ roles/secrets/objectives drawn from pools per
run | Recognisable charactersᚺ variable circumstances (brief §13). |
| Pᚠ03 | Central incidentᚹ **sample ERBᚠ7 missing from cold
store**ᚺ discovered 06ᚹ00 | Containedᚺ physicalᚺ evidenceᚠrich. |
| Pᚠ04 | Tick = **5 gameᚠminutes**; action costs are multiples of 5
| Granular enough for interleavingᚺ cheap enough to simulate. |
| Pᚠ05 | NPC↔NPC conversations resolve as **structured exchanges**;
prose rendered lazily | Saves ~80% of inference; prevents
crossᚠcharacter info leakage in prompts. |
| Pᚠ06 | On each strategic turn the model picks **one legal
primitive** from a simᚠbuilt listᚺ and may rewrite a private
intention sentence. It does not adopt a plot template | Small models
will not reliably expand an abstract plan. The story has to fall out
of concrete moves plus speech (Dᚠ28). |
| Pᚠ07 | Eventᚠsourced persistence (appendᚠonly events). Commit and
snapshot cadence is **Dᚠ17** (every tick)ᚺ not every inᚠgame hour |
Replayᚺ debrief and crash recovery all fall out of the log. |
| Pᚠ08 | NPCs can **incapacitateᚺ detainᚺ sabotageᚺ endanger and
kill**ᚺ under the gate in **Dᚠ18** | Same gate for the player.
Thriller stakesᚺ rare lethal outcomes. |
| Pᚠ09 | Player death is an early collapse (`you_died`) and goes
straight to the debrief. Being stranded (the deadline passes with no
aircraft) ends the run as well. Detention and incapacitation do not
(Dᚠ32)ᚺ and neither does having a secret exposed | The player is an
actor (Dᚠ15). Death is rare because the gate is strictᚺ not because
the player is immune. |
| Pᚠ10 | Packaged locals are small instruct models that fit the 12
GB floor at 4ᚠbit (the practical band is about 4B–9B). Every
cognition profile uses whichever model the run selected. Each file's
licence must allow commercial redistribution | A 27B weight does not
fit the minimum spec beside the client. The remote path is how a
player reaches a larger model (Dᚠ27). |
| Pᚠ11 | Portraitsᚹ **2D highᚠquality portraits with 6 expression
variants**ᚺ CRT/scanline treatment; camera feeds use **lowᚠpoly
standᚠins in grainy lowᚠres render** | Strongest visual identity
per unit of art effort. |
| Pᚠ12 | Localᚠonly opsᚹ bind `127.0.0.1`ᚺ perᚠlaunch bearer tokenᚺ
**no Redis and no hosted tracing** (Langfuse etc.). LLM traces live
in the run's SQLite `llm_calls` table | Ships offline; nothing for
the player to install. A hosted tracer can be added for dev later
behind a flag. |
| Pᚠ13 | Player commands name an **affordance id** plus paramsᚺ and
are **idempotent** (`client_cmd_id`). The client never sends a raw
verb. Results stream over the WebSocket | Stops double
timeᚠadvances on retry and stops truth leaking through error
strings. |
| Pᚠ14 | The shareᚠcard **image is composited by the Unity client**
from a structured payload | The backend stays headless and testable
without an image library. |
| Pᚠ15 | Each primitive action declares `perception_scope`ᚹ
`local`ᚺ `station_audio`ᚺ `log`ᚺ or `none`. PAᚺ alarms and
lifeᚠsupport warnings are `station_audio` | Interruptions and ᛒwho
heard itᛒ stay dataᚺ matching docs/01 §4. |
| Pᚠ16 | HQ and the relief aircraft are **scripted radio content**ᚺ
not LLM agentsᚺ in the prototype | Stops the model inventing
outsideᚠworld facts. Crew are the only minds. |
## Implementation notes from the M0/M1 build
These refine the design docs where the code had to pick a concrete
shape. They are binding until a doc section absorbs them.
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ01 | **Vocabulary additions.** `is_in(itemᚺ holder)` records
where an item was put or found. `door_set(doorᚺ locked\|unlocked)`
is the subject of a terminal door log lineᚺ which does not name who
used the terminal | `content/predicates.yaml` |
| Iᚠ02 | **Action schema additions.** `ActionParams.claims` carries
the propositions a `converse` / `say` asserts (M1 has no LLM to pick
them). Param source `doors_all`. Checks `at_terminal`ᚺ
`in_conversation`; `has_access` also takes `door` (own tagᚺ or
`systems` for an unrestricted door). Effect `set_channels`. Executor
`end_conversation`. `cost_min` is an intᚺ `travel`ᚺ `paramᚹ<field>`
or `rules.<key>` | `content/actions/`ᚺ `sim/rules/` |
| Iᚠ03 | **Shared types.** `ItemProperty` and `PublicIncident` live
in `core` because both truth and `KnownWorld` use them.
`Assertion.evidence` feeds the belief formula's evidence term |
`core/models.py`ᚺ `epistemics/models.py` |
| Iᚠ04 | **Placeholder ids.** Rules and minds steps write
`factᚹpending_N`ᚺ `claimᚹpending_N`ᚺ `logᚹpending_N`ᚺ `evtᚹpending`.
`runtime.ids.commit_ids` swaps each for the next counter value at
commitᚺ so ids depend only on commit order | `runtime/ids.py` |
| Iᚠ04 | **Placeholder ids.** Rules and minds steps write
`factᚹpending_N`ᚺ `claimᚹpending_N`ᚺ `logᚹpending_N`ᚺ `evtᚹpending`.
`runtime.ids.commit_ids` swaps each for the next counter value at
commitᚺ so ids depend only on commit order | `runtime/ids.py` |
| Iᚠ05 | **Options are reᚠchecked at run time.** A proposal that is
not a completing activity must match an option from the actor's own
`KnownWorld` (free textᚺ claims and the camera list excepted)ᚺ or
it fails with `not offered`. `validate` then checks truth. This
stops a script or a malformed model reply from acting on an item the
actor has not found | `runtime/turn.py`ᚺ `sim/rules/legal.py` |
| Iᚠ06 | **Private facts.** A fact an event grants to one actor
directly (inspectᚺ a search find) is not shared by perception with
onlookers. Onlookers see the actionᚺ not what it revealed | `sim/
perception.py` |
| Iᚠ07 | **Door logs need a keycard.** Passing a logged door writes
a `door_open(keycardᚺ location)` line only if the actor carries
their own keycard | `sim/rules/effects.py` |
| Iᚠ08 | **Within a bandᚺ proposals resolve one after another** in
the docs/04 §11 orderᚺ each validated against the state left by the
previous one | `runtime/turn.py` |
| Iᚠ09 | **Runtime event types.** `command` (a player commandᚺ root
cause of its tick)ᚺ `tick`ᚺ `perceived`ᚺ `<def>.started`ᚺ
`beliefs_updated`ᚺ `caught_lying`ᚺ `inference`ᚺ `commitment_kept/
broken/void`ᚺ `relationships_updated`ᚺ `objectives_resolved`ᚺ
`run_ended` | `runtime/turn.py` |
| Iᚠ10 | **Start location is content.** `locations.yaml` has
`start_location` (the briefing room); M1 builds the startᚠofᚠday
world from static content until the M3 generator exists | `scenario/
static.py` |
| Iᚠ11 | **Snapshots every tickᚺ resume from the latest.** RNG
stream states are saved in `RuntimeState`; a resumed run continues
with the same event log hash as an uninterrupted one | `runtime/
checkpoint.py` |
## Implementation notes from the M2–M6 build
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ12 | **LLM profiles live in `content/llm.yaml`** (sampling per
profileᚺ hardware tiersᚺ the repair messageᚺ hardᚠblock rules)ᚺ not
`llm/profiles.yaml`. Prompt text is `content/prompts/<profile>.yaml`
| `content/llm.yaml`ᚺ `content_schemas/models.py` |
| Iᚠ13 | **`latency.p0_timeout_s` (20 s)** caps a whole talker
call; after it the NPC says a stall line.
**`latency.llama_ready_timeout_s` (120 s)** caps llamaᚠserver start
| `content/tuning.yaml` |
| Iᚠ14 | *Superseded by Iᚠ46.* **The night is executorᚠdriven**
(docs/05 §3 step 6)ᚹ a throwaway run from 00ᚹ00 where each step
validates and executes like play (no offer filter; a failed step
fails the attempt). Sleepers in `night_location` are `incapacitated`
and perceive nothing until their first step; at 06ᚹ00 all wake in
`start_location`. `hide_item` walks to its container first and only
draws reachable containers. The run continues the night's id
counters (`GeneratedScenario.counters`). Every character carries a
keycard so door logs can name them. Openᚹ `camera_toggle` needs
`systems`ᚺ so an adminᚠholder accomplice reᚠrolls | `scenario/
night.py`ᚺ `scenario/generator.py` |
fails the attempt). Sleepers in `night_location` are `incapacitated`
and perceive nothing until their first step; at 06ᚹ00 all wake in
`start_location`. `hide_item` walks to its container first and only
draws reachable containers. The run continues the night's id
counters (`GeneratedScenario.counters`). Every character carries a
keycard so door logs can name them. Openᚹ `camera_toggle` needs
`systems`ᚺ so an adminᚠholder accomplice reᚠrolls | `scenario/
night.py`ᚺ `scenario/generator.py` |
| Iᚠ15 | **IᚠPAIR matches docs/05 §5** (s1ᚺ s1bᚺ e2 with `by_do`ᚺ
e5 as the CAMᚠ03 tape entry of the culprit's corridor hop).
Evidence nodes point at real artifactsᚹ the step's log lineᚺ the
tape entry's event idᚺ a witness who perceived the move.
`item_trace` nodes create their trace item after the night instead
of forcing a trace rollᚺ since no executor writes `glove_fibres` or
`tool_marks`. With Dᚠ49 the coldᚠstore trace `e3` counts for the
player too | `content/scenarios/erebus/incidents/i_pair.yaml` |
| Iᚠ16 | **Container slot tokens.** `contᚹculprit_locker` resolves
by replacing the slot name with the assigned actor's short id
(`contᚹhale_locker`). A missing container falls back to the next
`to_one_of` entry that exists | `scenario/generator.py` |
| Iᚠ17 | **Truth stays serverᚠside in `RunContext.truth`**
(`ScenarioTruth`ᚹ rolesᚺ secretsᚺ evidenceᚺ red herringsᚺ hiding
placeᚺ night linesᚺ validator paths). It is saved in run meta and
only read by the debrief and the dev routes | `runtime/context.py`ᚺ
`runtime/checkpoint.py` |
| Iᚠ18 | **Generated trace item ids** are `itemᚹ<node>_trace` (for
example `itemᚹe3_trace`) | `scenario/generator.py` |
| Iᚠ19 | **`LogLine.source` adds `timelapse`** for timeᚠlapse lines
built from the player's journal | `api/dto/player.py` |
| Iᚠ20 | **Player conversation exchange.** The NPC's reply is
decided before the exchange tick and passed to `advance` as `extra`;
an NPC's `end_conversation` runs afterwards with `run_instant`ᚺ
because the instant band resolves first inside a tick | `api/
session.py`ᚺ `runtime/turn.py` |
| Iᚠ21 | *Superseded by Iᚠ34ᚺ Iᚠ56ᚺ Iᚠ57 and Iᚠ59; only wholeᚠslice
`view.delta` remains.* **Placeholder API behaviour.** Activities are
not interruptible yetᚺ conversation ticks are not held backᚺ
`view.delta` replaces whole changed slicesᚺ `PUT /system/provider`
only updates the inᚠprocess selection (no credential storeᚺ no
probe) | `api/session.py`ᚺ `api/routes/system.py` |
| Iᚠ22 | **Client fixtures.** `tools/export_fixture.py` plays a
fixed script on seed 3 with the `MockProvider` and writes `fixtures/
client/` (start viewᚺ recorded envelope streamᚺ end view). M4 reads
these instead of a live backend | `backend/hidden_agenda/tools/
export_fixture.py`ᚺ `fixtures/client/` |
## Implementation notes from the taskᚠcard pass
These came out of the `docs/tasks/` cards. Like Iᚠ01 to Iᚠ22 they
bind until a design doc absorbs them.
### Rules
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ23 | **Cost forms.** `cost_min` also takes `window_rate` and
any `<section>.<key>` tuning path (for example
`meeting.address_min`). New tuning `rules.guard_min` (60) |
`content_schemas/models.py`ᚺ `sim/rules/` |
| Iᚠ24 | **Action schema additions.** `CheckSpec.any_of`;
`ParamDef.optional`; param sources `locations_all`ᚺ
`items_held_here`ᚺ `meeting_present_any`; the `$here` token in
`move_item`; `ActionDef.reaction` (opens the player's reaction
window)ᚺ `warns` (threat or accusation aimed at the player)ᚺ
`target_trigger`ᚺ `interpreted`ᚺ `fulfils`ᚺ `anim` and
`target_anim`. `whoᚹ storyteller` and `whoᚹ system` defs are never
offered to anyone. They exist so staged and module events get normal
| Iᚠ24 | **Action schema additions.** `CheckSpec.any_of`;
`ParamDef.optional`; param sources `locations_all`ᚺ
`items_held_here`ᚺ `meeting_present_any`; the `$here` token in
`move_item`; `ActionDef.reaction` (opens the player's reaction
window)ᚺ `warns` (threat or accusation aimed at the player)ᚺ
`target_trigger`ᚺ `interpreted`ᚺ `fulfils`ᚺ `anim` and
`target_anim`. `whoᚹ storyteller` and `whoᚹ system` defs are never
offered to anyone. They exist so staged and module events get normal
perception. Perception scope `target`ᚹ only the targets perceiveᚺ on
the `told` channel | `content/actions/`ᚺ `content_schemas/models.py`
|
| Iᚠ25 | **Open affordances.** A param with many values is sent as
a `ParamSpec` (`PlayerOption.open_params`)ᚺ and the client picks
from the listed options instead of getting one affordance per value
| `runtime/player.py`ᚺ `api/project.py` |
| Iᚠ26 | **Small rulings.** Carried items with concealment 0 are
visible to occupants. Remnants of a destroyed item go to the room.
Sabotage leaves no item trace. A forged log line is a `was_at` with
`door_badge` text. `spoof_message` is its own def. A bug hears the
social band only. `expose` works from anywhereᚺ over the PA.
`flag_suspect` needs evidence that names the targetᚺ and the
evidence is shown to the room | `content/actions/`ᚺ `sim/rules/` |
| Iᚠ27 | **Meetings.** The meeting pauses between ticks
(`PausedTick` reason `meeting_turn`)ᚺ and only a turnᚠending
command answers it. `advance` keeps ticking on its own while a
meeting the player attends runs. The player gets a floor turn every
round but nominates once. The floor closes after a round with no
nominationᚺ at `max_nominations`ᚺ or at `closes_by_t`. Threshold is
ceil(voting crew / 2). Attendance is the reactive rule
`attend_meeting`; someone with no passable route votes by intercom.
Seated NPCs skip cognition | `sim/meeting.py`ᚺ `runtime/turn.py` |
| Iᚠ28 | **Reaction window.** A real midᚠtick pause
(`PausedTick.tick_id`ᚺ `resolve_tick` / `resume_tick`). A second
attacker in the same tick is revalidated on resume and opens its own
window. `react` costs 0. Flee destinations are adjacent rooms the
player does not know to be locked. `call_for_help` moves responders
in next tickᚺ and a free responder in the room blocks the held
attack. Restraining needs a second free person in the room.
`Actor.held_by` records who holds someone | `runtime/turn.py`ᚺ `sim/
rules/executors/combat.py` |
| Iᚠ29 | **Detention.** Detaining needs the target restrained or
incapacitatedᚺ or security or the commander acting on someone not
`clear` (any target under martial law). Escort is a standing
activityᚺ one hop per tick by `sim.derived.route_next`ᚺ and locks
the cell door on arrival. `escape` needs the cell door picked.
Recapture gives the detainer a guard activity
(`rules.redetain_guard_min`) | `content/actions/detain.yaml`ᚺ `sim/
rules/` |
| Iᚠ30 | **Command.** Commander verbs as in docs/04 §7.4ᚺ plus
checks `target_access`ᚺ `systems_admin`ᚺ and `is_commander` with
`valueᚹ false`. `clock_step` now expires lockdownᚺ brownout and
successor backing | `content/actions/`ᚺ `sim/tick.py` |
| Iᚠ31 | **Boarding and end order.** `Location.boarding` marks the
airstrip. At the deadlineᚺ freeᚺ seatedᚺ notᚠguilty actors there
departᚺ and only if the radio is up (otherwise nobody boardsᚹ
stranded). End orderᚹ `you_died`ᚺ deadline (`deadline` if the player
boardedᚺ else `stranded`)ᚺ `player_departed`ᚺ `decisive_objective`ᚺ
`station_collapse` (fewer than `rules.min_free_npcs` free NPCs).
Reactive rule `board_aircraft` walks NPCs to the airstrip | `sim/
tick.py`ᚺ `runtime/turn.py` |
| Iᚠ31 | **Boarding and end order.** `Location.boarding` marks the
airstrip. At the deadlineᚺ freeᚺ seatedᚺ notᚠguilty actors there
departᚺ and only if the radio is up (otherwise nobody boardsᚹ
stranded). End orderᚹ `you_died`ᚺ deadline (`deadline` if the player
boardedᚺ else `stranded`)ᚺ `player_departed`ᚺ `decisive_objective`ᚺ
`station_collapse` (fewer than `rules.min_free_npcs` free NPCs).
Reactive rule `board_aircraft` walks NPCs to the airstrip | `sim/
tick.py`ᚺ `runtime/turn.py` |
| Iᚠ32 | **Social currency.** Leverage comes from knowing a
`has_secret` fact for an unexposed secretᚺ or holding a
`proof_item_kinds` item; one card per holder and secret; rumours
give none. A kept `promise` earns a favour. Demands are built from
`sim/demands.py` `demand_menu` and checked per target by
`demand_fits`. NPC answers to blackmail and favours are formulas
over fearᚺ vindictivenessᚺ loyalty and trust (`social.*` tuning).
New predicates `backed_successor_is`ᚺ `has_access`ᚺ `voted`ᚺ
`nominated` | `social/leverage.py`ᚺ `sim/demands.py` |
| Iᚠ33 | **Abilities.** `abilities.yaml` covers every docs/04 §4.1–
4.3 card. `ItemPropertyDef.analysis_only` properties show only to
`analyse_sample`. Passivesᚹ `overlooked`ᚺ `pick_lock_bonus`ᚺ
eavesdroppersᚺ `cold_immunity`. Frostbite now impairs anyone
outdoors past `outdoor_safe_min`. Grants come from rolesᚺ
`SecretDef.abilities`ᚺ and `content/anomalies/<id>/anomaly.yaml`.
Multiᚠtick defs spend their use at completion | `content/
abilities.yaml`ᚺ `scenario/generator.py` |
| Iᚠ34 | **Interrupts.** `advance(stop_when=...)` stops after the
tick that triggers it. Refund = unpaid minutes. `partialᚹ
proportional` defs complete on their paid shareᚺ and others stop
with an `action_interrupted` event | `runtime/turn.py` |
### Agents
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ35 | **Followᚠthrough.** An idle NPC that is not due for a
strategic turn takes the next step of its intention when the top
option beats the runnerᚠup by `followup_margin` and touches an
intention targetᚺ up to `followup_max_chain` steps. Urgent events
use `urgent_gap` (`ActionDef.target_trigger`ᚺ attack witnesses) |
`agents/follow.py`ᚺ `runtime/cognition.py` |
| Iᚠ36 | **Completes and compliance.** `ObjectiveView.believed_met`
and `unmet_predicates` come from evaluating the condition under
`KnownSource`. Compliance = compliance × max(fearᚺ obligation) +
ally_compliance × loyalty − vindictive_resist × vindictivenessᚺ
floored at 0. `KnowledgeView.obligations` is computed (Dᚠ39) |
`runtime/knowledge.py`ᚺ `agents/options.py` |
| Iᚠ37 | **Memories and reflection.** One memory per perceived
event with a templateᚺ capped at `memory.max_kept` (reflections are
never dropped). The reflector (P2) runs at most every
`reflect_every_min` with at least `reflect_min_memories` new
memoriesᚺ must cite memory idsᚺ and its player notes go to
`PlayerProfile.notes` | `runtime/memory.py`ᚺ `content/prompts/
reflector.yaml` |
| Iᚠ38 | **NPC↔NPC exchanges** resolve in `plan_tick` into
`ActionParams.exchange` (goals plus ordered public lines). Prose is
rendered lazily per tick for exchanges the player heard. Deviation
from docs/03 §7ᚹ `ConversationRecord.prose` is `listᚲProseLineᚷ`
(speaker + text)ᚺ so overheard lines keep their speaker | `runtime/
exchange.py`ᚺ `agents/exchange.py` |
| Iᚠ38 | **NPC↔NPC exchanges** resolve in `plan_tick` into
`ActionParams.exchange` (goals plus ordered public lines). Prose is
rendered lazily per tick for exchanges the player heard. Deviation
from docs/03 §7ᚹ `ConversationRecord.prose` is `listᚲProseLineᚷ`
(speaker + text)ᚺ so overheard lines keep their speaker | `runtime/
exchange.py`ᚺ `agents/exchange.py` |
| Iᚠ39 | **Interpreter.** `interpreted` defs (`public_statement`ᚺ
`address_room`ᚺ `address_person`) get claims from one P0 call before
execution. The prompt holds only public names and predicates. Replay
derives the claims from the cassette | `runtime/interpret.py` |
| Iᚠ40 | **Stream holdback** is measured in charactersᚹ
`talker.stream_holdback_chars` (24). Secret keywords are regexes and
are matched with `re.search` | `llm/streaming.py` |
| Iᚠ41 | **Talker rules.** A topic is the sorted entity ids named
in the player's line; repeats cost extra patienceᚺ and `cover`
becomes `evade` once a topic has been pressed twice. Zero patienceᚹ
the NPC leaves and avoids the player for `avoid_min`. A reply
opening with an `accept_words` word turns a refusal into acceptance.
An accepted request the NPC can do now is queued for its next tick
(Dᚠ38). Clarify follows docs/03 §6.3ᚹ what the NPC heard stands |
`agents/talker.py`ᚺ `runtime/conversation.py` |
| Iᚠ42 | **Speculation.** Nextᚠtick strategist calls run at P2
while the player reads. An answer is used only if the fresh request
hashes the same. Uncommitted answers wait in `Cassette.pending`;
unused ones are logged with `committedᚹ false`ᚺ and replay serves
committed answers only | `runtime/cognition.py`ᚺ `llm/cassette.py` |
| Iᚠ43 | **Vote override and plea.** Profiles `vote` and `plea`
(prompts are keyed by profileᚺ so neither can share `talker` or
`strategist`). The vote call happens only for an NPC whose live
intention names the nominee or nominatorᚺ and stores
`Nomination.overrides`. The plea is one P0 call with the disposition
word; `relent` goes on `ActionParams.relent` | `runtime/vote.py`ᚺ
`runtime/plea.py` |
| Iᚠ44 | **One prompt per profile.** Every prompt in `content/
prompts/` has its own sampling profile in `content/llm.yaml`. Added
in this passᚹ `reflector`ᚺ `negotiator`ᚺ `interpreter`ᚺ `vote`ᚺ
`plea`ᚺ `flavour`ᚺ `thread_prose`ᚺ `probe` | `content/llm.yaml`ᚺ
`content/prompts/` |
### Storyteller
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ45 | **Storyteller layout.** Pure policy in `director/`
(metricsᚺ deckᚺ policy); `runtime/director_inputs.py` is the only
place the director reads truth. `DirectorState` stays in
`World.director` (docs/02ᚺ docs/06 §A5b). All scenario cards are
drawn (docs/06 §A3 gives no sampling rate). Deckᚠonly effects
`meeting`ᚺ `radio_incoming`ᚺ `deadline_shift`ᚺ `drop_item`. S1
holds only strategic proposals. S4 clamps every belief write in
`ClaimLedger.set_belief`. S5 tells are rolled on the director
stream. S7 false readings cover searchᚺ read_logs and medical_scan.
Situational templates are split into `player_templates` and
`npc_templates` | `director/`ᚺ `runtime/storyteller.py` |
### Scenario
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ46 | **Executorᚠdriven night** (replaces Iᚠ14). A throwaway run
from 00ᚹ00ᚺ with each step validated and executed like play.
Everyone sleeps in `locations.night_location` (incapacitated) and
wakes at their first step; at 06ᚹ00 everyone moves to
`start_location`. Night id counters carry into the run. Multiᚠhop
moves use a BFS route. Rolesᚹ the culprit firstᚺ then
`slot_requires` slots after secrets | `scenario/night.py`ᚺ
`scenario/generator.py` |
| Iᚠ47 | **Incidents.** All six templates. Singleᚠculprit templates
use an `unwitting_helper` slot to take CAMᚠ05 offline.
`IncidentTemplate.requires_secret` gives a slot to the holder of a
listed secret | `content/scenarios/erebus/incidents/` |
| Iᚠ48 | **Secrets and objectives.** All 18 docs/05 secrets. New
`SecretDef.module`ᚺ `requires`ᚺ `partner` (mutual → `lover`ᚺ
oneᚠway → `crush`). `player_eligible` now means the player may hold
it too. Anomaly secrets are forceᚠdealtᚺ never poolᚠdealt.
Relationship priors come from personality cores. Several core and
situational objectives added (see Known gaps for the rest) |
`content/secrets/`ᚺ `content/objectives/` |
| Iᚠ49 | **Validator checks.** Recording nodes count only with a
review window of at least `min_review_window_min`. Convictableᚹ on a
throwaway run the player presents every path artifact and accusesᚺ
and the formula vote must pass. Interestᚹ at least `min_conflicts`
conflictsᚺ a seat for everyoneᚺ and no hidden attachment. To let
inference fireᚺ `show_evidence` also shares the presenter's `is_in`
factsᚺ and `ItemPropertyDef.public` properties (such as
`keycard_of`) are known to everyone from the start | `scenario/
validator.py` |
| Iᚠ50 | **Erasedᚠfootage interlock.** The holder of the secret
tagged `erased_footage` gets an `ErasedWindow` of
`generator.erased_window_min` (40) ending `erased_overlap_min` into
the incident windowᚺ on a camera no recording node usesᚺ plus their
own `erased` fact. It applies to any holderᚺ not only the player |
`scenario/generator.py` |
| Iᚠ51 | **Anomaly ticks.** `AnomalyModule.tick(ctxᚺ truth)` runs
right after the clock event. Sampleᚹ carrying the loose sample or
sharing its room raises exposure; levels shift traitsᚺ impair at
`impaired_at_level`ᚺ show as `exposure_signs`ᚺ and pull the actor
toward the sample. Syntheticᚹ a `feed_glitch` on brownout and an
`anomalous` medical scan. Signalᚹ a scheduled `SignalReceived`ᚺ
heard with `signal_ear`ᚺ shown in `signal_log` | `scenario/
anomalies/` |
| Iᚠ52 | **Flavour pass.** `runtime/flavour.py`ᚺ P1ᚺ
`latency.flavour_timeout_s` (30). It writes `Flavourᚦbriefingᚺ
biosᚱ`ᚺ checked for one bio per NPCᚺ no unknown namesᚺ and no
secret keywords. Fallback text is in `flavour.yaml`. Shown as
`Dossier.public_bio` and `SelfSlice.briefing` | `runtime/flavour.py`
|
### Debrief and dev
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ53 | **Thread prose.** A P3 pass starts on `run.ended`. Every
sentence must cite an event in the threadᚺ with no outsider namesᚺ
within `debrief.prose_words` ᚲ80ᚺ 240ᚷ. The `threads` section is
`readyᚹ false` until `debrief.section_ready` | `debrief/prose.py`ᚺ
`runtime/thread_prose.py`ᚺ `api/session.py` |
| Iᚠ54 | **The You section.** It lists the player's lies a listener
believed (`debrief.believed_at`)ᚺ broken player promisesᚺ NPC lies
the player acted on within `debrief.manipulation_window_min`ᚺ and
evidenceᚠboard strings checked against truth. The falseᚠbelief
score counts decisive beliefᚠdriven yes votes on a false charge |
`debrief/you.py`ᚺ `debrief/threads.py` |
| Iᚠ55 | **Trace page.** `/v1/dev/trace` (dev only) serves a static
page. `?token=` is accepted only with `ᚠᚠdev` and only on `/v1/dev/
` paths | `api/static/trace.html`ᚺ `api/app.py` |
### API and packaging
| ID | Note | Where |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Iᚠ56 | **Conversation holdback.** A `say` streams the replyᚺ
sends `clock.pending_min`ᚺ and spends its tick in the background
without entering `resolving`. The next command waits for it. Events
stay held while the conversation is open and play as timeᚠlapse
once it closes. A stationᚠaudio event (`converse.interruptible_by`)
ends the conversation with an `action.interrupted` alert and no
refund. An incapacitated or critical player's run is driven tick by
tick | `api/session.py` |
| Iᚠ57 | **Provider settings.** The choice and the key live in
`ᚦdata_dirᚱ/provider.json` (mode 0600)ᚺ never in a run DBᚺ
`llm_calls` or a response. A remote endpoint is probed with the
`probe` profile before it replaces the active one. `POST /v1/runs`
returns 503 `model_unavailable` for a missing or failed local model
| `api/credentials.py`ᚺ `api/routes/system.py` |
| Iᚠ58 | **Run slot and protocol.** Each save upserts public meta
into the run DBᚺ so the active run is listed and resumable after a
restart. `RunMeta.provider_kind` and `model_label`. Middlewareᚹ 409
`protocol_mismatch`ᚺ and 503 `starting` until startup finishes |
`api/session.py`ᚺ `api/app.py` |
| Iᚠ59 | **Feed cues and slices.** `feed.cue` for watched cameras
and reviewed tapeᚺ with `anim` from the def and `carry_desc` from
`ItemDef.carried_look`. The `alerts` slice holds valid threats.
`alert` envelopes cover heard station audio and new warningsᚺ with
text from `log_text` `alert_*` keys. Also `radio.reply`ᚺ
`overheard.line`ᚺ and `reels` from `reel_block_min` and
`recording_retention_min` | `api/project.py` |
| Iᚠ60 | **Packaging.** `tools/packaging/build_backend.py` builds a
PyInstaller oneᚠfolder app with `content/`ᚺ `schemas/`ᚺ `models/`
and `llamaᚠserver` beside it. A frozen app resolves its folders
from the executable | `tools/packaging/`ᚺ `api/settings.py` |
## Open questions
Qᚠ01 through Qᚠ11 were closed by the owner (Dᚠ16 through Dᚠ35)ᚺ and
Qᚠ12 to Qᚠ14 by Dᚠ47 to Dᚠ49. These need an owner decision; the
placeholder is what the code does now.
Qᚠ01 through Qᚠ11 were closed by the owner (Dᚠ16 through Dᚠ35)ᚺ and
Qᚠ12 to Qᚠ14 by Dᚠ47 to Dᚠ49. These need an owner decision; the
placeholder is what the code does now.
| ID | Question | Placeholder in code |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Qᚠ15 | Should `camera_toggle` accept the admin password
(`access_or_admin`) like `erase_footage`? `slot_requires` lists
`has_admin`ᚺ but only `systems` can toggleᚺ so an admin accomplice
reᚠrolls and the helper is nearly always Reyes | `systems` only |
| Qᚠ16 | How do NPCs pick `no_confidence` and `strike_seat`
nominationsᚺ and what is a vote's objective term? Both need
objective tags that do not exist | NPCs never nominate these;
objective term 0 |
| Qᚠ17 | Should a guilty verdict raise listeners' culprit belief to
`guilty_verdict_belief`ᚺ and should security detain a guilty actor
reactively? | Neither happens; detain comes only from options |
| Qᚠ18 | Do escort hops write doorᚠlog lines? | No |
| Qᚠ19 | Who creates the morning briefing meeting? | No generator
creates one; a briefing closes at once |
| Qᚠ20 | Should finding a body be an urgent trigger (`body_found`)?
| Not classified |
| Qᚠ21 | NPC↔NPC exchangesᚹ should the receiver's requestsᚺ offers
and threats count? | Only the initiator's |
| Qᚠ22 | The docs/05 ᛒforced onto random eligible pairsᛒ attachmentᚹ
force a pairᚺ or reject drafts with a hidden attachment? | Reject
(about 30% of draftsᚺ absorbed by reᚠrolls). The four forced
relationship kinds are not forced |
| Qᚠ23 | docs/06 §A3 says cards are ᛒsampledᛒ. At what rate? |
Every scenario card is drawn |
| Qᚠ24 | What does `ErasedWindow.logged` change? | Storedᚺ read by
nothing |
| Qᚠ25 | The sample's case item from docs/05 does not exist. What
counts as a ᛒlooseᛒ sample? | The `cased` item held by no container
|
| Qᚠ26 | Should signal transcripts be flavourᚠpass text? Should the
flavour pass see night log lines? | Fixed content; no night lines
(smaller leak surface) |
| Qᚠ27 | Should a run with no model (`providerᚹ none`ᚺ rules only)
be allowed in a release? | Allowed |
| Qᚠ28 | Conversation interruptionᚹ should the NPC say a line (ᛒHold
that thoughtᛒ)? | No line; the alert explains |
| Qᚠ29 | Should reels list every cameraᚺ or only those the player
has systems access to? | Every camera |
| Qᚠ30 | Should the S7 log swap also swap keycard door lines? |
Actorᚠsubject lines only |
| Qᚠ31 | Tuning to check in M6ᚹ followᚠthrough `intent_bonus` (0.3)
barely clears `followup_margin` (0.25); one commitment's obligation
(0.09) is cancelled by vindictiveness ≥ 0.45 | As stated |
## Known gaps
Not decisionsᚺ just work not done yet. Each needs no owner inputᚺ
only time.
ᚠ **Rulesᚹ** search_person consentᚺ sidearm usesᚺ
`prove_falsification`ᚺ medbay stock beyond two sedativesᚺ breaking
a blackmail demand making `expose` a top optionᚺ givingᚺ copying or
destroying leverage with proof.
ᚠ **Rulesᚹ** search_person consentᚺ sidearm usesᚺ
`prove_falsification`ᚺ medbay stock beyond two sedativesᚺ breaking
a blackmail demand making `expose` a top optionᚺ givingᚺ copying or
destroying leverage with proof.
ᚠ **Agentsᚹ** conversationᚠoutcome memoriesᚺ `patience_accuse`ᚺ the
talker ᚲSTATEᚷ list of requests the NPC could fulfil nowᚺ the ᛒYou
owe Xᚹᛒ option labelᚺ a strategic `intentionᚹ null` refreshing
expiryᚺ the attacker's ᛒthey begged you to stopᛒ triggerᚺ arrival
speculation and the coᚠlocated commit capᚺ and recordingᚠreview
prose for overheard lines. The `confess` label shows a raw secret
id.
ᚠ **Storytellerᚹ** S1 reᚠscoring when the player walks inᚺ the S4
meeting ruleᚺ the S10 adrift clauseᚺ S7 false readings for
eavesdrop and analyse_sampleᚺ unreliable marks on search findsᚺ the
boarding PA warning.
ᚠ **Contentᚹ** IᚠSALE's buyer contactᚺ at least two interlocking
secrets per runᚺ copied_data's data tapeᚺ past_accident's leverageᚺ
`on_reveal` for synthetic and copied_dataᚺ objectives frame_X /
protect_X / find_the_truth / win_over / revenge_on / ruin /
obtain_data_tape / keep_lover_safeᚺ and dealing secondary
objectives.
ᚠ **Debriefᚹ** thread prose is not persisted (a resumed ended run
shows templates)ᚺ no preᚠrendering during playᚺ and the gainᚠdriver
half of the falseᚠbelief score (agent actions record no
`utility_breakdown`).
ᚠ **APIᚹ** serverᚠdriven time does not restart when a saved
incapacitated run is resumedᚺ resuming under a different provider is
not loggedᚺ `view.delta` replaces whole slicesᚺ and WebSockets are
not gated by the `starting` middleware.
