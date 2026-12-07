# 00 — Decision Log & Open Questions
Status keys: **LOCKED** (agreed with project owner), **PROPOSED**
(designer default, build to it unless overturned), **OPEN** (needs
owner decision; build behind a flag).
## Locked decisions
| ID | Decision | Rationale / notes |
|---|---|---|
| D-01 | Engine: **Unity 6 LTS, URP, C#** | Owner preference;
strong 3D lighting, render textures, Cinemachine for cinematic
scenes. |
| D-02 | Backend: **Python 3.12, FastAPI, Pydantic v2, asyncio**,
authoritative simulation | Owner's strongest language; clean
separation from rendering. |
| D-03 | Presentation: **hybrid** — diegetic control-room hub +
fixed-camera cinematic scenes | Distinctive visual identity, low
per-room art cost, avoids WASD. |
| D-04 | Player role: **Communications & Systems Officer**,
ordinary crew member with own secret and objective | Justifies hub
access; access can be revoked by NPC actions. |
| D-05 | Time: **action-costed clock** — time advances only when
the player commits an action | Hides LLM latency; no real-time
waiting. |
| D-06 | Tone: **psychological thriller + exactly one uncanny
element per run**, chosen randomly from anomaly modules (synthetic /
sample / signal) | Grounded and legible simulation, with paranoia
hook and replay variety. |
| D-07 | Visibility: player sees **only what is legitimately
observable**; all else revealed in debrief | Preserves deduction
tension; makes the debrief the payoff. |
| D-08 | Run end: **fixed deadline (relief aircraft 18:00 Day 1) OR
early collapse states** | Built-in pacing; NPC actions can move or
kill the deadline. |
| D-09 | **Local play is the default and works offline.** The
player may instead attach their own API key for a provider they pay.
The game itself has no per-call cost | Owner added an optional
remote path (D-27). |
| D-10 | Local inference runtime: **llama.cpp (`llama-server`)** |
Cross-platform (CUDA/Vulkan/Metal), bundleable, JSON-schema
constrained output, parallel slots, prompt cache. Used whenever the
selected model is one of the packaged GGUFs. |
| D-11 | Hardware: **dev 24 GB GPU; players 8 GB min / 16 GB
recommended** | Design is tuned for ~4B–9B Q4 models, the band that
fits 8 GB beside the client (P-10); 24 GB rig runs a larger
"ceiling" model for comparison evals. |
| D-12 | Persistence: **SQLite via SQLAlchemy 2 (+ Alembic)**, one
DB file per run | Nothing for players to install; Postgres remains
possible for hosted/multiplayer. |
| D-13 | Player input: **typed free text**. Architecture keeps a
**voice seam** (`IVoiceProvider`, `voice_id` + `emotion` on every
dialogue line) for later local TTS | Reliability with local models;
TTS later. |
| D-13 | Player input: **typed free text**. Architecture keeps a
**voice seam** (`IVoiceProvider`, `voice_id` + `emotion` on every
dialogue line) for later local TTS | Reliability with local models;
TTS later. |
| D-14 | Custom Python agent runtime (no LangGraph) | Full control
over scheduling, budgets, epistemics. |
| D-15 | Server-authoritative, multiplayer-compatible actor model;
prototype is single-player | Player = actor with `controller:
human`. |
| D-16 | Player is **player-named**. Secret and core objective are
**dealt** and shown as Sealed Orders. The player does not choose the
objective | Closed Q-01. |
| D-17 | Saves are **continue-only** (one slot, no reload of an
earlier point). The event log **commits every tick** (5
game-minutes). A snapshot is written on that same cadence, on
shutdown, and when the run ends | Owner: hourly autosave is too
coarse. A crash loses at most the tick in progress. Closed Q-02. |
| D-18 | **Violence is in. The player can die.** Lethal outcomes
use one gate for every actor: means, motive, opportunity, trait.
Rare (target ≤ 1 death in ~30% of runs). A death is shown on the
channel that perceives it (scene or feed); an unperceived death is
found afterwards. A scenario may instead stage a specific death as
aftermath only. Explicitness is per scenario. Player death ends the
run and opens the debrief | Closed Q-03. Overturns the old "player
cannot die / deaths are off-screen" default. |
| D-19 | Player text: NPCs react in character (abuse costs
relationship). A local classifier hard-blocks sexual content
involving minors and real-world extremist content; that text is not
delivered and does not advance time | Closed Q-04. |
| D-20 | Prototype cast is **6**. The engine refuses more than
**10**. A larger cast needs a new latency budget | Closed Q-05. |
| D-21 | **No cross-run memory.** Characters are recognisable by
personality only | Closed Q-06. |
| D-22 | **Multiplayer is out of scope.** The actor model stays
compatible | Closed Q-07. |
| D-23 | Replay variety is **authored scenario templates plus
procedural assignment**. User-generated scenarios come later |
Closed Q-08. |
| D-24 | NPC↔NPC romance is allowed. NPC↔player stays
**attachment / devotion**, without explicit content | Closed Q-09.
|
| D-25 | An **effects-intensity slider** is required. Prototype
copy is **English only** | Closed Q-10. |
| D-26 | The install **packages a small allowlist of GGUFs**, each
checksummed. The player picks one of those. They cannot point the
game at an arbitrary local file, and the game does not download
weights. Adding or removing a packaged model is a release | Revises
the single-file pin. The weights that ship are still fixed by the
build. |
| D-27 | All model calls go through one **provider interface**. A
run uses either a packaged local model or an OpenAI-compatible
endpoint with the player's key. The choice is fixed for that run.
Prompts and JSON schemas are shared; the manifest may override
sampling per local model | Owner: players choose a small local model
or bring a key for a stronger one. |
| D-28 | The model never calls a narrative verb. Its executable
choices are **primitive actions** with a written state change, plus
free text (dialogue, notes, a private intention). Schemes such as a
coup or a frame are sequences of those actions and of things the
character says | Owner: `take_control` and its relatives are not
tools. |
| D-28 | The model never calls a narrative verb. Its executable
choices are **primitive actions** with a written state change, plus
free text (dialogue, notes, a private intention). Schemes such as a
coup or a frame are sequences of those actions and of things the
character says | Owner: `take_control` and its relatives are not
tools. |
| D-29 | **Board-game rules layer** (docs/04): character ability
cards with limited uses, item limits, a public suspicion track
(clear / suspect / guilty), leverage and favour cards, meetings
with one nomination each and a vote threshold, one resolution per
meeting, a six-seat manifest, and a fixed resolution order inside
each tick | Owner: actions should feel like Stationfall and Blood on
the Clocktower, concrete and readable |
| D-30 | **The game is tilted toward the player, not fair to
NPCs.** The director becomes a Storyteller (docs/06) that may
handicap and steer NPCs for the player's drama. It may not edit
truth retroactively, and it may not cheat the player: no false
system UI without an in-world forgery, and no death or detention
without a prior perceivable warning plus a reaction window | Owner:
unlike a table of humans, NPCs can be unbalanced in the player's
favour |
| D-31 | **Code standards in docs/11 are binding** and enforced in
CI where a tool can check them. Highlights: Pydantic models for all
structured data, imports at the top only, underscore names are
module-private, at most 3 nested blocks, call depth of 5 or less,
every tunable number in `content/tuning.yaml`, Google docstrings,
behaviour-level tests | Owner: the prototype will be built by
smaller coding models, so the rules must be explicit and checkable |
| D-32 | **Detention and incapacitation do not end the run.** A
detained player plays on from isolation: talk to visitors, bargain,
lobby for a `clear` vote, or escape (docs/04 §7.3). Incapacitation
is a time skip. Only death, a decisive objective, the player's own
snowcat escape (act 3 only), being stranded, or the station
emptying out end the run early (docs/01 §3) | Owner: an early game
over at 10:00 is unfair, and the scenario deliberately makes the
player a suspect. |
| D-33 | **Live runs vary; recorded runs replay.** NPC choices come
from a sampled LLM and the player is free, so the same seed plays
differently. Seed + player commands + recorded LLM responses must
reproduce the event log exactly (docs/09 §3.5) | Owner: the
simulation cannot be deterministic with temperature > 0, and that's
fine. |
| D-34 | **Conversation time: 5 game-minutes per exchange**
(`rules.conversation_exchange_min`). Game-minutes per real minute
is a tracked metric from M2, target 16–24 | A day must fit 30–45
real minutes; 2 minutes per message made talking stall the clock. |
| D-35 | **Recordings are overwritten after 6 hours, and the
station shows it.** The CAMNET terminal app shows each reel's
overwrite time and the PA announces the night reels' overwrite 30
minutes ahead | Owner: keep the opening dilemma (watch footage or
interview people), but never as a hidden trap. |
| D-36 | **Rules gate what NPCs disclose; the model only phrases
it.** Before each talker call, code picks conceal, cover, evade or
reveal for each secret the topic touches (docs/03 §6.1). The talker
sees only the cover story or a "keep this private" note unless the
mode is reveal. Each NPC's own recent timeline is in its prompt so
innocent NPCs answer instead of inventing | Owner: a 4–9B model
given a secret leaks it; one given no timeline confabulates. |
| D-36 | **Rules gate what NPCs disclose; the model only phrases
it.** Before each talker call, code picks conceal, cover, evade or
reveal for each secret the topic touches (docs/03 §6.1). The talker
sees only the cover story or a "keep this private" note unless the
mode is reveal. Each NPC's own recent timeline is in its prompt so
innocent NPCs answer instead of inventing | Owner: a 4–9B model
given a secret leaks it; one given no timeline confabulates. |
| D-37 | **Pleas: the formula sets the disposition, the model
decides.** The plea formula (docs/04 §16) picks how the attacker is
prompted (inclined, torn, set on it). The model reads the player's
free-text plea and returns `relent`. Recorded like any LLM call |
Owner: lets the words of a plea matter and allows creative pleas,
with temperature adding variation. |
| D-38 | **What the player heard wins.** If an NPC's spoken line
and its structured decision disagree after one repair, the decision
is set to match the line. An accepted request the NPC can do now is
executed next tick by a reactive rule | Owner: an NPC saying "sure,
here" and then not doing it reads as a bug, not a lie. |
| D-39 | **Fewer, meaningful attributes.** Stored affect is
`stress` only. Relationships are trust, affinity, fear and labels;
obligation and the player record are computed. Every trait and skill
has at least one rule that reads it (docs/02 trait table) | Owner:
every attribute must do something distinct in rules or prompts, or
be removed. |
| D-40 | **A helpless player is never attacked.** No `kill`,
`incapacitate`, `restrain` or `detain` is legal against an
`incapacitated` or `critical` player. A restrained player's reaction
window offers only `call_for_help` and `plead` (docs/04 §5.1, §16) |
Owner: the player must always be able to respond to a reaction
window. |
| D-41 | **`critical` is gated like a kill.** A wounding blow
becomes `critical` only if the attacker would pass every lethal gate
against the target and the death cap (dead plus critical) has room
(docs/04 §5.1) | Owner: no back door to deaths the kill rules
forbid. |
| D-42 | **Beliefs go down as well as up.** A believed
contradicting claim or contradicting knowledge lowers the
contradicted belief, and inferred beliefs built on it are
recomputed. A caught lie costs trust once, through
`relationship_rules.yaml` only (docs/02 §2.3–2.4) | Owner: defences,
alibis and `clear` votes need a way to work. |
| D-43 | **Only credible threats pry out secrets, and never
crimes.** Fear opens `reveal` only after a threat backed by a
visible lethal item or leverage on that NPC, and never for a
crime-tagged secret. Repeated threats count less (docs/03 §6.1,
docs/02 §3) | Owner: stops "threaten until it confesses" as a cheap
win. |
| D-44 | **Clarify fixes the player's own record; the NPC heard
what it heard.** The secret guard works on a short stream holdback
and cuts the line to a deflection, with no retry (docs/03 §6.3) |
Owner: the player never sees words the simulation then contradicts.
|
| D-45 | **No cheap early endings.** Boarding is automatic at the
deadline tick for those at the airstrip (nobody boards early); the
snowcat works only in act 3; an attendee locked out of a meeting
votes by intercom; alarms have a station-wide cooldown (docs/04 §5,
§7.2) | Owner: "early endings only if they serve fun gameplay". |
| D-46 | **What the player is watching is world state.**
`World.player_channels` (cameras and audio) is written by
`watch_feed` / `monitor_feeds` and read by perception (docs/02 §1.2)
| Owner: perception depends on it, so replay must see it. |
| D-46 | **What the player is watching is world state.**
`World.player_channels` (cameras and audio) is written by
`watch_feed` / `monitor_feeds` and read by perception (docs/02 §1.2)
| Owner: perception depends on it, so replay must see it. |
| D-47 | **A locked door is learned by trying it.** A move that
fails `door_state` gives only the mover a `door_seen <door> locked`
fact; `KnownWorld.door_locked` is built from it, so the move is no
longer offered unless the actor holds the door's tag. The reading
stays until the actor learns otherwise (closes Q-12) | Owner: "they
learn it's locked when they try to open it". |
| D-48 | **No door-log trace without a keycard.** A player with no
keycard writes no door-log line (closes Q-13, keeps I-07) | Owner.
|
| D-49 | **The player can enter the cold store.** `door:cold_store`
needs its own `cold_store` tag, held by the player and the science
staff (Okafor, Hale, Vahl). The door stays `restricted`, so the
`systems` tag still cannot open it remotely. docs/05 §5's no-NPC
path {e3, e5} is reachable again (closes Q-14) | Owner: "give
player cold store access". |
| D-50 | **Culprit intent is incident-specific and protected.**
Each incident declares its culprit's core objective. Taking ERB-7 is
also an incident-only secret, so it never enters a talker prompt as
unrestricted information. The option scorer never counts the actor
itself as evidence that an objective entity is involved | Owner
review decision, 2026-12-07. |
| D-51 | **Camera toggle accepts station systems access or the admin
password.** This closes Q-15 and matches footage erasure | Owner
review decision, 2026-12-07. |
| D-52 | **The local minimum remains 8 GB VRAM, with 16 GB
recommended.** Model qualification remains a separate live-eval
decision | Owner review decision, 2026-12-07. |
| D-53 | **Remote provider keys belong to the OS credential store.**
`provider.json` contains public provider settings only; the key never
enters a run DB or JSON file | Owner review decision, 2026-12-07. |
## Proposed designer defaults (build to these unless overturned)
| ID | Proposal | Why |
|---|---|---|
| P-01 | Setting: **Erebus Deep Field Station**, Antarctic plateau,
alt-1987, corporate-funded ("Halvorsen-Tieu Applied Sciences") |
Retro-futurist hardware is diegetically justified; isolation is
natural. |
| P-02 | Cast: **6 authored NPCs + player** for prototype;
personalities fixed, roles/secrets/objectives drawn from pools per
run | Recognisable characters, variable circumstances (brief §13). |
| P-03 | Central incident: **sample ERB-7 missing from cold
store**, discovered 06:00 | Contained, physical, evidence-rich. |
| P-04 | Tick = **5 game-minutes**; action costs are multiples of 5
| Granular enough for interleaving, cheap enough to simulate. |
| P-05 | NPC↔NPC conversations resolve as **structured exchanges**;
prose rendered lazily | Saves ~80% of inference; prevents
cross-character info leakage in prompts. |
| P-06 | On each strategic turn the model picks **one legal
primitive** from a sim-built list, and may rewrite a private
intention sentence. It does not adopt a plot template | Small models
will not reliably expand an abstract plan. The story has to fall out
of concrete moves plus speech (D-28). |
| P-07 | Event-sourced persistence (append-only events). Commit and
snapshot cadence is **D-17** (every tick), not every in-game hour |
Replay, debrief and crash recovery all fall out of the log. |
| P-08 | NPCs can **incapacitate, detain, sabotage, endanger and
kill**, under the gate in **D-18** | Same gate for the player.
Thriller stakes, rare lethal outcomes. |
| P-09 | Player death is an early collapse (`you_died`) and goes
straight to the debrief. Being stranded (the deadline passes with no
aircraft) ends the run as well. Detention and incapacitation do not
(D-32), and neither does having a secret exposed | The player is an
actor (D-15). Death is rare because the gate is strict, not because
the player is immune. |
| P-10 | Packaged locals are small instruct models that fit the 12
GB floor at 4-bit (the practical band is about 4B–9B). Every
cognition profile uses whichever model the run selected. Each file's
licence must allow commercial redistribution | A 27B weight does not
fit the minimum spec beside the client. The remote path is how a
player reaches a larger model (D-27). |
| P-11 | Portraits: **2D high-quality portraits with 6 expression
variants**, CRT/scanline treatment; camera feeds use **low-poly
stand-ins in grainy low-res render** | Strongest visual identity
per unit of art effort. |
| P-12 | Local-only ops: bind `127.0.0.1`, per-launch bearer token,
**no Redis and no hosted tracing** (Langfuse etc.). LLM traces live
in the run's SQLite `llm_calls` table | Ships offline; nothing for
the player to install. A hosted tracer can be added for dev later
behind a flag. |
| P-13 | Player commands name an **affordance id** plus params, and
are **idempotent** (`client_cmd_id`). The client never sends a raw
verb. Results stream over the WebSocket | Stops double
time-advances on retry and stops truth leaking through error
strings. |
| P-14 | The share-card **image is composited by the Unity client**
from a structured payload | The backend stays headless and testable
without an image library. |
| P-15 | Each primitive action declares `perception_scope`:
`local`, `station_audio`, `log`, or `none`. PA, alarms and
life-support warnings are `station_audio` | Interruptions and "who
heard it" stay data, matching docs/01 §4. |
| P-16 | HQ and the relief aircraft are **scripted radio content**,
not LLM agents, in the prototype | Stops the model inventing
outside-world facts. Crew are the only minds. |
## Implementation notes from the M0/M1 build
These refine the design docs where the code had to pick a concrete
shape. They are binding until a doc section absorbs them.
| ID | Note | Where |
|---|---|---|
| I-01 | **Vocabulary additions.** `is_in(item, holder)` records
where an item was put or found. `door_set(door, locked\|unlocked)`
is the subject of a terminal door log line, which does not name who
used the terminal | `content/predicates.yaml` |
| I-02 | **Action schema additions.** `ActionParams.claims` carries
the propositions a `converse` / `say` asserts (M1 has no LLM to pick
them). Param source `doors_all`. Checks `at_terminal`,
`in_conversation`; `has_access` also takes `door` (own tag, or
`systems` for an unrestricted door). Effect `set_channels`. Executor
`end_conversation`. `cost_min` is an int, `travel`, `param:<field>`
or `rules.<key>` | `content/actions/`, `sim/rules/` |
| I-03 | **Shared types.** `ItemProperty` and `PublicIncident` live
in `core` because both truth and `KnownWorld` use them.
`Assertion.evidence` feeds the belief formula's evidence term |
`core/models.py`, `epistemics/models.py` |
| I-04 | **Placeholder ids.** Rules and minds steps write
`fact:pending_N`, `claim:pending_N`, `log:pending_N`, `evt:pending`.
`runtime.ids.commit_ids` swaps each for the next counter value at
commit, so ids depend only on commit order | `runtime/ids.py` |
| I-04 | **Placeholder ids.** Rules and minds steps write
`fact:pending_N`, `claim:pending_N`, `log:pending_N`, `evt:pending`.
`runtime.ids.commit_ids` swaps each for the next counter value at
commit, so ids depend only on commit order | `runtime/ids.py` |
| I-05 | **Options are re-checked at run time.** A proposal that is
not a completing activity must match an option from the actor's own
`KnownWorld` (free text, claims and the camera list excepted), or
it fails with `not offered`. `validate` then checks truth. This
stops a script or a malformed model reply from acting on an item the
actor has not found | `runtime/turn.py`, `sim/rules/legal.py` |
| I-06 | **Private facts.** A fact an event grants to one actor
directly (inspect, a search find) is not shared by perception with
onlookers. Onlookers see the action, not what it revealed | `sim/
perception.py` |
| I-07 | **Door logs need a keycard.** Passing a logged door writes
a `door_open(keycard, location)` line only if the actor carries
their own keycard | `sim/rules/effects.py` |
| I-08 | **Within a band, proposals resolve one after another** in
the docs/04 §11 order, each validated against the state left by the
previous one | `runtime/turn.py` |
| I-09 | **Runtime event types.** `command` (a player command, root
cause of its tick), `tick`, `perceived`, `<def>.started`,
`beliefs_updated`, `caught_lying`, `inference`, `commitment_kept/
broken/void`, `relationships_updated`, `objectives_resolved`,
`run_ended` | `runtime/turn.py` |
| I-10 | **Start location is content.** `locations.yaml` has
`start_location` (the briefing room); M1 builds the start-of-day
world from static content until the M3 generator exists | `scenario/
static.py` |
| I-11 | **Snapshots every tick, resume from the latest.** RNG
stream states are saved in `RuntimeState`; a resumed run continues
with the same event log hash as an uninterrupted one | `runtime/
checkpoint.py` |
## Implementation notes from the M2–M6 build
| ID | Note | Where |
|---|---|---|
| I-12 | **LLM profiles live in `content/llm.yaml`** (sampling per
profile, hardware tiers, the repair message, hard-block rules), not
`llm/profiles.yaml`. Prompt text is `content/prompts/<profile>.yaml`
| `content/llm.yaml`, `content_schemas/models.py` |
| I-13 | **`latency.p0_timeout_s` (20 s)** caps a whole talker
call; after it the NPC says a stall line.
**`latency.llama_ready_timeout_s` (120 s)** caps llama-server start
| `content/tuning.yaml` |
| I-14 | *Superseded by I-46.* **The night is executor-driven**
(docs/05 §3 step 6): a throwaway run from 00:00 where each step
validates and executes like play (no offer filter; a failed step
fails the attempt). Sleepers in `night_location` are `incapacitated`
and perceive nothing until their first step; at 06:00 all wake in
`start_location`. `hide_item` walks to its container first and only
draws reachable containers. The run continues the night's id
counters (`GeneratedScenario.counters`). Every character carries a
keycard so door logs can name them. Open: `camera_toggle` needs
`systems`, so an admin-holder accomplice re-rolls | `scenario/
night.py`, `scenario/generator.py` |
fails the attempt). Sleepers in `night_location` are `incapacitated`
and perceive nothing until their first step; at 06:00 all wake in
`start_location`. `hide_item` walks to its container first and only
draws reachable containers. The run continues the night's id
counters (`GeneratedScenario.counters`). Every character carries a
keycard so door logs can name them. Open: `camera_toggle` needs
`systems`, so an admin-holder accomplice re-rolls | `scenario/
night.py`, `scenario/generator.py` |
| I-15 | **I-PAIR matches docs/05 §5** (s1, s1b, e2 with `by_do`,
e5 as the CAM-03 tape entry of the culprit's corridor hop).
Evidence nodes point at real artifacts: the step's log line, the
tape entry's event id, a witness who perceived the move.
`item_trace` nodes create their trace item after the night instead
of forcing a trace roll, since no executor writes `glove_fibres` or
`tool_marks`. With D-49 the cold-store trace `e3` counts for the
player too | `content/scenarios/erebus/incidents/i_pair.yaml` |
| I-16 | **Container slot tokens.** `cont:culprit_locker` resolves
by replacing the slot name with the assigned actor's short id
(`cont:hale_locker`). A missing container falls back to the next
`to_one_of` entry that exists | `scenario/generator.py` |
| I-17 | **Truth stays server-side in `RunContext.truth`**
(`ScenarioTruth`: roles, secrets, evidence, red herrings, hiding
place, night lines, validator paths). It is saved in run meta and
only read by the debrief and the dev routes | `runtime/context.py`,
`runtime/checkpoint.py` |
| I-18 | **Generated trace item ids** are `item:<node>_trace` (for
example `item:e3_trace`) | `scenario/generator.py` |
| I-19 | **`LogLine.source` adds `timelapse`** for time-lapse lines
built from the player's journal | `api/dto/player.py` |
| I-20 | **Player conversation exchange.** The NPC's reply is
decided before the exchange tick and passed to `advance` as `extra`;
an NPC's `end_conversation` runs afterwards with `run_instant`,
because the instant band resolves first inside a tick | `api/
session.py`, `runtime/turn.py` |
| I-21 | *Superseded by I-34, I-56, I-57 and I-59; only whole-slice
`view.delta` remains.* **Placeholder API behaviour.** Activities are
not interruptible yet, conversation ticks are not held back,
`view.delta` replaces whole changed slices, `PUT /system/provider`
only updates the in-process selection (no credential store, no
probe) | `api/session.py`, `api/routes/system.py` |
| I-22 | **Client fixtures.** `tools/export_fixture.py` plays a
fixed script on seed 3 with the `MockProvider` and writes `fixtures/
client/` (start view, recorded envelope stream, end view). M4 reads
these instead of a live backend | `backend/hidden_agenda/tools/
export_fixture.py`, `fixtures/client/` |
## Implementation notes from the task-card pass
These came out of the `docs/tasks/` cards. Like I-01 to I-22 they
bind until a design doc absorbs them.
### Rules
| ID | Note | Where |
|---|---|---|
| I-23 | **Cost forms.** `cost_min` also takes `window_rate` and
any `<section>.<key>` tuning path (for example
`meeting.address_min`). New tuning `rules.guard_min` (60) |
`content_schemas/models.py`, `sim/rules/` |
| I-24 | **Action schema additions.** `CheckSpec.any_of`;
`ParamDef.optional`; param sources `locations_all`,
`items_held_here`, `meeting_present_any`; the `$here` token in
`move_item`; `ActionDef.reaction` (opens the player's reaction
window), `warns` (threat or accusation aimed at the player),
`target_trigger`, `interpreted`, `fulfils`, `anim` and
`target_anim`. `who: storyteller` and `who: system` defs are never
offered to anyone. They exist so staged and module events get normal
| I-24 | **Action schema additions.** `CheckSpec.any_of`;
`ParamDef.optional`; param sources `locations_all`,
`items_held_here`, `meeting_present_any`; the `$here` token in
`move_item`; `ActionDef.reaction` (opens the player's reaction
window), `warns` (threat or accusation aimed at the player),
`target_trigger`, `interpreted`, `fulfils`, `anim` and
`target_anim`. `who: storyteller` and `who: system` defs are never
offered to anyone. They exist so staged and module events get normal
perception. Perception scope `target`: only the targets perceive, on
the `told` channel | `content/actions/`, `content_schemas/models.py`
|
| I-25 | **Open affordances.** A param with many values is sent as
a `ParamSpec` (`PlayerOption.open_params`), and the client picks
from the listed options instead of getting one affordance per value
| `runtime/player.py`, `api/project.py` |
| I-26 | **Small rulings.** Carried items with concealment 0 are
visible to occupants. Remnants of a destroyed item go to the room.
Sabotage leaves no item trace. A forged log line is a `was_at` with
`door_badge` text. `spoof_message` is its own def. A bug hears the
social band only. `expose` works from anywhere, over the PA.
`flag_suspect` needs evidence that names the target, and the
evidence is shown to the room | `content/actions/`, `sim/rules/` |
| I-27 | **Meetings.** The meeting pauses between ticks
(`PausedTick` reason `meeting_turn`), and only a turn-ending
command answers it. `advance` keeps ticking on its own while a
meeting the player attends runs. The player gets a floor turn every
round but nominates once. The floor closes after a round with no
nomination, at `max_nominations`, or at `closes_by_t`. Threshold is
ceil(voting crew / 2). Attendance is the reactive rule
`attend_meeting`; someone with no passable route votes by intercom.
Seated NPCs skip cognition | `sim/meeting.py`, `runtime/turn.py` |
| I-28 | **Reaction window.** A real mid-tick pause
(`PausedTick.tick_id`, `resolve_tick` / `resume_tick`). A second
attacker in the same tick is revalidated on resume and opens its own
window. `react` costs 0. Flee destinations are adjacent rooms the
player does not know to be locked. `call_for_help` moves responders
in next tick, and a free responder in the room blocks the held
attack. Restraining needs a second free person in the room.
`Actor.held_by` records who holds someone | `runtime/turn.py`, `sim/
rules/executors/combat.py` |
| I-29 | **Detention.** Detaining needs the target restrained or
incapacitated, or security or the commander acting on someone not
`clear` (any target under martial law). Escort is a standing
activity, one hop per tick by `sim.derived.route_next`, and locks
the cell door on arrival. `escape` needs the cell door picked.
Recapture gives the detainer a guard activity
(`rules.redetain_guard_min`) | `content/actions/detain.yaml`, `sim/
rules/` |
| I-30 | **Command.** Commander verbs as in docs/04 §7.4, plus
checks `target_access`, `systems_admin`, and `is_commander` with
`value: false`. `clock_step` now expires lockdown, brownout and
successor backing | `content/actions/`, `sim/tick.py` |
| I-31 | **Boarding and end order.** `Location.boarding` marks the
airstrip. At the deadline, free, seated, not-guilty actors there
depart, and only if the radio is up (otherwise nobody boards:
stranded). End order: `you_died`, deadline (`deadline` if the player
boarded, else `stranded`), `player_departed`, `decisive_objective`,
`station_collapse` (fewer than `rules.min_free_npcs` free NPCs).
Reactive rule `board_aircraft` walks NPCs to the airstrip | `sim/
tick.py`, `runtime/turn.py` |
| I-31 | **Boarding and end order.** `Location.boarding` marks the
airstrip. At the deadline, free, seated, not-guilty actors there
depart, and only if the radio is up (otherwise nobody boards:
stranded). End order: `you_died`, deadline (`deadline` if the player
boarded, else `stranded`), `player_departed`, `decisive_objective`,
`station_collapse` (fewer than `rules.min_free_npcs` free NPCs).
Reactive rule `board_aircraft` walks NPCs to the airstrip | `sim/
tick.py`, `runtime/turn.py` |
| I-32 | **Social currency.** Leverage comes from knowing a
`has_secret` fact for an unexposed secret, or holding a
`proof_item_kinds` item; one card per holder and secret; rumours
give none. A kept `promise` earns a favour. Demands are built from
`sim/demands.py` `demand_menu` and checked per target by
`demand_fits`. NPC answers to blackmail and favours are formulas
over fear, vindictiveness, loyalty and trust (`social.*` tuning).
New predicates `backed_successor_is`, `has_access`, `voted`,
`nominated` | `social/leverage.py`, `sim/demands.py` |
| I-33 | **Abilities.** `abilities.yaml` covers every docs/04 §4.1–
4.3 card. `ItemPropertyDef.analysis_only` properties show only to
`analyse_sample`. Passives: `overlooked`, `pick_lock_bonus`,
eavesdroppers, `cold_immunity`. Frostbite now impairs anyone
outdoors past `outdoor_safe_min`. Grants come from roles,
`SecretDef.abilities`, and `content/anomalies/<id>/anomaly.yaml`.
Multi-tick defs spend their use at completion | `content/
abilities.yaml`, `scenario/generator.py` |
| I-34 | **Interrupts.** `advance(stop_when=...)` stops after the
tick that triggers it. Refund = unpaid minutes. `partial:
proportional` defs complete on their paid share, and others stop
with an `action_interrupted` event | `runtime/turn.py` |
### Agents
| ID | Note | Where |
|---|---|---|
| I-35 | **Follow-through.** An idle NPC that is not due for a
strategic turn takes the next step of its intention when the top
option beats the runner-up by `followup_margin` and touches an
intention target, up to `followup_max_chain` steps. Urgent events
use `urgent_gap` (`ActionDef.target_trigger`, attack witnesses) |
`agents/follow.py`, `runtime/cognition.py` |
| I-36 | **Completes and compliance.** `ObjectiveView.believed_met`
and `unmet_predicates` come from evaluating the condition under
`KnownSource`. Compliance = compliance × max(fear, obligation) +
ally_compliance × loyalty − vindictive_resist × vindictiveness,
floored at 0. `KnowledgeView.obligations` is computed (D-39) |
`runtime/knowledge.py`, `agents/options.py` |
| I-37 | **Memories and reflection.** One memory per perceived
event with a template, capped at `memory.max_kept` (reflections are
never dropped). The reflector (P2) runs at most every
`reflect_every_min` with at least `reflect_min_memories` new
memories, must cite memory ids, and its player notes go to
`PlayerProfile.notes` | `runtime/memory.py`, `content/prompts/
reflector.yaml` |
| I-38 | **NPC↔NPC exchanges** resolve in `plan_tick` into
`ActionParams.exchange` (goals plus ordered public lines). Prose is
rendered lazily per tick for exchanges the player heard. Deviation
from docs/03 §7: `ConversationRecord.prose` is `list[ProseLine]`
(speaker + text), so overheard lines keep their speaker | `runtime/
exchange.py`, `agents/exchange.py` |
| I-38 | **NPC↔NPC exchanges** resolve in `plan_tick` into
`ActionParams.exchange` (goals plus ordered public lines). Prose is
rendered lazily per tick for exchanges the player heard. Deviation
from docs/03 §7: `ConversationRecord.prose` is `list[ProseLine]`
(speaker + text), so overheard lines keep their speaker | `runtime/
exchange.py`, `agents/exchange.py` |
| I-39 | **Interpreter.** `interpreted` defs (`public_statement`,
`address_room`, `address_person`) get claims from one P0 call before
execution. The prompt holds only public names and predicates. Replay
derives the claims from the cassette | `runtime/interpret.py` |
| I-40 | **Stream holdback** is measured in characters:
`talker.stream_holdback_chars` (24). Secret keywords are regexes and
are matched with `re.search` | `llm/streaming.py` |
| I-41 | **Talker rules.** A topic is the sorted entity ids named
in the player's line; repeats cost extra patience, and `cover`
becomes `evade` once a topic has been pressed twice. Zero patience:
the NPC leaves and avoids the player for `avoid_min`. A reply
opening with an `accept_words` word turns a refusal into acceptance.
An accepted request the NPC can do now is queued for its next tick
(D-38). Clarify follows docs/03 §6.3: what the NPC heard stands |
`agents/talker.py`, `runtime/conversation.py` |
| I-42 | **Speculation.** Next-tick strategist calls run at P2
while the player reads. An answer is used only if the fresh request
hashes the same. Uncommitted answers wait in `Cassette.pending`;
unused ones are logged with `committed: false`, and replay serves
committed answers only | `runtime/cognition.py`, `llm/cassette.py` |
| I-43 | **Vote override and plea.** Profiles `vote` and `plea`
(prompts are keyed by profile, so neither can share `talker` or
`strategist`). The vote call happens only for an NPC whose live
intention names the nominee or nominator, and stores
`Nomination.overrides`. The plea is one P0 call with the disposition
word; `relent` goes on `ActionParams.relent` | `runtime/vote.py`,
`runtime/plea.py` |
| I-44 | **One prompt per profile.** Every prompt in `content/
prompts/` has its own sampling profile in `content/llm.yaml`. Added
in this pass: `reflector`, `negotiator`, `interpreter`, `vote`,
`plea`, `flavour`, `thread_prose`, `probe` | `content/llm.yaml`,
`content/prompts/` |
### Storyteller
| ID | Note | Where |
|---|---|---|
| I-45 | **Storyteller layout.** Pure policy in `director/`
(metrics, deck, policy); `runtime/director_inputs.py` is the only
place the director reads truth. `DirectorState` stays in
`World.director` (docs/02, docs/06 §A5b). All scenario cards are
drawn (docs/06 §A3 gives no sampling rate). Deck-only effects
`meeting`, `radio_incoming`, `deadline_shift`, `drop_item`. S1
holds only strategic proposals. S4 clamps every belief write in
`ClaimLedger.set_belief`. S5 tells are rolled on the director
stream. S7 false readings cover search, read_logs and medical_scan.
Situational templates are split into `player_templates` and
`npc_templates` | `director/`, `runtime/storyteller.py` |
### Scenario
| ID | Note | Where |
|---|---|---|
| I-46 | **Executor-driven night** (replaces I-14). A throwaway run
from 00:00, with each step validated and executed like play.
Everyone sleeps in `locations.night_location` (incapacitated) and
wakes at their first step; at 06:00 everyone moves to
`start_location`. Night id counters carry into the run. Multi-hop
moves use a BFS route. Roles: the culprit first, then
`slot_requires` slots after secrets | `scenario/night.py`,
`scenario/generator.py` |
| I-47 | **Incidents.** All six templates. Single-culprit templates
use an `unwitting_helper` slot to take CAM-05 offline.
`IncidentTemplate.requires_secret` gives a slot to the holder of a
listed secret | `content/scenarios/erebus/incidents/` |
| I-48 | **Secrets and objectives.** All 18 docs/05 secrets. New
`SecretDef.module`, `requires`, `partner` (mutual → `lover`,
one-way → `crush`). `player_eligible` now means the player may hold
it too. Anomaly secrets are force-dealt, never pool-dealt.
Relationship priors come from personality cores. Several core and
situational objectives added (see Known gaps for the rest) |
`content/secrets/`, `content/objectives/` |
| I-49 | **Validator checks.** Recording nodes count only with a
review window of at least `min_review_window_min`. Convictable: on a
throwaway run the player presents every path artifact and accuses,
and the formula vote must pass. Interest: at least `min_conflicts`
conflicts, a seat for everyone, and no hidden attachment. To let
inference fire, `show_evidence` also shares the presenter's `is_in`
facts, and `ItemPropertyDef.public` properties (such as
`keycard_of`) are known to everyone from the start | `scenario/
validator.py` |
| I-50 | **Erased-footage interlock.** The holder of the secret
tagged `erased_footage` gets an `ErasedWindow` of
`generator.erased_window_min` (40) ending `erased_overlap_min` into
the incident window, on a camera no recording node uses, plus their
own `erased` fact. It applies to any holder, not only the player |
`scenario/generator.py` |
| I-51 | **Anomaly ticks.** `AnomalyModule.tick(ctx, truth)` runs
right after the clock event. Sample: carrying the loose sample or
sharing its room raises exposure; levels shift traits, impair at
`impaired_at_level`, show as `exposure_signs`, and pull the actor
toward the sample. Synthetic: a `feed_glitch` on brownout and an
`anomalous` medical scan. Signal: a scheduled `SignalReceived`,
heard with `signal_ear`, shown in `signal_log` | `scenario/
anomalies/` |
| I-52 | **Flavour pass.** `runtime/flavour.py`, P1,
`latency.flavour_timeout_s` (30). It writes `Flavour{briefing,
bios}`, checked for one bio per NPC, no unknown names, and no
secret keywords. Fallback text is in `flavour.yaml`. Shown as
`Dossier.public_bio` and `SelfSlice.briefing` | `runtime/flavour.py`
|
### Debrief and dev
| ID | Note | Where |
|---|---|---|
| I-53 | **Thread prose.** A P3 pass starts on `run.ended`. Every
sentence must cite an event in the thread, with no outsider names,
within `debrief.prose_words` [80, 240]. The `threads` section is
`ready: false` until `debrief.section_ready` | `debrief/prose.py`,
`runtime/thread_prose.py`, `api/session.py` |
| I-54 | **The You section.** It lists the player's lies a listener
believed (`debrief.believed_at`), broken player promises, NPC lies
the player acted on within `debrief.manipulation_window_min`, and
evidence-board strings checked against truth. The false-belief
score counts decisive belief-driven yes votes on a false charge |
`debrief/you.py`, `debrief/threads.py` |
| I-55 | **Trace page.** `/v1/dev/trace` (dev only) serves a static
page. `?token=` is accepted only with `--dev` and only on `/v1/dev/
` paths | `api/static/trace.html`, `api/app.py` |
### API and packaging
| ID | Note | Where |
|---|---|---|
| I-56 | **Conversation holdback.** A `say` streams the reply,
sends `clock.pending_min`, and spends its tick in the background
without entering `resolving`. The next command waits for it. Events
stay held while the conversation is open and play as time-lapse
once it closes. A station-audio event (`converse.interruptible_by`)
ends the conversation with an `action.interrupted` alert and no
refund. An incapacitated or critical player's run is driven tick by
tick | `api/session.py` |
| I-57 | **Provider settings.** Public choice fields live in
`{data_dir}/provider.json` (mode 0600); the remote key lives in the
operating-system credential store, never in a run DB, `llm_calls` or
a response. A remote endpoint is probed with the `probe` profile
before it replaces the active one. `POST /v1/runs`
returns 503 `model_unavailable` for a missing or failed local model
| `api/credentials.py`, `api/routes/system.py` |
| I-58 | **Run slot and protocol.** Each save upserts public meta
into the run DB, so the active run is listed and resumable after a
restart. `RunMeta.provider_kind` and `model_label`. Middleware: 409
`protocol_mismatch`, and 503 `starting` until startup finishes |
`api/session.py`, `api/app.py` |
| I-59 | **Feed cues and slices.** `feed.cue` for watched cameras
and reviewed tape, with `anim` from the def and `carry_desc` from
`ItemDef.carried_look`. The `alerts` slice holds valid threats.
`alert` envelopes cover heard station audio and new warnings, with
text from `log_text` `alert_*` keys. Also `radio.reply`,
`overheard.line`, and `reels` from `reel_block_min` and
`recording_retention_min` | `api/project.py` |
| I-60 | **Packaging.** `tools/packaging/build_backend.py` builds a
PyInstaller one-folder app with `content/`, `schemas/`, `models/`
and `llama-server` beside it. A frozen app resolves its folders
from the executable | `tools/packaging/`, `api/settings.py` |
## Open questions
Q-01 through Q-11 were closed by the owner (D-16 through D-35), and
Q-12 to Q-14 by D-47 to D-49. These need an owner decision; the
placeholder is what the code does now.
Q-01 through Q-11 were closed by the owner (D-16 through D-35), and
Q-12 to Q-14 by D-47 to D-49. These need an owner decision; the
placeholder is what the code does now.
| ID | Question | Placeholder in code |
|---|---|---|
| Q-16 | How do NPCs pick `no_confidence` and `strike_seat`
nominations, and what is a vote's objective term? Both need
objective tags that do not exist | NPCs never nominate these;
objective term 0 |
| Q-17 | Should a guilty verdict raise listeners' culprit belief to
`guilty_verdict_belief`, and should security detain a guilty actor
reactively? | Neither happens; detain comes only from options |
| Q-18 | Do escort hops write door-log lines? | No |
| Q-19 | Who creates the morning briefing meeting? | No generator
creates one; a briefing closes at once |
| Q-20 | Should finding a body be an urgent trigger (`body_found`)?
| Not classified |
| Q-21 | NPC↔NPC exchanges: should the receiver's requests, offers
and threats count? | Only the initiator's |
| Q-22 | The docs/05 "forced onto random eligible pairs" attachment:
force a pair, or reject drafts with a hidden attachment? | Reject
(about 30% of drafts, absorbed by re-rolls). The four forced
relationship kinds are not forced |
| Q-23 | docs/06 §A3 says cards are "sampled". At what rate? |
Every scenario card is drawn |
| Q-24 | What does `ErasedWindow.logged` change? | Stored, read by
nothing |
| Q-25 | The sample's case item from docs/05 does not exist. What
counts as a "loose" sample? | The `cased` item held by no container
|
| Q-26 | Should signal transcripts be flavour-pass text? Should the
flavour pass see night log lines? | Fixed content; no night lines
(smaller leak surface) |
| Q-27 | Should a run with no model (`provider: none`, rules only)
be allowed in a release? | Allowed |
| Q-28 | Conversation interruption: should the NPC say a line ("Hold
that thought")? | No line; the alert explains |
| Q-29 | Should reels list every camera, or only those the player
has systems access to? | Every camera |
| Q-30 | Should the S7 log swap also swap keycard door lines? |
Actor-subject lines only |
| Q-31 | Tuning to check in M6: follow-through `intent_bonus` (0.3)
barely clears `followup_margin` (0.25); one commitment's obligation
(0.09) is cancelled by vindictiveness ≥ 0.45 | As stated |
| Q-32 | The min-tier five-seed live eval of Qwen 2.5 1.5B Q4_K_M
did not finish within 40 minutes on an RTX 3080 10 GB. The completed
seed-0 report is leak-free, but its fallback rate (25.4%) and schema
repair rate (26.0%) miss the locked targets. Can this model be used as
an accessibility tier, or must local packaging wait for a more
instruction-reliable quantization/model? | Measure a five-seed run on
the final candidate; do not claim M6 certification yet |
| Q-33 | The corrected five-seed Qwen 3 4B Q4_K_M evaluation is
leak-free, but 69.3% of logical calls time out at the 4-second commit
cap and 8.4% need schema repair. The headless seeds contain no P0
conversation samples, and the 4B/8 GB target has not been certified.
Can timeout-heavy 4B play be accepted as an accessibility tier, or
must cognition cadence/slot allocation change before packaging it as
the automatic local default? | Model behaviour needs a human tuning
decision; do not claim L04/M6 certification |
| Q-34 | Should the tracing import stay lazy as implemented, with
Langfuse loaded only after `HA_TRACING=langfuse` and credentials pass?
| Use the lazy implementation now; packaged builds ignore tracing |
## Known gaps
Not decisions, just work not done yet. Each needs no owner input,
only time.
- **Rules:** search_person consent, sidearm uses,
`prove_falsification`, medbay stock beyond two sedatives, breaking
a blackmail demand making `expose` a top option, giving, copying or
destroying leverage with proof.
- **Rules:** search_person consent, sidearm uses,
`prove_falsification`, medbay stock beyond two sedatives, breaking
a blackmail demand making `expose` a top option, giving, copying or
destroying leverage with proof.
- **Agents:** conversation-outcome memories, `patience_accuse`, the
talker [STATE] list of requests the NPC could fulfil now, the "You
owe X:" option label, a strategic `intention: null` refreshing
expiry, the attacker's "they begged you to stop" trigger, arrival
speculation and the co-located commit cap, and recording-review
prose for overheard lines. The `confess` label shows a raw secret
id.
- **Storyteller:** S1 re-scoring when the player walks in, the S4
meeting rule, the S10 adrift clause, S7 false readings for
eavesdrop and analyse_sample, unreliable marks on search finds, the
boarding PA warning.
- **Content:** I-SALE's buyer contact, at least two interlocking
secrets per run, copied_data's data tape, past_accident's leverage,
`on_reveal` for synthetic and copied_data, objectives frame_X /
protect_X / find_the_truth / win_over / revenge_on / ruin /
obtain_data_tape / keep_lover_safe, and dealing secondary
objectives.
- **Debrief:** thread prose is not persisted (a resumed ended run
shows templates), no pre-rendering during play, and the gain-driver
half of the false-belief score (agent actions record no
`utility_breakdown`).
- **API:** server-driven time does not restart when a saved
incapacitated run is resumed, resuming under a different provider is
not logged, `view.delta` replaces whole slices, and WebSockets are
not gated by the `starting` middleware.
