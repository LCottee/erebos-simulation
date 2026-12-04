# 04 — Actionsᚺ Rules and Objectives
Characters get agency the way boardᚠgame players doᚹ a hand of
concrete movesᚺ a few scarce powers only they holdᚺ public tracks
everyone can seeᚺ and a table where accusations are voted on.
Language sits on top. They talkᚺ lieᚺ bargain and threaten in free
textᚺ and the rules turn the parts that matter into state.
Inspirationsᚺ taken deliberatelyᚹ
| From | What we take |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Stationfall | Every character has printed abilitiesᚺ an item
limitᚺ and a public Innocent / Suspect / Guilty status. Compromising
secrets are physical cards you hold and spend. Revealing who you
really are unlocks a power |
| Blood on the Clocktower | Limitedᚠuse abilities (ᛒonce per
gameᛒ). One accusation per person per meetingᚺ a vote thresholdᚺ
one resolution per meeting. A fixed resolution order so protection
beats attack. Impaired characters receive false readings and are not
told. A Storyteller whose job is fun (docs/06) |
An action is a tool only when the simulation can sayᚺ in codeᚺ
which fields change. A coupᚺ a frameᚺ a rumour and a betrayal are
not tools. They are what it looks like afterwards.
## 1. What the model may output
| Output | Executed? | Example |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| An index into the legal action list | Yesᚺ by `sim.rules` | ᛒBᛒ
where B is `plant_item(gloveᚺ cold_store)` |
| Text fields that action declared | Stored on the event or the
created item | The words of a noteᚺ a PA lineᚺ a spoofed message |
| Dialogue and speech acts | The conversation rules write
assertionsᚺ commitments and belief updates | ᛒReyes was in the cold
storeᛒ |
| A meeting vote | Yesᚺ as a `vote` record | yes / no on a
nomination |
| A private **intention** | No. Shown back to that character next
turn | ᛒGet Quinlan to back meᚺ then take commandᛒ |
The model cannot invent a verb. If `assume_command` is not in the
list this turnᚺ the character cannot take command this turnᚺ
whatever the intention says. Free text never creates facts. ᛒI am
the commander nowᛒ changes nothing until `assume_command` succeeds.
## 2. The board
Everything below is state in `World`ᚺ and most of it is **public**ᚹ
printed on the station's security boardᚺ which the player sees in
the `PERSONNEL` and `ACCESS` apps (docs/08 `station_record` slice).
Public state is fair game for every prompt.
| Component | Public? | What it is |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Roomsᚺ doorsᚺ camerasᚺ consoles | Layout yes; door locks and
camera status only to those who can perceive them | docs/01 §5 |
| Items | No | Holderᚺ concealmentᚺ properties. Each character has
an **item limit** (default 3ᚺ Quinlan 4) |
| Character status | Yes | `free`ᚺ `restrained`ᚺ `incapacitated`ᚺ
`critical`ᚺ `detained`ᚺ `dead`ᚺ `departed`. Separatelyᚺ `busy` (has
an activity) and `impaired` (flag) |
| **Suspicion track** | Yes | Per characterᚹ `clear` → `suspect` →
`guilty` (§7) |
| **Command** | Yes | Who is commander (`CommandState.commander`)ᚺ
who is `backed_successor`ᚺ whether security assents to martial law |
| **Manifest** | Yes | Six seats on the 18ᚹ00 aircraft for seven
people. Held by the commander (§8) |
| **Leverage cards** | No | Proofᚠbacked knowledge of someone's
secretᚺ held by one character (§6) |
| **Favours** | Creditor and debtor know | One owed action (§6) |
| Ability uses left | Own only | Limited powers (§4) |
## 3. Turns and economy
There are no rounds. Each action costs gameᚠminutesᚺ and an actor
is `busy` until it completes. That is the action economyᚹ Brandt
spending 20 minutes searching the cold store cannot also be in the
mess defending himself.
Scarcity comes from three placesᚺ all concreteᚹ
ᚠ **Uses.** Strong abilities are countedᚹ `lockdown` 1 per run and
`veto` 1 per run (stationᚠwideᚺ on `CommandState`ᚺ whoever is
commander)ᚺ sedatives are items that get used up.
ᚠ **Cooldowns.** `call_meeting` has a 90ᚠminute stationᚠwide
cooldown. A character's own strategic decisions are capped (docs/03
§2).
ᚠ **Item limit.** You cannot carry everything. Hiding the sample
means choosing what else to drop.
## 4. Abilities
Every character has 2–4 abilities from their cardᚺ plus any granted
by the role or secret dealt this run. Abilities are ordinary
primitives whose preconditions name that characterᚺ role or item.
Each ability is defined once in `content/abilities.yaml`. Characterᚺ
role and secret files list the ability ids they grant.
### 4.1 Character cards (prototype cast)
| Character | Abilities | Uses |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **Vahl** (Director) | Starts as commanderᚺ so she holds the
commander powers (§9) until someone takes them. `audit_logs` | — |
| **Okafor** (Lead Scientist) | `analyse_sample` (Lab Bᚺ 20 minᚺ
true readout of a sample's properties including anomaly flags)ᚺ
`science_override` (open the cold store with no door log) | override
1 |
| **Quinlan** (Security) | `search_person` (needs consent unless the
target is `suspect` or worse; reveals what they carry and lets her
`take` it)ᚺ `restrain` aloneᚺ `guard`ᚺ `flag_suspect` (§7)ᚺ
`audit_logs`ᚺ starts holding `itemᚹsidearm` | flag 2ᚺ sidearm 3 |
| **Brandt** (Medic) | `medical_scan`ᚺ `sedate` (uses a sedative
item; medbay stocks 2)ᚺ `stabilise` (turns `critical` into
`incapacitated`) | sedatives 2 |
| **Reyes** (Engineer) | `pick_lock` at +2ᚺ `sabotage_power`ᚺ
`repair`ᚺ `jury_rig_camera` (physically kill a cameraᚺ no system
log)ᚺ holds `itemᚹsnowcat_keys` | juryᚠrig 2 |
| **Hale** (Junior Tech) | `eavesdrop` (receive the public record of
one conversation in an adjacent roomᚹ who spoke and what was saidᚺ
never who liedᚺ docs/03 §7)ᚺ passive `overlooked` (notice rolls
against her stealthy actions get −0.1ᚺ §16)ᚺ `read_research_logs` |
eavesdrop 3 |
| **Player** (Comms & Systems) | The terminal suiteᚹ camera controlᚺ
`review_recording`ᚺ `erase_footage`ᚺ `read_logs`ᚺ door controlᚺ
`send_message`ᚺ `public_statement`ᚺ `radio_contact`. Passive
`signal_ear` (only you hear the signal module). `bug_room` with one
spare mic | mic 1 |
### 4.2 Granted by role or secret
| Source | Grants |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Admin password (`secretᚹknows_password`ᚺ which may be dealt to the
player or to an NPC; nobody has it by default) | Admin login at any
terminalᚺ without the `systems` tagᚹ `forge_log`ᚺ `spoofed_from` on
`send_message`ᚺ logᚠfree `erase_footage` |
| Culprit role | Knows the hiding place (unless the incident step is
`rememberedᚹ false`ᚺ docs/05 §3); one extra concealment point when
hiding ERBᚠ7 |
| Syntheticᚺ aware | `cold_immunity` (outdoors without frostbite)ᚺ
`door_override` 1 per run |
| Exposed to the sample | `sense_sample`ᚹ once per
`anomaly.sense_sample_cooldown_min` (60)ᚺ learns which room ERBᚠ7
is in |
### 4.3 Reveal powers
Stationfall's best ideaᚹ hidden identity is power held in reserve.
`confess(secret)` is a public statement of your own secret. It sets
`secret_exposed`ᚺ can never be undoneᚺ and some secrets carry an
`on_reveal` abilityᚹ
| Secret | On reveal |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `Sᚠinformant` | `invoke_hq`ᚹ a scripted HQ radio order naming you
as acting commanderᚺ which sets `backed_successor = you` |
| `Sᚠwhistleblower` | `broadcast_leak`ᚹ one radio transmission to
the outside. Sets `flags.project_leaked`ᚺ which several objectives
read |
| `Sᚠsynthetic` (aware) | `door_override` is no longer limited |
| `Sᚠcopiedᚠdata` | `prove_falsification`ᚹ presenting the tape in a
meeting counts as evidence against Okafor's results |
## 5. Primitive catalogue
Costs are gameᚠminutes. ᛒWritesᛒ is the state the executor is
allowed to touch. Executors do not edit beliefsᚺ relationships or
objective status. Those move later in the tick through perceptionᚺ
the belief formula and the evaluator.
### 5.0 Action definition format
Every primitive is one file in `content/actions/<id>.yaml`ᚺ
validated by `ActionDef`. The tables in §5.1–5.3 summarise those
files. When a table and a file disagreeᚺ fix one in the same change.
```yaml
idᚹ plant_item
bandᚹ covert # resolution band (§11)ᚹ instant|
protection|movement|covert|aggression|information|social
cost_minᚹ 5
whoᚹ any # any | npc | player | ability |
commander | storyteller | system
# (ability = only actors whose card
lists it; storyteller and system defs are never offeredᚺ
# they exist so staged deck events and
anomaly tells get normal perception)
allowed_statusesᚹ ᚲfreeᚷ # docs/02 §1.1 ᛒWho can actᛒ
paramsᚹ
ᚠ ᚦ nameᚹ itemᚺ kindᚹ itemᚺ sourceᚹ own_inventory ᚱ
ᚠ ᚦ nameᚹ containerᚺ kindᚹ containerᚺ sourceᚹ containers_here ᚱ
preconditionsᚹ
ᚠ ᚦ checkᚹ can_act ᚱ # status in allowed_statuses and not
busy
ᚠ ᚦ checkᚹ holdsᚺ itemᚹ $item ᚱ
ᚠ ᚦ checkᚹ container_accessᚺ containerᚹ $container ᚱ
effectsᚹ
ᚠ ᚦ effectᚹ move_itemᚺ itemᚹ $itemᚺ toᚹ $containerᚺ concealmentᚹ
2 ᚱ
ᚠ ᚦ effectᚹ trace_rollᚺ chanceᚹ trace.plant_item ᚱ
perception_scopeᚹ local # local | station_audio | target | log
| none (Pᚠ15; target = only the targets perceiveᚺ on `told`)
stealthyᚹ true # sight needs a notice roll (§16)
dramaticᚹ true # Storyteller S1 may hold it
text_paramᚹ null # or ᚦ max_lengthᚹ 200 ᚱ
interruptible_byᚹ ᚲtrigger_alarmᚺ incoming_callᚺ ᛒ@station_audioᛒᚷ
# event types; ᛒ@station_audioᛒ = any stationᚠaudio event (alarmsᚺ
PA linesᚺ reel warnings)
interruptible_byᚹ ᚲtrigger_alarmᚺ incoming_callᚺ ᛒ@station_audioᛒᚷ
# event types; ᛒ@station_audioᛒ = any stationᚠaudio event (alarmsᚺ
PA linesᚺ reel warnings)
usesᚹ null # or ᚦ ability_idᚹ eavesdrop ᚱ — spends
one use of a card ability
utilityᚹ ᚦ advancesᚹ ᚲholdsᚺ atᚷᚺ riskᚹ 0.5ᚺ tagsᚹ ᚲcovertᚷᚺ
targets_player_ifᚹ ᚲcontainer_owner_is_playerᚷ ᚱ
labelᚹ ᛒPlant ᚦitemᚱ in ᚦcontainerᚱᛒ # option text for
prompts and affordances
partialᚹ none # none | proportionalᚹ what an
interrupted activity keeps (below)
animᚹ work # feed cue for the actor (docs/08 §8);
target_animᚹ die | lie_down | struggle cues each target
```
Optional fields that only some defs useᚹ
| Field | Meaning |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `cost_min` | An intᚺ `travel`ᚺ `window_rate` (review cost per
span of tape)ᚺ `paramᚹ<field>`ᚺ or any `<section>.<key>` tuning path
such as `rules.conversation_exchange_min` or `meeting.address_min` |
| `reactionᚹ true` | Passing validation against the player opens the
reaction window (§16) |
| `warnsᚹ threat \| accusation` | Perceiving this aimed at the
player records a warning (§16). Every `aggression`ᚠband def warns
as an attack |
| `target_trigger` | The urgent salience trigger a perceiving target
gets (docs/03 §3.1)ᚺ such as `threatened` or `accused_self` |
| `interpretedᚹ true` | Public speech whose claims come from the
interpreter call (docs/03)ᚺ not from the speaker's `claims` |
| `fulfilsᚹ ᚦkindᚺ bindᚱ` | Which accepted demand kind this def
carries outᚺ and how its params bind from the demand (docs/03 §6) |
| `paramsᚲᚷ.optional` | The param may be left unbound (for example
`react`'s flee `location`) |
| `ᚦ checkᚹ any_ofᚺ checksᚹ ᚲ...ᚷ ᚱ` | Passes if any listed check
passes; hidden if any of them is |
**Activities.** A def with `cost_min` above one tick is an activity.
`validate` runs and the cost is committed when it starts. Its
effects apply when `ends_t` arrivesᚺ after a second `validate`
against the state at that moment (the item may have gone). An
interrupted activity applies nothingᚺ unless the def says `partialᚹ
proportional`ᚹ then it applies its effects to the share of its
targets matching the elapsed timeᚺ in sorted id order (a search
interrupted halfway rolls for half the hidden items).
`utility.tags` feed the trait term in docs/03 §4.1. The closed listᚹ
`aggression`ᚺ `covert`ᚺ `helping`ᚺ `confront`ᚺ `command`ᚺ
`betrays_ally` (set at binding time when the option breaks the
actor's own open commitment or harms an ally)ᚺ `harms_wrongdoer`
(set when the target broke a commitment to the actor).
Field rulesᚹ
| Field | Values |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `paramsᚲᚷ.kind` | `actor`ᚺ `item`ᚺ `location`ᚺ `container`ᚺ
`door`ᚺ `camera`ᚺ `secret`ᚺ `leverage`ᚺ `demand`ᚺ `charge`ᚺ
`record` (a log record id or a recording event id)ᚺ `bool`ᚺ
`minutes`ᚺ `window` (binds `t_from` and `t_to`)ᚺ `text`ᚺ `choice`ᚺ
`ability` |
| `paramsᚲᚷ.source` | `own_inventory`ᚺ `items_here`ᚺ `actors_here`ᚺ
`actors_reachable`ᚺ `adjacent_locations`ᚺ `containers_here`ᚺ
`doors_here`ᚺ `cameras_all`ᚺ `own_secrets`ᚺ `own_leverage`ᚺ
`own_evidence` (items held plus log records and recordings the actor
has knowledge of)ᚺ `demand_menu`ᚺ `meeting_present`ᚺ
`meeting_present_any`ᚺ `locations_all`ᚺ `items_held_here` (items
carried by the target in the room)ᚺ `doors_all`ᚺ `fixed_list` (with
`options`) |
| `check` | Closed list in `sim/rules/checks.py`ᚺ registered with
`@register_check(nameᚺ hidden=False)`ᚹ `can_act`ᚺ `holds`ᚺ
`has_ability`ᚺ `target_holds`ᚺ `at_location`ᚺ `same_room`ᚺ
`adjacent`ᚺ `has_access`ᚺ `has_admin`ᚺ `skill_at_least`ᚺ
`has_tag_item`ᚺ `container_access`ᚺ `door_state`ᚺ `target_status`ᚺ
`target_not_helpless_player` (§5.1)ᚺ `commander_unable` (hidden)ᚺ
`is_commander`ᚺ `is_security`ᚺ `is_backed_successor`ᚺ
`command_field` (a `CommandState` field has a value)ᚺ
`on_manifest`ᚺ `seats_free`ᚺ `suspicion_is`ᚺ `in_meeting`ᚺ
`meeting_cooldown_clear`ᚺ `time_at_least`ᚺ `flag_is`ᚺ `uses_left`ᚺ
`not_guarded`ᚺ `no_cooldown` (attack cooldownsᚺ §16)ᚺ
`no_pick_retry` (§5.1)ᚺ `no_own_bug`ᚺ `lethal_gates` (§16)ᚺ
`player_warned` (§16)ᚺ `under_item_limit` |
| `effect` | Closed list in `sim/rules/effects.py`ᚺ registered with
`@register_effect(name)`ᚹ `move_actor`ᚺ `move_item`ᚺ
`destroy_item`ᚺ `create_item`ᚺ `add_item_property`ᚺ `set_status`ᚺ
`set_flag`ᚺ `set_door`ᚺ `pick_door`ᚺ `set_camera`ᚺ `break_camera`ᚺ
`set_access`ᚺ `set_suspicion`ᚺ `set_command`ᚺ `set_manifest`ᚺ
`expose_secret`ᚺ `append_order`ᚺ `append_message`ᚺ `append_log`ᚺ
`erase_log`ᚺ `erase_footage`ᚺ `open_meeting`ᚺ `trace_roll`ᚺ
`use_ability`ᚺ `start_activity`ᚺ `grant_knowledge` |
| custom | `executorᚹ assume_command` names a function registered
with `@register_executor`. Used for actions whose writes are not a
flat listᚹ `assume_command`ᚺ `nominate`ᚺ `vote`ᚺ `adjourn`ᚺ `veto`ᚺ
`blackmail`ᚺ `expose`ᚺ `call_in_favour`ᚺ `converse`ᚺ `say`ᚺ
`steal_from`ᚺ `incapacitate`ᚺ `kill`ᚺ `search`ᚺ `review_recording`ᚺ
`read_logs`ᚺ `audit_logs`ᚺ `react`ᚺ `detain`ᚺ `escape`ᚺ `clarify`ᚺ
`board` (the system executor at the deadline tickᚺ docs/02 §6 step
7) |
`$name` refers to a bound parameter. `chanceᚹ trace.plant_item`
names a key under `tuning.rolls`. A registry name that does not
exist fails content load. Every action in §5.1–5.4 has either
effects that cover its ᛒWritesᛒ column or a custom executor. A
content test checks that every def's writes map to at least one
effect or executor.
`legal_actions(ctxᚹ RuleContextᚺ actor_idᚹ ActorIdᚺ knownᚹ
KnownWorld) ᚠ> listᚲActionOptionᚷ` walks the actor's allowed defs.
It fills each param from its sourceᚺ takes the cartesian product in
sorted id orderᚺ keeps the bindings whose checks all passᚺ and then
keeps the first `options.max_bindings_per_def` (12). Filtering
before the cap means a legal binding is never crowded out by illegal
ones.
`legal_actions(ctxᚹ RuleContextᚺ actor_idᚹ ActorIdᚺ knownᚹ
KnownWorld) ᚠ> listᚲActionOptionᚷ` walks the actor's allowed defs.
It fills each param from its sourceᚺ takes the cartesian product in
sorted id orderᚺ keeps the bindings whose checks all passᚺ and then
keeps the first `options.max_bindings_per_def` (12). Filtering
before the cap means a legal binding is never crowded out by illegal
ones.
**Sources and checks use what the actor knowsᚺ not truth.**
Otherwise the option list would leak the hidden sample (ᛒtake
ERBᚠ7ᛒ appearing in the room where it is hidden). `KnownWorld` is a
`core/models.py` model that `runtime.views` builds from the actor's
knowledge entries (itemsᚺ holdersᚺ door and camera states and
statuses as last perceived). Checks registered with `hidden=True`
receive it as an extra argument during enumerationᚹ
ᚠ `items_here` means items at the actor's location that the actor
has a knowledge entry for (it saw the itemᚺ searched it outᚺ or was
told and then saw)ᚺ plus items with concealment 0. It includes items
held by a `dead`ᚺ `incapacitated`ᚺ `restrained` or `detained` actor
in the room.
ᚠ `actors_here` means occupants the actor perceives.
`containers_here`ᚺ `doors_here` and `adjacent_locations` come from
the mapᚺ which everyone knows.
ᚠ A check registered with `hidden=True` tests state the actor may
not be able to perceiveᚹ `door_state`ᚺ `target_holds`ᚺ
`container_access` (when it depends on a lock) and `not_guarded`
(when the guard is out of sight). During enumeration such a check
uses the actor's last perceived valueᚺ and passes if there is none.
At resolutionᚺ `validate` runs it against truth. ᛒMove through the
doorᛒ can therefore be chosen by someone who does not know it is
lockedᚺ and fail with a perceived `failure` that teaches them.
ᚠ `success` estimates use known values only.
The player's affordances (docs/08 §6) come from the same function
with the player's `KnownWorld`.
```python
class ActionParams(BaseModel)ᚹ # every field optional; the
def says which are used
model_config = ConfigDict(extra=ᛒforbidᛒ)
targetᚹ ActorId | None = None
itemᚹ ItemId | None = None
locationᚹ LocationId | None = None
containerᚹ ContainerId | None = None
doorᚹ DoorId | None = None
camerasᚹ listᚲCameraIdᚷ = ᚲᚷ
secretᚹ SecretId | None = None
leverageᚹ str | None = None
demandᚹ Demand | None = None # §6
chargeᚹ Charge | None = None # §7.2
vote_yesᚹ bool | None = None
recordᚹ str | None = None # present_evidenceᚹ a log
record or recording event the actor knows
successorᚹ ActorId | None = None # no_confidence nominations
ability_idᚹ str | None = None
choiceᚹ str | None = None # fixed_list paramsᚹ alarm
kindᚺ react choiceᚺ radio target
choiceᚹ str | None = None # fixed_list paramsᚹ alarm
kindᚺ react choiceᚺ radio target
minutesᚹ int | None = None
t_fromᚹ int | None = None
t_toᚹ int | None = None
textᚹ str | None = None
class ActionOption(BaseModel)ᚹ # core/models.py
option_idᚹ str # stable within one decisionᚹ
ᛒᚦdef_idᚱᚹᚦnᚱᛒ
def_idᚹ str
paramsᚹ ActionParams
labelᚹ str # rendered from the def's
label template
successᚹ float # the actor's estimated chance
(docs/03 §4.1)
riskᚹ float # def.utility.risk
advancesᚹ listᚲstrᚷ # predicates from
def.utility.advances
entitiesᚹ listᚲstrᚷ # every id bound in params
targets_playerᚹ bool
class Proposal(BaseModel)ᚹ # core/models.py
idᚹ str | None = None # ᛒactionᚹᚦnᚱᛒᚺ assigned by
runtime.ids only when committed
actorᚹ ActorId
def_idᚹ str
paramsᚹ ActionParams
intent_idᚹ str | None
rationaleᚹ str | None
causesᚹ listᚲEventIdᚷ # the trigger events that led
to this decision
sourceᚹ Literalᚲᛒplayerᛒᚺ ᛒstrategicᛒᚺ ᛒreactiveᛒᚺ ᛒroutineᛒᚺ
ᛒscriptᛒᚺ ᛒstorytellerᛒᚷ
```
### 5.1 Bodies and objects
| Id | Preconditions | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `move` | Freeᚺ destination adjacentᚺ access if the door is
locked. Costs `rules.move_min` (5)ᚺ or `rules.outdoor_move_min` (10)
when either end is `outdoor` | `location`ᚺ `spot`. Door log if a
door opened; an outdoor log line when either end is outdoor |
| `work` | Free. 5 minᚺ NPC routine only | No state change. Shows
the actor busy on feeds |
| `search` | At the location. 20 minᚺ `partialᚹ proportional`.
`allowed_statusesᚹ ᚲfreeᚺ detainedᚷ` | Knowledge of items whose
concealment the roll beats. Each (searcherᚺ item) is rolled once and
remembered in `World.searched` until the item's holder or
concealment changes (§16). A search while impaired writes no memoᚺ
so a false miss is not permanent. When every hidden item in the room
already has a memo for this searcherᚺ the result is one lineᚹ ᛒYou
have been through this room thoroughly.ᛒ |
| `inspect` | At the item | Knowledge from the item's `properties` |
| `take` / `give` | Same place; item known and reachable (looseᚺ in
an open containerᚺ or held by a `dead`ᚺ `incapacitated`ᚺ
`restrained` or `detained` actor); under item limit | `item.holder`
|
| `plant_item` / `hide_item` | Holds it; at an openable container |
Holder and concealment. Trace roll |
| `destroy_item` | Holds it; not indestructible | `item.destroyed`.
Remnant trace if the yaml says so |
| `pick_lock` | Lockpick item or `technical ≥ 2`. `allowed_statusesᚹ
ᚲfreeᚺ detainedᚷ`. Fails while the actor is guarded and the guard
is present. `no_pick_retry`ᚹ after a failed pickᚺ the same actor
cannot try the same door again for `rules.pick_retry_min` (30) |
`door_picked` with `picked_until_t = t + rules.tick_min ×
(rules.pick_open_ticks (1) + 1)`ᚺ so the door is open through the
next tick's movement band; anyone may pass while it is open. The
base `locked` value is untouchedᚺ so a terminal unlock in the
meantime is not undone. Trace 0.5 |
| `steal_from` | Same roomᚺ target holds it | Contest vs target
perceptiveness. Failure is perceived by the target |
| `guard` | Same room as targetᚺ free | A `guard` activity on the
target. Nothing else is writtenᚹ the target counts as guarded while
the guard is `free`ᚺ in the same room and still on that activity
(`guard_of`ᚺ docs/02 §1.2)ᚺ so the guard ends by itself when either
moves or the guard is taken out. Aggression against a guarded target
fails and is perceived |
| `restrain` | Securityᚺ or two free actorsᚺ or target
incapacitated. Band 5. `target_not_helpless_player` | `target.status
= restrained` until `t + rules.restrain_min` (120)ᚺ or until
`release` |
| `release` | Same room as a `restrained` or `detained` target;
securityᚺ the commanderᚺ or the actor who restrained or detained
them. A passed `clear` nomination releases a detained actor without
this action | `target.status = free` |
| `incapacitate` | A means item (sedativeᚺ bluntᚺ sidearm).
`target_not_helpless_player` | `target.status = incapacitated` for
`rules.incapacitate_minᚲmeansᚷ` (sedative 60ᚺ blunt 30ᚺ sidearm
30). A sedative also leaves the target impaired for
`rules.sedative_impaired_min` (30) after waking. Blunt or sidearmᚹ
`rolls.critical_chance` (0.3) of `critical` insteadᚺ but only if the
attacker would pass every lethal gate (§16) against this target and
the death cap has room. Otherwise the result is `incapacitated`. A
wounding blow is never a back door to a death the kill rules would
forbid |
| `stabilise` | Brandtᚺ or `medical ≥ 2`ᚺ target `critical` |
`critical → incapacitated` until `t + rules.stabilised_min` (60) |
| `kill` | The lethal gates (§16). `target_not_helpless_player` |
`target.status = dead`. The dead actor stays where it fell and is
the body (docs/02 §1.2). Player target ends the run (`you_died`) |
| `escape_on_snowcat` | Garageᚺ holds `itemᚹsnowcat_keys`ᚺ
`flags.outdoor_visibility` is `good`ᚺ and act 3 (`time_at_leastᚹ
storyteller.act3_t`). Nobody can drive off in the first hour and end
the story early | `departed` with held items. If the player escapesᚺ
the run ends (`player_departed`) |
A `critical` character becomes `dead` after
`rules.critical_to_dead_min` (30) unless stabilised. A body found
before then is a race to the medbay.
**A helpless player is never attacked.**
`target_not_helpless_player` fails `kill`ᚺ `incapacitate`ᚺ
`restrain` and `detain` against a player who is `incapacitated` or
`critical`. The player cannot respond to a reaction window while
unconsciousᚺ so nothing may happen to them that needs one. A
`restrained` player can still be attackedᚺ but their reaction window
offers only `call_for_help` and `plead` (§16).
**Against the player** there is one extra validator rule for `kill`ᚺ
`incapacitate`ᚺ `restrain` and `detain` (docs/06 S6)ᚹ the
`player_warned` check in §16. When the action is legalᚺ it does not
execute directly. It opens the player's reaction window (§16)ᚺ and
the outcome depends on the player's choiceᚹ fleeᚺ resistᚺ call for
helpᚺ or plead. NPC targets get no such window.
### 5.2 Terminals
All require a terminal and the listed access.
| Id | Access | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `door_lock` / `door_unlock` | Door tagᚺ or `systems` for a door
that is not `restricted` (docs/02 §1.2) | `door.locked`. Log line |
| `lockdown` | `whoᚹ commander`ᚺ `CommandState.lockdown_used` false
| `flags.lockdown`ᚺ `lockdown_until_t`ᚺ `lockdown_used`. Every door
seals for everyone but the commander (docs/02 §1.2). Station audio |
| `lift_lockdown` | `whoᚹ commander`ᚺ `flags.lockdown` true |
`flags.lockdown` falseᚺ `lockdown_until_t` cleared. Station audio |
| `camera_toggle` | `systems` | `camera.online`. Log line. Visible
as OFFLINE |
| `erase_footage` | `systems`ᚺ or admin | Recording window erased.
Logged unless admin |
| `forge_log` | Admin (`has_admin`) | Appends a `LogRecord` with
`forgedᚹ true` in truth. Readers get a beliefᚺ not knowledge. Trace
roll `trace.forge_log` (0.4)ᚹ on a hitᚺ an `audit` log line records
that the log table was edited at this time from this terminal (not
by whom) |
| `audit_logs` | `systems` access (the player)ᚺ or `whoᚹ ability`
(on Quinlan's and Vahl's cards)ᚺ 15 min | Checks one log window. For
each forged record in itᚹ `rolls.audit_detect_base (0.5) +
audit_detect_per_technical (0.15) × technical` to learn
`forged(record)`. Audit lines from `forge_log` traces are always
found. Quinlan and Vahl have this on their card |
| `revoke_access` / `grant_access` | The commander (revoke also
`systems` + admin) | One access tag. Command itself is not a tag and
cannot be granted or revoked (docs/02 §1.2) |
| `sabotage_radio` / `repair_radio` | At the mast hut; repair needs
engineering | `flags.radio_up` |
| `sabotage_power` | At the plantᚺ engineering or a tool |
`flags.power = brownout` and `power_restore_t = t +
rules.brownout_min` (15). Cameras in `brownout_cameras` read as
offline and failᚠsafe doors read as unlocked through the
derivedᚠstate rule (docs/02 §1.2). Restoring power changes only the
flagᚺ so broken cameras stay broken and deliberate locks stay locked
|
| `sabotage_power` | At the plantᚺ engineering or a tool |
`flags.power = brownout` and `power_restore_t = t +
rules.brownout_min` (15). Cameras in `brownout_cameras` read as
offline and failᚠsafe doors read as unlocked through the
derivedᚠstate rule (docs/02 §1.2). Restoring power changes only the
flagᚺ so broken cameras stay broken and deliberate locks stay locked
|
| `trigger_alarm` | Any terminal; `flag_isᚹ alarm_cooldown_until`
has passed | Alarm event (`fire`ᚺ `intrusion`ᚺ `medical`). Station
audio. No damage. Sets `flags.alarm_cooldown_until = t +
rules.alarm_cooldown_min` (30)ᚺ stationᚠwideᚺ so alarms cannot be
chained to interrupt every activity |
| `radio_contact` | `systems`ᚺ radio up | Scripted outside reply
(Pᚠ16) |
| `read_logs` / `review_recording` | As docs/01 | `record_seen` for
each record (docs/02 §2.1); a recording also gives feed knowledge of
what it shows |
| `send_message` | Terminal or radio | Inbox entry. `text_param`.
Spoof needs admin; truth keeps the real sender |
### 5.3 Social and institutional
| Id | Preconditions | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `converse` | Reachable target (same roomᚺ intercomᚺ radio) | A
conversation record (docs/03 §6–7) |
| `public_statement` | Free | Station audio. `text_param` |
| `confess` | Own secret | `secret_exposed`; may unlock an
`on_reveal` power |
| `present_evidence` | `item` or `record` from `own_evidence`ᚺ in a
meeting or in a conversation with the listener | Listeners gain
knowledge of the evidence itselfᚺ not of the conclusion |
| `order` | `whoᚹ commander` | An `Order` record the target learns.
The verb is not executed |
| `call_in_favour` / `blackmail` / `expose` | §6 | §6 |
| `call_meeting` | Free; `meeting_cooldown_clear` | A meeting at the
mess in `meeting.assembly_min` (15) (§7) |
| `nominate` / `vote` / `veto` / `adjourn` | In a meeting | §7 |
| `flag_suspect` | Quinlan or commander; has just presented evidence
about the target | `suspicion = suspect` |
| `detain` / `release` | §7.3. `detain` is band 5 | `status =
detained` or `free` |
| `back_successor` | Security access | `backed_successor`ᚺ expires
60 min |
| `assent_martial_law` | Security access | `security_assents = true`
|
| `assume_command` | §9 | `CommandState.commander` |
| `hand_over_command` | `whoᚹ commander` | Same writeᚺ the other way
|
| `declare_martial_law` | `whoᚹ commander`ᚺ security assents |
`flags.martial_law` |
| `veto` | `whoᚹ commander`ᚺ `CommandState.veto_used` falseᚺ in a
meeting | §7.2 |
| `assign_seat` / `strike_seat` | `whoᚹ commander` | Manifest |
| `board` | Not a chosen action. At the deadline tick the system
executor boards every `free` actor at `locᚹairstrip` who is on the
manifest and not `guilty` (docs/02 §6 step 7) | `departed` with held
items |
| `board` | Not a chosen action. At the deadline tick the system
executor boards every `free` actor at `locᚹairstrip` who is on the
manifest and not `guilty` (docs/02 §6 step 7) | `departed` with held
items |
Commander powers (`lockdown`ᚺ `order`ᚺ `veto`ᚺ `assign_seat`ᚺ
`strike_seat`ᚺ `hand_over_command`ᚺ `declare_martial_law`) use `whoᚹ
commander`ᚹ whoever holds command has themᚺ and nobody else. They
are not card abilities.
Boarding is not left to cognition. A reactive rule in `content/
reactive_rules.yaml` makes every free actor on the manifest `move`
toward `locᚹairstrip` from `deadline_t − rules.boarding_walk_min`
(30)ᚺ or as soon as the boarding meeting ends if that is laterᚺ and
wait there. The boarding meeting's floor closes by `deadline_t −
rules.boarding_walk_min` at the latest. An NPC's strategist can
still choose otherwise before thenᚺ for example to strike someone or
escape by snowcat. The player gets a PA warning
`rules.boarding_pa_lead_min` (15) before the landing and a ᛒGo to
the airstripᛒ affordance; once thereᚺ `wait` runs the clock to the
landing. Whoever is at the airstrip and eligible when the deadline
tick runs is aboard. Nobody boards earlyᚺ so there is no way to
leave before the landing other than the snowcat.
### 5.4 Player and interface verbs
These are ordinary action defs that go through the same pipeline
(AGENTS invariant 8). Band 0 (`instant`) defs run when submitted and
never start a tick.
| Id | Band | Cost | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `watch_feed`ᚺ `read_dossier` | instant | 0 | Nothing. The view
changes |
| `end_conversation` | instant | 0 | Closes the conversation and
spends its pending minutes |
| `react` | instant | 0 | Resolves the first `pending_reactions`
entry (§16)ᚺ then the paused tick resumes |
| `wait` | information | `rules.tick_min` (5) | Nothing. Lets one
tick pass. `allowed_statusesᚹ ᚲfreeᚺ detainedᚺ restrainedᚷ` |
| `clarify` | instant | 0 | Inside the clarify window after a `say`ᚺ
drops one ᛒtaken asᛒ reading from the player's own records of that
line (docs/03 §6.3). What the NPC heard stands |
| `monitor_feeds` | information | `minutes` (15ᚺ 30 or 60) | An
activity. Feed perception for the chosen 1–4 cameras |
| `converse` | social | opens a conversation | `incoming_call` for
an NPC target. `choice` sets the channelᚹ `in_person` (same room)ᚺ
`intercom` or `radio` |
| `say` | social | `rules.conversation_exchange_min` (5) per
exchange | Assertionsᚺ requests and commitments from the
conversation rules (docs/03 §6). `allowed_statusesᚹ ᚲfreeᚺ detainedᚺ
restrainedᚷ` |
| `address_room` / `address_person` | social | `meeting.address_min`
(5) | The sameᚺ through the `interpreter` profile (docs/03 §6).
Inside a meeting or the briefing only. A nominee's defence is an
`address_room` |
| `pass_turn` | social | 0 | The player declines to nominate or
speak this meeting turn |
| `bug_room` | covert | 15 | Needs `itemᚹspare_mic` and to be in the
room. `no_own_bug`ᚹ fails if the actor already has a bug there.
`item_moved` puts the mic in the room at concealment 2ᚺ and
`item_property_added` gives it `bug_ofᚹ <actor>`. That item is the
bug (`bugs_in`ᚺ docs/02 §1.2). Several actors may bug the same
roomᚺ and each hears it independently. Nobody learns of another's
bug unless they find the mic with `search`; taking or destroying it
ends that bug |
Leaving a meeting is a `move`. Card abilities are their own defs
(`sedate`ᚺ `analyse_sample`ᚺ `eavesdrop` …)ᚺ each with `whoᚹ
ability`ᚺ so there is no generic ᛒuse abilityᛒ verb.
## 6. Social currency
Talk is free text. Leverage is a card.
**Leverage.** Created automatically when an actor knows a fact
proving someone's secretᚺ or holds an item or recording that does.
`Leverage(holderᚺ aboutᚺ secret_idᚺ proof_ids)`. Hearing a rumour
gives a beliefᚺ not leverage.
ᚠ `blackmail(targetᚺ demandᚺ leverage)`ᚹ private. The target learns
the threat and the demand.
ᚠ `expose(leverage)`ᚹ in a meeting or by PA. Sets `secret_exposed`.
With proofᚺ every listener gets knowledge of the proof. A
crimeᚠtagged secret moves the target to `suspect`. The card is
spent.
ᚠ Leverage can be `give`nᚺ copied by showing the proofᚺ or
destroyed with the proof item.
**Favours.** When A completes something B asked for in conversationᚺ
B owes A one `Favour`. `call_in_favour(targetᚺ demand)` spends it.
**Demands** come from one closed menuᚺ used by blackmailᚺ favours
and accepted requestsᚹ
| Demand | Becomes |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Give me an item | `give` |
| Back X for command | `back_successor(X)` |
| Vote yes / no on X | A commitment checked against the next
meeting's votes. If no meeting is held before its deadline it is
voidᚺ not broken |
| Say nothing about me | `stay_silent`ᚹ a commitment on one
`secret`ᚺ checked against the told ledger (`not told(debtorᚺ anyᚺ
secret)`) |
| Grant access / open a door | `grant_access`ᚺ `door_unlock` |
| Be at a place by a time | `move` chainᚺ checked by `at(...)` |
| Give X a seat / strike X | `assign_seat`ᚺ `strike_seat` |
| Nominate X | `nominate` at the next meeting; void if no meeting is
held |
```python
class Demand(BaseModel)ᚹ
kindᚹ Literalᚲᛒgive_itemᛒᚺ ᛒback_successorᛒᚺ ᛒvoteᛒᚺ
ᛒstay_silentᛒᚺ ᛒgrant_accessᛒᚺ
ᛒopen_doorᛒᚺ ᛒbe_atᛒᚺ ᛒassign_seatᛒᚺ
ᛒstrike_seatᛒᚺ ᛒnominateᛒᚷ
targetᚹ ActorId | None = None
itemᚹ ItemId | None = None
locationᚹ LocationId | None = None
doorᚹ DoorId | None = None
access_tagᚹ str | None = None
secretᚹ SecretId | None = None # stay_silentᚹ the secret
the debtor must not tell
vote_yesᚹ bool | None = None
chargeᚹ Charge | None = None # vote / nominateᚹ which
nomination
by_tᚹ int | None = None
```
Every term a demand creates has `after_t` = the time it was agreed
(docs/02 §4)ᚺ so a vote cast before the deal does not count as
keeping it. Vote and nominate commitments have `deadline_t` = the
end of the next meeting and `void_if_no_meeting`.
How compliance worksᚹ the demanded primitive is pinned into the
target's next legal list (docs/03 §4.1)ᚺ labelled ᛒYou owe Brandtᛒ
or ᛒBrandt can expose youᛒᚺ with the compliance bonus from docs/03
§4.1. The model may still choose something else.
**Accepted requests that can be done now.** When an NPC accepts a
request in conversation and the demanded primitive is legal for it
at once (`give_item` to someone in the roomᚺ `open_door` or
`grant_access` from a terminal it is atᚺ `be_at` an adjacent room)ᚺ
a reactive rule proposes it on the next tickᚺ unless a strategic
decision since then chose otherwise. ᛒHereᚺ take itᛒ is followed by
the keycard actually changing hands. The talker is told which
requests it could fulfil immediately (docs/03 §6). Every demand
becomes a `Commitment` (docs/02 §4)ᚹ `stay_silent` is `maintain`
modeᚺ all others are `achieve`. `by_t` defaults to `t +
social.commitment_default_min` (120). Breaking it applies
`commitment_broken` from `content/relationship_rules.yaml` once the
creditor perceives the breachᚺ a blackmailer gains `expose` as a top
optionᚺ and the creditor may tell others. A demand also counts as an
urgent trigger for the target (docs/03 §3).
## 7. Suspicionᚺ meetings and detention
### 7.1 The suspicion track
Publicᚺ per character. It is not a belief; it is the station's
official record.
| Step | How you get there | Effect |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `clear` | Start | — |
| `suspect` | A passed `suspect` nominationᚺ `flag_suspect` after
presented evidenceᚺ or `expose` of a crimeᚠtagged secret |
`search_person` without consent. Security may `detain` without a
vote. Others' terminals show the flag |
| `guilty` | A passed `guilty` nominationᚺ with at least one
`present_evidence` against the target in that meeting | Struck from
the manifest and cannot `board`. Security gets a reactive rule that
proposes `detain` on them as soon as security is free; that proposal
goes through `validate` like any otherᚺ so for the player it still
opens a reaction window (the verdict itself is the warningᚺ §16).
Every listener's `is_culprit_of` belief is set to at least
`meeting.guilty_verdict_belief` (0.8) by inference rule |
Clearing goes back one step only by a passed `clear` nomination.
`clear` may only be nominated against someone who is `suspect`ᚺ
`guilty` or `detained`.
### 7.2 Meetings
Modelled on Blood on the Clocktower's day phase.
1. `call_meeting`. Everyone is told. `meeting.assembly_min` (15) to
assemble. Attendance is a reactive ruleᚹ while a meeting is
assemblingᚺ every free NPC that is not busy with a dramatic activity
moves toward itᚺ one hop per tickᚺ until it arrives. If a door lock
blocks an attendee's route when assembly endsᚺ that attendee joins
by intercomᚹ they count as present for quorum and vote from where
they are. Locking voters out therefore gains nothingᚺ and the PA
announces the lock with the door's log lineᚺ which is evidence in
its own right.
2. **Quorum.** No nomination can pass unless at least
`meeting.quorum` (4) characters are present.
3. **Floor.** Present charactersᚺ in initiative orderᚺ may each
`nominate` once per meetingᚹ target plus charge (`suspect`ᚺ
`guilty`ᚺ `clear`ᚺ `no_confidence` against the commander naming a
successorᚺ `strike_seat`). Each character may be nominated once per
meetingᚺ and at most `meeting.max_nominations` (3) nominations are
heard per meeting.
4. **Defence.** The nominee gets one `address_room` turn. Anyone may
`present_evidence`. An NPC nominator automatically presents its
strongest known evidence against the nominee (the item or record
with the highest inference confidence toward `is_culprit_of`).
5. **Vote.** Every present character votes yes or no. A nomination
passes if yes votes are at least half of the **voting crew**
(everyone not deadᚺ departedᚺ detained or incapacitatedᚺ whether
present or not) **and** more than any earlier passed nomination in
this meeting. Absent crew therefore count against itᚺ and a
twoᚠperson meeting can never convict. A tie with an earlier one
cancels both. A `clear` nomination can never displace a passed
`suspect` or `guilty` nomination of the same person in the same
meeting.
6. **Resolution.** Only the leading passed nomination resolves when
the floor closes or the commander `adjourn`s (no earlier than
`meeting.min_adjourn_min` (15) minutes in). One resolution per
meeting.
6. **Resolution.** Only the leading passed nomination resolves when
the floor closes or the commander `adjourn`s (no earlier than
`meeting.min_adjourn_min` (15) minutes in). One resolution per
meeting.
7. **Veto.** The commander may `veto` once per run. Everyone present
loses `meeting.veto_trust_cost` (0.15) trust in them.
Nobody may nominate themselvesᚺ except for `clear`. A nominee always
votes no on `suspect`ᚺ `guilty`ᚺ `no_confidence` and `strike_seat`
against themselvesᚺ and yes on their own `clear`.
**NPC lines.** NPC nominationsᚺ defencesᚺ evidence and votes cost
no model callᚺ but they are not silent. Each picks a short line from
the voice sheet's `meeting_lines` by its main reason (the largest
term in the formulaᚹ beliefᚺ a debtᚺ dislikeᚺ an objective)ᚺ and
each `vote` event stores the formula's term breakdown in
`Event.utility_breakdown` so the debrief can explain who voted how
and why. Only the NPC chosen to answer a player's `address_room`
uses the talker.
**The morning briefing** is a meeting of `kindᚹ briefing`ᚹ talk
onlyᚺ no nominations or votes. Each NPC gives one templated
statement built from its own knowledge (where it says it was
overnightᚺ which for someone concealing a secret is its cover
storyᚺ docs/03 §7)ᚺ in `seat_order`. The player may `address_room`.
Resolution writesᚹ
| Charge | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `suspect` / `guilty` / `clear` | Suspicion track. `guilty` also
strikes the seat (§8). `clear` on a detained actor also releases
them |
| `no_confidence` | `backed_successor = named successor`. They may
then `assume_command` |
| `strike_seat` | Manifest |
**Timing.**
ᚠ Assembly is `meeting.assembly_min` (15).
ᚠ Each nomination cycle (nominateᚺ defenceᚺ evidenceᚺ vote) is one
tick. A player `address_room` adds `meeting.address_min` (5).
ᚠ The floor closes after a full round in which nobody nominatesᚺ
after `meeting.max_nominations`ᚺ or after `meeting.max_floor_min`
(30).
ᚠ The player's turn pauses the tick in mode `in_meeting` until the
player acts (a `PausedTick` with reason `meeting_turn`ᚺ docs/02 §6).
Between player turns the server advances meeting ticks by itself
(docs/08 §6)ᚺ so the meeting never waits on a command that is not
the player's to give.
**NPC nominations** are deterministic. An NPC nominates the present
characterᚺ other than itselfᚺ with its highest `is_culprit_of`
belief if that belief is at least `meeting.nominate_threshold (0.6)
× (1.5 − assertiveness)`ᚺ subject to Storyteller S4 (docs/06). The
charge is `guilty` if the belief is at least
`meeting.nominate_guilty_threshold` (0.8) and it has evidence to
presentᚺ else `suspect`. While the Storyteller's culprit cap is in
force (docs/06 S4)ᚺ a belief sitting at the cap counts as reaching
the guilty threshold at a meeting the player attendsᚺ and never at
one the player misses. Otherwise it nominates `no_confidence` if its
objective is `take_command` and it is backedᚺ or `strike_seat` if a
manifest objective needs it. Otherwise it passes. An NPC never holds
**NPC nominations** are deterministic. An NPC nominates the present
characterᚺ other than itselfᚺ with its highest `is_culprit_of`
belief if that belief is at least `meeting.nominate_threshold (0.6)
× (1.5 − assertiveness)`ᚺ subject to Storyteller S4 (docs/06). The
charge is `guilty` if the belief is at least
`meeting.nominate_guilty_threshold` (0.8) and it has evidence to
presentᚺ else `suspect`. While the Storyteller's culprit cap is in
force (docs/06 S4)ᚺ a belief sitting at the cap counts as reaching
the guilty threshold at a meeting the player attendsᚺ and never at
one the player misses. Otherwise it nominates `no_confidence` if its
objective is `take_command` and it is backedᚺ or `strike_seat` if a
manifest objective needs it. Otherwise it passes. An NPC never holds
an `is_culprit_of` belief about itself; its own guilt is knowledgeᚺ
not a beliefᚺ and the culprit uses it to deflect.
**NPC votes** are a formulaᚹ
```
belief_term = belief(nominee is_culprit_of incident) /
meeting.nominate_thresholdᚺ capped at 1 for suspect / guilty
= 1 ᚠ belief(nominee is_culprit_of incident) /
meeting.nominate_thresholdᚺ floor 0 for clearᚺ only if the voter
holds that belief at all;
0 if it has never formed one (no opinion is not a
reason to clear)
= 1 ᚠ rel(voter→commander).trust
for no_confidence
= 0.5 ᚠ 0.5 * rel(voter→nominee).affinity
for strike_seat
score = vote.w_belief (0.5) * belief_term
+ vote.w_affinity (0.3) * (rel(voter→nominator).affinity ᚠ
rel(voter→nominee).affinity)
+ vote.w_commitment (0.4) * (+1 owes yesᚺ ᚠ1 owes noᚺ 0 none)
+ vote.w_objective (0.2) * (+1 result helps an open
objectiveᚺ ᚠ1 hurts itᚺ 0 neither)
vote yes if score >= vote.threshold (0.35)
```
Belief is scaled by the nomination thresholdᚺ so an NPC that would
nominate (belief 0.6) also votes yes on the same charge. With
neutral relationships and no debtsᚹ
ᚠ `guilty`ᚹ yes from belief 0.42.
ᚠ `clear` (the nominee is already `suspect` or worse)ᚹ yes only from
a voter that has weighed the case and holds a belief below 0.18. A
voter with no opinion scores 0 on belief and votes yes only through
affinityᚺ a debt or an objective.
The nominator always votes yes on its own nomination.
The model is called only for an NPC whose current intention names
the nominee or the nominator. That call is one P1 `strategist` call
whose options are ᛒvote yesᛒ and ᛒvote noᛒᚺ shown in the seeded
option order (docs/02 §7)ᚺ with the formula's choice marked as the
recommendation. Votes are revealed one at a time in `seat_order`.
The player votes like anyone else.
```python
Charge = Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ
class Nomination(BaseModel)ᚹ
nominatorᚹ ActorId; nomineeᚹ ActorId; chargeᚹ Charge
successorᚹ ActorId | None # no_confidence only
evidence_event_idsᚹ listᚲEventIdᚷ
votes_yesᚹ listᚲActorIdᚷ; votes_noᚹ listᚲActorIdᚷ
passedᚹ bool
class Meeting(BaseModel)ᚹ
idᚹ str; kindᚹ Literalᚲᛒbriefingᛒᚺ ᛒcalledᛒᚺ ᛒboardingᛒᚷ
callerᚹ ActorId | None
locationᚹ LocationId
opens_tᚹ int
closes_by_tᚹ int | None # boardingᚹ deadline_t −
rules.boarding_walk_min
phaseᚹ Literalᚲᛒassemblingᛒᚺ ᛒopenᛒᚺ ᛒnominationᛒᚺ ᛒvotingᛒᚺ
ᛒresolvedᛒᚺ ᛒendedᛒᚷ
# who is present is derivedᚹ free actors at `location`ᚺ plus
attendees joined by intercom (docs/02 §1.2)
intercomᚹ IdSet # attendees whose route was
locked when assembly ended
nominated_byᚹ IdSet; nominatedᚹ IdSet
currentᚹ Nomination | None
passedᚹ listᚲNominationᚷ
passes_without_nominationᚹ int
```
### 7.3 Detention
`detain` needs the actor present and one ofᚹ target `restrained` or
`incapacitated` (but never an `incapacitated` playerᚺ §5.1); target
`suspect` or `guilty` and actor is security or commander; or martial
law with actor security or commander.
The `detain` executor writes `detained` and escorts the targetᚹ
detainer and target move together toward `locᚹisolation`ᚺ one hop
per tickᚺ as an activity for both. On arrival the isolation door
(`restricted`ᚺ so `systems` door control cannot open it) is
baseᚠlocked. If the route is blockedᚺ the target stays `detained`
where they areᚺ and the escort resumes when a route opens. A
detained character can still talk to visitors and can still be the
subject of nominations.
**A detained player keeps playing** (Dᚠ32). Detention is a hard
setbackᚺ not the end of the runᚹ
ᚠ The player is in isolation. Their verbs are `converse` with
anyone in the room or by intercom (the isolation room has one)ᚺ
`say`ᚺ `send_message` from the room's terminal (crew access onlyᚺ
no `systems` actions)ᚺ `pick_lock` on the isolation doorᚺ and
waiting.
ᚠ Visitors can be asked to `release` themᚺ to call a meetingᚺ or to
nominate them `clear`. A passed `clear` nomination releases a
detained character automatically.
ᚠ NPCs treat the detained player as a reachable conversation
targetᚺ so the player can still bargainᚺ threaten and be
threatened.
ᚠ NPCs treat the detained player as a reachable conversation
targetᚺ so the player can still bargainᚺ threaten and be
threatened.
ᚠ Escapeᚹ `pick_lock` on the isolation door takes
`rolls.isolation_pick_penalty` (0.3) off its chanceᚺ and a failed
pick waits `rules.pick_retry_min` (30) before the next try. While
the door is pickedᚺ `escape` is legalᚹ its executor moves the
escapee to the adjacent roomᚺ writes `actor_statusᚹ free`ᚺ makes the
escapee `suspect` (or keeps them `guilty`)ᚺ and is perceived by
anyone present.
ᚠ Recaptureᚹ whoever reᚠdetains an escapee also `guard`s them for
`rules.redetain_guard_min` (60)ᚺ and `pick_lock` fails while the
guard is present. Escape is possible onceᚺ not a revolving door.
ᚠ The Storyteller keeps a detained player busyᚹ S2 sends visitors
and S10 deals a `clear_name` objective (docs/06).
A detained player cannot `board` unless released or escaped before
the deadline. Their objectives are scored at the debrief as usual.
## 8. The manifest
Seven peopleᚺ six seats. The scenario generator decides which NPC
starts without a seat (docs/05 §3). The player always starts seatedᚺ
and the Sealed Orders say so and that seats can be struck. The
commander holds the list and can change it with `assign_seat` and
`strike_seat` until the deadline. `guilty` characters are struck
automatically. An hour before the landing the Storyteller fires the
boarding meeting (docs/06 S8)ᚹ the manifest is read aloud and the
room may nominate `strike_seat`. Who gets left behind is a concrete
prize everyone can fight over.
## 9. Commandᚺ as it actually runs
`world.command` (`CommandState`ᚺ docs/02 §1.2) starts with
`commander` set from the scenario (Vahl)ᚺ no backed successorᚺ and
`security_assentsᚹ false`.
`assume_command` is legal when the actor is free and either
`commander_unable` passes (the commander is `dead`ᚺ `detained`ᚺ
`incapacitated`ᚺ `critical` or `departed`; a `hidden=True` checkᚺ
so during enumeration it uses the status the actor last perceivedᚺ
and a death nobody has found does not offer the chair) or
`backed_successor` is this actor and has not expired. It sets
`CommandState.commander`ᚺ clears the backingᚺ and is station audio.
The announcement is `text_param`ᚺ not a fact.
A coup is a chain of choicesᚺ for exampleᚹ
1. Brandt's intentionᚹ ᛒQuinlan has to back me before I can take the
chair.ᛒ
2. `blackmail(quinlanᚺ back_successor(brandt)ᚺ
leverageᚹquinlan_addiction)`.
3. Quinlanᚺ next turnᚺ sees ᛒBrandt can expose youᛒ at the top of
her list and chooses `back_successor(brandt)`.
4. `assume_command` appears in Brandt's list. He takes itᚺ then
`strike_seat(vahl)`.
4. `assume_command` appears in Brandt's list. He takes itᚺ then
`strike_seat(vahl)`.
The other paths are a passed `no_confidence` voteᚺ or a physical
oneᚹ `incapacitate` or `detain` Vahl. All end in the same executor.
## 10. Framingᚺ as it actually runs
1. `steal_from` Haleᚺ or `pick_lock` her quarters and `take` her
glove.
2. `plant_item` the glove in the coldᚠstore freezer.
3. `forge_log` a door line for Hale's cardᚺ if he was dealt the
admin password.
4. `call_meeting`ᚺ `nominate(haleᚺ guilty)`ᚺ
`present_evidence(glove)`.
5. The room votes. If it passesᚺ Hale is `guilty`ᚺ struck from the
manifestᚺ and detained.
The debrief reconstructs the chain from `Event.causes` and
intentions. Nothing in it is a single ᛒframeᛒ event.
## 11. Resolution order inside a tick
Blood on the Clocktower wakes the Monk before the Demon so
protection can work. Within one 5ᚠminute tickᚺ proposed actions
resolve in this order. Within a band the player goes firstᚺ then
higher `assertiveness`ᚺ then lower `seat_order`.
0. `instant`ᚹ zeroᚠcost player actions (switch feedᚺ read dossier).
They run when submittedᚺ not in a tick
1. Status expiriesᚺ scheduled deck cardsᚺ `critical` deaths
2. Protection and positionᚹ `guard`ᚺ locksᚺ `lockdown`
3. Movement
4. Covertᚹ `take`ᚺ `steal_from`ᚺ `plant_item`ᚺ `hide_item`ᚺ
`destroy_item`ᚺ `forge_log`ᚺ `erase_footage`ᚺ sabotage
5. Aggressionᚹ `restrain`ᚺ `detain`ᚺ `incapacitate`ᚺ `kill` (a
guard or a locked door stops it here). All four have `no_cooldown`ᚺ
and against the player all four open the reaction window
6. Informationᚹ `search`ᚺ `inspect`ᚺ scansᚺ logs
7. Socialᚹ conversationsᚺ statementsᚺ meetings
## 12. Impairment
`impaired` comes from a sedative wearing offᚺ a blow to the headᚺ
or anomaly exposure at level `anomaly.impaired_at_level` (2) or
more. While impairedᚺ each information action (`search`ᚺ
`medical_scan`ᚺ `analyse_sample`ᚺ `eavesdrop`ᚺ `read_logs`) returns
a false reading with probability `rolls.impaired_false_reading`
(0.5)ᚹ
ᚠ `search` misses one item it would have found;
ᚠ a scan reports the opposite value for one flag;
ᚠ `read_logs` swaps the actor on one line for another actor present
that day;
ᚠ `eavesdrop` drops one assertion.
The Storyteller picks which itemᚺ flag or line using the `director`
streamᚺ preferring ones that touch the player's open threads.
ᚠ **NPCs are not told.** They believe what they readᚺ as a drunk
player does in Blood on the Clocktower.
ᚠ **The player is always told.** The UI shows the status and marks
readings ᛒUNRELIABLEᛒ (docs/06 S7).
A false reading is a claimᚺ not a fact. It never writes truth.
## 13. What is deliberately not a tool
`take_control`ᚺ `frame_character`ᚺ `recruit_character`ᚺ
`spread_rumour`ᚺ `cover_up`ᚺ `stage_discovery`ᚺ
`manufacture_crisis`ᚺ `stage_disappearance`ᚺ `create_faction`ᚺ
`protect_character`ᚺ `investigate`ᚺ `revenge`ᚺ
`sacrifice_objective`ᚺ `orchestrate_betrayal`.
Those are outcomes. The tools that produce them are in the tablesᚺ
plus speech.
## 14. Intentions
```python
class Intention(BaseModel)ᚹ
idᚹ str # ᛒintentᚹᚦnᚱᛒᚺ from
the run counter (docs/09 §5)
actorᚹ ActorId
textᚹ str = Field(max_length=200) # privateᚺ
inᚠcharacter
targetsᚹ listᚲstrᚷ = Field(max_length=3) # entity ids the NPC
means to act on; drives followᚠthrough (docs/03 §3.1)
tᚹ int
expires_tᚹ int # t +
cognition.intention_ttl_min
```
One current intention per actor. The strategist may replaceᚺ restate
or drop itᚺ and it lapses at `expires_t`. Targets the NPC does not
know are dropped in postᚠprocessing. It is rendered into that
actor's next prompt (strategist and talker) and into the debrief. It
has no steps and grants no actions. `Event.intent_id` points at the
intention current when the actor's strategistᚺ followᚠthrough or
talker chose the action (docs/02 §1.4). Coᚠconspirators do not
share one; what they know is what they were toldᚺ plus the
commitments they accepted.
## 15. Objectives
Objectives stay data. The evaluator reads world truthᚺ public state
and belief stores. The model never sets `succeeded`.
Conditions are **structured YAML nodes**ᚺ not stringsᚺ so there is
no parser to write. The same `ConditionNode` type is used by
objectivesᚺ commitment termsᚺ radio scriptsᚺ deck triggers and
opportunity cards.
Conditions are **structured YAML nodes**ᚺ not stringsᚺ so there is
no parser to write. The same `ConditionNode` type is used by
objectivesᚺ commitment termsᚺ radio scriptsᚺ deck triggers and
opportunity cards.
```yaml
idᚹ objᚹtake_command
kindᚹ core # core | secondary | situational
decisiveᚹ false # true = success ends the run early
(docs/01 §3)
paramsᚹ ᚲᚷ # template paramsᚺ e.g. ᚲᚦ nameᚹ xᚺ
kindᚹ actor ᚱᚷ
textᚹ ᛒHold station command when the aircraft lands.ᛒ
conditionᚹ
allᚹ
ᚠ ᚦ predᚹ commander_isᚺ actorᚹ self ᚱ
fail_ifᚹ
anyᚹ
ᚠ ᚦ predᚹ statusᚺ actorᚹ selfᚺ inᚹ ᚲdeadᚷ ᚱ
```
```yaml
idᚹ objᚹescape_with_sample
kindᚹ core
decisiveᚹ true
textᚹ ᛒLeave Erebus with ERBᚠ7.ᛒ
conditionᚹ
allᚹ
ᚠ ᚦ predᚹ statusᚺ actorᚹ selfᚺ inᚹ ᚲdepartedᚷ ᚱ
ᚠ ᚦ predᚹ holdsᚺ actorᚹ selfᚺ itemᚹ itemᚹsample_erb7 ᚱ
fail_ifᚹ
anyᚹ
ᚠ ᚦ predᚹ statusᚺ actorᚹ selfᚺ inᚹ ᚲdeadᚷ ᚱ
ᚠ ᚦ predᚹ departed_withᚺ actorᚹ selfᚺ itemᚹ itemᚹsample_erb7ᚺ
negatedᚹ true ᚱ # left without it
```
```python
class PredicateNode(BaseModel)ᚹ
model_config = ConfigDict(extra=ᛒforbidᛒ)
predᚹ Literalᚲᛒatᛒᚺ ᛒholdsᛒᚺ ᛒstatusᛒᚺ ᛒaliveᛒᚺ ᛒdeparted_withᛒᚺ
ᛒcommander_isᛒᚺ ᛒbacked_successor_isᛒᚺ
ᛒon_manifestᛒᚺ ᛒsuspicionᛒᚺ ᛒhas_accessᛒᚺ ᛒflagᛒᚺ
ᛒdoor_lockedᛒᚺ ᛒdestroyedᛒᚺ
ᛒbelievesᛒᚺ ᛒknowsᛒᚺ ᛒtoldᛒᚺ ᛒasserted_publiclyᛒᚺ
ᛒrelᛒᚺ ᛒvotedᛒᚺ ᛒnominatedᛒᚺ
ᛒcommitment_statusᛒᚺ ᛒsecret_exposedᛒᚺ ᛒtimeᛒᚺ
ᛒevent_countᛒᚺ ᛒnpc_approached_playerᛒᚷ
typeᚹ str | None = None # event_countᚹ event type
at_leastᚹ int | None = None # event_count
actorᚹ str | None = None # actor idᚺ ᛒselfᛒᚺ or
ᛒ$paramᛒ
targetᚹ str | None = None
itemᚹ str | None = None
locationᚹ str | None = None
secretᚹ str | None = None
flagᚹ StationFlagName | None = None
propᚹ PropositionPattern | None = None # believes / knows
whoᚹ Literalᚲᛒactorᛒᚺ ᛒmajorityᛒᚺ ᛒallᛒᚷ | None = None #
believes
dimᚹ Literalᚲᛒtrustᛒᚺ ᛒaffinityᛒᚺ ᛒfearᛒᚷ | None = None
doorᚹ str | None = None # door_locked
chargeᚹ Charge | None = None # voted / nominatedᚹ which
nomination; voted also uses vote_yes
vote_yesᚹ bool | None = None
commitmentᚹ str | None = None
opᚹ Literalᚲᛒ==ᛒᚺ ᛒ!=ᛒᚺ ᛒ>=ᛒᚺ ᛒ<=ᛒᚺ ᛒ>ᛒᚺ ᛒ<ᛒᚷ | None = None
valueᚹ float | int | str | bool | None = None # the token
ᛒdeadlineᛒ means World.deadline_t
in_ᚹ listᚲstrᚷ | None = Field(default=Noneᚺ alias=ᛒinᛒ)
negatedᚹ bool = False # departed_withᚹ
actor departed without the item
StationFlagName = Literalᚲᛒlockdownᛒᚺ ᛒmartial_lawᛒᚺ ᛒradio_upᛒᚺ
ᛒpowerᛒᚺ ᛒoutdoor_visibilityᛒᚺ ᛒproject_leakedᛒᚷ
class PropositionPattern(BaseModel)ᚹ # a Proposition whose fields
may be omitted (match anything) or tokens
subjectᚹ str | None = None; predicateᚹ str; objectᚹ str | None =
None
t_fromᚹ int | None = None; t_toᚹ int | None = None; negatedᚹ
bool = False
min_confidenceᚹ float | None = None # believesᚹ thresholdᚺ
default 0.5
```
Predicates added for demands and objectivesᚹ
`backed_successor_is(actor)`; `voted(actorᚺ targetᚺ chargeᚺ
vote_yes)` and `nominated(actorᚺ targetᚺ charge)` over the current
day's meetings; `told(actorᚺ listenerᚺ prop)` over the told ledger
(`stay_silent` is `not told(debtorᚺ anyᚺ prop about creditor's
secret)`); `door_locked(door)` (derived state); `destroyed(item)`;
`asserted_publicly(actorᚺ prop)` for a stationᚠaudio assertion or
one made in a meeting.
```python
class AllNode(BaseModel)ᚹ allᚹ listᚲᛒConditionNodeᛒᚷ
class AnyNode(BaseModel)ᚹ anyᚹ listᚲᛒConditionNodeᛒᚷ
class NotNode(BaseModel)ᚹ not_ᚹ ᛒConditionNodeᛒ = Field(alias=ᛒnotᛒ)
class CountNode(BaseModel)ᚹ countᚹ listᚲᛒConditionNodeᛒᚷ; at_leastᚹ
int
ConditionNode = PredicateNode | AllNode | AnyNode | NotNode |
CountNode
class ObjectiveState(BaseModel)ᚹ
objective_idᚹ ObjectiveId; bindingsᚹ dictᚲstrᚺ strᚷ; priorityᚹ
float
statusᚹ Literalᚲᛒopenᛒᚺ ᛒsucceededᛒᚺ ᛒfailedᛒᚷ;
resolved_by_eventᚹ EventId | None
self_awareᚹ bool = True # False for a hidden directive
(unaware synthetic)ᚹ not in the holder's view
```
Reserved tokens in id fieldsᚹ `self` (the owning actor)ᚺ `player`ᚺ
`player_location`ᚺ `commander`ᚺ and `$name` for a bound parameter.
In `value`ᚺ `deadline` means `World.deadline_t`. Literal clock times
for the landing are not allowed in content (a content test rejects
`valueᚹ 1080`)ᚺ because a storm can move the deadline. All tokens
are resolved before evaluation.
`epistemics/conditions.py` has one function per predicateᚺ
registered with `@register_predicate`ᚺ and `evaluate(nodeᚺ ctxᚹ
EvalContext) ᚠ> bool`. `EvalContext` holds the owning actorᚺ the
bindingsᚺ and a `ConditionSource` (core protocol)ᚹ **either**
`sim.truth_source.TruthSource` over the world and minds (truthᚹ
objective resolutionᚺ commitmentsᚺ deck triggers) **or** the
actor's `KnownWorld` (what the actor believes holds). One evaluator
serves bothᚺ so `agents` can evaluate reactive rules without
importing `sim` (docs/09 §2). An NPC's `KnowledgeView` carries its
objectives as `ObjectiveView(objective_idᚺ textᚺ priorityᚺ
believed_met)`ᚺ where `believed_met` is evaluated against its
`KnownWorld`ᚺ never against truth. An NPC learns that the sample was
destroyed only by perceiving it. Content load checks that every
predicate's required fields are present.
**When objectives resolveᚹ**
ᚠ `fail_if` is checked every tickᚺ and a hit fails the objective
for good. Put only irreversible things in `fail_if`ᚹ deathᚺ leaving
without somethingᚺ a secret exposed. Detention and suspicion can be
reversedᚺ so they belong in `condition`ᚺ not `fail_if`.
ᚠ A `decisive` objective succeeds the first tick its `condition`
holdsᚺ and that ends the run (docs/01 §3).
ᚠ Every other objective is resolved onceᚺ at run endᚹ succeeded if
`condition` holds thenᚺ failed otherwise. Nothing is stored before
then; the player's objective card computes whether a condition
currently holds against the player's own `KnownWorld` when the view
is built (docs/08). ᛒBe on the manifestᛒ therefore cannot be won at
06ᚹ05 and kept after being struck at the boarding meeting.
Situational objectives the model may propose come from `content/
objectives/situational.yaml` (`protect(x)`ᚺ `expose(x)`ᚺ
`revenge_on(x)`ᚺ `escape`ᚺ `obtain(item)`ᚺ `clear_name`ᚺ
`win_over(x)`ᚺ `get_seat`ᚺ and the sample module's
`obsessed_with(item)`ᚺ which only the event deck deals). They may
bind only entities the character already knows.
## 16. Rolls and formulas
Every probability below is a `tuning.rolls` key (docs/09 §10). Rolls
use `Rolls.chance` with the stream named (docs/02 §7). `npc` means
the actor is not the player. Those terms are the Storyteller's
handicaps (docs/06 S4ᚺ S5).
| Roll | Probability | Stream |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **Search** finds one item | `search_base (0.6) +
search_per_perceptiveness (0.3) × perceptiveness −
search_per_concealment (0.2) × concealment − (npc ?
npc_search_penalty (0.15) ᚹ 0)`ᚺ rolled once per (searcherᚺ hidden
item). The result is kept in `World.searched` and reused until the
item's holder or concealment changesᚺ so searching the same room
again cannot reᚠroll | contest |
| **Notice** a stealthy action (per observer) | `notice_base (0.5) +
notice_per_perceptiveness (0.4) × observer.perceptiveness −
notice_per_stealth (0.15) × actor.stealth − actor's `overlooked`
card bonus (0.1ᚺ else 0) + (npc actor ? npc_notice_bonus (0.1) ᚹ 0)`
| perception |
| **Trace** left by an action | the action's `trace.<id>` value `+
(npc ? npc_trace_bonus (0.15) ᚹ 0)` | contest |
| **Contest** A vs B | `0.5 + contest_per_point (0.1) × (score_a −
score_b)` | contest |
| `steal_from` | contest with `score_a = stealth`ᚺ `score_b =
round(3 × target.perceptiveness)` | contest |
| `incapacitate` | fails outright if the target is guarded.
Otherwise a contest of `combat + means_bonus` (sedative 2ᚺ blunt 1ᚺ
sidearm 3) against `combat`. Blunt or sidearm success becomes
`critical` with `critical_chance (0.3)` | contest |
| `pick_lock` | `pick_base (0.5) + pick_per_technical (0.15) ×
(technical + card bonus) − (isolation door ? isolation_pick_penalty
(0.3) ᚹ 0)`. Reyes's card gives +2 | contest |
| Lie tell shown to player (S5) | Insincere assertionᚹ `npc_lie_tell
(0.35) × repeat_tell_factor (0.6) ^ n`ᚺ where n is how often this
NPC already told the player this lie. Sincere assertionᚹ
`false_tell_base (0.05) + false_tell_per_stress (0.2) × stress`. In
person only. The tell attaches to the line it was rolled for |
perception |
| Remote lie detection | an NPC's contradiction check against the
player uses `perceptiveness × remote_detect_factor (0.7)` on
intercom or radio | perception |
**Lethal gates (Dᚠ18).** `kill` is legal only if all four passᚹ
1. **Meansᚹ** the actor holds an item tagged `lethal`.
2. **Motiveᚹ** the actor has an open objective that names the target
or needs the target out of the wayᚺ **or**
`rel(actor→target).affinity ≤ lethal.max_affinity (−0.6)`ᚺ **or**
`rel(actor→target).fear ≥ lethal.min_fear (0.7)` (the actor is
afraid of the target).
3. **Opportunityᚹ** no freeᚺ conscious third party is in the roomᚺ
or the target is `restrained` or `incapacitated`.
4. **Traitᚹ** `volatility ≥ lethal.min_volatility (0.6)`ᚺ or `stress
≥ lethal.min_stress (0.8)`ᚺ or `ambition ≥
lethal.ruthless_min_ambition (0.8)` and `empathy ≤
lethal.ruthless_max_empathy (0.3)`.
The number of `dead` plus `critical` actors must also be below
`lethal.max_deaths_per_run` (2). The player's own attacks check
means and opportunity onlyᚹ motive and temperament are the player's
decision. A `kill` always succeeds once legalᚺ unless the target is
guardedᚺ a locked door intervenes in band 2ᚺ or the player's
reaction window changes it.
The number of `dead` plus `critical` actors must also be below
`lethal.max_deaths_per_run` (2). The player's own attacks check
means and opportunity onlyᚹ motive and temperament are the player's
decision. A `kill` always succeeds once legalᚺ unless the target is
guardedᚺ a locked door intervenes in band 2ᚺ or the player's
reaction window changes it.
**Player warning (S6).** The `player_warned` check passes when the
player perceived **one** of these within the last
`storyteller.warning_valid_min` (120)ᚹ
ᚠ a `speech.threaten` or `speech.accuse` from the attacker aimed at
the player (speechᚠact eventsᚺ docs/03 §6);
ᚠ an `attacked` event by that attackerᚺ against anyone;
ᚠ the attacker showing the means item after one of the two above.
The attack the window is being opened for never counts as its own
warningᚺ and neither does a revalidation of it after
`call_for_help`.
or the player is currently `suspect` or `guilty` and the action is
`restrain` or `detain` (the verdict is the warningᚺ and it lasts as
long as the status). Seeing someone carry their everyday sidearmᚺ or
hearing them mention youᚺ is not a warning. A perceived warning
raises a ᛒTHREATᛒ alert in the player's view (docs/08 §7).
It fails before `storyteller.no_attack_before_t` (600).
**Reaction window.** When an attack on the player passes `validate`
in band 5ᚺ the tick pauses (docs/02 §6) and appends this to
`World.pending_reactions`ᚹ
```python
class PendingReaction(BaseModel)ᚹ # core/models.py
attack_proposalᚹ Proposal
attackerᚹ ActorId
actionᚹ Literalᚲᛒkillᛒᚺ ᛒincapacitateᛒᚺ ᛒrestrainᛒᚺ ᛒdetainᛒᚷ
locationᚹ LocationId
flee_destinationsᚹ listᚲLocationIdᚷ # adjacentᚺ and the
player believes the door is passable
respondersᚹ listᚲActorIdᚷ = ᚲᚷ # filled by
call_for_help
```
A `restrained` player's window offers only `call_for_help` and
`plead`.
Because the window opens only after band 5 validationᚺ a guard
placed in band 2 or the player's own move in band 3 has already
stopped the attackᚺ and no window opens. If two attackers pass in
the same tickᚺ both are queued. The player answers them in orderᚺ
and the second is revalidated after the first is resolved.
| Choice | Resolution |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `flee` | Succeeds with `flee_base (0.75)`ᚺ minus
`flee_guarded_penalty` (0.25) if the attacker is guarding the exit.
On success the player moves and the attack fails |
| `resist` | Contest of player `combat + resist_bonus (2)` against
attacker `combat + means_bonus`. Successᚹ the attack failsᚺ and the
attacker is perceived with `attacked(attackerᚺ player)` |
| `call_for_help` | `station_audio`. The attack is held one tick.
Every free NPCᚺ other than the attacker and anyone with an attack
pending or on cooldown against the playerᚺ within
`rules.help_radius_hops` (1) whose affinity toward the player is at
least `rules.help_min_affinity` (−0.2)ᚺ and whose `empathy +
affinity` is at least `rules.help_min_will` (0.4)ᚺ is added to
`responders` and gets a reactive `move` to the player's location
next tick (band 3). When the attack is revalidated in band 5ᚺ a
responder in the room blocks itᚺ as a guard would. For `kill`ᚺ a
responder in the room also fails the opportunity gate |
| `plead` | The player types one plea. A formula sets the attacker's
dispositionᚺ the disposition shapes the attacker's `talker` promptᚺ
and the model reads the plea and decides (below). If it relentsᚺ the
attack is aborted and `plead_success` from `relationship_rules.yaml`
applies (affinity toward the player up). Otherwise the attack
resolves normally |
**Plea disposition.**
```
p = plead.base (0.3)
+ plead.per_empathy (0.4) × attacker.empathy
+ plead.per_affinity (0.3) × rel(attacker→player).affinity
− plead.per_stress (0.2) × attacker.stress
+ plead.action_modᚲactionᚷ # kill 0.1ᚺ incapacitate 0ᚺ
restrain −0.2ᚺ detain −0.3
p = clamp(p × plead.repeat_factor (0.5) ** nᚺ 0ᚺ 1) # n =
earlier pleas to this attacker today
```
`p` becomes a word in the talker's `ᚲTASKᚷ`ᚹ `inclined to stop` (p
≥ `odds.medium_below`)ᚺ `torn` (otherwiseᚺ down to
`odds.low_below`)ᚺ or `set on it` (below). The prompt asks the model
to let the plea's words decide within that dispositionᚺ and the plea
profile's output adds `relentᚹ bool` to `say` and `emotion` (docs/03
§6). The talker samples at its usual temperatureᚺ so the same plea
can land differently. A clever or personal plea can move a `torn`
attackerᚺ and a `set on it` attacker rarely relents. The
`ReactionOption.odds` shown to the player for `plead` is the same
word. The decision is recorded like every LLM responseᚺ so replay is
exact.
**After any failed or aborted attack**ᚺ the attacker gets an
`AttackCooldown` on the player until `t +
lethal.attack_cooldown_min` (60). Every aggression def has the
`no_cooldown` checkᚺ so the same attacker cannot try again until it
expires. The attacker also gets an urgent strategic job whose
trigger describes what happened (ᛒThey begged you to stopᚺ and you
stoppedᛒ). Without thisᚺ a pleaded attack would simply be
reᚠproposed next tick.
If the choice failsᚺ the attack resolves as normal. A player `kill`
result ends the run with `you_died`. `incapacitate` makes the player
lose the time until it wears offᚹ a timeᚠlapse skip with the screen
darkᚺ and the run continues. `detain` puts the player in isolation
(§7.3)ᚺ and the run continues.
