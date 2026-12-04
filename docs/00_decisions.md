# 00 — Decision Log & Open Questions

Status keys: **LOCKED** (agreed with project owner), **PROPOSED** (designer default, build to it unless overturned), **OPEN** (needs owner decision; build behind a flag).

## Locked decisions

| ID | Decision | Rationale / notes |
|---|---|---|
| D-01 | Engine: **Unity 6 LTS, URP, C#** | Owner preference; strong 3D lighting, render textures, Cinemachine for cinematic scenes. |
| D-02 | Backend: **Python 3.12, FastAPI, Pydantic v2, asyncio**, authoritative simulation | Owner's strongest language; clean separation from rendering. |
| D-03 | Presentation: **hybrid** — diegetic control-room hub + fixed-camera cinematic scenes | Distinctive visual identity, low per-room art cost, avoids WASD. |
| D-04 | Player role: **Communications & Systems Officer**, ordinary crew member with own secret and objective | Justifies hub access; access can be revoked by NPC actions. |
| D-05 | Time: **action-costed clock** — time advances only when the player commits an action | Hides LLM latency; no real-time waiting. |
| D-06 | Tone: **psychological thriller + exactly one uncanny element per run**, chosen randomly from anomaly modules (synthetic / sample / signal) | Grounded and legible simulation, with paranoia hook and replay variety. |
| D-07 | Visibility: player sees **only what is legitimately observable**; all else revealed in debrief | Preserves deduction tension; makes the debrief the payoff. |
| D-08 | Run end: **fixed deadline (relief aircraft 18:00 Day 1) OR early collapse states** | Built-in pacing; NPC actions can move or kill the deadline. |
| D-09 | **Local play is the default and works offline.** The player may instead attach their own API key for a provider they pay. The game itself has no per-call cost | Owner added an optional remote path (D-27). |
| D-10 | Local inference runtime: **llama.cpp (`llama-server`)** | Cross-platform (CUDA/Vulkan/Metal), bundleable, JSON-schema constrained output, parallel slots, prompt cache. Used whenever the selected model is one of the packaged GGUFs. |
| D-11 | Hardware: **dev 24 GB GPU; players 12 GB min / 16 GB recommended** | Design is tuned for ~4B–9B Q4 models, the band that fits 12 GB beside the client (P-10); 24 GB rig runs a larger "ceiling" model for comparison evals. |
| D-12 | Persistence: **SQLite via SQLAlchemy 2 (+ Alembic)**, one DB file per run | Nothing for players to install; Postgres remains possible for hosted/multiplayer. |
| D-13 | Player input: **typed free text**. Architecture keeps a **voice seam** (`IVoiceProvider`, `voice_id` + `emotion` on every dialogue line) for later local TTS | Reliability with local models; TTS later. |
| D-14 | Custom Python agent runtime (no LangGraph) | Full control over scheduling, budgets, epistemics. |
| D-15 | Server-authoritative, multiplayer-compatible actor model; prototype is single-player | Player = actor with `controller: human`. |
| D-16 | Player is **player-named**. Secret and core objective are **dealt** and shown as Sealed Orders. The player does not choose the objective | Closed Q-01. |
| D-17 | Saves are **continue-only** (one slot, no reload of an earlier point). The event log **commits every tick** (5 game-minutes). A snapshot is written on that same cadence, on shutdown, and when the run ends | Owner: hourly autosave is too coarse. A crash loses at most the tick in progress. Closed Q-02. |
| D-18 | **Violence is in. The player can die.** Lethal outcomes use one gate for every actor: means, motive, opportunity, trait. Rare (target ≤ 1 death in ~30% of runs). A death is shown on the channel that perceives it (scene or feed); an unperceived death is found afterwards. A scenario may instead stage a specific death as aftermath only. Explicitness is per scenario. Player death ends the run and opens the debrief | Closed Q-03. Overturns the old "player cannot die / deaths are off-screen" default. |
| D-19 | Player text: NPCs react in character (abuse costs relationship). A local classifier hard-blocks sexual content involving minors and real-world extremist content; that text is not delivered and does not advance time | Closed Q-04. |
| D-20 | Prototype cast is **6**. The engine refuses more than **10**. A larger cast needs a new latency budget | Closed Q-05. |
| D-21 | **No cross-run memory.** Characters are recognisable by personality only | Closed Q-06. |
| D-22 | **Multiplayer is out of scope.** The actor model stays compatible | Closed Q-07. |
| D-23 | Replay variety is **authored scenario templates plus procedural assignment**. User-generated scenarios come later | Closed Q-08. |
| D-24 | NPC↔NPC romance is allowed. NPC↔player stays **attachment / devotion**, without explicit content | Closed Q-09. |
| D-25 | An **effects-intensity slider** is required. Prototype copy is **English only** | Closed Q-10. |
| D-26 | The install **packages a small allowlist of GGUFs**, each checksummed. The player picks one of those. They cannot point the game at an arbitrary local file, and the game does not download weights. Adding or removing a packaged model is a release | Revises the single-file pin. The weights that ship are still fixed by the build. |
| D-27 | All model calls go through one **provider interface**. A run uses either a packaged local model or an OpenAI-compatible endpoint with the player's key. The choice is fixed for that run. Prompts and JSON schemas are shared; the manifest may override sampling per local model | Owner: players choose a small local model or bring a key for a stronger one. |
| D-28 | The model never calls a narrative verb. Its executable choices are **primitive actions** with a written state change, plus free text (dialogue, notes, a private intention). Schemes such as a coup or a frame are sequences of those actions and of things the character says | Owner: `take_control` and its relatives are not tools. |
| D-29 | **Board-game rules layer** (docs/04): character ability cards with limited uses, item limits, a public suspicion track (clear / suspect / guilty), leverage and favour cards, meetings with one nomination each and a vote threshold, one resolution per meeting, a six-seat manifest, and a fixed resolution order inside each tick | Owner: actions should feel like Stationfall and Blood on the Clocktower, concrete and readable |
| D-30 | **The game is tilted toward the player, not fair to NPCs.** The director becomes a Storyteller (docs/06) that may handicap and steer NPCs for the player's drama. It may not edit truth retroactively, and it may not cheat the player: no false system UI without an in-world forgery, and no death or detention without a prior perceivable warning plus a reaction window | Owner: unlike a table of humans, NPCs can be unbalanced in the player's favour |
| D-31 | **Code standards in docs/11 are binding** and enforced in CI where a tool can check them. Highlights: Pydantic models for all structured data, imports at the top only, underscore names are module-private, at most 3 nested blocks, call depth of 5 or less, every tunable number in `content/tuning.yaml`, Google docstrings, behaviour-level tests | Owner: the prototype will be built by smaller coding models, so the rules must be explicit and checkable |
| D-32 | **Detention and incapacitation do not end the run.** A detained player plays on from isolation: talk to visitors, bargain, lobby for a `clear` vote, or escape (docs/04 §7.3). Incapacitation is a time skip. Only death, a decisive objective, the player's own snowcat escape (act 3 only), being stranded, or the station emptying out end the run early (docs/01 §3) | Owner: an early game over at 10:00 is unfair, and the scenario deliberately makes the player a suspect. |
| D-33 | **Live runs vary; recorded runs replay.** NPC choices come from a sampled LLM and the player is free, so the same seed plays differently. Seed + player commands + recorded LLM responses must reproduce the event log exactly (docs/09 §3.5) | Owner: the simulation cannot be deterministic with temperature > 0, and that's fine. |
| D-34 | **Conversation time: 5 game-minutes per exchange** (`rules.conversation_exchange_min`). Game-minutes per real minute is a tracked metric from M2, target 16–24 | A day must fit 30–45 real minutes; 2 minutes per message made talking stall the clock. |
| D-35 | **Recordings are overwritten after 6 hours, and the station shows it.** The CAMNET terminal app shows each reel's overwrite time and the PA announces the night reels' overwrite 30 minutes ahead | Owner: keep the opening dilemma (watch footage or interview people), but never as a hidden trap. |
| D-36 | **Rules gate what NPCs disclose; the model only phrases it.** Before each talker call, code picks conceal, cover, evade or reveal for each secret the topic touches (docs/03 §6.1). The talker sees only the cover story or a "keep this private" note unless the mode is reveal. Each NPC's own recent timeline is in its prompt so innocent NPCs answer instead of inventing | Owner: a 4–9B model given a secret leaks it; one given no timeline confabulates. |
| D-37 | **Pleas: the formula sets the disposition, the model decides.** The plea formula (docs/04 §16) picks how the attacker is prompted (inclined, torn, set on it). The model reads the player's free-text plea and returns `relent`. Recorded like any LLM call | Owner: lets the words of a plea matter and allows creative pleas, with temperature adding variation. |
| D-38 | **What the player heard wins.** If an NPC's spoken line and its structured decision disagree after one repair, the decision is set to match the line. An accepted request the NPC can do now is executed next tick by a reactive rule | Owner: an NPC saying "sure, here" and then not doing it reads as a bug, not a lie. |
| D-39 | **Fewer, meaningful attributes.** Stored affect is `stress` only. Relationships are trust, affinity, fear and labels; obligation and the player record are computed. Every trait and skill has at least one rule that reads it (docs/02 trait table) | Owner: every attribute must do something distinct in rules or prompts, or be removed. |
| D-40 | **A helpless player is never attacked.** No `kill`, `incapacitate`, `restrain` or `detain` is legal against an `incapacitated` or `critical` player. A restrained player's reaction window offers only `call_for_help` and `plead` (docs/04 §5.1, §16) | Owner: the player must always be able to respond to a reaction window. |
| D-41 | **`critical` is gated like a kill.** A wounding blow becomes `critical` only if the attacker would pass every lethal gate against the target and the death cap (dead plus critical) has room (docs/04 §5.1) | Owner: no back door to deaths the kill rules forbid. |
| D-42 | **Beliefs go down as well as up.** A believed contradicting claim or contradicting knowledge lowers the contradicted belief, and inferred beliefs built on it are recomputed. A caught lie costs trust once, through `relationship_rules.yaml` only (docs/02 §2.3–2.4) | Owner: defences, alibis and `clear` votes need a way to work. |
| D-43 | **Only credible threats pry out secrets, and never crimes.** Fear opens `reveal` only after a threat backed by a visible lethal item or leverage on that NPC, and never for a crime-tagged secret. Repeated threats count less (docs/03 §6.1, docs/02 §3) | Owner: stops "threaten until it confesses" as a cheap win. |
| D-44 | **Clarify fixes the player's own record; the NPC heard what it heard.** The secret guard works on a short stream holdback and cuts the line to a deflection, with no retry (docs/03 §6.3) | Owner: the player never sees words the simulation then contradicts. |
| D-45 | **No cheap early endings.** Boarding is automatic at the deadline tick for those at the airstrip (nobody boards early); the snowcat works only in act 3; an attendee locked out of a meeting votes by intercom; alarms have a station-wide cooldown (docs/04 §5, §7.2) | Owner: "early endings only if they serve fun gameplay". |
| D-46 | **What the player is watching is world state.** `World.player_channels` (cameras and audio) is written by `watch_feed` / `monitor_feeds` and read by perception (docs/02 §1.2) | Owner: perception depends on it, so replay must see it. |

