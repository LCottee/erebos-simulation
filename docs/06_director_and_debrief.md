# 06 — The Storyteller and the Debrief
## Part A — The Storyteller
In Blood on the Clocktower the Storyteller is not neutralᚹ their job
is that everyone has a good gameᚺ and the rules give them discretion
to make that happen. Our Storyteller has the same jobᚺ with one
difference a human table cannot haveᚹ **only the player's experience
counts.** NPCs are not people with a right to a fair game. They can
be handicappedᚺ slowedᚺ made clumsy and steered toward the playerᚺ
as long as the result still feels like their own choice and the
debrief can explain it.
The Storyteller is deterministic code (`director/`). It uses the
`director` RNG streamᚺ and every decision is a logged `director.*`
event with a reason. It never calls the model.
### A1. The two lines it does not cross
1. **Truth is not edited after the fact.** No fact is created except
through scenario generationᚺ a preᚠgenerated deck cardᚺ or an
executed primitive. A belief may be shifted only by the routes
belowᚺ never written directly. The culprit is fixed at generation.
The Storyteller never makes ᛒwhoever the player accusesᛒ turn out to
be guilty.
2. **The player is not cheated.** The player's own systems never
show something false unless an inᚠworld actor forged it. The player
is never killed or detained without a perceivable warning first. The
player can still lose.
Everything else is allowed if it serves the player.
### A2. Powers
| Id | Power | What it concretely does |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **S1** | Spotlight scheduling | When an NPC chooses a dramatic
primitive (`kill`ᚺ `incapacitate`ᚺ `plant_item`ᚺ `forge_log`ᚺ
`assume_command`ᚺ `steal_from`ᚺ `expose`)ᚺ the Storyteller may hold
it for up to `storyteller.max_hold_ticks` (2) ticks while the player
has no channel on it. ᛒChannelᛒ means the player is in that roomᚺ is
watching that room's online cameraᚺ or has audio on it. While the
player is in a conversationᚺ only the conversation's room countsᚹ
feeds left running on the wall are not being watched. Not everything
waits for the player. A dramatic proposal is not held with
probability `storyteller.s1_skip_p` (0.25ᚺ `director` stream)ᚺ and
at most `storyteller.s1_holds_per_hour` (3) holds start in any 60
gameᚠminutes. Some schemes still happen offᚠscreen and surface in
the debrief. Each tick the held proposal is revalidated and
reᚠproposed. It executes as soon as the player has a camera or
audio channelᚺ or when the holds run out. If the player has a
channel because they walked into the roomᚺ the NPC now has a witness
standing thereᚹ the proposal is reᚠscored with the current witness
risk (docs/03 §4.1)ᚺ and if it is no longer the NPC's top option the
hold ends without executing and the NPC gets a followᚠthrough step
(docs/03 §3.1). Nobody plants a glove with the player watching from
a metre away. Routine pathfinding for NPCs with a dramatic intention
waits for the player. A dramatic proposal is not held with
probability `storyteller.s1_skip_p` (0.25ᚺ `director` stream)ᚺ and
at most `storyteller.s1_holds_per_hour` (3) holds start in any 60
gameᚠminutes. Some schemes still happen offᚠscreen and surface in
the debrief. Each tick the held proposal is revalidated and
reᚠproposed. It executes as soon as the player has a camera or
audio channelᚺ or when the holds run out. If the player has a
channel because they walked into the roomᚺ the NPC now has a witness
standing thereᚹ the proposal is reᚠscored with the current witness
risk (docs/03 §4.1)ᚺ and if it is no longer the NPC's top option the
hold ends without executing and the NPC gets a followᚠthrough step
(docs/03 §3.1). Nobody plants a glove with the player watching from
a metre away. Routine pathfinding for NPCs with a dramatic intention
prefers routes through rooms with live camerasᚺ as a tieᚠbreak
between equally short routesᚺ with weight
`storyteller.camera_route_bonus × (1 − caution)`. The bonus is off
for a camera the NPC knows is live and that its intention would not
want seenᚺ so a careful schemer is not marched past the lens. The
hold itself never cancels an action |
| **S2** | Player gravity | Adds a utility bonus to legal options
that involve the player (approachᚺ offerᚺ threatenᚺ ask for helpᚺ
frameᚺ recruit). At most `storyteller.gravity_max_npcs` (2) NPCs get
the high weight at once (§A5 rule 1)ᚺ so the player is not mobbed.
Gravity never applies to an aggressionᚠtagged option against the
player from an NPC not in `player_warned_by`ᚹ the Storyteller can
bring people to the playerᚺ not make them attack unannounced. While
the player is detainedᚺ gravity targets `converse` options toward
the player in `locᚹisolation`ᚺ so visitors come |
| **S3** | Opportunity cards | A preᚠgeneratedᚺ truthᚠconsistent
deck aimed at the playerᚹ a dropped keycardᚺ a halfᚠburned noteᚺ an
argument through a ventᚺ a misfiled log. Each card names the actor
and cause that make it true. Dealt when the player stagnatesᚺ drawn
at random (§A5 rule 2) so the same card does not open every run
(there is no memory across runsᚺ Dᚠ21) |
| **S4** | NPC competence cap | NPC `search` rolls take
`rolls.npc_search_penalty` (docs/04 §16). NPC `is_culprit_of`
beliefs **about the true culprit** are capped at
`storyteller.npc_culprit_cap` (0.75) until the player has at least
one evidence item implicating the culprit
(`DirectorInputs.player_evidence_for`)ᚺ or `storyteller.cap_lifts_t`
(840ᚺ 14ᚹ00) passes. Beliefs about innocent people are never cappedᚺ
so NPCs can still be wrong at full confidence. The belief step
enforces the cap as a clamp on every route that raises the beliefᚹ
inferenceᚺ hearsay and LLM inference (docs/02 §2.4). The one
exception is a `guilty` verdict passed in a meetingᚺ which still
applies its docs/04 §7.1 effect. The cap sits below
`meeting.nominate_guilty_threshold`ᚺ so on its own it would stop
every guilty nomination of the culprit; insteadᚺ a capped belief
counts as reaching that threshold at a meeting the player attends
and never at one the player misses (docs/04 §7.2). NPCs cannot solve
the mystery without the player |
| **S5** | Leaky schemers | NPC covert primitives add
`rolls.npc_trace_bonus` to their trace roll. An NPC lying to the
player has a tell chanceᚺ `rolls.npc_lie_tell`ᚺ that shows on the
portrait (docs/04 §16). A confabulated statement (docs/03 §6.1)
shows no tell. Nervous NPCs also show false tells on true
statementsᚺ and a repeated lie gets harder to spot (docs/04 §16)ᚺ
so the tell is a hintᚺ not a lie detector. NPC listeners get no such
tell from the player |
| **S6** | Telegraph and reaction | Before any `kill`ᚺ
`incapacitate`ᚺ `restrain` or `detain` that targets the playerᚹ (a)
the `player_warned` check must pass (docs/04 §16)ᚺ and (b) the tick
pauses and the player gets one reactionᚹ fleeᚺ resistᚺ call for help
or pleadᚺ resolved by the table in docs/04 §16. No such action
against the player is legal before 10ᚹ00. After a failed or pleaded
attack the attacker is on cooldown (docs/04 §16). Detention and
incapacitation do not end the run (docs/04 §7.3) |
| **S6** | Telegraph and reaction | Before any `kill`ᚺ
`incapacitate`ᚺ `restrain` or `detain` that targets the playerᚹ (a)
the `player_warned` check must pass (docs/04 §16)ᚺ and (b) the tick
pauses and the player gets one reactionᚹ fleeᚺ resistᚺ call for help
or pleadᚺ resolved by the table in docs/04 §16. No such action
against the player is legal before 10ᚹ00. After a failed or pleaded
attack the attacker is on cooldown (docs/04 §16). Detention and
incapacitation do not end the run (docs/04 §7.3) |
| **S7** | Asymmetric impairment | Impaired NPCs receive false
readings and are not told (docs/04 §12). An impaired player is toldᚺ
and readings are marked UNRELIABLE |
| **S8** | Climax guarantee | At `deadline_t −
storyteller.boarding_meeting_lead_min` (60ᚺ so 17ᚹ00 unless a storm
moved the landing) the boarding meeting firesᚹ the commander reads
the manifest and the room may nominate `strike_seat`. If no one
holds commandᚺ the manifest goes to a vote |
| **S9** | Acts | Act 1 (06ᚹ00–10ᚹ00) hooksᚹ at least one accusation
and one NPC approaching the player. Act 2 (10ᚹ00–15ᚹ00) escalatesᚹ a
crisis card or a broken commitment. Act 3 (15ᚹ00–deadline) pays off.
Act targets change S2 weights and which deck cards may fire |
| **S10** | A live goal | If the player's core objective becomes
impossible more than `storyteller.live_goal_lead_min` (180) before
the deadlineᚺ deal a situational objective that uses where they are
now (`clear_name`ᚺ `revenge_on(x)`ᚺ `get_seat`ᚺ `expose(x)`). The
player always has something to play for. Separatelyᚺ when the player
becomes `suspect`ᚺ `guilty` or detained and does not already hold
`clear_name`ᚺ it is dealt as a secondary objective. NPCs get the
same treatmentᚹ an adrift NPC (§A5 rule 6) is dealt one from
`content/storyteller/situational_for_npc.yaml`ᚺ or goes back to
routine if none fitsᚺ so it does not drift after the player for the
rest of the day |
| **S11** | Cognition priority | Choose which NPC gets the next
strategic call when the budget is short (§A5) |
### A3. Event deck
Each scenario and each anomaly module contributes cards. Cards are
**sampled at generation** into `DeckState.drawn`ᚺ so truth includes
ᛒa storm arrives between 10ᚹ00 and 15ᚹ00ᛒ. Only drawn cards can
fire. The Storyteller chooses the firing moment inside the window.
```yaml
ᚠ idᚹ deckᚹaircraft_approach # the relief aircraft radios
in; without it nobody lands
before_deadline_minᚹ storyteller.aircraft_call_lead_min # 30
criticalᚹ true
requiresᚹ ᚦ allᚹ ᚲ ᚦ predᚹ flagᚺ flagᚹ radio_upᚺ valueᚹ true ᚱ ᚷ
ᚱ
effectsᚹ
ᚠ ᚦ effectᚹ radio_incomingᚺ partyᚹ aircraftᚺ script_idᚹ
aircraft_approach ᚱ
ᚠ idᚹ deckᚹstorm_front
windowᚹ ᚲᛒ10ᚹ00ᛒᚺ ᛒ15ᚹ00ᛒᚷ
triggerᚹ ᚦ min_quiet_minutesᚹ 45 ᚱ
effectsᚹ
ᚠ ᚦ effectᚹ set_flagᚺ flagᚹ outdoor_visibilityᚺ valueᚹ low ᚱ
ᚠ ᚦ effectᚹ deadline_shiftᚺ minutesᚹ 90ᚺ chanceᚹ
storm_deadline_shift ᚱ # tuning.rolls key
observableᚹ ᚲ weather_bulletin ᚷ
ᚠ idᚹ deckᚹpower_brownout
windowᚹ ᚲᛒ09ᚹ00ᛒᚺ ᛒ16ᚹ00ᛒᚷ
triggerᚹ ᚦ tension_belowᚹ 0.3 ᚱ
effectsᚹ
ᚠ ᚦ effectᚹ set_flagᚺ flagᚹ powerᚺ valueᚹ brownoutᚺ for_minᚹ 15
ᚱ
ᚠ idᚹ deckᚹhq_radio_call
windowᚹ ᚲᛒ11ᚹ30ᛒᚺ ᛒ13ᚹ00ᛒᚷ
effectsᚹ
ᚠ ᚦ effectᚹ radio_incomingᚺ partyᚹ hqᚺ script_idᚹ hq_call_1 ᚱ
ᚠ idᚹ oppᚹdropped_keycard # S3
audienceᚹ player
kindᚹ dropped_item # S3 avoids repeating a kind
(§A5 rule 2)
windowᚹ ᚲᛒ08ᚹ00ᛒᚺ ᛒ15ᚹ00ᛒᚷ
triggerᚹ ᚦ player_stagnation_minᚹ 30 ᚱ
bindᚹ ᚦ actorᚹ ᚦ kindᚹ actorᚺ notᚹ player ᚱᚺ itemᚹ ᚦ kindᚹ itemᚺ
item_kindᚹ keycard ᚱ ᚱ
requiresᚹ
allᚹ
ᚠ ᚦ predᚹ holdsᚺ actorᚹ $actorᚺ itemᚹ $item ᚱ
ᚠ ᚦ predᚹ atᚺ actorᚹ $actorᚺ locationᚹ player_location ᚱ
effectsᚹ
ᚠ ᚦ effectᚹ drop_itemᚺ actorᚹ $actorᚺ itemᚹ $item ᚱ
ᚠ idᚹ deckᚹboarding_meeting # S8
before_deadline_minᚹ storyteller.boarding_meeting_lead_min # a
tuning keyᚺ not a second copy of 60; moves with the deadline
criticalᚹ true
effectsᚹ
ᚠ ᚦ effectᚹ meetingᚺ kindᚹ boarding ᚱ
```
An opportunity card's `requires` is checked against truth when it
would fire. If no actor fitsᚺ it does not fire. It never conjures an
item.
`DeckCard` fieldsᚹ
ᚠ `id`;
ᚠ `audience` (`all` or `player`);
ᚠ `kind` (opportunity cards onlyᚹ `dropped_item`ᚺ `overheard`ᚺ
`misfiled_log`ᚺ `note`);
ᚠ `window`ᚺ `at`ᚺ or `before_deadline_min` (minutesᚺ or the name of
a tuning key);
ᚠ `trigger`ᚹ `min_quiet_minutesᚹ n` holds while `stagnation ≥ n`;
`tension_belowᚹ x` holds while `tension < x`;
`player_stagnation_minᚹ n` holds while `player_stagnation ≥ n`
(opportunity cards onlyᚺ dealt by rule 2). No trigger means ᛒfire at
the drawn timeᛒ (below);
ᚠ `bind` (named params with a kind and filtersᚺ bound from truth
when the card would fire);
ᚠ `requires` (`ConditionNode` over the bound params);
ᚠ `effects` (a list of the effect names from docs/04 §5.0ᚺ plus the
deckᚠonly `meeting`ᚺ `radio_incoming`ᚺ `deadline_shift` and
`drop_item`);
ᚠ `observable` (log `text_key`s);
ᚠ `repeats`;
ᚠ `critical`.
The effect `drop_item` is `move_item` to the actor's location with
concealment 0ᚺ executed as that actor's event with `causes` pointing
at the card.
**When a drawn card fires.** Each tickᚺ step 8 checks every drawnᚺ
unfired card (not opportunity cardsᚺ which rule 2 deals)ᚹ
ᚠ a card with an `at` or `before_deadline_min` time fires at that
time;
ᚠ a card with a window and no trigger fires at its `fire_at` timeᚺ
drawn inside the window at generation (`DeckState.fire_at`);
ᚠ a card with a window and a trigger fires on the first tick inside
the window that its trigger holds and its `requires` passes;
ᚠ a triggered card whose trigger never held fires on the last tick
of its windowᚺ unless rule 4 is postponing itᚺ in which case it
lapses.
A card whose `requires` fails at its firing time does not fire. A
`critical` card that cannot fire is logged with the reason (for the
aircraftᚹ the radio is downᚺ so the run ends stranded at the
deadlineᚺ docs/01 §3).
### A4. Metrics (every tick)
```python
class StoryMetrics(BaseModel)ᚹ # computed by director.metrics
from DirectorInputs
tensionᚹ float # 0..1
player_contact_gapᚹ int # minutes since the player
perceived an NPC event that had an intent_id
# or targeted the player
(routine walking past a camera does not count)
player_stagnationᚹ int # minutes since the player
gained an evidence itemᚺ a secretᚺ or knowledge
# about the incident (incident
itemᚺ scene or window); reading a dull log does not reset it
stagnationᚹ int # minutes since any NPC action
other than move / work succeeded
spotlight_debtᚹ dictᚲActorIdᚺ intᚷ # minutes since the player
perceived this NPC act
actᚹ Literalᚲ1ᚺ 2ᚺ 3ᚷ
```
```
tension = w.threats (0.3) × min(1ᚺ inputs.open_threats /
storyteller.tension_norm (3))
+ w.hostile (0.2) × min(1ᚺ inputs.broken_commitments /
storyteller.tension_norm)
+ w.hostile (0.2) × min(1ᚺ inputs.broken_commitments /
storyteller.tension_norm)
+ w.stress (0.3) × inputs.mean_npc_stress
+ w.deadline (0.2) × (1 − minutes_to_deadline / (deadline_t
− rules.start_t))
```
`open_threats` counts open commitments that carry a threat (a demand
made with `threaten` or `blackmail`ᚺ docs/04 §6).
`broken_commitments` counts commitments broken in the last
`storyteller.open_thread_min` (60). `mean_npc_stress` is over free
NPCs.
Weights are under `storyteller.tension`. `act` is 1 before
`storyteller.act2_t` (600)ᚺ 2 before `storyteller.act3_t` (900)ᚺ
else 3.
### A5. Rules
The Storyteller has two entry pointsᚺ because S1 needs this tick's
proposals and everything else looks back at the finished tickᚹ
ᚠ `director.policy.pre_resolution(inputsᚺ tuningᚺ rng) ᚠ>
listᚲDirectiveᚷ` runs at tick step 4 (docs/02 §6). It returns only
`hold_action` directives (S1).
ᚠ `director.policy.post_tick(metricsᚺ inputsᚺ tuningᚺ rng) ᚠ>
listᚲDirectiveᚷ` runs at step 8 and applies these rules in order.
Every threshold is a `storyteller.*` keyᚹ
1. `player_contact_gap > contact_gap_min (30)` → `utility_terms`
with player gravity `gravity_high (0.4)` for the `gravity_max_npcs`
(2) NPCs with the highest `spotlight_debt` that are not already in
the player's room (`npc_locations`). Every other NPC gets
`gravity_base (0.15)`. NPCs with no open objective get no gravity.
The terms apply to `targets_player` and `visits_player` options and
last `gravity_term_min` (30).
2. `player_stagnation > stagnation_min (30)` → `deal_opportunity`
with an eligible S3 card (window openᚺ `requires` satisfiedᚺ not
yet dealt). Pick with the `director` streamᚺ weighting each card
`1 / (1 + uses)`ᚺ where `uses` counts cards of the same `kind`
already dealt this run. Because the pick is randomᚺ the first
opportunity differs from run to run.
3. Drawn deck cards fire by the rule in §A3 (`fire_card`).
`stagnation` and `tension` are what their triggers read.
4. `tension > high_tension (0.8)` for `high_tension_min (60)` →
postpone cards not marked `critical`.
5. An act target is unmet (`act_targets_unmet`) with
`act_warning_min (45)` left in the act → `utility_terms` act weight
`act_bonus (0.3)` on `meets_act_target` options for `act_term_min`
(30)ᚺ and `prioritise` the NPC with the most such options
(`act_option_counts`ᚺ ties by `seat_order`).
6. An adrift NPC (`npcs_adrift`ᚹ every open objective is failed or
already believed metᚺ or no legal option has gain above
`utility.none` for `npc_drift_min` (60)) →
`deal_situational_objective` for that NPC (S10)ᚺ at most one per NPC
per `npc_drift_min`.
**S11 cognition priority.** When more strategic jobs are due than
the budget allows (docs/03 §8.1)ᚺ run them in descending order ofᚹ
```
urgency + min(spotlight_debtᚺ storyteller.s11_debt_cap (120)) /
storyteller.s11_debt_scale (60) + trigger_salience
+ storyteller.s11_player_bonus (0.5) if the intention
targets the player
+ storyteller.s11_watched_bonus (0.5) if the NPC is in a
room the player has a channel on
urgency = storyteller.s11_urgent (2.0) for an urgent jobᚺ
storyteller.s11_followup (1.0) for a followᚠthrough jobᚺ else 0
```
The debt term is capped so an NPC that has been offᚠscreen all day
cannot outrank an accused one forever. `trigger_salience` is the
salience summed into the job when it was queued (docs/03 §3)ᚺ not
the NPC's running totalᚺ which was reset to 0. An NPC who was just
accused outranks one that has been quiet for an hour.
**S9 act targets** (`content/storyteller/acts.yaml`) are
`ConditionNode`s over the event logᚺ for example `ᚦ predᚹ
event_countᚺ typeᚹ speech.accuseᚺ at_leastᚹ 1 ᚱ`. Speech acts are
logged as `speech.<act>` events by the conversation rules (docs/03
§6). Add the predicates `event_count` and `npc_approached_player` to
the evaluator for this.
**S10.** If the player's core objective is `failed` more than
`storyteller.live_goal_lead_min` before the deadlineᚺ pick the first
template in `content/storyteller/situational_for_player.yaml` whose
condition holds. Add it as a `situational` objective via
`deal_situational_objective`. The objective card says ᛒNew ordersᛒ
inᚠfictionᚺ so it reads as a development rather than a consolation
prize.
### A5b. Models
```python
class HeldAction(BaseModel)ᚹ # core/models.py
proposalᚹ Proposal; holds_usedᚹ int # released when
holds_used reaches storyteller.max_hold_ticks
class DeckState(BaseModel)ᚹ # core/models.py; World.deck
drawnᚹ listᚲstrᚷ = ᚲᚷ # card ids sampled into this
run at generation; only these can fire
firedᚹ listᚲstrᚷ = ᚲᚷ
fire_atᚹ dictᚲstrᚺ intᚷ = ᚦᚱ # triggerᚠless window cardsᚹ
the time drawn at generation (§A3)
queuedᚹ listᚲstrᚷ = ᚲᚷ # to fire at the next tick's
step 2
dealtᚹ listᚲstrᚷ = ᚲᚷ # opportunity cards dealt
class ActiveTerm(BaseModel)ᚹ # core/models.py
actorᚹ ActorId; termᚹ UtilityTerm; until_tᚹ int
class DirectorState(BaseModel)ᚹ # core/models.py;
World.director; written by director_changedᚺ expired terms dropped
at clock_set
termsᚹ listᚲActiveTermᚷ = ᚲᚷ # utility_terms directives in
force; expire at until_t
priorityᚹ listᚲActorIdᚷ = ᚲᚷ # prioritise directives; an
entry is removed when its job runs
heldᚹ listᚲHeldActionᚷ = ᚲᚷ # S1
hold_startsᚹ listᚲintᚷ = ᚲᚷ # t of each S1 hold startedᚺ
for s1_holds_per_hour (older than 60 min dropped)
high_tension_since_tᚹ int | None = None
dealt_clear_nameᚹ bool = False
class DirectorInputs(BaseModel)ᚹ # built by runtime from
TruthViewᚺ never a World
tᚹ int
deadline_tᚹ int
culpritᚹ ActorId
player_locationᚹ LocationId
player_channelsᚹ listᚲLocationIdᚷ # rooms the player
is inᚺ watching or hearing
player_in_personᚹ listᚲLocationIdᚷ # the subset the
player is physically in
npc_locationsᚹ dictᚲActorIdᚺ LocationIdᚷ
pendingᚹ listᚲPendingInfoᚷ # this tick's
proposalsᚺ for S1
player_in_conversation_atᚹ LocationId | None
player_warned_byᚹ IdSet # actors whose
warning to the player is valid now (docs/04 §16 rule)
player_statusᚹ ActorStatus; player_suspicionᚹ SuspicionLevel
player_evidence_forᚹ dictᚲActorIdᚺ intᚷ # evidence items
the player holds or knowsᚺ per implicated actor
open_threadsᚹ listᚲActorIdᚷ # actors the player
interacted with in the last storyteller.open_thread_min (60)
npcs_adriftᚹ listᚲActorIdᚷ # §A5 rule 6
open_threatsᚹ int; broken_commitmentsᚹ int; mean_npc_stressᚹ
float
radio_upᚹ bool
eligible_cardsᚹ listᚲstrᚷ # drawnᚺ unfiredᚺ
window openᚺ requires passing now
act_targets_unmetᚹ listᚲstrᚷ # ids from content/
storyteller/acts.yaml for the current act
act_option_countsᚹ dictᚲActorIdᚺ intᚷ # legal options per
NPC that would meet an unmet act target
last_contact_tᚹ int; last_player_progress_tᚹ int;
last_npc_action_tᚹ int
last_seen_tᚹ dictᚲActorIdᚺ intᚷ # when the player
last perceived each NPC act
# the last_* times are derived by runtime.views from the event
log; they are not stored
deckᚹ DeckState
stateᚹ DirectorState
class PendingInfo(BaseModel)ᚹ
proposalᚹ Proposal; locationᚹ LocationId; dramaticᚹ bool
class Directive(BaseModel)ᚹ # one modelᚺ kindᚠdependent
fields
kindᚹ Literalᚲᛒfire_cardᛒᚺ ᛒdeal_opportunityᛒᚺ ᛒprioritiseᛒᚺ
ᛒhold_actionᛒᚺ
ᛒutility_termsᛒᚺ ᛒdeal_situational_objectiveᛒᚷ
card_idᚹ str | None = None
actorᚹ ActorId | None = None
proposal_idᚹ str | None = None
termsᚹ listᚲUtilityTermᚷ = ᚲᚷ
until_tᚹ int | None = None # utility_termsᚹ when they
expire
template_idᚹ str | None = None # deal_situational_objective;
`actor` says for whom (player or NPC)
reasonᚹ str # logged with the director.*
event
class UtilityTerm(BaseModel)ᚹ
applies_toᚹ Literalᚲᛒtargets_playerᛒᚺ ᛒmeets_act_targetᛒᚺ
ᛒvisits_playerᛒᚷ
# targets_playerᚹ ActionOption.targets_player; visits_playerᚹ a
move toward the player's location or a
# converse with the player; meets_act_targetᚹ the option's
advances match an unmet act target
bonusᚹ float
```
Every directive is applied as one `director_changed` event (docs/02
§4)ᚺ so replay rebuilds `DirectorState` exactly.
### A6. What the player sees of this
Nothing during the run. The debug trace shows every `director.*`
event. The debrief may include a shortᚺ optional ᛒStoryteller's
handᛒ section (off by default)ᚹ ᛒReyes's move was held 10 minutes so
you'd see it on CAMᚠ03.ᛒ
## Part B — The Debrief
### B1. Format
A **classified investigation report** viewed on the controlᚠroom
CRT after the runᚹ ᛒHTAS INTERNAL REVIEW — EREBUS INCIDENT 87ᚠ11 —
EYES ONLYᛒ. Sectionsᚹ
1. **Station Outcome** headlineᚹ one sentenceᚺ then who boardedᚺ who
stayedᚺ who was detainedᚺ where ERBᚠ7 ended up.
2. **The Truth of the Night**ᚹ what actually happened 00ᚹ00–06ᚹ00
(the incident template's script rendered as a timeline).
3. **Anomaly File**ᚹ the module's truth (e.g.ᚺ ᛒSubject SOL REYES —
SYNTHETICᚺ UNAWAREᛒ).
4. **Personnel Files**ᚹ for each characterᚺ original objectives →
outcome (✓/✗)ᚺ secrets (exposed or kept)ᚺ and a 2–3 sentence
ᛒassessmentᛒ of what they really did.
5. **Threads** (the heart)ᚹ the 3–6 most interesting causal chainsᚺ
each as a timeline card with scenes the player never saw (rendered
prose for key conversations)ᚺ linked event IDs and the agent's
private rationales (ᛒBrandtᚺ 09ᚹ12ᚹ *'If Mara looks at Juneᚺ she
won't look at me.'*ᛒ).
6. **You**ᚹ how the player influenced the simulationᚹ lies the
player told that were believedᚺ promises brokenᚺ who manipulated
the player and how (ᛒVahl's tip at 10ᚹ40 was designed to send you to
the Plant while she erased the logsᛒ). It closes with ᛒYour theory
vs the truthᛒᚹ the player's evidenceᚠboard strings and notes set
against what happened. In the prototype (`debrief/you.py`)ᚹ a player
lie counts as believed when a listener's belief reaches
`debrief.believed_at` (0.5); a manipulation is an NPC lie the player
acted on within `debrief.manipulation_window_min` (60)ᚺ meaning an
action whose targets or location name the claim's subject or object.
A board string is right when it joins the culprit and accompliceᚺ or
a secret's holder and the person the secret is about.
7. **Missed Evidence**ᚹ discoverable evidence paths the player never
followed (from the validator).
8. **Share card**ᚹ an autoᚠgenerated image (portrait collage +
headline + 3 ᛒtwistsᛒ) for screenshots and socials.
### B2. Thread extraction (deterministic)
Build the causal DAG from `Event.causes` and `intent_id`. Score
candidate threads (connected subgraphs rooted at an intention or a
betrayal)ᚹ
```
score = 2·(betrayal events) + 1.5·(false beliefs that changed an
outcome) + 1·(agent actions in the chain)
+ 1.5·(player affected but unaware) + 1·(objective outcome
changed) − 0.5·(length beyond 12 events)
```
**Candidates.**
1. Roots are events that resolved an objective
(`objective_changed`)ᚺ broke a commitmentᚺ changed suspicionᚺ
command or the manifestᚺ or killed or incapacitated someoneᚺ and
that have at least one cause. A candidate with fewer than
`debrief.min_thread_events` (3) events is dropped.
2. For each rootᚺ walk `causes` backwards breadthᚠfirstᚺ up to
`debrief.max_thread_events` (16) events.
3. Add the events that share the root actor's `intent_id`.
Score each candidate with the formula above (weights under
`debrief.score`). The terms countᚺ within the candidateᚹ
ᚠ **betrayal events**ᚹ `commitment_broken` eventsᚺ and actions
whose `utility_breakdown` has a `betrays_ally` trait term;
ᚠ **false beliefs that changed an outcome**ᚹ beliefs false in truth
that were the largest term of a voteᚺ or the `gain` driver of a
chosen actionᚺ in the thread. The prototype counts the vote halfᚹ a
yes vote whose largest term was `belief`ᚺ on a `suspect` or `guilty`
charge against an innocent or a `clear` charge on the culprit (the
charge comes from the meeting state before the vote). Agent actions
do not record a utility breakdown yetᚺ so the `gain` half is not
counted;
ᚠ **false beliefs that changed an outcome**ᚹ beliefs false in truth
that were the largest term of a voteᚺ or the `gain` driver of a
chosen actionᚺ in the thread. The prototype counts the vote halfᚹ a
yes vote whose largest term was `belief`ᚺ on a `suspect` or `guilty`
charge against an innocent or a `clear` charge on the culprit (the
charge comes from the meeting state before the vote). Agent actions
do not record a utility breakdown yetᚺ so the `gain` half is not
counted;
ᚠ **agent actions**ᚹ events with an `intent_id`;
ᚠ **player affected but unaware**ᚹ events whose params name the
player or the player's objective entities and that the player did
not perceive;
ᚠ **objective outcome changed**ᚹ `objective_changed` events.
**Selection.** Sort by score. Take a candidate if it shares less
than `debrief.max_overlap` (0.3) of its events with the threads
already chosen. Stop at 6ᚺ and keep at least 3 if that many exist.
The headline and the personnel assessments are first filled from
`content/debrief/templates.yaml`ᚺ keyed by outcome conditions. The
scriptwriter call only rewrites thread prose. For each threadᚺ the
selected eventsᚺ conversation records and rationales go to the
`thread_prose` profile (its own prompt; `scriptwriter` is the
NPCᚠexchange prompt)ᚺ which writes ~120–200 words of report prose.
The accepted range is `debrief.prose_words` (ᚲ80ᚺ 240ᚷ)ᚺ and no
name of a person outside the thread may appear. **Validation**ᚹ the
prose may only mention entities from the thread. Each sentence must
be traceableᚺ which is enforced by requiring the writer to emit
`ᚲevtᚹidᚷ` markers that are stripped for display and checked for
coverage. On a failure it gets one repair retry. If that fails tooᚺ
the thread is rendered from `content/debrief/templates.yaml` (one
line per event from its readable summary)ᚺ so the debrief never
shows broken or invented prose.
**Rationales are quoted only when they match the act.** A small
model's private intention can drift from what it actually chose. An
event's stored intention is quoted (ᛒBrandtᚺ 09ᚹ12ᚹ *'…'*ᛒ) only if
it names at least one entity in the event's params. Otherwise the
debrief gives the utility reason insteadᚺ from the largest term in
the event's `utility_breakdown` (ᛒBrandt took the keycard mainly
because it served his objective to keep his secretᛒ).
### B3. Preᚠrendering
The prototype starts the P3 pass when `run.ended` is sent. The
`threads` section is `readyᚹ false` until it finishesᚺ then
`debrief.section_ready` is sent. Prose is held in memoryᚺ so a
resumed ended run shows the template lines. Preᚠrendering during
play is not built yet. The design target follows.
The debrief threads are expensive. The P3 queue renders candidate
thread prose **during play** whenever there is idle GPU time
(threads are reᚠscored at the end; most top threads are already
rendered). The target is a debrief available ≤ 10 s after the run
ends on min specᚺ with progressive reveal (a diegetic ᛒdecrypting…ᛒ
animation per section) masking the rest.
### B4. Debug ᛒGod viewᛒ (dev builds only)
The same data powers a devᚠonly observer overlay in Unity and a web
trace viewer in the backend (`/v1/dev/trace`ᚺ a static page that
reads the dev JSON routes and may pass the token as `?token=`)ᚹ live
truthᚺ beliefs per NPCᚺ current intentionsᚺ the LLM call log with
prompts and outputs. Never compiled into release builds (`HA_DEV`
define + backend `ᚠᚠdev` flag).
