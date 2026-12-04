# 03 — NPC Agent Runtime
## 1. Design stanceᚹ built for small local models
We ship small local modelsᚺ about 4B–9B at 4ᚠbitᚺ on 12–16 GB GPUs
that are also rendering the game. A player may instead point the run
at a provider they pay for (Dᚠ27). Either way the model is asked to
do the same narrow jobsᚹ write inᚠcharacter textᚺ pick a letter
from a list the simulation already validatedᚺ and fill the text
field that one action allows.
| The simulation does | The LLM does |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Enumerate *legal* primitive actions with targets already bound |
Pick one letterᚺ in characterᚺ with a short rationale |
| Check preconditionsᚺ write the state in that action's tableᚺ emit
events | Supply `text_param` when the action has one (a noteᚺ a
messageᚺ an announcement) |
| Track what each character knows and has said | Interpret free text
into speech acts and propositions |
| Detect contradictionsᚺ broken promisesᚺ discoveries | Write
dialogueᚺ a private intentionᚺ and reflective notes |
The model does not choose a plot templateᚺ and the runtime does not
expand one. An intention is a sentenceᚺ not a script (docs/04 §14).
**Every LLM call** goes through the provider interface (docs/09 §3).
Output is a Pydantic model compiled to JSON Schema. Local calls
enforce it with llama.cpp grammar. Remote calls send
`response_formatᚹ ᚦtypeᚹ json_schemaᚱ` and are rejected at
configuration time if the endpoint cannot honour that. Each call has
a maxᚠtoken capᚺ a timeoutᚺ and a **deterministic fallback**.
## 2. Cognition layers
| Layer | LLM? | Frequency | Output |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **Reactive** | No | Every tick | Immediate responsesᚹ flee fireᚺ
go to muster on alarmᚺ answer intercomᚺ continue activity |
| **Routine** | No | Every tick when idle | Scheduleᚠdriven
behaviour from character content (work shiftᚺ meals) |
| **Followᚠthrough** | No | When the NPC's own action completes or
fails while it holds an intention | The next step toward the
intentionᚺ if one option clearly wins (§3.1) |
| **Followᚠthrough** | No | When the NPC's own action completes or
fails while it holds an intention | The next step toward the
intentionᚺ if one option clearly wins (§3.1) |
| **Strategic** | Yes (`strategist` profile) | On salient triggerᚺ
at most once per `cognition.min_gap_min` (30) per NPC. Urgent
triggers wait only `cognition.urgent_gap_min` (10)ᚺ and
followᚠthrough calls only `cognition.followup_gap_min` (5). Forced
after `cognition.max_gap_min` (90) | Which legal primitive to takeᚺ
plus the private intention sentence |
| **Conversational** | Yes (`talker` profile) | Per player message;
per NPC↔NPC encounter | Speech acts + decisions + dialogue |
| **Reflective** | Yes (`reflector`) | At most once per
`cognition.reflect_every_min` (60) per NPCᚺ only when budget is left
| One `Reflection` (§5)ᚹ a selfᚠsummary memory and up to 2
`PlayerProfile.notes` |
Reactive rules are data in `content/reactive_rules.yaml`. Each one
has a `when` (a `ConditionNode` evaluated against the actor's
`KnownWorld`ᚺ never truthᚺ or an event type perceived this tick)ᚺ a
proposal (`def_id` plus param sources)ᚺ and a priority. The
highestᚠpriority rule that matches replaces the routine proposal.
Exampleᚹ on a perceived `trigger_alarm(fire)`ᚺ `move` toward
`locᚹmess`.
The prototype's required reactive rulesᚹ
ᚠ answer an alarm;
ᚠ attend a meeting or the briefingᚹ while a meeting the actor knows
of is assembling and the actor is not at its locationᚺ `move` one
hop toward it (a conditionᚺ not a oneᚠoff event triggerᚺ so the
walk continues every tick)ᚺ unless a strategic decision since then
chose otherwise;
ᚠ `detain` a `guilty` actor (security onlyᚺ docs/04 §7.1);
ᚠ answer the player's `call_for_help` (docs/04 §16);
ᚠ honour an accepted request that can be done now (docs/04 §6);
ᚠ **door blocked**ᚹ when the actor's `move` fails on a locked doorᚺ
it uses the nearest intercom to `converse` with whoever it believes
locked it (the door log if it can read oneᚺ else the commander) and
demand it be opened. Its routine then picks a reachable fallback
location. It does not retry the same door every tick;
ᚠ walk to the airstrip before the landing and wait there; boarding
itself is automatic at the deadline tick (docs/04 §5.3).
## 3. Triggers and salience
Each new knowledge/belief entry gets a **salience** score for the
NPCᚹ
```
salience = base(type) * relevance_to_objectives * (1 + |
Δconfidence|) * personal_factor
```
ᚠ `base` comes from `tuning.salience.base`ᚺ keyed by the entry's
causeᚹ `secret_discovered` 1.0ᚺ `accused_self` 1.0ᚺ `threatened`
1.0ᚺ `witnessed_attack` 1.0ᚺ `body_found` 1.0ᚺ `own_action_failed`
0.9ᚺ `demand_received` 0.9ᚺ `ally_contradiction` 0.8ᚺ
`player_arrived` 0.7ᚺ `item_of_interest` 0.6ᚺ `evasion` 0.4ᚺ
`routine` 0.1.
ᚠ `base` comes from `tuning.salience.base`ᚺ keyed by the entry's
causeᚹ `secret_discovered` 1.0ᚺ `accused_self` 1.0ᚺ `threatened`
1.0ᚺ `witnessed_attack` 1.0ᚺ `body_found` 1.0ᚺ `own_action_failed`
0.9ᚺ `demand_received` 0.9ᚺ `ally_contradiction` 0.8ᚺ
`player_arrived` 0.7ᚺ `item_of_interest` 0.6ᚺ `evasion` 0.4ᚺ
`routine` 0.1.
ᚠ `relevance_to_objectives` is `salience.relevant` (1.0) if the
proposition's entities overlap entities named by the NPC's
objectives or by its intention's `targets`ᚺ else
`salience.irrelevant` (0.3).
ᚠ `personal_factor` is `salience.about_self` (1.5) when the subject
is the NPCᚺ else 1.0.
The score is also written to the belief the entry created or raised
(`belief_salience`ᚺ docs/02 §2)ᚺ keeping the highest valueᚺ which
is how the view ranks beliefs. When something is ᛒmost salient
towardᛒ a person or topic (who answers the roomᚺ who the player's
evasion bothers)ᚺ it means the highest summed `Belief.salience` over
beliefs naming that entity.
Accumulated salience at or above `cognition.strategic_threshold`
(1.2) queues a strategic job and resets the total to 0. The queue
keeps at most one pending job per NPCᚹ a new trigger merges into itᚺ
and the merged job keeps the shortest gap of its triggers.
A job's **gap** is the minimum game time since that NPC's last
strategic decision before the job may runᚹ
ᚠ `cognition.urgent_gap_min` (10) if any trigger's cause is in
`cognition.urgent_causes` (`accused_self`ᚺ `secret_discovered`ᚺ
`demand_received`ᚺ `threatened`ᚺ `witnessed_attack`ᚺ `body_found`).
Someone accused or threatened answers within minutesᚺ not half an
hour. An urgent cause queues a job on its ownᚺ even if the salience
total is still below the threshold.
ᚠ `cognition.followup_gap_min` (5) for a followᚠthrough job (§3.1).
ᚠ `cognition.min_gap_min` (30) otherwise.
**Messages.** An NPC learns an inbox entry the first tick it is at a
terminal (or the radioᚺ for radio traffic) after the message
arrivedᚺ through ordinary perception. A demand or threat in a
message is a `demand_received` or `threatened` trigger like a spoken
one.
Every job still counts against the budget (§8.1). When the budget is
spentᚺ S11 priority (docs/06) picks which jobs runᚺ and the rest
fall back as usual.
### 3.1 Followᚠthrough
An intention usually needs more than one actionᚹ walk to Lab Bᚺ then
take the sample. Without followᚠthroughᚺ the NPC would arrive and
go back to its shift until the next strategic call. So when an NPC's
own action completes or failsᚺ the action came from a strategic
decision or a followᚠthrough step (not from routine or a reactive
rule)ᚺ and the NPC has a current intentionᚺ the runtime runs this
step in the minds step of that tick (docs/02 §6ᚺ step 6)ᚺ with no
LLMᚹ
1. Enumerate and score options as in §4.1ᚺ including the `intent`
term.
2. If the top option's entities include one of the intention's
`targets`ᚺ or it is a `move` to the next room on the actor's known
shortest path toward a target (a target locationᚺ or where the actor
believes a target actor or item is)ᚺ and its utility beats the
secondᚠbest by at least `cognition.followup_margin` (0.25)ᚺ it
becomes the NPC's committed proposal for the next tick. Its
`intent_id` is the current intentionᚺ and the event's `rationale`
reads ᛒfollowᚠthroughᛒ.
3. Otherwiseᚺ queue a followᚠthrough strategic job (gap
`followup_gap_min`). Its `ᚲTRIGGERᚷ` section says what just
finished or failed.
4. After `cognition.followup_max_chain` (3) followᚠthrough steps in
a row without an LLM callᚺ step 2 is skipped and a strategic job is
queued instead. This stops loops like searching the same room again
and again.
A failed action counts as a followᚠthrough trigger tooᚺ so an NPC
whose door was locked reconsiders instead of standing in the
corridor. The repetition penalty (§4.1) counts followᚠthrough steps
as well as strategic choicesᚺ so it keeps the NPC from retrying the
same thing.
**Intentions expire.** An intention lapses at `t +
cognition.intention_ttl_min` (120). A strategic decision that
returns `intentionᚹ null` keeps it and refreshes `expires_t` (the
model looked at it and kept it); `intentionᚹ ᛒᛒ` drops it.
Followᚠthrough steps never refresh it. A lapsed or dropped
intention stops followᚠthrough and the `intent` termᚺ and the NPC
goes back to routine until its next trigger. Without thisᚺ an NPC
would chase a stale goal all day.
## 4. Strategic cognition
### 4.1 Option enumeration (deterministic)
`sim.rules.legal_actions` (docs/04 §5.0) produces the candidate
`ActionOption`sᚺ which are copied into the actor's `KnowledgeView`.
`agents/options.py` scores them using only that view and keeps the
top `options.max_shown` (8). Each is already bound to real ids
(`plant_item` Hale's glove into the coldᚠstore freezerᚺ not ᛒframe
Haleᛒ).
```
utility = gain × success × (1 − risk × caution) + intent + trait +
storyteller + compliance − repetition
gain = max over open objectives of (objective.priority ×
relevance)
relevance = utility.completes (1.5) if executing the
option would make the objective's condition hold
and the actor does
not already believe it holds (a maintainᚠstyle
objective that is
already met gets `full`ᚺ not `completes`)
= utility.full (1.0) if the option's
entities overlap the objective's
and its def's
`utility.advances` names a predicate the objective uses
= utility.partial (0.5) if only the entities
overlap
= utility.none (0.1) otherwise
ᛒThe option's entitiesᛒ always include the actor
itselfᚺ so `assume_command` (no params)
overlaps `commander_is(self)` and a `move` to
`locᚹairstrip` overlaps `departed`ᚠstyle objectives.
objective.priority defaultsᚹ core 1.0ᚺ secondary 0.5ᚺ
situational 0.7
An NPC with no open objective has gain 0 everywhere
and follows routine until S10 deals it one
success = the option's roll probability (docs/04 §16) from the
actor's known valuesᚺ or 1.0
risk = def.utility.risk × witnessᚺ where witness = 1 − Π(1 −
p_notice) over occupants the actor
perceives hereᚺ plus utility.camera_risk (0.5) if the
actor knows the room camera is online
(capped at 1)
caution = traits.caution
intent = utility.intent_bonus (0.3) if the option's entities
overlap the current intention's `targets`ᚺ else 0
trait = utility.trait_weight (0.3) × Σ over the option's
`utility.tags` (docs/04 §5.0)ᚹ
aggression → volatility · helping → empathy ·
confront → assertiveness · command → ambition
covert → (1 − honesty) · harms_wrongdoer →
vindictiveness · betrays_ally → −loyalty
storyteller = Σ terms the Storyteller set for this actor (S2 player
gravityᚺ S9 act weight)
compliance = utility.compliance (0.6) × max(rel.fearᚺ obligation)
toward the creditor (obligationᚹ docs/02 §3)
+ utility.ally_compliance (0.2) × loyalty if the
creditor is an ally
− utility.vindictive_resist (0.2) × vindictivenessᚺ
for an option that meets a demand
repetition = utility.repeat_penalty (0.3) for each of the last two
strategic or followᚠthrough choices this option repeats
```
The trait term is why two NPCs with the same goal act differentlyᚹ a
loyal one hesitates to sell out an allyᚺ an assertive one confronts
instead of waitingᚺ an empathetic one answers a call for help. It
shows on the feeds without a model callᚺ because routineᚺ
followᚠthrough and fallbacks score options the same way.
**Pinned options.** Two kinds of option are always shownᚺ even if
they score below the top 8. They take slots inside
`options.max_shown`ᚺ replacing the lowestᚠscoring optionsᚺ so the
letters never run past Hᚹ
**Pinned options.** Two kinds of option are always shownᚺ even if
they score below the top 8. They take slots inside
`options.max_shown`ᚺ replacing the lowestᚠscoring optionsᚺ so the
letters never run past Hᚹ
ᚠ an option that meets an open demand (ᛒYou owe Brandtᛒ);
ᚠ an option that would complete an open objective (`relevance =
completes`).
Rash options (§4.4) follow the same rule. Pinned options are marked
in their label (ᛒYou owe Brandtᚹ …ᛒ)ᚺ not by position. All shown
options are listed in an order permuted per decision (docs/02 §7)ᚺ
because small models favour the first letter.
The check for ᛒwould completeᛒ applies the option's declared
`utility.advances` predicates to a copy of the actor's known stateᚺ
then evaluates the objective's condition. It is approximate by
designᚺ because it uses only what the actor knows.
The model sees odds wordsᚺ not numbersᚹ `success < odds.low_below
(0.35)` is ᛒlowᛒᚺ below `odds.medium_below (0.7)` is ᛒmediumᛒᚺ
otherwise ᛒhighᛒ. The success values already include the NPC
penalties from **S4** and **S5**ᚺ so the model is not misled about
its chances. NPCs are weaker than the player by ruleᚺ not by lying
to them.
**Most meeting votes are not LLM calls.** Each NPC votes with a
formula (docs/04 §7.2)ᚹ belief in the chargeᚺ relationship with
nominee and nominatorᚺ and whether the result serves an objective.
The exception is an NPC whose current intention names the nominee or
nominator. That NPC gets one P1 call whose two options are shown in
the seeded order (docs/02 §7)ᚺ with the formula's vote marked as its
inclinationᚺ and it may override it.
`converse` with a specific person is one of those primitives when
that person is reachable. Pending threats and requests show up as
`converse` linesᚺ not as a `respond` verb. If the model picks no
letterᚺ the routine layer keeps the character on their shift.
### 4.2 Strategic prompt (structure)
Prompt sections are ordered **from most static to most dynamic** to
maximise llama.cpp promptᚠcache reuse (docs/09 §3.4)ᚹ
```
ᚲSYSTEMᚷ Game rules for characters (staticᚺ shared by all NPCs)
~400 tok
ᚲPERSONAᚷ Character sheetᚹ identityᚺ personalityᚺ voice (static per
run) ~400 tok
ᚲGOALSᚷ Your secrets and your objectives with their believed
status (changes only when one resolves or is dealt) ~200 tok
ᚲSTATEᚷ Timeᚺ locationᚺ statusᚺ stress wordᚺ inventoryᚺ access
~120 tok
ᚲBELIEFSᚷ Topᚠ12 salient beliefs with confidence words
(ᛒcertainᛒᚺᛒsuspectᛒᚺᛒdoubtᛒ) ~350 tok
ᚲMEMORYᚷ Your latest reflection + retrieved memories (≤8) ~400 tok
ᚲSOCIALᚷ Relationships to each other character as words (compact
table)ᚺ the player's line with their
profile and recordᚺ commitmentsᚺ leverageᚺ favours ~280
tok
ᚲINTENTIONᚷ Your private intention from last timeᚺ or ᛒnoneᛒᚺ and
your last two choices ~60 tok
ᚲTRIGGERᚷ What just happened ~100 tok
ᚲOPTIONSᚷ Enumerated options A..H with oneᚠline descriptions & odds
~300 tok
ᚲTASKᚷ ᛒChoose as ᚦnameᚱ would. You are not a hero; act in your
own interest as your personality dictates.ᛒ
```
Total target ≤ 3ᚺ000 input tokens. `strategist.max_tokens` (500)
covers the worst case of the output schema in §4.3ᚺ so a long but
valid answer is never cut off into broken JSON. Typical answers use
about half of it. A content test computes the worstᚠcase token
count of every output schema and fails if a profile's `max_tokens`
is below it.
Each section is rendered by one function in `agents/prompts.py` that
takes the `KnowledgeView` (or a field of it) and returns a string.
The fixed text (system rulesᚺ section headersᚺ task line) comes
from `content/prompts/strategist.yaml` (§9.1). Beliefs render as
wordsᚹ `≥ 0.85` ᛒcertainᛒᚺ `≥ 0.6` ᛒthinkᛒᚺ `≥ 0.35` ᛒsuspectᛒᚺ
else ᛒdoubtᛒ. Thresholds are under `prompt.belief_words`. Stress
renders as `calm`ᚺ `tense`ᚺ `anxious` or `desperate` at the
thresholds in `prompt.stress_words` (0.3ᚺ 0.6ᚺ 0.8). Relationships
render as one word per dimension from `prompt.rel_words`ᚺ each with
its own thresholdsᚹ trust (ᛒtrustsᛒ ≥ 0.6ᚺ ᛒunsure ofᛒᚺ ᛒdistrustsᛒ
< 0.3)ᚺ affinity (ᛒlikesᛒ ≥ 0.3ᚺ ᛒneutralᛒᚺ ᛒdislikesᛒ ≤ −0.3)ᚺ
fear (ᛒafraid ofᛒ ≥ 0.6ᚺ ᛒwary ofᛒ ≥ 0.3ᚺ otherwise nothing).
### 4.3 Output schema
```python
EntityRef = Annotatedᚲstrᚺ StringConstraints(max_length=40)ᚷ #
every id string in an LLM schema is bounded
class PropositionRef(BaseModel)ᚹ # shared by every LLM
schema
model_config = ConfigDict(extra=ᛒforbidᛒ)
subjectᚹ EntityRef # entity id from the
knownᚠentity list
predicateᚹ EntityRef # from content/
predicates.yaml
objectᚹ EntityRef | None = None
whenᚹ EntityRef | None = None # a timeᚠslot name from
content/predicates.yaml `time_slots` (ᛒ02ᚹ00ᚠ04ᚹ00ᛒ)ᚺ
# which code converts to
t_from / t_to. Models never write raw minutes
negatedᚹ bool = False
class DemandRef(BaseModel)ᚹ # the compact form of a
docs/04 §6 Demand inside LLM output
model_config = ConfigDict(extra=ᛒforbidᛒ)
kindᚹ Literalᚲᛒgive_itemᛒᚺ ᛒback_successorᛒᚺ ᛒvoteᛒᚺ
ᛒstay_silentᛒᚺ ᛒgrant_accessᛒᚺ
ᛒopen_doorᛒᚺ ᛒbe_atᛒᚺ ᛒassign_seatᛒᚺ
ᛒstrike_seatᛒᚺ ᛒnominateᛒᚷ
targetᚹ EntityRef | None = None # actorᚺ door or
locationᚺ depending on kind
itemᚹ EntityRef | None = None
secretᚹ EntityRef | None = None # stay_silent
access_tagᚹ EntityRef | None = None # grant_access
vote_yesᚹ bool | None = None # vote
chargeᚹ Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ | None = None # vote / nominate
# by_t takes its default (social.commitment_default_min); vote /
nominate deadlines follow docs/04 §6
class SituationalObjectiveProposal(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
template_idᚹ EntityRef # from content/
objectives/situational.yaml
bindingsᚹ dictᚲEntityRefᚺ EntityRefᚷ = Field(max_length=3) #
param name ᚠ> known entity id
class StrategicDecision(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
thoughtᚹ str = Field(max_length=200) # private;
stored as Event.rationale
intentionᚹ str | None = Field(default=Noneᚺ max_length=200) #
None keeps the current one (refreshing expiry)ᚺ ᛒᛒ drops it
intention_targetsᚹ listᚲEntityRefᚷ = Field(default=ᚲᚷᚺ
max_length=3) # entity ids to act on or go toᚺ never ones to avoid
choiceᚹ LiteralᚲᛒAᛒᚺ ᛒBᛒᚺ ᛒCᛒᚺ ᛒDᛒᚺ ᛒEᛒᚺ ᛒFᛒᚺ ᛒGᛒᚺ ᛒHᛒᚺ ᛒnoneᛒᚷ
text_paramᚹ str | None = Field(default=Noneᚺ max_length=200) #
kept only if the def declares one
text_claimsᚹ listᚲPropositionRefᚷ = Field(default=ᚲᚷᚺ
max_length=3) # what the note or message asserts
new_beliefsᚹ listᚲPropositionRefᚷ = Field(default=ᚲᚷᚺ
max_length=2) # capped per docs/02 §2.3
new_situational_objectiveᚹ SituationalObjectiveProposal | None =
None # ignored while the actor has
# cognition.max_situational_objectives (2) open
```
Postᚠprocessing (`agents/decisions.py`)ᚹ
1. Map the letter to the option.
2. Drop `text_claims` and `new_beliefs` whose entities are not in
the knownᚠentity list.
3. Build the proposal with `intent_id` set to the new or current
intention.
A semantic failure (letter beyond the shown optionsᚺ unknown entity
in the only claim) gets the one repair retry from docs/09 §3.3.
`thought` comes first in the schema so the model ᛒreasonsᛒ before
choosing (a cheap chain of thought); it's capped to keep latency
down.
`thought` comes first in the schema so the model ᛒreasonsᛒ before
choosing (a cheap chain of thought); it's capped to keep latency
down.
### 4.4 Personalityᚺ stress and irrationality
Character traits (0..1)ᚹ `caution`ᚺ `ambition`ᚺ `empathy`ᚺ
`loyalty`ᚺ `credulity`ᚺ `perceptiveness`ᚺ `assertiveness`ᚺ
`volatility`ᚺ `vindictiveness`ᚺ `honesty`.
ᚠ Traits shape the **utility preᚠscores** (the trait term in §4.1ᚺ
and the rules listed in docs/02 §1.2) and the **persona text**.
ᚠ **Stress** is the one stored affect value. Prompts render it as a
wordᚺ and the talker's `emotion` is the playerᚠfacing expression of
the moment; neither is stored separately. Stress changes in the
minds step of each tick (docs/02 §6)ᚹ
ᚠ It rises by `stress.per_threat` (0.15) per perceived threatᚺ
`stress.per_accusation` (0.1) per accusation against selfᚺ
`stress.per_failed_action` (0.05) per own failure and
`stress.per_suspect_step` (0.15) per suspicion step.
ᚠ Repeats count less. An accusation or threat from the same
source against the same target is multiplied by
`stress.repeat_factor (0.5) ^ n` for the nᚠth repeat that dayᚺ and
a failure counts once per (actorᚺ actionᚺ target) per hour. Locking
doors and shouting the same accusation cannot farm someone into a
breakdown.
ᚠ It falls by `stress.decay_per_tick` (0.01). From
`storyteller.act3_t` it cannot fall below
`stress.deadline_floor_per_hour` (0.15) × hours since act 3 beganᚺ
so the cast gets tenser as the aircraft approaches instead of
calming down. It is clamped to 0..1.
ᚠ Above `stress.anxious_above` (0.6) the routine layer prefers
anxious idle variants (§10).
ᚠ When `stress > stress.rash_stress` (0.7) and `volatility >
stress.rash_volatility` (0.5)ᚺ the enumerator *adds* rash primitives
it had scored below the cut (`destroy_item` on evidenceᚺ
`escape_on_snowcat`ᚺ `kill` if the lethal gates already pass). Risk
is multiplied by `stress.rash_risk_factor` (0.5). That's how
mistakes and selfᚠdestructive moves happenᚺ with a legible cause in
the debrief (ᛒReyes was at stress 0.86 after Quinlan's threatᛒ). The
player is a legal target of `kill` under those same gatesᚺ plus the
telegraph rule and reaction window (docs/06 S6).
ᚠ **Antiᚠrepetition**ᚹ options identical to the NPC's last two
strategic choices get a penaltyᚺ and `ᚲINTENTIONᚷ` lists those two
choices from the actor's timeline.
## 5. Memory
```python
class Memory(BaseModel)ᚹ # core/models.py
idᚹ str; actorᚹ ActorId; tᚹ int
kindᚹ Literalᚲᛒobservationᛒᚺ ᛒconversationᛒᚺ ᛒactionᛒᚺ
ᛒreflectionᛒᚷ # retrieval treats them alike;
# the view always
includes the latest reflection
summaryᚹ str = Field(max_length=700) # one line from content/
memory_templates.yamlᚺ or a reflection
entitiesᚹ IdSet
importanceᚹ float # min(1ᚺ salience at
creation / memory.importance_scale (2.0)); reflections 1.0
event_idsᚹ listᚲEventIdᚷ # the events it came
from; the debrief links them
class Reflection(BaseModel)ᚹ # reflector output schema
model_config = ConfigDict(extra=ᛒforbidᛒ)
summaryᚹ str = Field(max_length=700) # first personᚺ about 80
words plus ᚲmemᚹidᚷ citations after every sentence
player_notesᚹ listᚲstrᚷ = Field(default=ᚲᚷᚺ max_length=2) #
each ≤ 120 chars
```
ᚠ **Creation**ᚹ most memories are generated **from templates** off
events (ᛒ08ᚹ40 — Saw Reyes leave Lab B carrying a caseᛒ).
Conversations produce a memory from the structured outcome. No LLM
is needed.
ᚠ **Retrieval**ᚹ `score = memory.w_importance (0.5) × importance +
memory.w_recency (0.3) × 0.5^((now − t) / memory.half_life_min
(120)) + memory.w_overlap (0.2) × |entities ∩ trigger entities| /
max(1ᚺ |trigger entities|)`. Take the top `memory.max_retrieved`
(8). No embeddingsᚺ because everything is idᚠtagged. Memories the
latest reflection cites are skippedᚺ because the reflection already
covers them.
ᚠ **Reflection** (`reflector`ᚺ at most every
`cognition.reflect_every_min` (60) when budget allows)ᚹ a reflection
job is due at a named tickᚺ the first tick after the gap with budget
left. Its result is committed at that tick's step 6. If it has not
finished by that tick's commitᚺ it is logged `fallbackᚹ skipped` and
the next attempt waits another hourᚺ so replay never depends on when
the GPU happened to finish. The input is the memories since the last
reflection. The output is a `Reflection`. Postᚠprocessing drops
every sentence without a `ᚲmemᚹidᚷ` citation of a memory it was
givenᚺ so a madeᚠup detail cannot become a permanent ᛒmemoryᛒ. The
rest is stored as `Memory(kind=ᛒreflectionᛒ)` whose entities are the
union of the cited memories' entities. `player_notes` are appended
to `PlayerProfile.notes`ᚺ keeping the last `player_model.max_notes`
(5). Fallbackᚹ no reflection this hour.
ᚠ **Told ledger**ᚹ every assertion an NPC madeᚺ to whomᚺ and
whether sincere (the NPC knows its own lies). Rendered into
conversation prompts as ᛒWhat you've told X so farᚹ …ᛒ to keep cover
stories consistent.
## 6. Player conversations
Player message → **one constrained call**. The schema puts the short
display field firstᚺ then the spoken lineᚺ then the structured
reading of the exchange. The first spoken token therefore arrives
about 10 tokens into the outputᚺ not 200–350. The structured fields
describe what was just said and decidedᚺ so they stay consistent
with the line.
Each `say` exchange costs `rules.conversation_exchange_min` (5)
gameᚠminutes (docs/01 §4). The ticks that time pays for start as
soon as the NPC's reply has finished streamingᚺ while the player
reads and typesᚺ and finish before the next talker prompt is builtᚺ
so every prompt sees a settled world. Neither party wanders offᚹ
routine and followᚠthrough skip any actor that `World.conversation`
names (derivedᚺ docs/02 §1.2)ᚺ so there is no separate activity to
keep in step. If a tick pauses during a conversation (an attack on
the playerᚺ the player's meeting turn)ᚺ the conversation ends
first.
### 6.1 What the rules decide before the model speaks
A small model handed a secret will hint at it as soon as it is
asked. So the rules decide what the NPC will and will not sayᚺ and
the talker only sees what it may use.
**Disclosure gate.** Before each talker callᚺ code finds the topicᚹ
entity ids whose names or aliases appear in the player's message (a
deterministic match against the NPC's knownᚠentity list)ᚺ timeᚠslot
words (ᛒ02ᚹ00ᛒᚺ ᛒlast nightᛒᚺ mapped to slots by `content/
predicates.yaml` `time_slots` aliases)ᚺ plus the last exchange's
topics. A secret is touched by a time slot when one of its facts
falls in that slotᚺ so ᛒwhere were you at two?ᛒ touches the secret
about what you did at two. For each of the NPC's own secrets and
objectives the topic touchesᚺ the same disclosure rule as NPC↔NPC
talks (§7) picks one modeᚹ
| Mode | When | What the talker sees |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `reveal` | The player holds leverage on this secret and has
presented its proof in this conversation; or `rel(npc→player).trust
≥ disclosure.reveal_trust` (0.8) and the secret is not
crimeᚠtagged; or `rel(npc→player).fear ≥ disclosure.reveal_fear`
(0.7)ᚺ the player has made a **credible threat** in this
conversation (a `speech.threaten` while visibly holding a `lethal`
item the NPC perceivesᚺ or while holding leverage on this NPC)ᚺ and
the secret is not crimeᚠtagged | The secret's textᚺ and ᛒyou may
admit thisᛒ |
| `cover` | `honesty < disclosure.lie_below_honesty` (0.5) | Only
the cover story (`SecretState.cover`ᚺ docs/05 §3)ᚹ ᛒIf askedᚺ your
account isᚹ …ᛒ |
| `evade` | Otherwise | ᛒYou have something to keep private about
ᚦentityᚱ. Do not lie outright; deflectᛒ |
| `conceal` | The topic does not touch the secret | ᛒThere are
things you keep to yourselfᛒᚺ with no content |
Threats alone never pry out a crimeᚹ a confession to a crime needs
proof or trust. Each threat also counts toward the conversation's
relationship cap and the fear repeat factor (docs/02 §3)ᚺ so
repeating a threat buys less each time.
A secret the topic does not touch is in `conceal` mode. The raw text
of a secret is in the talker prompt **only** in `reveal` mode. The
strategistᚺ which does not speak to the playerᚺ still sees all of
the NPC's secrets. The modes are stored in
`OpenConversation.disclosure` and recorded with the call.
A secret the topic does not touch is in `conceal` mode. The raw text
of a secret is in the talker prompt **only** in `reveal` mode. The
strategistᚺ which does not speak to the playerᚺ still sees all of
the NPC's secrets. The modes are stored in
`OpenConversation.disclosure` and recorded with the call.
**Own timeline.** `ᚲWHAT YOU DIDᚷ` lists the NPC's whereabouts for
the whole runᚺ one compressed entry per time slotᚺ from
`KnowledgeView.timeline`. An innocent NPC asked ᛒwhere were you at
02ᚹ00?ᛒ reads the answer instead of inventing one. The timeline is
filtered through the gateᚹ an entry that belongs to a secret not in
`reveal` mode is replaced by that secret's coverᚠstory entry in
`cover` modeᚺ and by ᛒ(private)ᛒ in `evade` or `conceal` mode. The
talker never reads the truth it is meant to hide.
**Intention.** `ᚲINTENTIONᚷ` shows the intention text only when
none of its `targets` is an entity of a secret outside `reveal`
mode. Otherwise it shows ᛒYou have plans you keep to yourselfᛒᚺ plus
ᛒyou want something from themᛒ if the player is a target. A false
claim about its own `was_at` that the disclosure mode did not call
for is a **confabulation**. It is recorded as an `Assertion` with
`confabulatedᚹ true`ᚹ no lie tellᚺ and the debrief does not call it
a lie.
**Requests it can fulfil now.** `ᚲSTATEᚷ` lists the player's open
requests that are legal for the NPC this tick (docs/04 §6)ᚺ so
ᛒSureᚺ hereᛒ is only said when the handᚠover can happen.
**Patience.** `OpenConversation.patience` starts at
`talker.patience_base (0.6) + talker.patience_per_affinity (0.3) ×
rel(npc→player).affinity`ᚺ clamped to 0..1ᚺ and fallsᚹ
ᚠ by `talker.patience_per_exchange` (0.05) each exchange;
ᚠ by `talker.patience_repeat` (0.15) × n when the player presses a
topic for the nᚠth further time;
ᚠ by `talker.patience_accuse` (0.15) for an accusation or threat.
It is rendered as a word (ᛒpatientᛒᚺ ᛒgetting shortᛒᚺ ᛒabout to
leaveᛒ). A topic pressed twice moves its mode from `cover` to
`evade` (the NPC stops repeating the story and gets cagey); it never
moves `reveal` down. At 0 the rules end the conversation with one of
the voice sheet's `exit_lines`ᚺ and the NPC refuses the player's
`converse` for `talker.avoid_min` (30). An NPC afraid of the player
(`fear ≥ disclosure.reveal_fear`) does not walk out. The model's own
`end_conversation` is honoured only when patience is below
`talker.leave_below` (0.3). Grinding one NPC with the same question
gets you shown the doorᚺ not a confession.
### 6.2 Output schema
```python
Emotion = Literalᚲᛒneutralᛒᚺ ᛒsmileᛒᚺ ᛒfrownᛒᚺ ᛒfearᛒᚺ ᛒangerᛒᚺ
ᛒshockᛒᚷ
class SpeechAct(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
actᚹ Literalᚲᛒassertᛒᚺ ᛒaskᛒᚺ ᛒrequestᛒᚺ ᛒofferᛒᚺ ᛒpromiseᛒᚺ
ᛒthreatenᛒᚺ ᛒaccuseᛒᚺ ᛒrevealᛒᚺ ᛒsmall_talkᛒᚷ
propᚹ PropositionRef | None = None
demandᚹ DemandRef | None = None # docs/04 §6ᚺ for
request / offer / threaten
sentimentᚹ float = Field(ge=ᚠ1ᚺ le=1) # drives the
conversation's affinity change (docs/02 §3)
class TurnDecision(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
kindᚹ Literalᚲᛒaccept_requestᛒᚺ ᛒrefuse_requestᛒᚺ
ᛒcounter_offerᛒᚺ ᛒmake_promiseᛒᚺ ᛒassert_claimᛒᚺ
ᛒreveal_secretᛒᚺ ᛒlieᛒᚺ ᛒask_backᛒᚺ ᛒthreatenᛒᚷ
propᚹ PropositionRef | None = None
demandᚹ DemandRef | None = None # what is promisedᚺ
countered or threatened
request_indexᚹ int | None = None # index into
interpreted_acts this answers
class ConversationTurn(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
emotionᚹ Emotion # firstᚹ the portrait
reacts before the words arrive
sayᚹ str = Field(max_length=400) # streamed to the client
as it decodes
interpreted_actsᚹ listᚲSpeechActᚷ = Field(max_length=3) #
what the player's message did
decisionsᚹ listᚲTurnDecisionᚷ = Field(max_length=2) #
what the NPC just committed to
end_conversationᚹ bool # honoured only below
talker.leave_below patience
class PleaTurn(BaseModel)ᚹ # the attacker's answer
to a plea (docs/04 §16)
model_config = ConfigDict(extra=ᛒforbidᛒ)
emotionᚹ Emotion
sayᚹ str = Field(max_length=300)
relentᚹ bool
```
class InterpretedSpeech(BaseModel)ᚹ # interpreter output
model_config = ConfigDict(extra=ᛒforbidᛒ)
actsᚹ listᚲSpeechActᚷ = Field(max_length=4)
```
```python
class ExchangeResponse(BaseModel)ᚹ # negotiator outputᚺ
step 3 of §7
model_config = ConfigDict(extra=ᛒforbidᛒ)
thoughtᚹ str = Field(max_length=150)
decisionᚹ Literalᚲᛒacceptᛒᚺ ᛒrefuseᛒᚺ ᛒcounterᛒᚺ ᛒanswerᛒᚷ
counterᚹ DemandRef | None = None # counter only
answerᚹ PropositionRef | None = None # answer to an ask that
touched a secret; may be false
```
The talker profile's `max_tokens` (600ᚺ §9) covers
`ConversationTurn`'s worst caseᚹ about 100 tokens of `say`ᚺ about 90
per speech act and 80 per decisionᚺ plus keys. A content test
computes it from the schema.
**Talker prompt sections**ᚺ in cache order (what changes every
exchange sits next to the transcript)ᚹ
ᚠ `ᚲSYSTEMᚷ` conversation rules;
ᚠ `ᚲPERSONAᚷ` identityᚺ voiceᚺ public role (no secretsᚹ they are in
`ᚲGUARDᚷ`);
ᚠ `ᚲWHAT YOU DIDᚷ` (the filtered timeline);
ᚠ `ᚲINTENTIONᚷ` the NPC's current private intentionᚺ gated as
above;
ᚠ `ᚲABOUT THE PLAYERᚷ` `PlayerProfile`ᚺ `PlayerRecord` and the
relationship as words;
ᚠ `ᚲGUARDᚷ` the disclosure modes and cover stories;
ᚠ `ᚲBELIEFSᚷ` the top `prompt.talker_beliefs` (8) relevant to the
player and to mentioned entitiesᚺ ranked with salience decay (docs/
02 §8);
ᚠ `ᚲTOLDᚷ` the told ledger with the playerᚺ plus `ᚲTOLD OTHERSᚷ`ᚺ
the NPC's claims to others on the mentioned topics;
ᚠ `ᚲCOMMITMENTSᚷ` open ones with the player;
ᚠ `ᚲSTATEᚷ` timeᚺ placeᚺ fulfillable requests and the patience
word;
ᚠ `ᚲTRANSCRIPTᚷ` the last `talker.transcript_turns` (6) turns;
ᚠ `ᚲPLAYER SAYSᚷ`;
ᚠ `ᚲTASKᚷ`ᚺ which ends with a short voice reminderᚹ three voice
tagsᚺ one example lineᚺ and any catchphrase used in the last
`talker.catchphrase_cooldown_lines` (8) lines marked ᛒused recentlyᚺ
avoidᛒ.
Target input is ≤ 2ᚺ200 tokens. The voice reminder sits at the end
on purposeᚹ small models lose the persona block's influence over a
long prompt.
**Interpreter profile.** Player text that is not addressed to one
NPC goes through one `interpreter` call against the **player's**
knownᚠentity list. That covers PAᚺ `address_room` and terminal
messages. The call returns `InterpretedSpeech`. Every listener then
applies the §2.4 belief formula. In a meetingᚺ the present NPC most
salient toward the content's entities (§3; ties by `assertiveness`)
replies with one `talker` call. Others react through the formula
only.
### 6.3 Postᚠprocessing (deterministic)
1. Validate entity ids against the NPC's knownᚠentity list (unknown
→ dropped). Convert `when` slot names to times.
2. **Secret guard.** Drop a `reveal_secret` decision unless that
secret's mode is `reveal`. The `say` stream reaches the client
`talker.stream_holdback_chars` (24) characters behind decoding
(`llm/streaming.HoldbackStreamer`). The decoded text is checked
incrementally against every guarded secret's `keywords` (regexesᚺ
content `SecretDef`); nothing at or after the first match is
released. On a hitᚺ decoding is aborted before the held tokens are
releasedᚺ the line ends with one of the voice sheet's
`deflect_lines` (ᛒAnyway. That's not what matters.ᛒ)ᚺ and the eval
metric `secret_slip_rate` counts it. There is no retryᚺ because the
player has already seen the start of the line. A content test
2. **Secret guard.** Drop a `reveal_secret` decision unless that
secret's mode is `reveal`. The `say` stream reaches the client
`talker.stream_holdback_chars` (24) characters behind decoding
(`llm/streaming.HoldbackStreamer`). The decoded text is checked
incrementally against every guarded secret's `keywords` (regexesᚺ
content `SecretDef`); nothing at or after the first match is
released. On a hitᚺ decoding is aborted before the held tokens are
releasedᚺ the line ends with one of the voice sheet's
`deflect_lines` (ᛒAnyway. That's not what matters.ᛒ)ᚺ and the eval
metric `secret_slip_rate` counts it. There is no retryᚺ because the
player has already seen the start of the line. A content test
rejects keywords longer than the holdback.
3. **Interpreted acts and clarify.** The player's acts are shown
under their message as a ᛒtaken asᛒ line (`TranscriptLine.taken_as`ᚺ
ᛒBrandt heardᚹ you accused Haleᛒ). What the NPC heard standsᚹ its
belief updates (docs/02 §2.4) and its relationship change apply at
onceᚺ as heard. The player may `clarify` (instantᚺ cost 0) before
their next `say` or before leavingᚺ which replaces only the player's
own records of that lineᚹ the toldᚠledger entry (used for
contradiction checks)ᚺ the `PlayerRecord`ᚺ and any commitment the
player made in it. The line's `speech.*` events and the player's
commitments are therefore emitted when the clarify window closesᚺ
not before. Clarifying says nothing to the NPC; to correct the NPCᚺ
say so.
4. Convert `decisions` into `Assertion`s and `Commitment`s.
5. **Line and decision must agree.** If `say` reads as accepting or
refusing (marker phrases in `content/prompts/talker.yaml`) while
`decisions` says the oppositeᚺ or says nothingᚺ one repair retry
asks the model to make the decisions match the line. If they still
disagreeᚺ **what the player heard wins**ᚹ the decision is set to
match the line. Track the mismatch rate in evals.
6. Emit one `speech.<act>` event per speech act on either side
(`speech.accuse`ᚺ `speech.threaten`ᚺ `speech.assert` …)ᚺ with the
speaker as actor. The NPC's side comes from its `decisions`ᚹ
`assert_claim` and `lie` → `speech.assert`ᚺ `make_promise` →
`speech.promise`ᚺ `threaten` → `speech.threaten`ᚺ `reveal_secret` →
`speech.reveal`ᚺ `accept_request` / `refuse_request` /
`counter_offer` → `speech.offer` with the outcomeᚺ `ask_back` →
`speech.ask`. These are what `player_warned`ᚺ S9 act targets and
`interruptible_by` match on.
7. Update patience and the affinity change from `sentiment` (docs/02
§3)ᚺ bounded per conversation.
8. Contradictions by the player are caught from the told ledger
(docs/02 §2.4) only when both claims name the same subject and a
time slotᚺ so a vague paraphrase is not treated as a lie.
**Latency budget**ᚹ first token of `say` within **≤ 2.5 s** on min
spec. Achieved through a static prompt prefix (cached)ᚺ ≤ 2ᚺ200
input tokensᚺ `say` early in the schemaᚺ and the talker running at
top priority.
**Stall lines.** Each voice sheet has at least three `stall_lines`.
A slow first token plays one at random from the `presentation`
stream (docs/02 §7)ᚺ never the same one twice in a conversation.
Stall lines are presentation onlyᚹ they are not speechᚺ never enter
the transcriptᚺ the told ledger or any stateᚺ and whether one
played is not recordedᚺ so replay does not depend on timing.
**NPCᚠinitiated conversations.** When an NPC's chosen `converse`
targets the playerᚹ
ᚠ In person or by intercomᚺ it emits an `incoming_call` event. That
event is in every player activity's `interruptible_by`ᚺ so the
player's action stops and the run enters `in_conversation`.
ᚠ The NPC speaks first. Its `talker` call gets `ᚲPLAYER SAYSᚷ`
replaced by `ᚲYOU OPENᚷ`ᚺ holding its intention and the demand it
wants to make.
ᚠ The player may decline with `end_conversation`. That costs 0
minutes. The NPC's salience rises by `salience.base.evasion`ᚺ its
next trigger names the playerᚺ and it cannot call the player again
for `talker.decline_cooldown_min` (30).
**Remote vs in person**ᚹ intercom/radio conversations hide `emotion`
from the player (no portrait)ᚺ which makes lying easier for both
sidesᚹ the NPC's `perceptiveness` check against the player's lies is
multiplied by `rolls.remote_detect_factor` (0.7) remotely.
## 7. NPC↔NPC conversationsᚹ the exchange protocol
Putting two characters' private contexts into one prompt would leak
secrets between themᚺ so conversations are resolved in **independent
calls** plus a deterministic resolverᚹ
1. **Opening intents** (one `negotiator` call per participantᚺ each
with only its own `KnowledgeView`)ᚹ
```python
class SharedClaim(BaseModel)ᚹ
propᚹ PropositionRef
# no `sincere` fieldᚹ the resolver derives sincerity from the
speaker's own knowledge and beliefs
# (sincere if it knows the claim or believes it at ≥ 0.5)ᚺ so
the told ledger cannot be mislabelled
class ConversationIntent(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
goalᚹ str = Field(max_length=120) # stored on the record;
the scriptwriter uses it for the scene's shape
shareᚹ listᚲSharedClaimᚷ = Field(default=ᚲᚷᚺ max_length=3)
askᚹ listᚲPropositionRefᚷ = Field(default=ᚲᚷᚺ max_length=2)
requestᚹ DemandRef | None = None # ᛒgive me Quinlan's
keycardᛒ = give_item
offerᚹ DemandRef | None = None # what I give in return
threatᚹ DemandRef | None = None # what happens if you
refuseᚺ from the demand menu
```
2. **Resolver** (deterministic)ᚹ each `share` becomes an Assertion
to the other partyᚺ and belief updates run. Each `ask` is answered
by the answerer's **disclosure rule**ᚺ the same function the
player's talker gate uses (§6.1)ᚹ
ᚠ It answers with what it believes if the topic does not touch
its own secrets or objectives and `rel.trust ≥ disclosure.min_trust`
(0.4).
ᚠ It answers with what it believes if the topic does not touch
its own secrets or objectives and `rel.trust ≥ disclosure.min_trust`
(0.4).
ᚠ If the topic touches its secretᚹ `reveal` under the §6.1
conditions; otherwise it lies when `honesty <
disclosure.lie_below_honesty` (0.5)ᚺ giving its cover story or a
matching claim from its told ledger; otherwise it evades.
ᚠ Otherwise it evades.
Evasion is an assertion of nothing. It raises the asker's
salience by `salience.base.evasion` (0.4).
3. **Response call** (only if a `request`ᚺ `offer` or `threat` was
madeᚺ or an `ask` touches the answerer's secret)ᚹ one `negotiator`
call for the receiving NPC with its own contextᚺ returning
`ExchangeResponse` (§6.2). An `answer` that contradicts what the NPC
knows is recorded as a lie.
4. **Outcome** stored as `ConversationRecord`ᚹ
```python
class ConversationRecord(BaseModel)ᚹ # core/models.py; truthᚺ
in World.conversation_records
idᚹ str; participantsᚹ listᚲActorIdᚷ; locationᚹ LocationId |
None
channelᚹ Literalᚲᛒin_personᛒᚺ ᛒintercomᛒᚺ ᛒradioᛒᚷ
t_startᚹ int; duration_minᚹ int
goalsᚹ dictᚲActorIdᚺ strᚷ
assertion_idsᚹ listᚲstrᚷ; commitment_idsᚹ listᚲstrᚷ
decisionsᚹ listᚲTurnDecisionᚷ # includes `lie`; never
leaves the truth side
proseᚹ str | None # filled lazilyᚺ step 5
class PublicConversationRecord(BaseModel)ᚹ # what a listener
could have heard
idᚹ str; participantsᚹ listᚲActorIdᚷ; locationᚹ LocationId |
None; channelᚹ str; t_startᚹ int
linesᚹ listᚲPublicLineᚷ # speakerᚺ actᚺ prop or
demandᚺ in order; no sincerityᚺ no decisions
proseᚹ str | None
```
Relationship changes from the exchange are ordinary
`relationship_delta` events caused by it.
Anyone who overhearsᚺ eavesdrops or reviews the recording
receives the `PublicConversationRecord`ᚺ never the truth record. The
two can differ only in what they omit.
5. **Prose** is rendered **lazily** by a `scriptwriter` call that
sees only the `PublicConversationRecord`ᚺ the two goalsᚺ the public
personas and the voice notes. It never sees private context or who
lied. It is triggered whenᚹ
ᚠ the player is listening live (render immediatelyᚺ streamed
into the feed audio panel)ᚺ
ᚠ the player reviews a recording with audioᚺ
ᚠ the debrief needs the conversation as a highlighted thread.
Costᚹ 2–3 short calls per conversation (~150 output tokens each)
versus ~6–10 for turnᚠbyᚠturn dialogue.
Costᚹ 2–3 short calls per conversation (~150 output tokens each)
versus ~6–10 for turnᚠbyᚠturn dialogue.
## 8. Inference scheduling and budget
### 8.1 The budget equation
Real time per player action ≈ 30–60 s (readingᚺ typingᚺ deciding).
On minᚠspec hardware with an 8B Q4 modelᚺ expect roughly **40–70
output tok/s** singleᚠstream (measure on target hardware; numbers
here are for planning). That gives **~1ᚺ500–3ᚺ000 output tokens of
background cognition per player action** if we preᚠcompute while
the player thinks.
The budget is a **bucket per 15 gameᚠminutes of clock**ᚺ charged
when a job's result is committedᚺ by the tokens the recorded
response actually used. Speculative work that is discarded costs
nothingᚺ and the charge is the same on replay. it refills at 06ᚹ00ᚺ
06ᚹ15ᚺ 06ᚹ30 and so onᚺ and jobs due in a tick draw from the bucket
that tick falls in. A 5ᚠminute action at 08ᚹ00 has the whole 08ᚹ00–
08ᚹ15 bucket availableᚺ and a 60ᚠminute wait spans four buckets.
Budget left in a bucket does not carry into the next. The default
per bucketᚹ
| Job | Count | Out tokens (actualᚺ not `max_tokens`) |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Strategic decisions | ≤ 2 | ≤ 500 |
| NPC↔NPC exchanges | ≤ 2 (≤ 6 calls) | ≤ 900 |
| Reflection | ≤ 1 | ≤ 150 |
Configurable in `content/tuning.yaml` per hardware profile (`min`ᚺ
`rec`ᚺ `dev`). Followᚠthrough steps that need no LLM call (§3.1)
are free.
### 8.2 Speculative preᚠcomputation
As soon as a tick resolvesᚺ the runtime **speculatively runs
cognition for the next ticks** against the current state while the
player reads and types. When the player commits an actionᚹ
ᚠ A speculative job is built for the specific tick it would commit
atᚹ its `KnowledgeView`ᚺ clock includedᚺ is the view as of that
tick's startᚺ as far as the current state predicts. At commitᚺ the
real view for that tick is built and hashed. If the hash matchesᚺ
the result is **committed** asᚠisᚺ and the prompt it came from is
byteᚠidentical to the one replay will rebuildᚺ so the cassette
lookup hits.
ᚠ Jobs invalidated by the player's action (the player walked into
the roomᚺ said something to them) are reᚠqueued at high priority.
If they don't finish within the `commit_cap` (default 4 s)ᚺ the NPC
**falls back** to routine.
The NPC the player is confronting must not be the one that falls
back. Two rules prevent itᚹ
ᚠ **Arrival speculation.** For each NPC in a room the player can
reach in one moveᚺ the runtime also speculates that NPC's decision
with a ᛒthe player walks inᛒ trigger. This runs at P2ᚺ after the
normal speculative jobs. When the player does walk inᚺ that result
is committed only if the real view's hash equals the speculated one
(which assumed the arrival). Otherwise the job is reᚠqueued like
any other.
ᚠ **Arrival speculation.** For each NPC in a room the player can
reach in one moveᚺ the runtime also speculates that NPC's decision
with a ᛒthe player walks inᛒ trigger. This runs at P2ᚺ after the
normal speculative jobs. When the player does walk inᚺ that result
is committed only if the real view's hash equals the speculated one
(which assumed the arrival). Otherwise the job is reᚠqueued like
any other.
ᚠ **Coᚠlocated cap.** A reᚠqueued job for an NPC in the player's
room gets `latency.colocated_commit_cap_s` (8) instead of
`commit_cap_s`. It does not apply to the player's conversation
partnerᚺ who makes no strategic decisions while the conversation is
open (§6). The scene transition and the NPC's idle animation cover
the extra seconds.
### 8.3 Gateway priority classes
`P0` player conversation · `P1` cognition blocking a committed tick
· `P2` speculative cognition · `P3` reflection / lazy prose /
debrief preᚠrendering. llamaᚠserver runs with `ᚠᚠparallel 2`. Slot
0 is reserved for P0 to avoid headᚠofᚠline blocking.
### 8.4 Fallbacks (never blockᚺ never crash)
| Failure | Fallback |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Timeout | Stay on routine; log `cognition_skipped` |
| Schemaᚠvalid but semantically invalid (unknown optionᚺ bad
entity) | One **repair retry** with the validation error appended;
then routine |
| Player conversation timeout | NPC says one of its inᚠcharacter
stall lines (§6) and the call continues |
| Local model not loaded / crashed | Backend restarts llamaᚠserver;
the UI shows a diegetic ᛒSYSTEM RESYNCᛒ overlay |
| Remote provider error | The same routine fallback. The UI shows
ᛒUPLINK LOSTᛒ. The run does not switch to a local model midᚠway |
### 8.5 Many actors on one local model
One model is loaded once. ᛒSimultaneousᛒ NPCs come from four
propertiesᚺ in order of importance.
**1. Simultaneity is a simulation propertyᚺ not an inference
property.** Within a tickᚺ every actor decides against the same
startᚠofᚠtick `KnowledgeView`. Proposals are collectedᚺ then
resolved together in the fixed order (docs/02 §6ᚺ docs/04 §11). Each
decision depends only on that viewᚺ so it does not matter whether
the calls ran in parallelᚺ in sequenceᚺ or a minute early during
speculation. The result is identicalᚺ and the cassette replays it.
The model only has to finish every due decision **before the tick
commits**ᚺ not at the same moment.
**2. Most actors make no model call in most ticks.** Reactive and
routine behaviour is rules. A strategic call happens only when
salience crosses the threshold (§3)ᚺ and the §8.1 budget caps itᚹ at
most 2 strategic decisions per 15ᚠminute bucket across the whole
cast. During a long waitᚺ S11 (docs/06) gives NPCs in the rooms the
player is watching a priority bonusᚺ so the decisions that do get
made are the ones on screen. The Storyteller makes no callsᚺ and
meeting votes make one only for an NPC whose intention names the
nominee or nominator (docs/06ᚺ docs/04 §7.2). Six NPCs usually means
one or two calls per player actionᚺ not six.
**2. Most actors make no model call in most ticks.** Reactive and
routine behaviour is rules. A strategic call happens only when
salience crosses the threshold (§3)ᚺ and the §8.1 budget caps itᚹ at
most 2 strategic decisions per 15ᚠminute bucket across the whole
cast. During a long waitᚺ S11 (docs/06) gives NPCs in the rooms the
player is watching a priority bonusᚺ so the decisions that do get
made are the ones on screen. The Storyteller makes no callsᚺ and
meeting votes make one only for an NPC whose intention names the
nominee or nominator (docs/06ᚺ docs/04 §7.2). Six NPCs usually means
one or two calls per player actionᚺ not six.
**3. One model can decode several requests at once.** `llamaᚠserver
ᚠᚠparallel N` runs N slots against one copy of the weightsᚺ with
continuous batching. Local decoding is limited by memory bandwidthᚺ
so decoding 2–3 sequences together costs little more per step than
decoding one. Planning guessᚹ about 1.6–2.5× the aggregate tokens
per secondᚺ to be measured in M6. The costsᚹ
ᚠ `ctx` is split across the slotsᚺ so each slot gets `ctx / N`;
ᚠ KV cache memory grows with `N × ctx`;
ᚠ each stream gets somewhat slower.
Slot 0 stays reserved for the player's conversation. The tier table
in §9 sets Nᚺ and M6 decides whether `min` can afford 3 slots (1 for
the playerᚺ 2 for NPCs). With a remote providerᚺ N is effectively
the provider's concurrency limit (`remote_concurrency`ᚺ default 4).
**4. The player's own thinking time is the main cover.** A player
spends 30–60 s readingᚺ deciding and typing per action (§8.1).
Speculative cognition (§8.2) fills that time. Costᚠ0 actions
(reading a dossierᚺ switching a feedᚺ reading logs already pulled)
do not advance the clockᚺ so the GPU keeps working while the player
reads. Masking only has to hide what's left over.
**Masking that is part of the fiction.** None of these is a loading
screen. Each is something the player would do or watch anywayᚺ and
each one ends as soon as the work is doneᚹ
| Moment | Cover | Typical slack |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Run start | Briefing cinematic and sealed orders while generation
and the first speculative cognition run | 30–90 s |
| Moving to a scene | Fixedᚠcamera transitionᚺ a corridor shotᚺ the
door cycle | 2–4 s |
| Committing an action | The timeᚠlapse (docs/01 §4ᚺ docs/07 §5.5)
| 1–3 s |
| Long wait (`monitor_feeds` 30–60 min) | The watched feeds play as
fastᚠforward footage. Playback runs as fast as ticks resolveᚺ with
a floor of 0.4 s and a ceiling of 2.5 s per tick | up to about 30 s
per hour |
| Conversation | Tokens stream as they decode (`dialogue.token`).
The partner's portrait reacts first. The voice sheet's stall line
covers a slow first token (§8.4) | first token ≤ 2.5 s |
| Calling a meeting | 15 gameᚠminutes of assembly. Attendees walk
to the mess on the feeds while their votes and lines are prepared |
5–10 s |
| Debrief | The ᛒdecryptingᛒ reveal per section (docs/06 B3) |
progressive |
**Rules for long advances.** A multiᚠtick advance pipelines its
work. While tick *n* plays backᚺ cognition for tick *n+1* runs. Each
tick's P1 work is still capped by `commit_cap`. The whole advance
also has a wallᚠclock capᚺ `advance_wall_cap_s` (default 25 s for
60 gameᚠminutes). Once that is spentᚺ the remaining due jobs in the
advance go to routineᚺ and each is logged `fallbackᚹ advance_cap`. A
long wait therefore never stalls. It just has fewer considered NPC
movesᚺ and the Storyteller's S11 priority decides which NPCs get the
remaining calls.
**What is not possible locallyᚹ** truly concurrent reasoning for all
six NPCs on every tick at the 12 GB floor. The design does not need
it. If evals show the player regularly waiting past these capsᚺ the
fix is in this orderᚹ
1. Lower the strategic budget.
2. Raise the salience threshold.
3. Shorten the output schemas (fewer or shorter fields)ᚺ then lower
`max_tokens` to the new worst case. Never set `max_tokens` below the
schema's worst case.
4. Only thenᚺ require more hardware.
## 9. Model profiles
`llm/profiles.yaml` maps logical roles to models and samplingᚹ
The allowlist of packaged GGUFs is `models/manifest.json` (docs/09
§8)ᚺ the single source for fileᚺ sha256ᚺ label and `min_vram_gb`.
`profiles.yaml` does not repeat it.
```yaml
profilesᚹ # sampling; every role uses the
run's selected model
talkerᚹ ᚦ temperatureᚹ 0.8ᚺ top_pᚹ 0.95ᚺ repeat_penaltyᚹ 1.1ᚺ
max_tokensᚹ 600 ᚱ # also PleaTurn
strategistᚹ ᚦ temperatureᚹ 0.7ᚺ max_tokensᚹ 500 ᚱ
scriptwriterᚹᚦ temperatureᚹ 0.9ᚺ repeat_penaltyᚹ 1.1ᚺ max_tokensᚹ
400 ᚱ
reflectorᚹ ᚦ temperatureᚹ 0.5ᚺ max_tokensᚹ 320 ᚱ
interpreterᚹ ᚦ temperatureᚹ 0.2ᚺ max_tokensᚹ 400 ᚱ
negotiatorᚹ ᚦ temperatureᚹ 0.7ᚺ max_tokensᚹ 250 ᚱ #
ConversationIntent and ExchangeResponse
hardwareᚹ # ctx and parallel for local
runs; does not select a file
minᚹ ᚦ ctxᚹ 8192ᚺ parallelᚹ 2 ᚱ
recᚹ ᚦ ctxᚹ 8192ᚺ parallelᚹ 2 ᚱ
devᚹ ᚦ ctxᚹ 16384ᚺ parallelᚹ 4 ᚱ
```
A perᚠmodel block may override a profile temperature. It may not
replace the prompt body. Remote runs use the same profiles and the
same schemas; the player supplies `base_url`ᚺ `model` name and key
(Dᚠ27).
Choose packaged files with the eval harness before a release (docs/
09 §6). Each file's licence must allow commercial redistributionᚺ
and at least one file must fit in 12 GB beside the client. Dev
builds may pass `ᚠᚠdev ᚠᚠmodel <candidate>` to compare a file that
is not in the allowlist. Release builds ignore that flag.
Choose packaged files with the eval harness before a release (docs/
09 §6). Each file's licence must allow commercial redistributionᚺ
and at least one file must fit in 12 GB beside the client. Dev
builds may pass `ᚠᚠdev ᚠᚠmodel <candidate>` to compare a file that
is not in the allowlist. Release builds ignore that flag.
### 9.1 Prompt text
Prompt wording is contentᚺ tuned per release. Each profile has one
fileᚺ `content/prompts/<profile>.yaml`ᚹ
```yaml
profileᚹ strategist
schemaᚹ StrategicDecision # output model nameᚺ checked at
load
systemᚹ |
You are playing one crew member at a 1987 Antarctic research
station. ...
sectionsᚹ ᚲpersonaᚺ goalsᚺ stateᚺ beliefsᚺ memoryᚺ socialᚺ
intentionᚺ triggerᚺ optionsᚷ
headersᚹ ᚦ personaᚹ ᛒᚲPERSONAᚷᛒᚺ stateᚹ ᛒᚲSTATEᚷᛒᚺ beliefsᚹ
ᛒᚲBELIEFSᚷᛒᚺ ... ᚱ
taskᚹ |
Choose as ᚦnameᚱ would. You are not a hero; act in your own
interest as your personality dictates.
```
`llm/prompts.py` loads these into `PromptTemplate` models. `agents/
prompts.py` renders each section from the `KnowledgeView`ᚺ then
joins them in the listed order. Only `ᚦnameᚱ`ᚠstyle fields from the
view are substitutedᚺ using `str.format_map` on a model dump. Python
code holds no prompt prose. A prompt change alters the request hashᚺ
so cassettes are reᚠrecorded with it.
## 10. Persona content format (example)
```yaml
idᚹ charᚹbrandt
nameᚹ Dr. Felix Brandt
public_roleᚹ Station Medic
age_bandᚹ 50s
voiceᚹ >
Warmᚺ unhurriedᚺ uses first names and gentle humour. Deflects
with concern for others.
Never swears.
voice_tagsᚹ ᚲwarmᚺ unhurriedᚺ deflectsᚠwithᚠconcernᚷ # the three
repeated in the talker's ᚲTASKᚷ
catchphrasesᚹ ᚲᛒLet's not get ahead of ourselves.ᛒᚷ # held back
for 8 lines after each use
example_linesᚹ # 4–6; one
rotates into ᚲTASKᚷ
ᚠ ᛒJuneᚺ sit down a minute. You look like you haven't slept.ᛒ
ᚠ ᛒI'd rather not guess about people. Guessing gets people hurt.ᛒ
ᚠ ᛒHm. That's not quite how I remember it.ᛒ
ᚠ ᛒIf you're asking whether I'm worriedᚺ yes. Not about you.ᛒ
stall_linesᚹ ᚲᛒHm. Give me a second.ᛒᚺ ᛒLet me think about how to
put this.ᛒᚺ ᛒThat's... a fair question.ᛒᚷ
exit_linesᚹ ᚲᛒI think we're done here. I have patients.ᛒᚺ ᛒLet's
pick this up laterᚺ shall we?ᛒᚷ
deflect_linesᚹ ᚲᛒAnyway. That's not what matters right now.ᛒᚺ ᛒLet's
leave thatᚺ shall we?ᛒᚷ # end a line the secret guard cut
meeting_linesᚹ # templated
meeting speechᚺ by the vote formula's main reason
beliefᚹ ᚲᛒI've seen enough. I think it was ᚦnomineeᚱ.ᛒᚷ
debtᚹ ᚲᛒI gave my word. I'm voting with ᚦnominatorᚱ.ᛒᚷ
dislikeᚹ ᚲᛒI don't trust ᚦnomineeᚱᚺ and I won't pretend I do.ᛒᚷ
objectiveᚹ ᚲᛒThis is best for the station.ᛒᚷ
defenceᚹ ᚲᛒI was in the medbay. Check the door log.ᛒᚷ
idle_variantsᚹ ᚲpaceᚺ seek_companyᚺ stay_in_cabinᚷ # §10
routine
traitsᚹ ᚦ cautionᚹ 0.6ᚺ ambitionᚹ 0.4ᚺ empathyᚹ 0.7ᚺ loyaltyᚹ 0.5ᚺ
credulityᚹ 0.3ᚺ
perceptivenessᚹ 0.8ᚺ assertivenessᚹ 0.4ᚺ volatilityᚹ 0.2ᚺ
vindictivenessᚹ 0.3ᚺ honestyᚹ 0.4 ᚱ
portrait_setᚹ brandt_v1 # 6 expressions
voice_idᚹ brandt # TTS seam
routineᚹ ᚲ ᚦfromᚹ ᛒ07ᚹ00ᛒᚺ toᚹ ᛒ12ᚹ00ᛒᚺ locᚹ ᛒlocᚹmedbayᛒᚱᚺ ᚦfromᚹ
ᛒ12ᚹ00ᛒᚺ toᚹ ᛒ12ᚹ45ᛒᚺ locᚹ ᛒlocᚹmessᛒᚱ ᚷ
skillsᚹ ᚦ medicalᚹ 3ᚺ technicalᚹ 1ᚺ persuasionᚹ 3ᚺ stealthᚹ 1 ᚱ
seat_orderᚹ 4
item_limitᚹ 3
abilitiesᚹ # docs/04 §4.1
ᚠ ᚦ ability_idᚹ medical_scanᚺ usesᚹ null ᚱ
ᚠ ᚦ ability_idᚹ sedateᚺ usesᚹ null ᚱ # limited by sedative
itemsᚺ not uses
ᚠ ᚦ ability_idᚹ stabiliseᚺ usesᚹ null ᚱ
starting_itemsᚹ ᚲᚷ
```
**Routine** is the fallback behaviour. If the actor is not at the
scheduled locationᚺ it proposes `move` along the shortest pathᚺ
using breadthᚠfirst search over `adjacent` and skipping doors it
believes it cannot open. If no path existsᚺ it picks the nearest
reachable location from its schedule instead (the doorᚠblocked
reactive rule handles the complaintᚺ §2). Once thereᚺ it proposes
an idle activity (no state changeᚺ cost 5) so it shows on feeds.
The idle activity is `work` on a normal day. Today is not a normal
dayᚺ so when stress is above `stress.anxious_above` or the actor has
an intentionᚺ routine picks from the persona's `idle_variants` by
its traitsᚺ at no model costᚹ
ᚠ `pace` (volatility)ᚹ walks between its room and the adjacent one;
ᚠ `seek_company`ᚹ moves to the room of the actor it has the highest
affinity for;
ᚠ `stay_in_cabin` (caution)ᚹ goes to its quarters and stays;
ᚠ `avoid`ᚹ keeps out of rooms holding someone it fears or has
accused.
Personality and tension then show on the camera feeds even when
nobody is making a strategic call.
Personality and tension then show on the camera feeds even when
nobody is making a strategic call.
Rolesᚺ secrets and objectives are **not** in the persona file; they
are dealt by the scenario generator (docs/05).