## Proposed designer defaults (build to these unless overturned)

| ID | Proposal | Why |
|---|---|---|
| P-01 | Setting: **Erebus Deep Field Station**, Antarctic plateau, alt-1987, corporate-funded ("Halvorsen-Tieu Applied Sciences") | Retro-futurist hardware is diegetically justified; isolation is natural. |
| P-02 | Cast: **6 authored NPCs + player** for prototype; personalities fixed, roles/secrets/objectives drawn from pools per run | Recognisable characters, variable circumstances (brief §13). |
| P-03 | Central incident: **sample ERB-7 missing from cold store**, discovered 06:00 | Contained, physical, evidence-rich. |
| P-04 | Tick = **5 game-minutes**; action costs are multiples of 5 | Granular enough for interleaving, cheap enough to simulate. |
| P-05 | NPC↔NPC conversations resolve as **structured exchanges**; prose rendered lazily | Saves ~80% of inference; prevents cross-character info leakage in prompts. |
| P-06 | On each strategic turn the model picks **one legal primitive** from a sim-built list, and may rewrite a private intention sentence. It does not adopt a plot template | Small models will not reliably expand an abstract plan. The story has to fall out of concrete moves plus speech (D-28). |
| P-07 | Event-sourced persistence (append-only events). Commit and snapshot cadence is **D-17** (every tick), not every in-game hour | Replay, debrief and crash recovery all fall out of the log. |
| P-08 | NPCs can **incapacitate, detain, sabotage, endanger and kill**, under the gate in **D-18** | Same gate for the player. Thriller stakes, rare lethal outcomes. |
| P-09 | Player death is an early collapse (`you_died`) and goes straight to the debrief. Being stranded (the deadline passes with no aircraft) ends the run as well. Detention and incapacitation do not (D-32), and neither does having a secret exposed | The player is an actor (D-15). Death is rare because the gate is strict, not because the player is immune. |
| P-10 | Packaged locals are small instruct models that fit the 12 GB floor at 4-bit (the practical band is about 4B–9B). Every cognition profile uses whichever model the run selected. Each file's licence must allow commercial redistribution | A 27B weight does not fit the minimum spec beside the client. The remote path is how a player reaches a larger model (D-27). |
| P-11 | Portraits: **2D high-quality portraits with 6 expression variants**, CRT/scanline treatment; camera feeds use **low-poly stand-ins in grainy low-res render** | Strongest visual identity per unit of art effort. |
| P-12 | Local-only ops: bind `127.0.0.1`, per-launch bearer token, **no Redis and no hosted tracing** (Langfuse etc.). LLM traces live in the run's SQLite `llm_calls` table | Ships offline; nothing for the player to install. A hosted tracer can be added for dev later behind a flag. |
| P-13 | Player commands name an **affordance id** plus params, and are **idempotent** (`client_cmd_id`). The client never sends a raw verb. Results stream over the WebSocket | Stops double time-advances on retry and stops truth leaking through error strings. |
| P-14 | The share-card **image is composited by the Unity client** from a structured payload | The backend stays headless and testable without an image library. |
| P-15 | Each primitive action declares `perception_scope`: `local`, `station_audio`, `log`, or `none`. PA, alarms and life-support warnings are `station_audio` | Interruptions and "who heard it" stay data, matching docs/01 §4. |
| P-16 | HQ and the relief aircraft are **scripted radio content**, not LLM agents, in the prototype | Stops the model inventing outside-world facts. Crew are the only minds. |

