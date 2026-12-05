# 06 — The Storyteller and the Debrief
## Part A — The Storyteller
In Blood on the Clocktower the Storyteller is not neutral: their job
is that everyone has a good game, and the rules give them discretion
to make that happen. Our Storyteller has the same job, with one
difference a human table cannot have: **only the player's experience
counts.** NPCs are not people with a right to a fair game. They can
be handicapped, slowed, made clumsy and steered toward the player,
as long as the result still feels like their own choice and the
debrief can explain it.
The Storyteller is deterministic code (`director/`). It uses the
`director` RNG stream, and every decision is a logged `director.*`
event with a reason. It never calls the model.
### A1. The two lines it does not cross
1. **Truth is not edited after the fact.** No fact is created except
through scenario generation, a pre-generated deck card, or an
executed primitive. A belief may be shifted only by the routes
below, never written directly. The culprit is fixed at generation.
The Storyteller never makes "whoever the player accuses" turn out to
be guilty.
2. **The player is not cheated.** The player's own systems never
show something false unless an in-world actor forged it. The player
is never killed or detained without a perceivable warning first. The
player can still lose.
Everything else is allowed if it serves the player.
### A2. Powers
| Id | Power | What it concretely does |
|---|---|---|
| **S1** | Spotlight scheduling | When an NPC chooses a dramatic
primitive (`kill`, `incapacitate`, `plant_item`, `forge_log`,
`assume_command`, `steal_from`, `expose`), the Storyteller may hold
it for up to `storyteller.max_hold_ticks` (2) ticks while the player
has no channel on it. "Channel" means the player is in that room, is
watching that room's online camera, or has audio on it. While the
player is in a conversation, only the conversation's room counts:
feeds left running on the wall are not being watched. Not everything
waits for the player. A dramatic proposal is not held with
probability `storyteller.s1_skip_p` (0.25, `director` stream), and
at most `storyteller.s1_holds_per_hour` (3) holds start in any 60
game-minutes. Some schemes still happen off-screen and surface in
the debrief. Each tick the held proposal is revalidated and
re-proposed. It executes as soon as the player has a camera or
audio channel, or when the holds run out. If the player has a
channel because they walked into the room, the NPC now has a witness
standing there: the proposal is re-scored with the current witness
risk (docs/03 §4.1), and if it is no longer the NPC's top option the
hold ends without executing and the NPC gets a follow-through step
(docs/03 §3.1). Nobody plants a glove with the player watching from
a metre away. Routine pathfinding for NPCs with a dramatic intention
waits for the player. A dramatic proposal is not held with
probability `storyteller.s1_skip_p` (0.25, `director` stream), and
at most `storyteller.s1_holds_per_hour` (3) holds start in any 60
game-minutes. Some schemes still happen off-screen and surface in
the debrief. Each tick the held proposal is revalidated and
re-proposed. It executes as soon as the player has a camera or
audio channel, or when the holds run out. If the player has a
channel because they walked into the room, the NPC now has a witness
standing there: the proposal is re-scored with the current witness
risk (docs/03 §4.1), and if it is no longer the NPC's top option the
hold ends without executing and the NPC gets a follow-through step
(docs/03 §3.1). Nobody plants a glove with the player watching from
a metre away. Routine pathfinding for NPCs with a dramatic intention
prefers routes through rooms with live cameras, as a tie-break
between equally short routes, with weight
`storyteller.camera_route_bonus × (1 − caution)`. The bonus is off
for a camera the NPC knows is live and that its intention would not
want seen, so a careful schemer is not marched past the lens. The
hold itself never cancels an action |
| **S2** | Player gravity | Adds a utility bonus to legal options
that involve the player (approach, offer, threaten, ask for help,
frame, recruit). At most `storyteller.gravity_max_npcs` (2) NPCs get
the high weight at once (§A5 rule 1), so the player is not mobbed.
Gravity never applies to an aggression-tagged option against the
player from an NPC not in `player_warned_by`: the Storyteller can
bring people to the player, not make them attack unannounced. While
the player is detained, gravity targets `converse` options toward
the player in `loc:isolation`, so visitors come |
| **S3** | Opportunity cards | A pre-generated, truth-consistent
deck aimed at the player: a dropped keycard, a half-burned note, an
argument through a vent, a misfiled log. Each card names the actor
and cause that make it true. Dealt when the player stagnates, drawn
at random (§A5 rule 2) so the same card does not open every run
(there is no memory across runs, D-21) |
| **S4** | NPC competence cap | NPC `search` rolls take
`rolls.npc_search_penalty` (docs/04 §16). NPC `is_culprit_of`
beliefs **about the true culprit** are capped at
`storyteller.npc_culprit_cap` (0.75) until the player has at least
one evidence item implicating the culprit
(`DirectorInputs.player_evidence_for`), or `storyteller.cap_lifts_t`
(840, 14:00) passes. Beliefs about innocent people are never capped,
so NPCs can still be wrong at full confidence. The belief step
enforces the cap as a clamp on every route that raises the belief:
inference, hearsay and LLM inference (docs/02 §2.4). The one
exception is a `guilty` verdict passed in a meeting, which still
applies its docs/04 §7.1 effect. The cap sits below
`meeting.nominate_guilty_threshold`, so on its own it would stop
every guilty nomination of the culprit; instead, a capped belief
counts as reaching that threshold at a meeting the player attends
and never at one the player misses (docs/04 §7.2). NPCs cannot solve
the mystery without the player |
| **S5** | Leaky schemers | NPC covert primitives add
`rolls.npc_trace_bonus` to their trace roll. An NPC lying to the
player has a tell chance, `rolls.npc_lie_tell`, that shows on the
portrait (docs/04 §16). A confabulated statement (docs/03 §6.1)
shows no tell. Nervous NPCs also show false tells on true
statements, and a repeated lie gets harder to spot (docs/04 §16),
so the tell is a hint, not a lie detector. NPC listeners get no such
tell from the player |
| **S6** | Telegraph and reaction | Before any `kill`,
`incapacitate`, `restrain` or `detain` that targets the player: (a)
the `player_warned` check must pass (docs/04 §16), and (b) the tick
pauses and the player gets one reaction: flee, resist, call for help
or plead, resolved by the table in docs/04 §16. No such action
against the player is legal before 10:00. After a failed or pleaded
attack the attacker is on cooldown (docs/04 §16). Detention and
incapacitation do not end the run (docs/04 §7.3) |
| **S6** | Telegraph and reaction | Before any `kill`,
`incapacitate`, `restrain` or `detain` that targets the player: (a)
the `player_warned` check must pass (docs/04 §16), and (b) the tick
pauses and the player gets one reaction: flee, resist, call for help
or plead, resolved by the table in docs/04 §16. No such action
against the player is legal before 10:00. After a failed or pleaded
attack the attacker is on cooldown (docs/04 §16). Detention and
incapacitation do not end the run (docs/04 §7.3) |
| **S7** | Asymmetric impairment | Impaired NPCs receive false
readings and are not told (docs/04 §12). An impaired player is told,
and readings are marked UNRELIABLE |
| **S8** | Climax guarantee | At `deadline_t −
storyteller.boarding_meeting_lead_min` (60, so 17:00 unless a storm
moved the landing) the boarding meeting fires: the commander reads
the manifest and the room may nominate `strike_seat`. If no one
holds command, the manifest goes to a vote |
| **S9** | Acts | Act 1 (06:00–10:00) hooks: at least one accusation
and one NPC approaching the player. Act 2 (10:00–15:00) escalates: a
crisis card or a broken commitment. Act 3 (15:00–deadline) pays off.
Act targets change S2 weights and which deck cards may fire |
| **S10** | A live goal | If the player's core objective becomes
impossible more than `storyteller.live_goal_lead_min` (180) before
the deadline, deal a situational objective that uses where they are
now (`clear_name`, `revenge_on(x)`, `get_seat`, `expose(x)`). The
player always has something to play for. Separately, when the player
becomes `suspect`, `guilty` or detained and does not already hold
`clear_name`, it is dealt as a secondary objective. NPCs get the
same treatment: an adrift NPC (§A5 rule 6) is dealt one from
`content/storyteller/situational_for_npc.yaml`, or goes back to
routine if none fits, so it does not drift after the player for the
rest of the day |
| **S11** | Cognition priority | Choose which NPC gets the next
strategic call when the budget is short (§A5) |
### A3. Event deck
Each scenario and each anomaly module contributes cards. Cards are
**sampled at generation** into `DeckState.drawn`, so truth includes
"a storm arrives between 10:00 and 15:00". Only drawn cards can
fire. The Storyteller chooses the firing moment inside the window.
```yaml
- id: deck:aircraft_approach # the relief aircraft radios
in; without it nobody lands
before_deadline_min: storyteller.aircraft_call_lead_min # 30
critical: true
requires: { all: [ { pred: flag, flag: radio_up, value: true } ]
}
effects:
- { effect: radio_incoming, party: aircraft, script_id:
aircraft_approach }
- id: deck:storm_front
window: ["10:00", "15:00"]
trigger: { min_quiet_minutes: 45 }
effects:
- { effect: set_flag, flag: outdoor_visibility, value: low }
- { effect: deadline_shift, minutes: 90, chance:
storm_deadline_shift } # tuning.rolls key
observable: [ weather_bulletin ]
- id: deck:power_brownout
window: ["09:00", "16:00"]
trigger: { tension_below: 0.3 }
effects:
- { effect: set_flag, flag: power, value: brownout, for_min: 15
}
- id: deck:hq_radio_call
window: ["11:30", "13:00"]
effects:
- { effect: radio_incoming, party: hq, script_id: hq_call_1 }
- id: opp:dropped_keycard # S3
audience: player
kind: dropped_item # S3 avoids repeating a kind
(§A5 rule 2)
window: ["08:00", "15:00"]
trigger: { player_stagnation_min: 30 }
bind: { actor: { kind: actor, not: player }, item: { kind: item,
item_kind: keycard } }
requires:
all:
- { pred: holds, actor: $actor, item: $item }
- { pred: at, actor: $actor, location: player_location }
effects:
- { effect: drop_item, actor: $actor, item: $item }
- id: deck:boarding_meeting # S8
before_deadline_min: storyteller.boarding_meeting_lead_min # a
tuning key, not a second copy of 60; moves with the deadline
critical: true
effects:
- { effect: meeting, kind: boarding }
```
An opportunity card's `requires` is checked against truth when it
would fire. If no actor fits, it does not fire. It never conjures an
item.
`DeckCard` fields:
- `id`;
- `audience` (`all` or `player`);
- `kind` (opportunity cards only: `dropped_item`, `overheard`,
`misfiled_log`, `note`);
- `window`, `at`, or `before_deadline_min` (minutes, or the name of
a tuning key);
- `trigger`: `min_quiet_minutes: n` holds while `stagnation ≥ n`;
`tension_below: x` holds while `tension < x`;
`player_stagnation_min: n` holds while `player_stagnation ≥ n`
(opportunity cards only, dealt by rule 2). No trigger means "fire at
the drawn time" (below);
- `bind` (named params with a kind and filters, bound from truth
when the card would fire);
- `requires` (`ConditionNode` over the bound params);
- `effects` (a list of the effect names from docs/04 §5.0, plus the
deck-only `meeting`, `radio_incoming`, `deadline_shift` and
`drop_item`);
- `observable` (log `text_key`s);
- `repeats`;
- `critical`.
The effect `drop_item` is `move_item` to the actor's location with
concealment 0, executed as that actor's event with `causes` pointing
at the card.
**When a drawn card fires.** Each tick, step 8 checks every drawn,
unfired card (not opportunity cards, which rule 2 deals):
- a card with an `at` or `before_deadline_min` time fires at that
time;
- a card with a window and no trigger fires at its `fire_at` time,
drawn inside the window at generation (`DeckState.fire_at`);
- a card with a window and a trigger fires on the first tick inside
the window that its trigger holds and its `requires` passes;
- a triggered card whose trigger never held fires on the last tick
of its window, unless rule 4 is postponing it, in which case it
lapses.
A card whose `requires` fails at its firing time does not fire. A
`critical` card that cannot fire is logged with the reason (for the
aircraft: the radio is down, so the run ends stranded at the
deadline, docs/01 §3).
### A4. Metrics (every tick)
```python
class StoryMetrics(BaseModel): # computed by director.metrics
from DirectorInputs
tension: float # 0..1
player_contact_gap: int # minutes since the player
perceived an NPC event that had an intent_id
# or targeted the player
(routine walking past a camera does not count)
player_stagnation: int # minutes since the player
gained an evidence item, a secret, or knowledge
# about the incident (incident
item, scene or window); reading a dull log does not reset it
stagnation: int # minutes since any NPC action
other than move / work succeeded
spotlight_debt: dict[ActorId, int] # minutes since the player
perceived this NPC act
act: Literal[1, 2, 3]
```
```
tension = w.threats (0.3) × min(1, inputs.open_threats /
storyteller.tension_norm (3))
+ w.hostile (0.2) × min(1, inputs.broken_commitments /
storyteller.tension_norm)
+ w.hostile (0.2) × min(1, inputs.broken_commitments /
storyteller.tension_norm)
+ w.stress (0.3) × inputs.mean_npc_stress
+ w.deadline (0.2) × (1 − minutes_to_deadline / (deadline_t
− rules.start_t))
```
`open_threats` counts open commitments that carry a threat (a demand
made with `threaten` or `blackmail`, docs/04 §6).
`broken_commitments` counts commitments broken in the last
`storyteller.open_thread_min` (60). `mean_npc_stress` is over free
NPCs.
Weights are under `storyteller.tension`. `act` is 1 before
`storyteller.act2_t` (600), 2 before `storyteller.act3_t` (900),
else 3.
### A5. Rules
The Storyteller has two entry points, because S1 needs this tick's
proposals and everything else looks back at the finished tick:
- `director.policy.pre_resolution(inputs, tuning, rng) ->
list[Directive]` runs at tick step 4 (docs/02 §6). It returns only
`hold_action` directives (S1).
- `director.policy.post_tick(metrics, inputs, tuning, rng) ->
list[Directive]` runs at step 8 and applies these rules in order.
Every threshold is a `storyteller.*` key:
1. `player_contact_gap > contact_gap_min (30)` → `utility_terms`
with player gravity `gravity_high (0.4)` for the `gravity_max_npcs`
(2) NPCs with the highest `spotlight_debt` that are not already in
the player's room (`npc_locations`). Every other NPC gets
`gravity_base (0.15)`. NPCs with no open objective get no gravity.
The terms apply to `targets_player` and `visits_player` options and
last `gravity_term_min` (30).
2. `player_stagnation > stagnation_min (30)` → `deal_opportunity`
with an eligible S3 card (window open, `requires` satisfied, not
yet dealt). Pick with the `director` stream, weighting each card
`1 / (1 + uses)`, where `uses` counts cards of the same `kind`
already dealt this run. Because the pick is random, the first
opportunity differs from run to run.
3. Drawn deck cards fire by the rule in §A3 (`fire_card`).
`stagnation` and `tension` are what their triggers read.
4. `tension > high_tension (0.8)` for `high_tension_min (60)` →
postpone cards not marked `critical`.
5. An act target is unmet (`act_targets_unmet`) with
`act_warning_min (45)` left in the act → `utility_terms` act weight
`act_bonus (0.3)` on `meets_act_target` options for `act_term_min`
(30), and `prioritise` the NPC with the most such options
(`act_option_counts`, ties by `seat_order`).
6. An adrift NPC (`npcs_adrift`: every open objective is failed or
already believed met, or no legal option has gain above
`utility.none` for `npc_drift_min` (60)) →
`deal_situational_objective` for that NPC (S10), at most one per NPC
per `npc_drift_min`.
**S11 cognition priority.** When more strategic jobs are due than
the budget allows (docs/03 §8.1), run them in descending order of:
```
urgency + min(spotlight_debt, storyteller.s11_debt_cap (120)) /
storyteller.s11_debt_scale (60) + trigger_salience
+ storyteller.s11_player_bonus (0.5) if the intention
targets the player
+ storyteller.s11_watched_bonus (0.5) if the NPC is in a
room the player has a channel on
urgency = storyteller.s11_urgent (2.0) for an urgent job,
storyteller.s11_followup (1.0) for a follow-through job, else 0
```
The debt term is capped so an NPC that has been off-screen all day
cannot outrank an accused one forever. `trigger_salience` is the
salience summed into the job when it was queued (docs/03 §3), not
the NPC's running total, which was reset to 0. An NPC who was just
accused outranks one that has been quiet for an hour.
**S9 act targets** (`content/storyteller/acts.yaml`) are
`ConditionNode`s over the event log, for example `{ pred:
event_count, type: speech.accuse, at_least: 1 }`. Speech acts are
logged as `speech.<act>` events by the conversation rules (docs/03
§6). Add the predicates `event_count` and `npc_approached_player` to
the evaluator for this.
**S10.** If the player's core objective is `failed` more than
`storyteller.live_goal_lead_min` before the deadline, pick the first
template in `content/storyteller/situational_for_player.yaml` whose
condition holds. Add it as a `situational` objective via
`deal_situational_objective`. The objective card says "New orders"
in-fiction, so it reads as a development rather than a consolation
prize.
### A5b. Models
```python
class HeldAction(BaseModel): # core/models.py
proposal: Proposal; holds_used: int # released when
holds_used reaches storyteller.max_hold_ticks
class DeckState(BaseModel): # core/models.py; World.deck
drawn: list[str] = [] # card ids sampled into this
run at generation; only these can fire
fired: list[str] = []
fire_at: dict[str, int] = {} # trigger-less window cards:
the time drawn at generation (§A3)
queued: list[str] = [] # to fire at the next tick's
step 2
dealt: list[str] = [] # opportunity cards dealt
class ActiveTerm(BaseModel): # core/models.py
actor: ActorId; term: UtilityTerm; until_t: int
class DirectorState(BaseModel): # core/models.py;
World.director; written by director_changed, expired terms dropped
at clock_set
terms: list[ActiveTerm] = [] # utility_terms directives in
force; expire at until_t
priority: list[ActorId] = [] # prioritise directives; an
entry is removed when its job runs
held: list[HeldAction] = [] # S1
hold_starts: list[int] = [] # t of each S1 hold started,
for s1_holds_per_hour (older than 60 min dropped)
high_tension_since_t: int | None = None
dealt_clear_name: bool = False
class DirectorInputs(BaseModel): # built by runtime from
TruthView, never a World
t: int
deadline_t: int
culprit: ActorId
player_location: LocationId
player_channels: list[LocationId] # rooms the player
is in, watching or hearing
player_in_person: list[LocationId] # the subset the
player is physically in
npc_locations: dict[ActorId, LocationId]
pending: list[PendingInfo] # this tick's
proposals, for S1
player_in_conversation_at: LocationId | None
player_warned_by: IdSet # actors whose
warning to the player is valid now (docs/04 §16 rule)
player_status: ActorStatus; player_suspicion: SuspicionLevel
player_evidence_for: dict[ActorId, int] # evidence items
the player holds or knows, per implicated actor
open_threads: list[ActorId] # actors the player
interacted with in the last storyteller.open_thread_min (60)
npcs_adrift: list[ActorId] # §A5 rule 6
open_threats: int; broken_commitments: int; mean_npc_stress:
float
radio_up: bool
eligible_cards: list[str] # drawn, unfired,
window open, requires passing now
act_targets_unmet: list[str] # ids from content/
storyteller/acts.yaml for the current act
act_option_counts: dict[ActorId, int] # legal options per
NPC that would meet an unmet act target
last_contact_t: int; last_player_progress_t: int;
last_npc_action_t: int
last_seen_t: dict[ActorId, int] # when the player
last perceived each NPC act
# the last_* times are derived by runtime.views from the event
log; they are not stored
deck: DeckState
state: DirectorState
class PendingInfo(BaseModel):
proposal: Proposal; location: LocationId; dramatic: bool
class Directive(BaseModel): # one model, kind-dependent
fields
kind: Literal["fire_card", "deal_opportunity", "prioritise",
"hold_action",
"utility_terms", "deal_situational_objective"]
card_id: str | None = None
actor: ActorId | None = None
proposal_id: str | None = None
terms: list[UtilityTerm] = []
until_t: int | None = None # utility_terms: when they
expire
template_id: str | None = None # deal_situational_objective;
`actor` says for whom (player or NPC)
reason: str # logged with the director.*
event
class UtilityTerm(BaseModel):
applies_to: Literal["targets_player", "meets_act_target",
"visits_player"]
# targets_player: ActionOption.targets_player; visits_player: a
move toward the player's location or a
# converse with the player; meets_act_target: the option's
advances match an unmet act target
bonus: float
```
Every directive is applied as one `director_changed` event (docs/02
§4), so replay rebuilds `DirectorState` exactly.
### A6. What the player sees of this
Nothing during the run. The debug trace shows every `director.*`
event. The debrief may include a short, optional "Storyteller's
hand" section (off by default): "Reyes's move was held 10 minutes so
you'd see it on CAM-03."
## Part B — The Debrief
### B1. Format
A **classified investigation report** viewed on the control-room
CRT after the run: "HTAS INTERNAL REVIEW — EREBUS INCIDENT 87-11 —
EYES ONLY". Sections:
1. **Station Outcome** headline: one sentence, then who boarded, who
stayed, who was detained, where ERB-7 ended up.
2. **The Truth of the Night**: what actually happened 00:00–06:00
(the incident template's script rendered as a timeline).
3. **Anomaly File**: the module's truth (e.g., "Subject SOL REYES —
SYNTHETIC, UNAWARE").
4. **Personnel Files**: for each character, original objectives →
outcome (✓/✗), secrets (exposed or kept), and a 2–3 sentence
"assessment" of what they really did.
5. **Threads** (the heart): the 3–6 most interesting causal chains,
each as a timeline card with scenes the player never saw (rendered
prose for key conversations), linked event IDs and the agent's
private rationales ("Brandt, 09:12: *'If Mara looks at June, she
won't look at me.'*").
6. **You**: how the player influenced the simulation: lies the
player told that were believed, promises broken, who manipulated
the player and how ("Vahl's tip at 10:40 was designed to send you to
the Plant while she erased the logs"). It closes with "Your theory
vs the truth": the player's evidence-board strings and notes set
against what happened. In the prototype (`debrief/you.py`): a player
lie counts as believed when a listener's belief reaches
`debrief.believed_at` (0.5); a manipulation is an NPC lie the player
acted on within `debrief.manipulation_window_min` (60), meaning an
action whose targets or location name the claim's subject or object.
A board string is right when it joins the culprit and accomplice, or
a secret's holder and the person the secret is about.
7. **Missed Evidence**: discoverable evidence paths the player never
followed (from the validator).
8. **Share card**: an auto-generated image (portrait collage +
headline + 3 "twists") for screenshots and socials.
### B2. Thread extraction (deterministic)
Build the causal DAG from `Event.causes` and `intent_id`. Score
candidate threads (connected subgraphs rooted at an intention or a
betrayal):
```
score = 2·(betrayal events) + 1.5·(false beliefs that changed an
outcome) + 1·(agent actions in the chain)
+ 1.5·(player affected but unaware) + 1·(objective outcome
changed) − 0.5·(length beyond 12 events)
```
**Candidates.**
1. Roots are events that resolved an objective
(`objective_changed`), broke a commitment, changed suspicion,
command or the manifest, or killed or incapacitated someone, and
that have at least one cause. A candidate with fewer than
`debrief.min_thread_events` (3) events is dropped.
2. For each root, walk `causes` backwards breadth-first, up to
`debrief.max_thread_events` (16) events.
3. Add the events that share the root actor's `intent_id`.
Score each candidate with the formula above (weights under
`debrief.score`). The terms count, within the candidate:
- **betrayal events**: `commitment_broken` events, and actions
whose `utility_breakdown` has a `betrays_ally` trait term;
- **false beliefs that changed an outcome**: beliefs false in truth
that were the largest term of a vote, or the `gain` driver of a
chosen action, in the thread. The prototype counts the vote half: a
yes vote whose largest term was `belief`, on a `suspect` or `guilty`
charge against an innocent or a `clear` charge on the culprit (the
charge comes from the meeting state before the vote). Agent actions
do not record a utility breakdown yet, so the `gain` half is not
counted;
- **false beliefs that changed an outcome**: beliefs false in truth
that were the largest term of a vote, or the `gain` driver of a
chosen action, in the thread. The prototype counts the vote half: a
yes vote whose largest term was `belief`, on a `suspect` or `guilty`
charge against an innocent or a `clear` charge on the culprit (the
charge comes from the meeting state before the vote). Agent actions
do not record a utility breakdown yet, so the `gain` half is not
counted;
- **agent actions**: events with an `intent_id`;
- **player affected but unaware**: events whose params name the
player or the player's objective entities and that the player did
not perceive;
- **objective outcome changed**: `objective_changed` events.
**Selection.** Sort by score. Take a candidate if it shares less
than `debrief.max_overlap` (0.3) of its events with the threads
already chosen. Stop at 6, and keep at least 3 if that many exist.
The headline and the personnel assessments are first filled from
`content/debrief/templates.yaml`, keyed by outcome conditions. The
scriptwriter call only rewrites thread prose. For each thread, the
selected events, conversation records and rationales go to the
`thread_prose` profile (its own prompt; `scriptwriter` is the
NPC-exchange prompt), which writes ~120–200 words of report prose.
The accepted range is `debrief.prose_words` ([80, 240]), and no
name of a person outside the thread may appear. **Validation**: the
prose may only mention entities from the thread. Each sentence must
be traceable, which is enforced by requiring the writer to emit
`[evt:id]` markers that are stripped for display and checked for
coverage. On a failure it gets one repair retry. If that fails too,
the thread is rendered from `content/debrief/templates.yaml` (one
line per event from its readable summary), so the debrief never
shows broken or invented prose.
**Rationales are quoted only when they match the act.** A small
model's private intention can drift from what it actually chose. An
event's stored intention is quoted ("Brandt, 09:12: *'…'*") only if
it names at least one entity in the event's params. Otherwise the
debrief gives the utility reason instead, from the largest term in
the event's `utility_breakdown` ("Brandt took the keycard mainly
because it served his objective to keep his secret").
### B3. Pre-rendering
The prototype starts the P3 pass when `run.ended` is sent. The
`threads` section is `ready: false` until it finishes, then
`debrief.section_ready` is sent. Prose is held in memory, so a
resumed ended run shows the template lines. Pre-rendering during
play is not built yet. The design target follows.
The debrief threads are expensive. The P3 queue renders candidate
thread prose **during play** whenever there is idle GPU time
(threads are re-scored at the end; most top threads are already
rendered). The target is a debrief available ≤ 10 s after the run
ends on min spec, with progressive reveal (a diegetic "decrypting…"
animation per section) masking the rest.
### B4. Debug "God view" (dev builds only)
The same data powers a dev-only observer overlay in Unity and a web
trace viewer in the backend (`/v1/dev/trace`, a static page that
reads the dev JSON routes and may pass the token as `?token=`): live
truth, beliefs per NPC, current intentions, the LLM call log with
prompts and outputs. Never compiled into release builds (`HA_DEV`
define + backend `--dev` flag).
