# 03 — NPC Agent Runtime
## 1. Design stance: built for small local models
We ship small local models, about 4B–9B at 4-bit, on 12–16 GB GPUs
that are also rendering the game. A player may instead point the run
at a provider they pay for (D-27). Either way the model is asked to
do the same narrow jobs: write in-character text, pick a letter
from a list the simulation already validated, and fill the text
field that one action allows.
| The simulation does | The LLM does |
|---|---|
| Enumerate *legal* primitive actions with targets already bound |
Pick one letter, in character, with a short rationale |
| Check preconditions, write the state in that action's table, emit
events | Supply `text_param` when the action has one (a note, a
message, an announcement) |
| Track what each character knows and has said | Interpret free text
into speech acts and propositions |
| Detect contradictions, broken promises, discoveries | Write
dialogue, a private intention, and reflective notes |
The model does not choose a plot template, and the runtime does not
expand one. An intention is a sentence, not a script (docs/04 §14).
**Every LLM call** goes through the provider interface (docs/09 §3).
Output is a Pydantic model compiled to JSON Schema. Local calls
enforce it with llama.cpp grammar. Remote calls send
`response_format: {type: json_schema}` and are rejected at
configuration time if the endpoint cannot honour that. Each call has
a max-token cap, a timeout, and a **deterministic fallback**.
## 2. Cognition layers
| Layer | LLM? | Frequency | Output |
|---|---|---|---|
| **Reactive** | No | Every tick | Immediate responses: flee fire,
go to muster on alarm, answer intercom, continue activity |
| **Routine** | No | Every tick when idle | Schedule-driven
behaviour from character content (work shift, meals) |
| **Follow-through** | No | When the NPC's own action completes or
fails while it holds an intention | The next step toward the
intention, if one option clearly wins (§3.1) |
| **Follow-through** | No | When the NPC's own action completes or
fails while it holds an intention | The next step toward the
intention, if one option clearly wins (§3.1) |
| **Strategic** | Yes (`strategist` profile) | On salient trigger,
at most once per `cognition.min_gap_min` (30) per NPC. Urgent
triggers wait only `cognition.urgent_gap_min` (10), and
follow-through calls only `cognition.followup_gap_min` (5). Forced
after `cognition.max_gap_min` (90) | Which legal primitive to take,
plus the private intention sentence |
| **Conversational** | Yes (`talker` profile) | Per player message;
per NPC↔NPC encounter | Speech acts + decisions + dialogue |
| **Reflective** | Yes (`reflector`) | At most once per
`cognition.reflect_every_min` (60) per NPC, only when budget is left
| One `Reflection` (§5): a self-summary memory and up to 2
`PlayerProfile.notes` |
Reactive rules are data in `content/reactive_rules.yaml`. Each one
has a `when` (a `ConditionNode` evaluated against the actor's
`KnownWorld`, never truth, or an event type perceived this tick), a
proposal (`def_id` plus param sources), and a priority. The
highest-priority rule that matches replaces the routine proposal.
Example: on a perceived `trigger_alarm(fire)`, `move` toward
`loc:mess`.
The prototype's required reactive rules:
- answer an alarm;
- attend a meeting or the briefing: while a meeting the actor knows
of is assembling and the actor is not at its location, `move` one
hop toward it (a condition, not a one-off event trigger, so the
walk continues every tick), unless a strategic decision since then
chose otherwise;
- `detain` a `guilty` actor (security only, docs/04 §7.1);
- answer the player's `call_for_help` (docs/04 §16);
- honour an accepted request that can be done now (docs/04 §6);
- **door blocked**: when the actor's `move` fails on a locked door,
it uses the nearest intercom to `converse` with whoever it believes
locked it (the door log if it can read one, else the commander) and
demand it be opened. Its routine then picks a reachable fallback
location. It does not retry the same door every tick;
- walk to the airstrip before the landing and wait there; boarding
itself is automatic at the deadline tick (docs/04 §5.3).
## 3. Triggers and salience
Each new knowledge/belief entry gets a **salience** score for the
NPC:
```
salience = base(type) * relevance_to_objectives * (1 + |
Δconfidence|) * personal_factor
```
- `base` comes from `tuning.salience.base`, keyed by the entry's
cause: `secret_discovered` 1.0, `accused_self` 1.0, `threatened`
1.0, `witnessed_attack` 1.0, `body_found` 1.0, `own_action_failed`
0.9, `demand_received` 0.9, `ally_contradiction` 0.8,
`player_arrived` 0.7, `item_of_interest` 0.6, `evasion` 0.4,
`routine` 0.1.
- `base` comes from `tuning.salience.base`, keyed by the entry's
cause: `secret_discovered` 1.0, `accused_self` 1.0, `threatened`
1.0, `witnessed_attack` 1.0, `body_found` 1.0, `own_action_failed`
0.9, `demand_received` 0.9, `ally_contradiction` 0.8,
`player_arrived` 0.7, `item_of_interest` 0.6, `evasion` 0.4,
`routine` 0.1.
- `relevance_to_objectives` is `salience.relevant` (1.0) if the
proposition's entities overlap entities named by the NPC's
objectives or by its intention's `targets`, else
`salience.irrelevant` (0.3).
- `personal_factor` is `salience.about_self` (1.5) when the subject
is the NPC, else 1.0.
The score is also written to the belief the entry created or raised
(`belief_salience`, docs/02 §2), keeping the highest value, which
is how the view ranks beliefs. When something is "most salient
toward" a person or topic (who answers the room, who the player's
evasion bothers), it means the highest summed `Belief.salience` over
beliefs naming that entity.
Accumulated salience at or above `cognition.strategic_threshold`
(1.2) queues a strategic job and resets the total to 0. The queue
keeps at most one pending job per NPC: a new trigger merges into it,
and the merged job keeps the shortest gap of its triggers.
A job's **gap** is the minimum game time since that NPC's last
strategic decision before the job may run:
- `cognition.urgent_gap_min` (10) if any trigger's cause is in
`cognition.urgent_causes` (`accused_self`, `secret_discovered`,
`demand_received`, `threatened`, `witnessed_attack`, `body_found`).
Someone accused or threatened answers within minutes, not half an
hour. An urgent cause queues a job on its own, even if the salience
total is still below the threshold.
- `cognition.followup_gap_min` (5) for a follow-through job (§3.1).
- `cognition.min_gap_min` (30) otherwise.
**Messages.** An NPC learns an inbox entry the first tick it is at a
terminal (or the radio, for radio traffic) after the message
arrived, through ordinary perception. A demand or threat in a
message is a `demand_received` or `threatened` trigger like a spoken
one.
Every job still counts against the budget (§8.1). When the budget is
spent, S11 priority (docs/06) picks which jobs run, and the rest
fall back as usual.
### 3.1 Follow-through
An intention usually needs more than one action: walk to Lab B, then
take the sample. Without follow-through, the NPC would arrive and
go back to its shift until the next strategic call. So when an NPC's
own action completes or fails, the action came from a strategic
decision or a follow-through step (not from routine or a reactive
rule), and the NPC has a current intention, the runtime runs this
step in the minds step of that tick (docs/02 §6, step 6), with no
LLM:
1. Enumerate and score options as in §4.1, including the `intent`
term.
2. If the top option's entities include one of the intention's
`targets`, or it is a `move` to the next room on the actor's known
shortest path toward a target (a target location, or where the actor
believes a target actor or item is), and its utility beats the
second-best by at least `cognition.followup_margin` (0.25), it
becomes the NPC's committed proposal for the next tick. Its
`intent_id` is the current intention, and the event's `rationale`
reads "follow-through".
3. Otherwise, queue a follow-through strategic job (gap
`followup_gap_min`). Its `[TRIGGER]` section says what just
finished or failed.
4. After `cognition.followup_max_chain` (3) follow-through steps in
a row without an LLM call, step 2 is skipped and a strategic job is
queued instead. This stops loops like searching the same room again
and again.
A failed action counts as a follow-through trigger too, so an NPC
whose door was locked reconsiders instead of standing in the
corridor. The repetition penalty (§4.1) counts follow-through steps
as well as strategic choices, so it keeps the NPC from retrying the
same thing.
**Intentions expire.** An intention lapses at `t +
cognition.intention_ttl_min` (120). A strategic decision that
returns `intention: null` keeps it and refreshes `expires_t` (the
model looked at it and kept it); `intention: ""` drops it.
Follow-through steps never refresh it. A lapsed or dropped
intention stops follow-through and the `intent` term, and the NPC
goes back to routine until its next trigger. Without this, an NPC
would chase a stale goal all day.
## 4. Strategic cognition
### 4.1 Option enumeration (deterministic)
`sim.rules.legal_actions` (docs/04 §5.0) produces the candidate
`ActionOption`s, which are copied into the actor's `KnowledgeView`.
`agents/options.py` scores them using only that view and keeps the
top `options.max_shown` (8). Each is already bound to real ids
(`plant_item` Hale's glove into the cold-store freezer, not "frame
Hale").
```
utility = gain × success × (1 − risk × caution) + intent + trait +
storyteller + compliance − repetition
gain = max over open objectives of (objective.priority ×
relevance)
relevance = utility.completes (1.5) if executing the
option would make the objective's condition hold
and the actor does
not already believe it holds (a maintain-style
objective that is
already met gets `full`, not `completes`)
= utility.full (1.0) if the option's
entities overlap the objective's
and its def's
`utility.advances` names a predicate the objective uses
= utility.partial (0.5) if only the entities
overlap
= utility.none (0.1) otherwise
"The option's entities" always include the actor
itself, so `assume_command` (no params)
overlaps `commander_is(self)` and a `move` to
`loc:airstrip` overlaps `departed`-style objectives.
objective.priority defaults: core 1.0, secondary 0.5,
situational 0.7
An NPC with no open objective has gain 0 everywhere
and follows routine until S10 deals it one
success = the option's roll probability (docs/04 §16) from the
actor's known values, or 1.0
risk = def.utility.risk × witness, where witness = 1 − Π(1 −
p_notice) over occupants the actor
perceives here, plus utility.camera_risk (0.5) if the
actor knows the room camera is online
(capped at 1)
caution = traits.caution
intent = utility.intent_bonus (0.3) if the option's entities
overlap the current intention's `targets`, else 0
trait = utility.trait_weight (0.3) × Σ over the option's
`utility.tags` (docs/04 §5.0):
aggression → volatility · helping → empathy ·
confront → assertiveness · command → ambition
covert → (1 − honesty) · harms_wrongdoer →
vindictiveness · betrays_ally → −loyalty
storyteller = Σ terms the Storyteller set for this actor (S2 player
gravity, S9 act weight)
compliance = utility.compliance (0.6) × max(rel.fear, obligation)
toward the creditor (obligation: docs/02 §3)
+ utility.ally_compliance (0.2) × loyalty if the
creditor is an ally
− utility.vindictive_resist (0.2) × vindictiveness,
for an option that meets a demand
repetition = utility.repeat_penalty (0.3) for each of the last two
strategic or follow-through choices this option repeats
```
The trait term is why two NPCs with the same goal act differently: a
loyal one hesitates to sell out an ally, an assertive one confronts
instead of waiting, an empathetic one answers a call for help. It
shows on the feeds without a model call, because routine,
follow-through and fallbacks score options the same way.
**Pinned options.** Two kinds of option are always shown, even if
they score below the top 8. They take slots inside
`options.max_shown`, replacing the lowest-scoring options, so the
letters never run past H:
**Pinned options.** Two kinds of option are always shown, even if
they score below the top 8. They take slots inside
`options.max_shown`, replacing the lowest-scoring options, so the
letters never run past H:
- an option that meets an open demand ("You owe Brandt");
- an option that would complete an open objective (`relevance =
completes`).
Rash options (§4.4) follow the same rule. Pinned options are marked
in their label ("You owe Brandt: …"), not by position. All shown
options are listed in an order permuted per decision (docs/02 §7),
because small models favour the first letter.
The check for "would complete" applies the option's declared
`utility.advances` predicates to a copy of the actor's known state,
then evaluates the objective's condition. It is approximate by
design, because it uses only what the actor knows.
The model sees odds words, not numbers: `success < odds.low_below
(0.35)` is "low", below `odds.medium_below (0.7)` is "medium",
otherwise "high". The success values already include the NPC
penalties from **S4** and **S5**, so the model is not misled about
its chances. NPCs are weaker than the player by rule, not by lying
to them.
**Most meeting votes are not LLM calls.** Each NPC votes with a
formula (docs/04 §7.2): belief in the charge, relationship with
nominee and nominator, and whether the result serves an objective.
The exception is an NPC whose current intention names the nominee or
nominator. That NPC gets one P1 call whose two options are shown in
the seeded order (docs/02 §7), with the formula's vote marked as its
inclination, and it may override it.
`converse` with a specific person is one of those primitives when
that person is reachable. Pending threats and requests show up as
`converse` lines, not as a `respond` verb. If the model picks no
letter, the routine layer keeps the character on their shift.
### 4.2 Strategic prompt (structure)
Prompt sections are ordered **from most static to most dynamic** to
maximise llama.cpp prompt-cache reuse (docs/09 §3.4):
```
[SYSTEM] Game rules for characters (static, shared by all NPCs)
~400 tok
[PERSONA] Character sheet: identity, personality, voice (static per
run) ~400 tok
[GOALS] Your secrets and your objectives with their believed
status (changes only when one resolves or is dealt) ~200 tok
[STATE] Time, location, status, stress word, inventory, access
~120 tok
[BELIEFS] Top-12 salient beliefs with confidence words
("certain","suspect","doubt") ~350 tok
[MEMORY] Your latest reflection + retrieved memories (≤8) ~400 tok
[SOCIAL] Relationships to each other character as words (compact
table), the player's line with their
profile and record, commitments, leverage, favours ~280
tok
[INTENTION] Your private intention from last time, or "none", and
your last two choices ~60 tok
[TRIGGER] What just happened ~100 tok
[OPTIONS] Enumerated options A..H with one-line descriptions & odds
~300 tok
[TASK] "Choose as {name} would. You are not a hero; act in your
own interest as your personality dictates."
```
Total target ≤ 3,000 input tokens. `strategist.max_tokens` (500)
covers the worst case of the output schema in §4.3, so a long but
valid answer is never cut off into broken JSON. Typical answers use
about half of it. A content test computes the worst-case token
count of every output schema and fails if a profile's `max_tokens`
is below it.
Each section is rendered by one function in `agents/prompts.py` that
takes the `KnowledgeView` (or a field of it) and returns a string.
The fixed text (system rules, section headers, task line) comes
from `content/prompts/strategist.yaml` (§9.1). Beliefs render as
words: `≥ 0.85` "certain", `≥ 0.6` "think", `≥ 0.35` "suspect",
else "doubt". Thresholds are under `prompt.belief_words`. Stress
renders as `calm`, `tense`, `anxious` or `desperate` at the
thresholds in `prompt.stress_words` (0.3, 0.6, 0.8). Relationships
render as one word per dimension from `prompt.rel_words`, each with
its own thresholds: trust ("trusts" ≥ 0.6, "unsure of", "distrusts"
< 0.3), affinity ("likes" ≥ 0.3, "neutral", "dislikes" ≤ −0.3),
fear ("afraid of" ≥ 0.6, "wary of" ≥ 0.3, otherwise nothing).
### 4.3 Output schema
```python
EntityRef = Annotated[str, StringConstraints(max_length=40)] #
every id string in an LLM schema is bounded
class PropositionRef(BaseModel): # shared by every LLM
schema
model_config = ConfigDict(extra="forbid")
subject: EntityRef # entity id from the
known-entity list
predicate: EntityRef # from content/
predicates.yaml
object: EntityRef | None = None
when: EntityRef | None = None # a time-slot name from
content/predicates.yaml `time_slots` ("02:00-04:00"),
# which code converts to
t_from / t_to. Models never write raw minutes
negated: bool = False
class DemandRef(BaseModel): # the compact form of a
docs/04 §6 Demand inside LLM output
model_config = ConfigDict(extra="forbid")
kind: Literal["give_item", "back_successor", "vote",
"stay_silent", "grant_access",
"open_door", "be_at", "assign_seat",
"strike_seat", "nominate"]
target: EntityRef | None = None # actor, door or
location, depending on kind
item: EntityRef | None = None
secret: EntityRef | None = None # stay_silent
access_tag: EntityRef | None = None # grant_access
vote_yes: bool | None = None # vote
charge: Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"] | None = None # vote / nominate
# by_t takes its default (social.commitment_default_min); vote /
nominate deadlines follow docs/04 §6
class SituationalObjectiveProposal(BaseModel):
model_config = ConfigDict(extra="forbid")
template_id: EntityRef # from content/
objectives/situational.yaml
bindings: dict[EntityRef, EntityRef] = Field(max_length=3) #
param name -> known entity id
class StrategicDecision(BaseModel):
model_config = ConfigDict(extra="forbid")
thought: str = Field(max_length=200) # private;
stored as Event.rationale
intention: str | None = Field(default=None, max_length=200) #
None keeps the current one (refreshing expiry), "" drops it
intention_targets: list[EntityRef] = Field(default=[],
max_length=3) # entity ids to act on or go to, never ones to avoid
choice: Literal["A", "B", "C", "D", "E", "F", "G", "H", "none"]
text_param: str | None = Field(default=None, max_length=200) #
kept only if the def declares one
text_claims: list[PropositionRef] = Field(default=[],
max_length=3) # what the note or message asserts
new_beliefs: list[PropositionRef] = Field(default=[],
max_length=2) # capped per docs/02 §2.3
new_situational_objective: SituationalObjectiveProposal | None =
None # ignored while the actor has
# cognition.max_situational_objectives (2) open
```
Post-processing (`agents/decisions.py`):
1. Map the letter to the option.
2. Drop `text_claims` and `new_beliefs` whose entities are not in
the known-entity list.
3. Build the proposal with `intent_id` set to the new or current
intention.
A semantic failure (letter beyond the shown options, unknown entity
in the only claim) gets the one repair retry from docs/09 §3.3.
`thought` comes first in the schema so the model "reasons" before
choosing (a cheap chain of thought); it's capped to keep latency
down.
`thought` comes first in the schema so the model "reasons" before
choosing (a cheap chain of thought); it's capped to keep latency
down.
### 4.4 Personality, stress and irrationality
Character traits (0..1): `caution`, `ambition`, `empathy`,
`loyalty`, `credulity`, `perceptiveness`, `assertiveness`,
`volatility`, `vindictiveness`, `honesty`.
- Traits shape the **utility pre-scores** (the trait term in §4.1,
and the rules listed in docs/02 §1.2) and the **persona text**.
- **Stress** is the one stored affect value. Prompts render it as a
word, and the talker's `emotion` is the player-facing expression of
the moment; neither is stored separately. Stress changes in the
minds step of each tick (docs/02 §6):
- It rises by `stress.per_threat` (0.15) per perceived threat,
`stress.per_accusation` (0.1) per accusation against self,
`stress.per_failed_action` (0.05) per own failure and
`stress.per_suspect_step` (0.15) per suspicion step.
- Repeats count less. An accusation or threat from the same
source against the same target is multiplied by
`stress.repeat_factor (0.5) ^ n` for the n-th repeat that day, and
a failure counts once per (actor, action, target) per hour. Locking
doors and shouting the same accusation cannot farm someone into a
breakdown.
- It falls by `stress.decay_per_tick` (0.01). From
`storyteller.act3_t` it cannot fall below
`stress.deadline_floor_per_hour` (0.15) × hours since act 3 began,
so the cast gets tenser as the aircraft approaches instead of
calming down. It is clamped to 0..1.
- Above `stress.anxious_above` (0.6) the routine layer prefers
anxious idle variants (§10).
- When `stress > stress.rash_stress` (0.7) and `volatility >
stress.rash_volatility` (0.5), the enumerator *adds* rash primitives
it had scored below the cut (`destroy_item` on evidence,
`escape_on_snowcat`, `kill` if the lethal gates already pass). Risk
is multiplied by `stress.rash_risk_factor` (0.5). That's how
mistakes and self-destructive moves happen, with a legible cause in
the debrief ("Reyes was at stress 0.86 after Quinlan's threat"). The
player is a legal target of `kill` under those same gates, plus the
telegraph rule and reaction window (docs/06 S6).
- **Anti-repetition**: options identical to the NPC's last two
strategic choices get a penalty, and `[INTENTION]` lists those two
choices from the actor's timeline.
## 5. Memory
```python
class Memory(BaseModel): # core/models.py
id: str; actor: ActorId; t: int
kind: Literal["observation", "conversation", "action",
"reflection"] # retrieval treats them alike;
# the view always
includes the latest reflection
summary: str = Field(max_length=700) # one line from content/
memory_templates.yaml, or a reflection
entities: IdSet
importance: float # min(1, salience at
creation / memory.importance_scale (2.0)); reflections 1.0
event_ids: list[EventId] # the events it came
from; the debrief links them
class Reflection(BaseModel): # reflector output schema
model_config = ConfigDict(extra="forbid")
summary: str = Field(max_length=700) # first person, about 80
words plus [mem:id] citations after every sentence
player_notes: list[str] = Field(default=[], max_length=2) #
each ≤ 120 chars
```
- **Creation**: most memories are generated **from templates** off
events ("08:40 — Saw Reyes leave Lab B carrying a case").
Conversations produce a memory from the structured outcome. No LLM
is needed.
- **Retrieval**: `score = memory.w_importance (0.5) × importance +
memory.w_recency (0.3) × 0.5^((now − t) / memory.half_life_min
(120)) + memory.w_overlap (0.2) × |entities ∩ trigger entities| /
max(1, |trigger entities|)`. Take the top `memory.max_retrieved`
(8). No embeddings, because everything is id-tagged. Memories the
latest reflection cites are skipped, because the reflection already
covers them.
- **Reflection** (`reflector`, at most every
`cognition.reflect_every_min` (60) when budget allows): a reflection
job is due at a named tick, the first tick after the gap with budget
left. Its result is committed at that tick's step 6. If it has not
finished by that tick's commit, it is logged `fallback: skipped` and
the next attempt waits another hour, so replay never depends on when
the GPU happened to finish. The input is the memories since the last
reflection. The output is a `Reflection`. Post-processing drops
every sentence without a `[mem:id]` citation of a memory it was
given, so a made-up detail cannot become a permanent "memory". The
rest is stored as `Memory(kind="reflection")` whose entities are the
union of the cited memories' entities. `player_notes` are appended
to `PlayerProfile.notes`, keeping the last `player_model.max_notes`
(5). Fallback: no reflection this hour.
- **Told ledger**: every assertion an NPC made, to whom, and
whether sincere (the NPC knows its own lies). Rendered into
conversation prompts as "What you've told X so far: …" to keep cover
stories consistent.
## 6. Player conversations
Player message → **one constrained call**. The schema puts the short
display field first, then the spoken line, then the structured
reading of the exchange. The first spoken token therefore arrives
about 10 tokens into the output, not 200–350. The structured fields
describe what was just said and decided, so they stay consistent
with the line.
Each `say` exchange costs `rules.conversation_exchange_min` (5)
game-minutes (docs/01 §4). The ticks that time pays for start as
soon as the NPC's reply has finished streaming, while the player
reads and types, and finish before the next talker prompt is built,
so every prompt sees a settled world. Neither party wanders off:
routine and follow-through skip any actor that `World.conversation`
names (derived, docs/02 §1.2), so there is no separate activity to
keep in step. If a tick pauses during a conversation (an attack on
the player, the player's meeting turn), the conversation ends
first.
### 6.1 What the rules decide before the model speaks
A small model handed a secret will hint at it as soon as it is
asked. So the rules decide what the NPC will and will not say, and
the talker only sees what it may use.
**Disclosure gate.** Before each talker call, code finds the topic:
entity ids whose names or aliases appear in the player's message (a
deterministic match against the NPC's known-entity list), time-slot
words ("02:00", "last night", mapped to slots by `content/
predicates.yaml` `time_slots` aliases), plus the last exchange's
topics. A secret is touched by a time slot when one of its facts
falls in that slot, so "where were you at two?" touches the secret
about what you did at two. For each of the NPC's own secrets and
objectives the topic touches, the same disclosure rule as NPC↔NPC
talks (§7) picks one mode:
| Mode | When | What the talker sees |
|---|---|---|
| `reveal` | The player holds leverage on this secret and has
presented its proof in this conversation; or `rel(npc→player).trust
≥ disclosure.reveal_trust` (0.8) and the secret is not
crime-tagged; or `rel(npc→player).fear ≥ disclosure.reveal_fear`
(0.7), the player has made a **credible threat** in this
conversation (a `speech.threaten` while visibly holding a `lethal`
item the NPC perceives, or while holding leverage on this NPC), and
the secret is not crime-tagged | The secret's text, and "you may
admit this" |
| `cover` | `honesty < disclosure.lie_below_honesty` (0.5) | Only
the cover story (`SecretState.cover`, docs/05 §3): "If asked, your
account is: …" |
| `evade` | Otherwise | "You have something to keep private about
{entity}. Do not lie outright; deflect" |
| `conceal` | The topic does not touch the secret | "There are
things you keep to yourself", with no content |
Threats alone never pry out a crime: a confession to a crime needs
proof or trust. Each threat also counts toward the conversation's
relationship cap and the fear repeat factor (docs/02 §3), so
repeating a threat buys less each time.
A secret the topic does not touch is in `conceal` mode. The raw text
of a secret is in the talker prompt **only** in `reveal` mode. The
strategist, which does not speak to the player, still sees all of
the NPC's secrets. The modes are stored in
`OpenConversation.disclosure` and recorded with the call.
A secret the topic does not touch is in `conceal` mode. The raw text
of a secret is in the talker prompt **only** in `reveal` mode. The
strategist, which does not speak to the player, still sees all of
the NPC's secrets. The modes are stored in
`OpenConversation.disclosure` and recorded with the call.
**Own timeline.** `[WHAT YOU DID]` lists the NPC's whereabouts for
the whole run, one compressed entry per time slot, from
`KnowledgeView.timeline`. An innocent NPC asked "where were you at
02:00?" reads the answer instead of inventing one. The timeline is
filtered through the gate: an entry that belongs to a secret not in
`reveal` mode is replaced by that secret's cover-story entry in
`cover` mode, and by "(private)" in `evade` or `conceal` mode. The
talker never reads the truth it is meant to hide.
**Intention.** `[INTENTION]` shows the intention text only when
none of its `targets` is an entity of a secret outside `reveal`
mode. Otherwise it shows "You have plans you keep to yourself", plus
"you want something from them" if the player is a target. A false
claim about its own `was_at` that the disclosure mode did not call
for is a **confabulation**. It is recorded as an `Assertion` with
`confabulated: true`: no lie tell, and the debrief does not call it
a lie.
**Requests it can fulfil now.** `[STATE]` lists the player's open
requests that are legal for the NPC this tick (docs/04 §6), so
"Sure, here" is only said when the hand-over can happen.
**Patience.** `OpenConversation.patience` starts at
`talker.patience_base (0.6) + talker.patience_per_affinity (0.3) ×
rel(npc→player).affinity`, clamped to 0..1, and falls:
- by `talker.patience_per_exchange` (0.05) each exchange;
- by `talker.patience_repeat` (0.15) × n when the player presses a
topic for the n-th further time;
- by `talker.patience_accuse` (0.15) for an accusation or threat.
It is rendered as a word ("patient", "getting short", "about to
leave"). A topic pressed twice moves its mode from `cover` to
`evade` (the NPC stops repeating the story and gets cagey); it never
moves `reveal` down. At 0 the rules end the conversation with one of
the voice sheet's `exit_lines`, and the NPC refuses the player's
`converse` for `talker.avoid_min` (30). An NPC afraid of the player
(`fear ≥ disclosure.reveal_fear`) does not walk out. The model's own
`end_conversation` is honoured only when patience is below
`talker.leave_below` (0.3). Grinding one NPC with the same question
gets you shown the door, not a confession.
### 6.2 Output schema
```python
Emotion = Literal["neutral", "smile", "frown", "fear", "anger",
"shock"]
class SpeechAct(BaseModel):
model_config = ConfigDict(extra="forbid")
act: Literal["assert", "ask", "request", "offer", "promise",
"threaten", "accuse", "reveal", "small_talk"]
prop: PropositionRef | None = None
demand: DemandRef | None = None # docs/04 §6, for
request / offer / threaten
sentiment: float = Field(ge=-1, le=1) # drives the
conversation's affinity change (docs/02 §3)
class TurnDecision(BaseModel):
model_config = ConfigDict(extra="forbid")
kind: Literal["accept_request", "refuse_request",
"counter_offer", "make_promise", "assert_claim",
"reveal_secret", "lie", "ask_back", "threaten"]
prop: PropositionRef | None = None
demand: DemandRef | None = None # what is promised,
countered or threatened
request_index: int | None = None # index into
interpreted_acts this answers
class ConversationTurn(BaseModel):
model_config = ConfigDict(extra="forbid")
emotion: Emotion # first: the portrait
reacts before the words arrive
say: str = Field(max_length=400) # streamed to the client
as it decodes
interpreted_acts: list[SpeechAct] = Field(max_length=3) #
what the player's message did
decisions: list[TurnDecision] = Field(max_length=2) #
what the NPC just committed to
end_conversation: bool # honoured only below
talker.leave_below patience
class PleaTurn(BaseModel): # the attacker's answer
to a plea (docs/04 §16)
model_config = ConfigDict(extra="forbid")
emotion: Emotion
say: str = Field(max_length=300)
relent: bool
```
class InterpretedSpeech(BaseModel): # interpreter output
model_config = ConfigDict(extra="forbid")
acts: list[SpeechAct] = Field(max_length=4)
```
```python
class ExchangeResponse(BaseModel): # negotiator output,
step 3 of §7
model_config = ConfigDict(extra="forbid")
thought: str = Field(max_length=150)
decision: Literal["accept", "refuse", "counter", "answer"]
counter: DemandRef | None = None # counter only
answer: PropositionRef | None = None # answer to an ask that
touched a secret; may be false
```
The talker profile's `max_tokens` (600, §9) covers
`ConversationTurn`'s worst case: about 100 tokens of `say`, about 90
per speech act and 80 per decision, plus keys. A content test
computes it from the schema.
**Talker prompt sections**, in cache order (what changes every
exchange sits next to the transcript):
- `[SYSTEM]` conversation rules;
- `[PERSONA]` identity, voice, public role (no secrets: they are in
`[GUARD]`);
- `[WHAT YOU DID]` (the filtered timeline);
- `[INTENTION]` the NPC's current private intention, gated as
above;
- `[ABOUT THE PLAYER]` `PlayerProfile`, `PlayerRecord` and the
relationship as words;
- `[GUARD]` the disclosure modes and cover stories;
- `[BELIEFS]` the top `prompt.talker_beliefs` (8) relevant to the
player and to mentioned entities, ranked with salience decay (docs/
02 §8);
- `[TOLD]` the told ledger with the player, plus `[TOLD OTHERS]`,
the NPC's claims to others on the mentioned topics;
- `[COMMITMENTS]` open ones with the player;
- `[STATE]` time, place, fulfillable requests and the patience
word;
- `[TRANSCRIPT]` the last `talker.transcript_turns` (6) turns;
- `[PLAYER SAYS]`;
- `[TASK]`, which ends with a short voice reminder: three voice
tags, one example line, and any catchphrase used in the last
`talker.catchphrase_cooldown_lines` (8) lines marked "used recently,
avoid".
Target input is ≤ 2,200 tokens. The voice reminder sits at the end
on purpose: small models lose the persona block's influence over a
long prompt.
**Interpreter profile.** Player text that is not addressed to one
NPC goes through one `interpreter` call against the **player's**
known-entity list. That covers PA, `address_room` and terminal
messages. The call returns `InterpretedSpeech`. Every listener then
applies the §2.4 belief formula. In a meeting, the present NPC most
salient toward the content's entities (§3; ties by `assertiveness`)
replies with one `talker` call. Others react through the formula
only.
### 6.3 Post-processing (deterministic)
1. Validate entity ids against the NPC's known-entity list (unknown
→ dropped). Convert `when` slot names to times.
2. **Secret guard.** Drop a `reveal_secret` decision unless that
secret's mode is `reveal`. The `say` stream reaches the client
`talker.stream_holdback_chars` (24) characters behind decoding
(`llm/streaming.HoldbackStreamer`). The decoded text is checked
incrementally against every guarded secret's `keywords` (regexes,
content `SecretDef`); nothing at or after the first match is
released. On a hit, decoding is aborted before the held tokens are
released, the line ends with one of the voice sheet's
`deflect_lines` ("Anyway. That's not what matters."), and the eval
metric `secret_slip_rate` counts it. There is no retry, because the
player has already seen the start of the line. A content test
2. **Secret guard.** Drop a `reveal_secret` decision unless that
secret's mode is `reveal`. The `say` stream reaches the client
`talker.stream_holdback_chars` (24) characters behind decoding
(`llm/streaming.HoldbackStreamer`). The decoded text is checked
incrementally against every guarded secret's `keywords` (regexes,
content `SecretDef`); nothing at or after the first match is
released. On a hit, decoding is aborted before the held tokens are
released, the line ends with one of the voice sheet's
`deflect_lines` ("Anyway. That's not what matters."), and the eval
metric `secret_slip_rate` counts it. There is no retry, because the
player has already seen the start of the line. A content test
rejects keywords longer than the holdback.
3. **Interpreted acts and clarify.** The player's acts are shown
under their message as a "taken as" line (`TranscriptLine.taken_as`,
"Brandt heard: you accused Hale"). What the NPC heard stands: its
belief updates (docs/02 §2.4) and its relationship change apply at
once, as heard. The player may `clarify` (instant, cost 0) before
their next `say` or before leaving, which replaces only the player's
own records of that line: the told-ledger entry (used for
contradiction checks), the `PlayerRecord`, and any commitment the
player made in it. The line's `speech.*` events and the player's
commitments are therefore emitted when the clarify window closes,
not before. Clarifying says nothing to the NPC; to correct the NPC,
say so.
4. Convert `decisions` into `Assertion`s and `Commitment`s.
5. **Line and decision must agree.** If `say` reads as accepting or
refusing (marker phrases in `content/prompts/talker.yaml`) while
`decisions` says the opposite, or says nothing, one repair retry
asks the model to make the decisions match the line. If they still
disagree, **what the player heard wins**: the decision is set to
match the line. Track the mismatch rate in evals.
6. Emit one `speech.<act>` event per speech act on either side
(`speech.accuse`, `speech.threaten`, `speech.assert` …), with the
speaker as actor. The NPC's side comes from its `decisions`:
`assert_claim` and `lie` → `speech.assert`, `make_promise` →
`speech.promise`, `threaten` → `speech.threaten`, `reveal_secret` →
`speech.reveal`, `accept_request` / `refuse_request` /
`counter_offer` → `speech.offer` with the outcome, `ask_back` →
`speech.ask`. These are what `player_warned`, S9 act targets and
`interruptible_by` match on.
7. Update patience and the affinity change from `sentiment` (docs/02
§3), bounded per conversation.
8. Contradictions by the player are caught from the told ledger
(docs/02 §2.4) only when both claims name the same subject and a
time slot, so a vague paraphrase is not treated as a lie.
**Latency budget**: first token of `say` within **≤ 2.5 s** on min
spec. Achieved through a static prompt prefix (cached), ≤ 2,200
input tokens, `say` early in the schema, and the talker running at
top priority.
**Stall lines.** Each voice sheet has at least three `stall_lines`.
A slow first token plays one at random from the `presentation`
stream (docs/02 §7), never the same one twice in a conversation.
Stall lines are presentation only: they are not speech, never enter
the transcript, the told ledger or any state, and whether one
played is not recorded, so replay does not depend on timing.
**NPC-initiated conversations.** When an NPC's chosen `converse`
targets the player:
- In person or by intercom, it emits an `incoming_call` event. That
event is in every player activity's `interruptible_by`, so the
player's action stops and the run enters `in_conversation`.
- The NPC speaks first. Its `talker` call gets `[PLAYER SAYS]`
replaced by `[YOU OPEN]`, holding its intention and the demand it
wants to make.
- The player may decline with `end_conversation`. That costs 0
minutes. The NPC's salience rises by `salience.base.evasion`, its
next trigger names the player, and it cannot call the player again
for `talker.decline_cooldown_min` (30).
**Remote vs in person**: intercom/radio conversations hide `emotion`
from the player (no portrait), which makes lying easier for both
sides: the NPC's `perceptiveness` check against the player's lies is
multiplied by `rolls.remote_detect_factor` (0.7) remotely.
## 7. NPC↔NPC conversations: the exchange protocol
Putting two characters' private contexts into one prompt would leak
secrets between them, so conversations are resolved in **independent
calls** plus a deterministic resolver:
1. **Opening intents** (one `negotiator` call per participant, each
with only its own `KnowledgeView`):
```python
class SharedClaim(BaseModel):
prop: PropositionRef
# no `sincere` field: the resolver derives sincerity from the
speaker's own knowledge and beliefs
# (sincere if it knows the claim or believes it at ≥ 0.5), so
the told ledger cannot be mislabelled
class ConversationIntent(BaseModel):
model_config = ConfigDict(extra="forbid")
goal: str = Field(max_length=120) # stored on the record;
the scriptwriter uses it for the scene's shape
share: list[SharedClaim] = Field(default=[], max_length=3)
ask: list[PropositionRef] = Field(default=[], max_length=2)
request: DemandRef | None = None # "give me Quinlan's
keycard" = give_item
offer: DemandRef | None = None # what I give in return
threat: DemandRef | None = None # what happens if you
refuse, from the demand menu
```
2. **Resolver** (deterministic): each `share` becomes an Assertion
to the other party, and belief updates run. Each `ask` is answered
by the answerer's **disclosure rule**, the same function the
player's talker gate uses (§6.1):
- It answers with what it believes if the topic does not touch
its own secrets or objectives and `rel.trust ≥ disclosure.min_trust`
(0.4).
- It answers with what it believes if the topic does not touch
its own secrets or objectives and `rel.trust ≥ disclosure.min_trust`
(0.4).
- If the topic touches its secret: `reveal` under the §6.1
conditions; otherwise it lies when `honesty <
disclosure.lie_below_honesty` (0.5), giving its cover story or a
matching claim from its told ledger; otherwise it evades.
- Otherwise it evades.
Evasion is an assertion of nothing. It raises the asker's
salience by `salience.base.evasion` (0.4).
3. **Response call** (only if a `request`, `offer` or `threat` was
made, or an `ask` touches the answerer's secret): one `negotiator`
call for the receiving NPC with its own context, returning
`ExchangeResponse` (§6.2). An `answer` that contradicts what the NPC
knows is recorded as a lie.
4. **Outcome** stored as `ConversationRecord`:
```python
class ConversationRecord(BaseModel): # core/models.py; truth,
in World.conversation_records
id: str; participants: list[ActorId]; location: LocationId |
None
channel: Literal["in_person", "intercom", "radio"]
t_start: int; duration_min: int
goals: dict[ActorId, str]
assertion_ids: list[str]; commitment_ids: list[str]
decisions: list[TurnDecision] # includes `lie`; never
leaves the truth side
prose: str | None # filled lazily, step 5
class PublicConversationRecord(BaseModel): # what a listener
could have heard
id: str; participants: list[ActorId]; location: LocationId |
None; channel: str; t_start: int
lines: list[PublicLine] # speaker, act, prop or
demand, in order; no sincerity, no decisions
prose: str | None
```
Relationship changes from the exchange are ordinary
`relationship_delta` events caused by it.
Anyone who overhears, eavesdrops or reviews the recording
receives the `PublicConversationRecord`, never the truth record. The
two can differ only in what they omit.
5. **Prose** is rendered **lazily** by a `scriptwriter` call that
sees only the `PublicConversationRecord`, the two goals, the public
personas and the voice notes. It never sees private context or who
lied. It is triggered when:
- the player is listening live (render immediately, streamed
into the feed audio panel),
- the player reviews a recording with audio,
- the debrief needs the conversation as a highlighted thread.
Cost: 2–3 short calls per conversation (~150 output tokens each)
versus ~6–10 for turn-by-turn dialogue.
Cost: 2–3 short calls per conversation (~150 output tokens each)
versus ~6–10 for turn-by-turn dialogue.
## 8. Inference scheduling and budget
### 8.1 The budget equation
Real time per player action ≈ 30–60 s (reading, typing, deciding).
On min-spec hardware with an 8B Q4 model, expect roughly **40–70
output tok/s** single-stream (measure on target hardware; numbers
here are for planning). That gives **~1,500–3,000 output tokens of
background cognition per player action** if we pre-compute while
the player thinks.
The budget is a **bucket per 15 game-minutes of clock**, charged
when a job's result is committed, by the tokens the recorded
response actually used. Speculative work that is discarded costs
nothing, and the charge is the same on replay. it refills at 06:00,
06:15, 06:30 and so on, and jobs due in a tick draw from the bucket
that tick falls in. A 5-minute action at 08:00 has the whole 08:00–
08:15 bucket available, and a 60-minute wait spans four buckets.
Budget left in a bucket does not carry into the next. The default
per bucket:
| Job | Count | Out tokens (actual, not `max_tokens`) |
|---|---|---|
| Strategic decisions | ≤ 2 | ≤ 500 |
| NPC↔NPC exchanges | ≤ 2 (≤ 6 calls) | ≤ 900 |
| Reflection | ≤ 1 | ≤ 150 |
Configurable in `content/tuning.yaml` per hardware profile (`min`,
`rec`, `dev`). Follow-through steps that need no LLM call (§3.1)
are free.
### 8.2 Speculative pre-computation
As soon as a tick resolves, the runtime **speculatively runs
cognition for the next ticks** against the current state while the
player reads and types. When the player commits an action:
- A speculative job is built for the specific tick it would commit
at: its `KnowledgeView`, clock included, is the view as of that
tick's start, as far as the current state predicts. At commit, the
real view for that tick is built and hashed. If the hash matches,
the result is **committed** as-is, and the prompt it came from is
byte-identical to the one replay will rebuild, so the cassette
lookup hits.
- Jobs invalidated by the player's action (the player walked into
the room, said something to them) are re-queued at high priority.
If they don't finish within the `commit_cap` (default 4 s), the NPC
**falls back** to routine.
The NPC the player is confronting must not be the one that falls
back. Two rules prevent it:
- **Arrival speculation.** For each NPC in a room the player can
reach in one move, the runtime also speculates that NPC's decision
with a "the player walks in" trigger. This runs at P2, after the
normal speculative jobs. When the player does walk in, that result
is committed only if the real view's hash equals the speculated one
(which assumed the arrival). Otherwise the job is re-queued like
any other.
- **Arrival speculation.** For each NPC in a room the player can
reach in one move, the runtime also speculates that NPC's decision
with a "the player walks in" trigger. This runs at P2, after the
normal speculative jobs. When the player does walk in, that result
is committed only if the real view's hash equals the speculated one
(which assumed the arrival). Otherwise the job is re-queued like
any other.
- **Co-located cap.** A re-queued job for an NPC in the player's
room gets `latency.colocated_commit_cap_s` (8) instead of
`commit_cap_s`. It does not apply to the player's conversation
partner, who makes no strategic decisions while the conversation is
open (§6). The scene transition and the NPC's idle animation cover
the extra seconds.
### 8.3 Gateway priority classes
`P0` player conversation · `P1` cognition blocking a committed tick
· `P2` speculative cognition · `P3` reflection / lazy prose /
debrief pre-rendering. llama-server runs with `--parallel 2`. Slot
0 is reserved for P0 to avoid head-of-line blocking.
### 8.4 Fallbacks (never block, never crash)
| Failure | Fallback |
|---|---|
| Timeout | Stay on routine; log `cognition_skipped` |
| Schema-valid but semantically invalid (unknown option, bad
entity) | One **repair retry** with the validation error appended;
then routine |
| Player conversation timeout | NPC says one of its in-character
stall lines (§6) and the call continues |
| Local model not loaded / crashed | Backend restarts llama-server;
the UI shows a diegetic "SYSTEM RESYNC" overlay |
| Remote provider error | The same routine fallback. The UI shows
"UPLINK LOST". The run does not switch to a local model mid-way |
### 8.5 Many actors on one local model
One model is loaded once. "Simultaneous" NPCs come from four
properties, in order of importance.
**1. Simultaneity is a simulation property, not an inference
property.** Within a tick, every actor decides against the same
start-of-tick `KnowledgeView`. Proposals are collected, then
resolved together in the fixed order (docs/02 §6, docs/04 §11). Each
decision depends only on that view, so it does not matter whether
the calls ran in parallel, in sequence, or a minute early during
speculation. The result is identical, and the cassette replays it.
The model only has to finish every due decision **before the tick
commits**, not at the same moment.
**2. Most actors make no model call in most ticks.** Reactive and
routine behaviour is rules. A strategic call happens only when
salience crosses the threshold (§3), and the §8.1 budget caps it: at
most 2 strategic decisions per 15-minute bucket across the whole
cast. During a long wait, S11 (docs/06) gives NPCs in the rooms the
player is watching a priority bonus, so the decisions that do get
made are the ones on screen. The Storyteller makes no calls, and
meeting votes make one only for an NPC whose intention names the
nominee or nominator (docs/06, docs/04 §7.2). Six NPCs usually means
one or two calls per player action, not six.
**2. Most actors make no model call in most ticks.** Reactive and
routine behaviour is rules. A strategic call happens only when
salience crosses the threshold (§3), and the §8.1 budget caps it: at
most 2 strategic decisions per 15-minute bucket across the whole
cast. During a long wait, S11 (docs/06) gives NPCs in the rooms the
player is watching a priority bonus, so the decisions that do get
made are the ones on screen. The Storyteller makes no calls, and
meeting votes make one only for an NPC whose intention names the
nominee or nominator (docs/06, docs/04 §7.2). Six NPCs usually means
one or two calls per player action, not six.
**3. One model can decode several requests at once.** `llama-server
--parallel N` runs N slots against one copy of the weights, with
continuous batching. Local decoding is limited by memory bandwidth,
so decoding 2–3 sequences together costs little more per step than
decoding one. Planning guess: about 1.6–2.5× the aggregate tokens
per second, to be measured in M6. The costs:
- `ctx` is split across the slots, so each slot gets `ctx / N`;
- KV cache memory grows with `N × ctx`;
- each stream gets somewhat slower.
Slot 0 stays reserved for the player's conversation. The tier table
in §9 sets N, and M6 decides whether `min` can afford 3 slots (1 for
the player, 2 for NPCs). With a remote provider, N is effectively
the provider's concurrency limit (`remote_concurrency`, default 4).
**4. The player's own thinking time is the main cover.** A player
spends 30–60 s reading, deciding and typing per action (§8.1).
Speculative cognition (§8.2) fills that time. Cost-0 actions
(reading a dossier, switching a feed, reading logs already pulled)
do not advance the clock, so the GPU keeps working while the player
reads. Masking only has to hide what's left over.
**Masking that is part of the fiction.** None of these is a loading
screen. Each is something the player would do or watch anyway, and
each one ends as soon as the work is done:
| Moment | Cover | Typical slack |
|---|---|---|
| Run start | Briefing cinematic and sealed orders while generation
and the first speculative cognition run | 30–90 s |
| Moving to a scene | Fixed-camera transition, a corridor shot, the
door cycle | 2–4 s |
| Committing an action | The time-lapse (docs/01 §4, docs/07 §5.5)
| 1–3 s |
| Long wait (`monitor_feeds` 30–60 min) | The watched feeds play as
fast-forward footage. Playback runs as fast as ticks resolve, with
a floor of 0.4 s and a ceiling of 2.5 s per tick | up to about 30 s
per hour |
| Conversation | Tokens stream as they decode (`dialogue.token`).
The partner's portrait reacts first. The voice sheet's stall line
covers a slow first token (§8.4) | first token ≤ 2.5 s |
| Calling a meeting | 15 game-minutes of assembly. Attendees walk
to the mess on the feeds while their votes and lines are prepared |
5–10 s |
| Debrief | The "decrypting" reveal per section (docs/06 B3) |
progressive |
**Rules for long advances.** A multi-tick advance pipelines its
work. While tick *n* plays back, cognition for tick *n+1* runs. Each
tick's P1 work is still capped by `commit_cap`. The whole advance
also has a wall-clock cap, `advance_wall_cap_s` (default 25 s for
60 game-minutes). Once that is spent, the remaining due jobs in the
advance go to routine, and each is logged `fallback: advance_cap`. A
long wait therefore never stalls. It just has fewer considered NPC
moves, and the Storyteller's S11 priority decides which NPCs get the
remaining calls.
**What is not possible locally:** truly concurrent reasoning for all
six NPCs on every tick at the 8 GB floor. The design does not need
it. If evals show the player regularly waiting past these caps, the
fix is in this order:
1. Lower the strategic budget.
2. Raise the salience threshold.
3. Shorten the output schemas (fewer or shorter fields), then lower
`max_tokens` to the new worst case. Never set `max_tokens` below the
schema's worst case.
4. Only then, require more hardware.
## 9. Model profiles
`llm/profiles.yaml` maps logical roles to models and sampling:
The allowlist of packaged GGUFs is `models/manifest.json` (docs/09
§8), the single source for file, sha256, label and `min_vram_gb`.
`profiles.yaml` does not repeat it.
```yaml
profiles: # sampling; every role uses the
run's selected model
talker: { temperature: 0.8, top_p: 0.95, repeat_penalty: 1.1,
max_tokens: 600 } # also PleaTurn
strategist: { temperature: 0.7, max_tokens: 500 }
scriptwriter:{ temperature: 0.9, repeat_penalty: 1.1, max_tokens:
400 }
reflector: { temperature: 0.5, max_tokens: 320 }
interpreter: { temperature: 0.2, max_tokens: 400 }
negotiator: { temperature: 0.7, max_tokens: 250 } #
ConversationIntent and ExchangeResponse
hardware: # ctx and parallel for local
runs; does not select a file
min: { ctx: 8192, parallel: 2 }
rec: { ctx: 8192, parallel: 2 }
dev: { ctx: 16384, parallel: 4 }
```
A per-model block may override a profile temperature. It may not
replace the prompt body. Remote runs use the same profiles and the
same schemas; the player supplies `base_url`, `model` name and key
(D-27).
Choose packaged files with the eval harness before a release (docs/
09 §6). Each file's licence must allow commercial redistribution,
and at least one file must fit in 8 GB beside the client. Dev
builds may pass `--dev --model <candidate>` to compare a file that
is not in the allowlist. Release builds ignore that flag.
Choose packaged files with the eval harness before a release (docs/
09 §6). Each file's licence must allow commercial redistribution,
and at least one file must fit in 8 GB beside the client. Dev
builds may pass `--dev --model <candidate>` to compare a file that
is not in the allowlist. Release builds ignore that flag.
### 9.1 Prompt text
Prompt wording is content, tuned per release. Each profile has one
file, `content/prompts/<profile>.yaml`:
```yaml
profile: strategist
schema: StrategicDecision # output model name, checked at
load
system: |
You are playing one crew member at a 1987 Antarctic research
station. ...
sections: [persona, goals, state, beliefs, memory, social,
intention, trigger, options]
headers: { persona: "[PERSONA]", state: "[STATE]", beliefs:
"[BELIEFS]", ... }
task: |
Choose as {name} would. You are not a hero; act in your own
interest as your personality dictates.
```
`llm/prompts.py` loads these into `PromptTemplate` models. `agents/
prompts.py` renders each section from the `KnowledgeView`, then
joins them in the listed order. Only `{name}`-style fields from the
view are substituted, using `str.format_map` on a model dump. Python
code holds no prompt prose. A prompt change alters the request hash,
so cassettes are re-recorded with it.
## 10. Persona content format (example)
```yaml
id: char:brandt
name: Dr. Felix Brandt
public_role: Station Medic
age_band: 50s
voice: >
Warm, unhurried, uses first names and gentle humour. Deflects
with concern for others.
Never swears.
voice_tags: [warm, unhurried, deflects-with-concern] # the three
repeated in the talker's [TASK]
catchphrases: ["Let's not get ahead of ourselves."] # held back
for 8 lines after each use
example_lines: # 4–6; one
rotates into [TASK]
- "June, sit down a minute. You look like you haven't slept."
- "I'd rather not guess about people. Guessing gets people hurt."
- "Hm. That's not quite how I remember it."
- "If you're asking whether I'm worried, yes. Not about you."
stall_lines: ["Hm. Give me a second.", "Let me think about how to
put this.", "That's... a fair question."]
exit_lines: ["I think we're done here. I have patients.", "Let's
pick this up later, shall we?"]
deflect_lines: ["Anyway. That's not what matters right now.", "Let's
leave that, shall we?"] # end a line the secret guard cut
meeting_lines: # templated
meeting speech, by the vote formula's main reason
belief: ["I've seen enough. I think it was {nominee}."]
debt: ["I gave my word. I'm voting with {nominator}."]
dislike: ["I don't trust {nominee}, and I won't pretend I do."]
objective: ["This is best for the station."]
defence: ["I was in the medbay. Check the door log."]
idle_variants: [pace, seek_company, stay_in_cabin] # §10
routine
traits: { caution: 0.6, ambition: 0.4, empathy: 0.7, loyalty: 0.5,
credulity: 0.3,
perceptiveness: 0.8, assertiveness: 0.4, volatility: 0.2,
vindictiveness: 0.3, honesty: 0.4 }
portrait_set: brandt_v1 # 6 expressions
voice_id: brandt # TTS seam
routine: [ {from: "07:00", to: "12:00", loc: "loc:medbay"}, {from:
"12:00", to: "12:45", loc: "loc:mess"} ]
skills: { medical: 3, technical: 1, persuasion: 3, stealth: 1 }
seat_order: 4
item_limit: 3
abilities: # docs/04 §4.1
- { ability_id: medical_scan, uses: null }
- { ability_id: sedate, uses: null } # limited by sedative
items, not uses
- { ability_id: stabilise, uses: null }
starting_items: []
```
**Routine** is the fallback behaviour. If the actor is not at the
scheduled location, it proposes `move` along the shortest path,
using breadth-first search over `adjacent` and skipping doors it
believes it cannot open. If no path exists, it picks the nearest
reachable location from its schedule instead (the door-blocked
reactive rule handles the complaint, §2). Once there, it proposes
an idle activity (no state change, cost 5) so it shows on feeds.
The idle activity is `work` on a normal day. Today is not a normal
day, so when stress is above `stress.anxious_above` or the actor has
an intention, routine picks from the persona's `idle_variants` by
its traits, at no model cost:
- `pace` (volatility): walks between its room and the adjacent one;
- `seek_company`: moves to the room of the actor it has the highest
affinity for;
- `stay_in_cabin` (caution): goes to its quarters and stays;
- `avoid`: keeps out of rooms holding someone it fears or has
accused.
Personality and tension then show on the camera feeds even when
nobody is making a strategic call.
Personality and tension then show on the camera feeds even when
nobody is making a strategic call.
Roles, secrets and objectives are **not** in the persona file; they
are dealt by the scenario generator (docs/05).