## Implementation notes from the M0/M1 build

These refine the design docs where the code had to pick a concrete shape. They are binding until a doc section absorbs them.

| ID | Note | Where |
|---|---|---|
| I-01 | **Vocabulary additions.** `is_in(item, holder)` records where an item was put or found. `door_set(door, locked\|unlocked)` is the subject of a terminal door log line, which does not name who used the terminal | `content/predicates.yaml` |
| I-02 | **Action schema additions.** `ActionParams.claims` carries the propositions a `converse` / `say` asserts (M1 has no LLM to pick them). Param source `doors_all`. Checks `at_terminal`, `in_conversation`; `has_access` also takes `door` (own tag, or `systems` for an unrestricted door). Effect `set_channels`. Executor `end_conversation`. `cost_min` is an int, `travel`, `param:<field>` or `rules.<key>` | `content/actions/`, `sim/rules/` |
| I-03 | **Shared types.** `ItemProperty` and `PublicIncident` live in `core` because both truth and `KnownWorld` use them. `Assertion.evidence` feeds the belief formula's evidence term | `core/models.py`, `epistemics/models.py` |
| I-04 | **Placeholder ids.** Rules and minds steps write `fact:pending_N`, `claim:pending_N`, `log:pending_N`, `evt:pending`. `runtime.ids.commit_ids` swaps each for the next counter value at commit, so ids depend only on commit order | `runtime/ids.py` |
| I-05 | **Options are re-checked at run time.** A proposal that is not a completing activity must match an option from the actor's own `KnownWorld` (free text, claims and the camera list excepted), or it fails with `not offered`. `validate` then checks truth. This stops a script or a malformed model reply from acting on an item the actor has not found | `runtime/turn.py`, `sim/rules/legal.py` |
| I-06 | **Private facts.** A fact an event grants to one actor directly (inspect, a search find) is not shared by perception with onlookers. Onlookers see the action, not what it revealed | `sim/perception.py` |
| I-07 | **Door logs need a keycard.** Passing a logged door writes a `door_open(keycard, location)` line only if the actor carries their own keycard | `sim/rules/effects.py` |
| I-08 | **Within a band, proposals resolve one after another** in the docs/04 §11 order, each validated against the state left by the previous one | `runtime/turn.py` |
| I-09 | **Runtime event types.** `command` (a player command, root cause of its tick), `tick`, `perceived`, `<def>.started`, `beliefs_updated`, `caught_lying`, `inference`, `commitment_kept/broken/void`, `relationships_updated`, `objectives_resolved`, `run_ended` | `runtime/turn.py` |
| I-10 | **Start location is content.** `locations.yaml` has `start_location` (the briefing room); M1 builds the start-of-day world from static content until the M3 generator exists | `scenario/static.py` |
| I-11 | **Snapshots every tick, resume from the latest.** RNG stream states are saved in `RuntimeState`; a resumed run continues with the same event log hash as an uninterrupted one | `runtime/checkpoint.py` |

## Open questions

Q-01 through Q-11 were closed by the owner (D-16 through D-35). New unknowns go here instead of being invented in code.

| ID | Question | Placeholder in code |
|---|---|---|
| Q-12 | How does an actor learn a door is locked? Today `KnownWorld.door_locked` is never filled, so a locked door is offered and the move fails with `failed door_state`. Should a failed move (or seeing a door) write a perceivable fact? | Unknown doors pass option checks; truth decides |
| Q-13 | Should a player with no keycard leave any door-log trace (e.g. an "unbadged entry" line)? | No line is written (I-07) |
