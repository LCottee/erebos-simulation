# 02 — Simulation Model
The simulation is synchronous and eventᚠsourcedᚺ and its rules code
is deterministicᚹ the same state and the same inputs give the same
result. A live run is **not** predictableᚺ by designᚹ
ᚠ NPC decisions come from an LLM sampled at temperature > 0ᚺ and
from remote providers or GPU batching that are not repeatable
anyway;
ᚠ the player's actions change everything downstream.
The same seed played twice produces two different stories.
What is guaranteed is **replay** (docs/09 §3.5). The two
unpredictable inputsᚺ player commands and LLM responsesᚺ are
recorded as they happen. Seedᚺ contentᚺ those commands and those
responses reproduce the same event logᚺ which is what testsᚺ bug
reports and the debrief rely on. Dice rolls (searchᚺ noticeᚺ
contests) are random during play but come from seeded streams (§7).
Random in playᚺ repeatable in replay.
All models below live in the `models.py` of the named package (docs/
11 §3). Field lists are complete for the prototype. Add a field only
with the doc change in the same commit.
## 1. State
### 1.1 Shared aliases (`hidden_agenda/core/ids.py`ᚺ `core/
models.py`)
`core` holds the types that both sides of the epistemic firewallᚺ or
several packagesᚺ needᚹ these aliasesᚺ `Traits`ᚺ `Skills`ᚺ
`Proposition`ᚺ `PropositionRef`ᚺ `DemandRef` and `TurnDecision`
(docs/03 §4.3ᚺ §6.2)ᚺ `PerceivedEvent` (§1.4)ᚺ `ConditionSource`
(the protocol the condition evaluator readsᚺ docs/09 §2)ᚺ
`ActionParams`ᚺ `ActionOption`ᚺ `Proposal`ᚺ `Demand`ᚺ `Charge`ᚺ
`Intention` (docs/04 §14)ᚺ `ConditionNode` and its node types (docs/
04 §15)ᚺ `CommandState`ᚺ `PublicBoard`ᚺ `SelfState`ᚺ `KnownWorld`
(§8)ᚺ `Relationship` (§3)ᚺ `Commitment` (§4)ᚺ `PlayerProfile` (§5)ᚺ
`Memory` (docs/03 §5)ᚺ `ObjectiveState` (docs/04 §15)ᚺ
`ConversationRecord` (docs/03 §7)ᚺ `HeldAction`ᚺ `DeckState`ᚺ
`DirectorState` (docs/06 §A5b) and `PendingReaction` (docs/04 §16).
It imports nothing else from the package. Because `Minds` holds only
`core` typesᚺ `epistemics` can own it without importing `social` or
`agents`.
Every id has one patternᚹ `^ᚦprefixᚱᚹᚲaᚠz0ᚠ9_ᚷ+(\.ᚲaᚠz0ᚠ9_ᚷ+)?$`.
The optional dotted part is for subᚠids such as `spotᚹlab_b.bench`.
Prefixesᚹ `char`ᚺ `loc`ᚺ `spot`ᚺ `item`ᚺ `cont`ᚺ `door`ᚺ `cam`ᚺ
`secret`ᚺ `obj`ᚺ `role`ᚺ `incident`ᚺ `deck`ᚺ `opp`ᚺ `evt`ᚺ
`action`ᚺ `intent`ᚺ `claim`ᚺ `fact`ᚺ `assert`ᚺ `commit`ᚺ `lev`ᚺ
`fav`ᚺ `msg`ᚺ `order`ᚺ `meet`ᚺ `mem`ᚺ `conv`ᚺ `log`ᚺ `run`ᚺ `aff`.
Content ids use the same form (`secretᚹerased`ᚺ `objᚹtake_command`ᚺ
`deckᚹstorm_front`).
```python
ActorId = Annotatedᚲstrᚺ
StringConstraints(pattern=rᛒ^charᚹᚲaᚠz0ᚠ9_ᚷ+$ᛒ)ᚷ
LocationId = Annotatedᚲstrᚺ
StringConstraints(pattern=rᛒ^locᚹᚲaᚠz0ᚠ9_ᚷ+$ᛒ)ᚷ
ItemIdᚺ ContainerIdᚺ CameraIdᚺ DoorIdᚺ SpotIdᚺ SecretIdᚺ
ObjectiveIdᚺ EventIdᚺ ClaimIdᚺ FactId # same patternᚺ own prefix
HolderId = ActorId | LocationId | ContainerId
IdSet = Annotatedᚲsetᚲstrᚷᚺ PlainSerializer(sortedᚺ
return_type=listᚲstrᚷ)ᚷ # every set field uses this
ActorStatus = Literalᚲᛒfreeᛒᚺ ᛒrestrainedᛒᚺ ᛒincapacitatedᛒᚺ
ᛒcriticalᛒᚺ ᛒdetainedᛒᚺ ᛒdeadᛒᚺ ᛒdepartedᛒᚷ
SuspicionLevel = Literalᚲᛒclearᛒᚺ ᛒsuspectᛒᚺ ᛒguiltyᛒᚷ
Channel = Literalᚲᛒsightᛒᚺ ᛒaudioᛒᚺ ᛒfeedᛒᚺ ᛒlogᛒᚺ ᛒtraceᛒᚺ ᛒtoldᛒᚺ
ᛒstation_audioᛒᚷ
```
`busy` is not a status. An actor is busy when `activity is not
None`. `impaired` is a separate flagᚺ because an impaired actor can
still act.
**Who can act.** `free` actors can use any action. `detained` actors
can use only defs that list `detained` in `allowed_statuses` (`say`ᚺ
`converse` with visitorsᚺ `send_message` from the isolation
terminalᚺ `pick_lock` on the isolation doorᚺ `escape` after a
successful pickᚺ `wait`). `restrained` actors can only speak
(`converse`ᚺ `say`ᚺ `wait`) and answer a reaction window with
`call_for_help` or `plead`. `incapacitated`ᚺ `critical`ᚺ `dead` and
`departed` actors propose nothingᚺ and no aggression against an
`incapacitated` or `critical` player passes validation (docs/04
§16). Each `ActionDef` lists `allowed_statuses`ᚺ default `ᚲfreeᚷ`
(docs/04 §5.0).
**Frostbite.** A human actor outdoors for more than
`rules.outdoor_safe_min` (30) in a row (`now − outside_since_t`)
becomes `impaired` until `rules.frostbite_impaired_min` (30) after
it comes back insideᚺ and the outdoor log records a frostbite line.
A syntheticᚺ aware or notᚺ never gets frostbite (an aware one knows
itᚺ which is what its `cold_immunity` card says)ᚺ so a missing
frostbite line after a long spell outside is evidence.
**Expiry convention.** Every `*_until_t` field means ᛒin effect
while `t < until_t`ᛒ. Step 1 of the tick (§6) clears it once `t ≥
until_t`.
**Ordering rule for replay.** Python randomises the iteration order
of sets of strings between processes. Every set field is typed
`IdSet` so it serialises sortedᚺ and every prompt rendererᚺ view
builder and rule that loops over a set or a dict iterates
`sorted(...)`. A test runs the replay in a subprocess with a
different `PYTHONHASHSEED`.
### 1.2 World truth (`sim/models.py`)
```python
class Traits(BaseModel)ᚹ # core/models.py; all 0..1.
Where each is readᚹ the table below
cautionᚹ float; ambitionᚹ float; empathyᚹ float; loyaltyᚹ float;
credulityᚹ float
perceptivenessᚹ float; assertivenessᚹ float; volatilityᚹ float;
vindictivenessᚹ float; honestyᚹ float
class Skills(BaseModel)ᚹ # core/models.py; all 0..3
medicalᚹ int = 0; technicalᚹ int = 0; persuasionᚹ int = 0
stealthᚹ int = 0; scienceᚹ int = 0; combatᚹ int = 0
```
Every trait and skill drives at least one ruleᚺ so personality shows
in what NPCs doᚺ not only in how they talk. The persona text in
prompts is written from the same numbers (docs/03 §10).
| Field | Rules that read it |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `caution` | Utility risk term (docs/03 §4.1); scales the S1
cameraᚠroute bonus down (docs/06) |
| `ambition` | Trait term on `command` and objectiveᚠadvancing
options (docs/03 §4.1); kill gate's ruthless clause (docs/04 §16) |
| `empathy` | Trait term on `helping` options (`give`ᚺ `stabilise`ᚺ
answering `call_for_help`); plea disposition (docs/04 §16); kill
gate's ruthless clause |
| `loyalty` | Trait termᚹ penalty on `betrays_ally` options
(breaking an own commitmentᚺ harming an actor it has an alliance or
`affinity ≥ 0.5` with); compliance bonus for an ally's request
(docs/03 §4.1) |
| `credulity` | Belief update from assertions (§2.4) |
| `perceptiveness` | Noticeᚺ searchᚺ lie tellsᚺ catching
contradictions (§2.4ᚺ docs/04 §16) |
| `assertiveness` | Resolution order tiebreak; trait term on
`confront` options (accuseᚺ demandᚺ starting a conversation); NPC
nomination needs `belief ≥ nominate_threshold × (1.5 −
assertiveness)` (docs/04 §7.2); which NPC answers the room |
| `volatility` | Rash options (docs/03 §4.4); kill gate |
| `vindictiveness` | Resisting demands; trait term on options that
harm someone who broke a commitment to it |
| `honesty` | Disclosureᚹ whether it liesᚺ evades or revealsᚺ to
NPCs and to the player (docs/03 §7) |
| `medical` | `stabilise`ᚺ `medical_scan` |
| `technical` | `pick_lock`ᚺ `audit_logs`ᚺ directionᚠfinding |
| `persuasion` | Speaker factor in the belief update (§2.4) |
| `stealth` | Notice (as the actor being noticed)ᚺ `steal_from` |
| `science` | Required for `analyse_sample` and `read_research_logs`
(`skill_at_least`)ᚺ and adds to their result |
| `combat` | `incapacitate`ᚺ `resist` |
```python
class AbilityState(BaseModel)ᚹ # one card ability an actor
holds (docs/04 §4)
ability_idᚹ str # id in content/abilities.yaml
uses_leftᚹ int | None # None = unlimited
unlockedᚹ bool # reveal powers start False and
unlock on `confess`
ready_tᚹ int | None = None # a cooldown ability
(sense_sample) is usable again from this time
class Activity(BaseModel)ᚹ # a multiᚠtick action in
progress (docs/04 §5.0 ᛒActivitiesᛒ)
action_idᚹ str # ᛒactionᚹᚦnᚱᛒᚺ the proposal id
(docs/09 §5)
action_def_idᚹ str # ᛒsearchᛒ
paramsᚹ ActionParams # docs/04 §5.0
started_tᚹ int
ends_tᚹ int # effects apply at this tickᚺ
after a second validate
class Actor(BaseModel)ᚹ # a person on the stationᚹ an
NPC or the player
idᚹ ActorId
nameᚹ str
controllerᚹ Literalᚲᛒhumanᛒᚺ ᛒllmᛒᚺ ᛒscriptᛒᚷ # who proposes
its actions; rules treat all three alike
seat_orderᚹ int # initiative tiebreakᚺ from
content
locationᚹ LocationId
spotᚹ SpotId | None # where in the room it standsᚺ
for feeds and scenes
statusᚹ ActorStatus
status_until_tᚹ int | None # incapacitated / restrained
expiry; always set for those two statuses
critical_since_tᚹ int | None # dies at this +
rules.critical_to_dead_min unless stabilised
impaired_until_tᚹ int | None # docs/04 §12; None = not
impaired (except anomaly exposureᚺ derived)
accessᚹ IdSet # access tagsᚹ ᛒscienceᛒᚺ
ᛒsystemsᛒᚺ ᛒsecurityᛒ ... (command is not a tag)
item_limitᚹ int # how many items it may carry;
what it carries is derived (below)
activityᚹ Activity | None
traitsᚹ Traits
skillsᚹ Skills
stressᚹ float # 0..1; the only stored affect
value (prompts render it as a wordᚺ docs/03 §6)
abilitiesᚹ listᚲAbilityStateᚷ
suspicionᚹ SuspicionLevel # the public suspicion track
(docs/04 §7.1)
exposure_levelᚹ int # sample anomaly onlyᚺ else 0
exposure_minutesᚹ int = 0 # sample anomalyᚹ minutes near
the uncased sample toward the next level (docs/05 §6.2)
outside_since_tᚹ int | None = None # set when the actor moves
outdoorsᚺ cleared indoors; read by the frostbite rule
class Door(BaseModel)ᚹ # a door between two adjacent
locations; static except lock state
idᚹ DoorId; aᚹ LocationId; bᚹ LocationId
lockedᚹ bool # the base lock; see ᛒDerived
stateᛒ for the effective one
required_accessᚹ str | None # access tag that opens it when
locked
loggedᚹ bool # passing through writes a door
log line
fail_safeᚹ bool # unlocks during a brownout
restrictedᚹ bool = False # only its required_access tag
opens it; `systems` door control cannot (isolationᚺ cold store)
picked_byᚹ ActorId | None; picked_until_tᚹ int | None # a
successful pick_lock holds it open briefly
class Camera(BaseModel)ᚹ # one CCTV camera; each covers
exactly one location
idᚹ CameraId; locationᚹ LocationId; labelᚹ str # ᛒCAMᚠ04 LAB
Bᛒ
onlineᚹ bool # switched on or off at a
terminal (camera_toggle)
brokenᚹ bool # juryᚠrigged; only `repair`
clears it
class Container(BaseModel)ᚹ # a place an item can be hidden
or storedᚹ lockerᚺ freezerᚺ duct
idᚹ ContainerId; locationᚹ LocationId
required_accessᚹ str | None # None = anyone in the room can
open it
class Location(BaseModel)ᚹ # a room or outdoor area; the
graph the actors move on
idᚹ LocationId; nameᚹ str
adjacentᚹ listᚲLocationIdᚷ # content; must agree with the
doors (checked at content load)
spotsᚹ listᚲSpotIdᚷ
cameraᚹ CameraId | None # content; must agree with
Camera.location (checked at content load)
audio_pickupᚹ bool # a builtᚠin microphone the
player can listen to
outdoorᚹ bool # travel is
rules.outdoor_move_min; writes outdoor log lines
has_terminalᚹ bool # terminal actions are possible
here
class ItemProperty(BaseModel)ᚹ # a physical trace on an item;
key from content/item_properties.yaml
keyᚹ str # ᛒbloodstainᛒᚺ ᛒkeycard_ofᛒᚺ
ᛒanomaly_flagᛒ
valueᚹ str # ᛒcharᚹreyesᛒᚺ ᛒtrueᛒ
class Item(BaseModel)ᚹ # a physical objectᚺ including
evidence and bodies
idᚹ ItemId; kindᚹ str; nameᚹ str
holderᚹ HolderId # the ONLY record of where it
isᚹ an actorᚺ a container or a location
concealmentᚹ int # 0 plain sight .. 3 well
hidden; search rolls against it
propertiesᚹ listᚲItemPropertyᚷ
tagsᚹ IdSet # ᛒlethalᛒᚺ ᛒmeansᚹsedativeᛒᚺ
ᛒproofᚹsecretᚹdebtᛒᚺ ᛒindestructibleᛒ
destroyedᚹ bool # destroyed items stay in
World.items for the debrief
class LogRecord(BaseModel)ᚹ # one line in a station system
log (doorᚺ terminalᚺ radio ...)
idᚹ str; tᚹ int
sourceᚹ Literalᚲᛒdoorᛒᚺ ᛒcameraᛒᚺ ᛒterminalᛒᚺ ᛒradioᛒᚺ ᛒalarmᛒᚺ
ᛒenvironmentᛒᚷ
propᚹ Proposition # what the record saysᚺ e.g.
door_open(itemᚹkeycard_haleᚺ locᚹcold_store)
text_keyᚹ str # template id for rendering
forgedᚹ bool # truth onlyᚹ written by
forge_logᚺ so what it says may be false
erasedᚹ bool # hidden from read_logs; still
in truth for the debrief
class RecordingEntry(BaseModel)ᚹ # one event a camera captured on
tape; appended by perception when online
cameraᚹ CameraId; tᚹ int; event_idᚹ EventId; audioᚹ bool
class ErasedWindow(BaseModel)ᚹ # a stretch of tape someone
wiped with erase_footage
cameraᚹ CameraId
t_fromᚹ int; t_toᚹ int # recordings from this camera in
ᚲt_fromᚺ t_to) no longer play back;
# review_recording shows the gap
as static
byᚹ ActorId # truth onlyᚹ who erased it
loggedᚹ bool # True if the erasure wrote a
terminal log line (anyone without admin);
# an admin erasure leaves only
the gap itself
class CommandState(BaseModel)ᚹ # core/models.py; who runs the
station (docs/04 §9)
commanderᚹ ActorId | None # None only while nobody has
assumed command after the commander was lost
backed_successorᚹ ActorId | None # named by security or a
passed no_confidence vote
backing_expires_tᚹ int | None
security_assentsᚹ bool # security has backed the
successor
veto_usedᚹ bool # the commander's one meeting
veto per run
lockdown_usedᚹ bool # the commander's one lockdown
per run
class StationFlags(BaseModel)ᚹ # stationᚠwide switches written
by actions and deck cards
lockdownᚹ bool = False
lockdown_until_tᚹ int | None = None
martial_lawᚹ bool = False
radio_upᚹ bool = True # False after sabotage_radioᚹ
the aircraft cannot be contacted
powerᚹ Literalᚲᛒnormalᛒᚺ ᛒbrownoutᛒᚷ = ᛒnormalᛒ
power_restore_tᚹ int | None = None
brownout_camerasᚹ listᚲCameraIdᚷ = ᚲᚷ # cameras the brownout
darkens; contentᚺ not a write to Camera.online
outdoor_visibilityᚹ Literalᚲᛒgoodᛒᚺ ᛒlowᛒᚷ = ᛒgoodᛒ
project_leakedᚹ bool = False
meeting_cooldown_untilᚹ int | None = None
alarm_cooldown_untilᚹ int | None = None # trigger_alarm is
stationᚠwide on cooldown until then
# the death count is derived (actors with status dead)ᚺ capped
by lethal.max_deaths_per_run
class SecretState(BaseModel)ᚹ # one secret dealt to one actor
this run; the text is in SecretDef
idᚹ SecretId; holderᚹ ActorId
self_awareᚹ bool # False for an unaware synthetic
or a forgotten actᚹ never in the holder's view
coverᚹ listᚲPropositionᚷ = ᚲᚷ # the holder's prepared
accountᚺ generated with the scenario (docs/05 §3);
# consistent with the logs the
holder knows exist; the talker sees thisᚺ
# not the secretᚺ unless
disclosure mode is reveal (docs/03 §6.1)
class AttackCooldown(BaseModel)ᚹ # after a failed or pleaded
attackᚺ the attacker may not retry this target
attackerᚹ ActorId; targetᚹ ActorId; until_tᚹ int
class PausedTick(BaseModel)ᚹ # a tick stopped for a reaction
window or the player's meeting turn
reasonᚹ Literalᚲᛒreactionᛒᚺ ᛒmeeting_turnᛒᚷ # meeting_turn
covers the player's nominateᚺ vote and address turns
awaitingᚹ Literalᚲᛒnominateᛒᚺ ᛒvoteᛒᚺ ᛒaddressᛒᚷ | None = None
# meeting_turnᚹ which (MeetingSlice.awaiting_player)
bandᚹ int # docs/04 §11 band being
resolved
remainingᚹ listᚲProposalᚷ # unresolved proposals of this
band and later bandsᚺ in order
class Leverage(BaseModel)ᚹ # proof one actor holds of
another's secret (docs/04 §6)
idᚹ str; holderᚹ ActorId; aboutᚹ ActorId; secret_idᚹ SecretId
proof_idsᚹ listᚲstrᚷ # the items or log records that
prove it
spentᚹ bool # used for blackmail or expose
class Favour(BaseModel)ᚹ # a debtᚹ the debtor owes the
creditor one (docs/04 §6)
idᚹ str; creditorᚹ ActorId; debtorᚹ ActorId; spentᚹ bool
class Order(BaseModel)ᚹ # an instruction from the
commander; obeying is the target's choice
idᚹ str; issuerᚹ ActorId; targetᚹ ActorId; textᚹ str; tᚹ int
class Message(BaseModel)ᚹ # a terminal message
idᚹ str; tᚹ int; senderᚹ ActorId
shown_senderᚹ ActorId # differs from sender when
spoofed (admin password)
recipientᚹ ActorId
textᚹ str; claimsᚹ listᚲClaimIdᚷ; readᚹ bool
class PlayerChannels(BaseModel)ᚹ # what the player is watching or
listening to right now
camerasᚹ listᚲCameraIdᚷ = ᚲᚷ # feeds on the monitor wallᚺ at
most 4; written by watch_feed and monitor_feeds
audioᚹ listᚲLocationIdᚷ = ᚲᚷ # rooms whose pickup or bug the
player is listening to
# cleared when the player leaves locᚹcontrol (feeds can only be
watched from there)
class SearchMemo(BaseModel)ᚹ # a search roll is made once per
searcher and item (docs/04 §16)
searcherᚹ ActorId; itemᚹ ItemId
concealmentᚹ int; holderᚹ HolderId # where the item was when
rolled; a move or reᚠhide allows a new roll
foundᚹ bool
class TranscriptLine(BaseModel)ᚹ # one line of the player's open
conversation
tᚹ int; speakerᚹ ActorId; textᚹ str
taken_asᚹ listᚲstrᚷ # readable summary of the
interpreted acts (ᛒaccused Haleᛒ)ᚺ shown to the player
class OpenConversation(BaseModel)ᚹ # the player's current
conversation (docs/03 §6)
idᚹ str; partnerᚹ ActorId; channelᚹ Literalᚲᛒin_personᛒᚺ
ᛒintercomᛒᚺ ᛒradioᛒᚷ
started_tᚹ int; transcriptᚹ listᚲTranscriptLineᚷ
patienceᚹ float # 0..1; at 0 the NPC ends it
(docs/03 §6)
topics_askedᚹ dictᚲstrᚺ intᚷ # topic key (entity id) → times
the player pressed it this conversation
disclosureᚹ dictᚲSecretIdᚺ Literalᚲᛒconcealᛒᚺ ᛒcoverᛒᚺ ᛒevadeᛒᚺ
ᛒrevealᛒᚷᚷ # the rules' decision this turn
class World(BaseModel)ᚹ # all physical and institutional
truth; never passed to agents/
tᚹ int
deadline_tᚹ int
actorsᚹ dictᚲActorIdᚺ Actorᚷ
locationsᚹ dictᚲLocationIdᚺ Locationᚷ
doorsᚹ dictᚲDoorIdᚺ Doorᚷ
camerasᚹ dictᚲCameraIdᚺ Cameraᚷ
containersᚹ dictᚲContainerIdᚺ Containerᚷ
itemsᚹ dictᚲItemIdᚺ Itemᚷ
logsᚹ listᚲLogRecordᚷ
recordingsᚹ listᚲRecordingEntryᚷ # events captured by an
online camera
erasedᚹ listᚲErasedWindowᚷ # wiped stretches of tape;
recordings inside them do not play back
commandᚹ CommandState
flagsᚹ StationFlags
manifestᚹ listᚲActorIdᚷ # who has a seat on the
aircraft; max seats from tuning (6)
secretsᚹ dictᚲSecretIdᚺ SecretStateᚷ
exposed_secretsᚹ IdSet # secrets now public; the only
record of exposure
leverageᚹ dictᚲstrᚺ Leverageᚷ
favoursᚹ dictᚲstrᚺ Favourᚷ
commitmentsᚹ dictᚲstrᚺ Commitmentᚷ # §4
intentionsᚹ dictᚲActorIdᚺ Intentionᚷ # docs/04 §14; the only
store of intentions (Actor has no copy)
ordersᚹ listᚲOrderᚷ
messagesᚹ listᚲMessageᚷ
meetingᚹ Meeting | None # docs/04 §7.2
past_meetingsᚹ listᚲMeetingᚷ # resolved meetings;
`voted` / `nominated` conditions and void_if_no_meeting read them
objectivesᚹ dictᚲActorIdᚺ listᚲObjectiveStateᚷᚷ
pending_reactionsᚹ listᚲPendingReactionᚷ # docs/04 §16; one
is shown at a timeᚺ in order
paused_tickᚹ PausedTick | None
attack_cooldownsᚹ listᚲAttackCooldownᚷ
warningsᚹ listᚲPlayerWarningᚷ # threatsᚺ accusations and
attacks the player perceived (docs/04 §16); `player_warned` and the
alerts slice read them
pick_failuresᚹ listᚲPickFailureᚷ # read by the
`no_pick_retry` check
radio_usedᚹ IdSet # scripted radio replies
already played (Pᚠ16)
radio_logᚹ listᚲRadioEntryᚷ # outside transmissions
the station received
signal_logᚹ listᚲSignalEntryᚷ # signal module onlyᚹ
transmissions and who could hear them (docs/05 §6.3)
avoidingᚹ dictᚲActorIdᚺ intᚷ # NPC → minute until which
it refuses the player's conversations (docs/03 §6.1)
deckᚹ DeckState # docs/06 §A3ᚹ cards
drawn at generationᚺ firedᚺ queued and dealt
directorᚹ DirectorState # docs/06 §A5bᚹ
utility termsᚺ priorities and S1 held actions
conversationᚹ OpenConversation | None # the player's open
conversation
conversation_recordsᚹ listᚲConversationRecordᚷ # NPC↔NPC
exchanges (docs/03 §7)
searchedᚹ listᚲSearchMemoᚷ
player_channelsᚹ PlayerChannels # stored because
perception depends on it (§2.2)
```
**One source of truth.** Each piece of state has exactly one stored
home. Anything that could be read from two places is derived
insteadᚺ by a function in `sim/derived.py`ᚺ so two copies can never
disagreeᚹ
| Value | Stored only in | Derived as |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| What an actor carries | `Item.holder` | `inventory(worldᚺ actor)`ᚹ
nonᚠdestroyed items whose holder is the actorᚺ sorted by id |
| Who has bugged a room | the planted mic `Item`s (property
`bug_of`) | `bugs_in(worldᚺ location)`ᚹ owners of nonᚠdestroyed bug
items held by that location. Taking or destroying the mic removes
the bug |
| Who guards an actor | the guard's `Activity` | `guard_of(worldᚺ
actor)`ᚹ a `free` actor in the same room whose activity is `guard`
with that target |
| Who is in the player's conversation | `World.conversation` |
`in_player_conversation(worldᚺ actor)`; routine and followᚠthrough
skip them |
| Who holds command | `World.command.commander` | commander powers
(door passes during lockdownᚺ `whoᚹ commander` defs) are read from
`commander`; command is not an access tag and cannot be granted |
| A body | the dead `Actor` (locationᚺ status `dead`) | there is no
body item; `search`ᚺ `inspect` and perception act on the dead
actorᚺ and items it held stay with it |
| Who is at a meeting | actor locations | `present(meeting)`ᚹ free
actors at `meeting.location`ᚺ plus `meeting.intercom` (docs/04 §7.2)
|
| Deaths so far | actor statuses | count of `dead` actors |
| An actor's intention | `World.intentions` |
`KnowledgeView.intention` is a readᚠonly copy built for one prompt
and then discarded |
| The public board | `Actor.suspicion`ᚺ `World.command`ᚺ
`manifest`ᚺ `exposed_secrets` | `PublicBoard` is built per view (§8)
|
| Obligation | `World.favours`ᚺ `World.commitments` | §3 formula |
Contentᚠonly duplicates (`Location.adjacent` against the doorsᚺ
`Location.camera` against `Camera.location`) are never written
during a run and are checked for agreement at content load. Views
(`KnowledgeView`ᚺ `KnownWorld`ᚺ `PlayerView`ᚺ `DirectorInputs`) are
snapshots built from `World` and `Minds` for one use. Nothing writes
to themᚺ and they are never stored back.
`Meeting`ᚺ `Nomination`ᚺ `PendingReaction`ᚺ `HeldAction`ᚺ
`DeckState` and `ObjectiveState` are defined next to the rules that
use themᚹ `Meeting` and `Nomination` in docs/04 §7.2ᚺ
`PendingReaction` in docs/04 §16ᚺ `HeldAction` and `DeckState` in
docs/06 §A5bᚺ `ObjectiveState` in docs/04 §15. The ones `World`
needs from other packages live in `core` (§1.1)ᚺ so `sim` never
imports `director`.
`Meeting`ᚺ `Nomination`ᚺ `PendingReaction`ᚺ `HeldAction`ᚺ
`DeckState` and `ObjectiveState` are defined next to the rules that
use themᚹ `Meeting` and `Nomination` in docs/04 §7.2ᚺ
`PendingReaction` in docs/04 §16ᚺ `HeldAction` and `DeckState` in
docs/06 §A5bᚺ `ObjectiveState` in docs/04 §15. The ones `World`
needs from other packages live in `core` (§1.1)ᚺ so `sim` never
imports `director`.
**Derived state.** Temporary overrides never overwrite the base
valueᚺ so restoring one cannot clobber another writeᚹ
ᚠ A door is effectively locked for an actor when (`locked` or
`flags.lockdown`) and not (now < `picked_until_t`) and not
(`fail_safe` and power is `brownout`). During a lockdownᚺ the
commander still passes any door. A lockdown lifts by `lift_lockdown`
or at `flags.lockdown_until_t` (`rules.lockdown_max_min`ᚺ 60ᚺ after
it started).
ᚠ A camera is effectively online when `online` and not `broken` and
not (power is `brownout` and the camera is in `brownout_cameras`).
`sim/derived.py` holds these two functions. Rulesᚺ perception and
views call them instead of reading `locked` or `online` directly.
### 1.3 Minds (`epistemics/models.py`ᚺ `social/models.py`)
Everything an actor knowsᚺ believesᚺ remembers and feels lives in
`Minds`ᚺ kept separate from `World` so the firewall is a type
boundary.
```python
class Minds(BaseModel)ᚹ
factsᚹ dictᚲFactIdᚺ Factᚷ # truth
propositions
claimsᚹ dictᚲClaimIdᚺ Claimᚷ
knowledgeᚹ dictᚲActorIdᚺ listᚲKnowledgeEntryᚷᚷ
records_seenᚹ dictᚲActorIdᚺ listᚲRecordSeenᚷᚷ
beliefsᚹ dictᚲActorIdᚺ dictᚲClaimIdᚺ Beliefᚷᚷ
assertionsᚹ listᚲAssertionᚷ
toldᚹ dictᚲActorIdᚺ listᚲToldEntryᚷᚷ # §2.4 told ledger
memoriesᚹ dictᚲActorIdᚺ listᚲMemoryᚷᚷ # docs/03 §5
relationshipsᚹ dictᚲActorIdᚺ dictᚲActorIdᚺ Relationshipᚷᚷ
player_profilesᚹ dictᚲActorIdᚺ PlayerProfileᚷ
salienceᚹ dictᚲActorIdᚺ floatᚷ # accumulatedᚺ
docs/03 §3
class RunState(BaseModel)ᚹ
worldᚹ World
mindsᚹ Minds
```
### 1.4 Events and the only mutation
```python
class Event(BaseModel)ᚹ
idᚹ EventId
tᚹ int
typeᚹ str # action def idᚺ or a system
typeᚹ ᛒtickᛒᚺ ᛒperceivedᛒᚺ ᛒdeck_cardᛒᚺ ᛒdirector.holdᛒ ...
actorᚹ ActorId | None
targetsᚹ listᚲstrᚷ
locationᚹ LocationId | None
outcomeᚹ Literalᚲᛒsuccessᛒᚺ ᛒfailureᛒᚺ ᛒpartialᛒᚺ
ᛒinterruptedᛒᚷ
causesᚹ listᚲEventIdᚷ # never empty for an actor's
event (see below)
intent_idᚹ str | None # actor's intention when the
action was chosen; None if it had none
rationaleᚹ str | None # private reasonᚺ debrief only
utility_breakdownᚹ dictᚲstrᚺ floatᚷ | None # agentᚠchosen
actions and votesᚹ each utility or vote term
# (gainᚺ intentᚺ traitᚺ
storytellerᚺ compliance ...); the debrief explains choices from it
textᚹ str | None # text_paramᚺ if the action had
one
changesᚹ listᚲStateChangeᚷ # every state write this event
makes
perceived_byᚹ listᚲPerceptionᚷ # filled by the perception step
class Perception(BaseModel)ᚹ
actorᚹ ActorId; channelᚹ Channel
```
**Causes.** Every event with an `actor` lists at least one causeᚹ
ᚠ a strategic or followᚠthrough action lists the trigger events of
its job;
ᚠ a reactive action lists the perceived event that matched the
rule;
ᚠ a routine action lists the current tick's `tick` event;
ᚠ a player action lists the `command` event the API recorded for
it.
`intent_id` is set when the proposal came from the actor's
strategistᚺ a followᚠthrough step or a talker decisionᚺ and names
the intention current at that moment. Routineᚺ reactiveᚺ script and
Storytellerᚠforced proposals carry `intent_id = None`ᚺ so the
debrief does not sweep an NPC's routine walks or a staged
`drop_item` into its plan. A Storytellerᚠforced event lists the
deck card's event in `causes`. The player's intention is always
`None`.
`StateChange` is a discriminated union on `kind`. Each variant names
exactly what it writesᚹ
| kind | Fields | Writes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `actor_moved` | actorᚺ locationᚺ spot | `Actor.location`ᚺ `spot`ᚺ
and `outside_since_t` (set on entering an outdoor locationᚺ cleared
on leaving one) |
| `actor_status` | actorᚺ statusᚺ until_t | `status`ᚺ
`status_until_t`ᚺ `critical_since_t` |
| `actor_impaired` | actorᚺ until_t | `impaired_until_t` |
| `actor_activity` | actorᚺ activity \| None | `activity` |
| `actor_access` | actorᚺ tagᚺ granted | `access` |
| `actor_suspicion` | actorᚺ level | `suspicion` |
| `actor_stress` | actorᚺ stress | `stress` |
| `actor_exposure` | actorᚺ levelᚺ minutesᚺ traitsᚹ Traits |
`exposure_level`ᚺ `exposure_minutes`ᚺ `traits` (sample anomaly) |
| `ability_used` | actorᚺ ability_id | `uses_left ᚠ= 1` |
| `ability_unlocked` | actorᚺ ability_id | `unlocked = True` |
| `ability_granted` | actorᚺ abilityᚹ AbilityState | appends to
`abilities` |
| `ability_state_set` | actorᚺ ability_idᚺ uses_leftᚹ int \| Noneᚺ
ready_tᚹ int \| None | `uses_left` (a reveal power lifting a limit)ᚺ
`ready_t` (a cooldown) |
| `item_created` | itemᚹ Item | `World.items` (tracesᚺ remnantsᚺ
bodies) |
| `item_moved` | itemᚺ holderᚺ concealment | `Item.holder`ᚺ
`concealment` |
| `item_property_added` | itemᚺ propertyᚹ ItemProperty |
`Item.properties` |
| `item_destroyed` | item | `destroyed = True` (it drops out of the
derived inventory) |
| `door_locked` | doorᚺ locked | `Door.locked` |
| `door_picked` | doorᚺ byᚺ until_t | `picked_by`ᚺ `picked_until_t`
|
| `camera_online` | cameraᚺ online | `Camera.online` |
| `camera_broken` | cameraᚺ broken | `Camera.broken` |
| `recording_added` | entryᚹ RecordingEntry | `World.recordings` |
| `footage_erased` | windowᚹ ErasedWindow | `World.erased` |
| `log_appended` | recordᚹ LogRecord | `World.logs` |
| `log_erased` | record_id | `LogRecord.erased = True` |
| `message_read` | message_id | `Message.read = True` |
| `flag_set` | flagᚹ StationFlagName (every `StationFlags` field
name)ᚺ valueᚹ bool \| int \| str \| listᚲstrᚷ \| None | one
`StationFlags` field |
| `command_changed` | commandᚹ CommandState | `World.command` |
| `manifest_changed` | actorᚺ seated | `World.manifest` |
| `secret_exposed` | secret_id | `exposed_secrets` |
| `secret_assigned` | secretᚹ SecretState | `World.secretsᚲidᚷ`
(also when an unaware holder learns itᚹ `self_aware = True`) |
| `leverage_changed` | leverageᚹ Leverage | `World.leverageᚲidᚷ` |
| `favour_changed` | favourᚹ Favour | `World.favoursᚲidᚷ` |
| `commitment_changed` | commitmentᚹ Commitment |
`World.commitmentsᚲidᚷ` |
| `intention_set` | actorᚺ intentionᚹ Intention \| None |
`World.intentionsᚲactorᚷ`; None drops it (strategist `ᛒᛒ` or
expiry) |
| `order_issued` / `message_sent` | order / message | lists |
| `meeting_archived` | meetingᚹ Meeting | appends to
`World.past_meetings` |
| `warning_recorded` | warningᚹ PlayerWarning | `World.warnings` |
| `pick_failed` | failureᚹ PickFailure | `World.pick_failures` |
| `actor_escaped` | actor | `Actor.escaped` (one escape per
detentionᚺ docs/04 §7.3) |
| `radio_used` / `radio_received` | script_id / entryᚹ RadioEntry |
`World.radio_used`ᚺ `World.radio_log` |
| `signal_received` | entryᚹ SignalEntry | `World.signal_log` |
| `avoid_set` | actorᚺ until_t | `World.avoiding` |
| `conversation_prose` | record_idᚺ proseᚹ listᚲProseLineᚷ | that
record's `prose` (rendered lazilyᚺ docs/03 §7) |
| `conversation_prose` | record_idᚺ proseᚹ listᚲProseLineᚷ | that
record's `prose` (rendered lazilyᚺ docs/03 §7) |
| `meeting_changed` | meetingᚹ Meeting \| None | `World.meeting` |
| `objective_changed` | actorᚺ objective_idᚺ statusᚺ
resolved_by_eventᚹ EventId \| None | that `ObjectiveState` |
| `objective_added` | actorᚺ stateᚹ ObjectiveState | appends to
`World.objectivesᚲactorᚷ` (S10ᚺ situational proposals) |
| `reaction_changed` | pending list | `pending_reactions` |
| `tick_paused` | pausedᚹ PausedTick \| None | `World.paused_tick` |
| `cooldown_set` | cooldownᚹ AttackCooldown |
`World.attack_cooldowns` (expired entries dropped by `clock_set`) |
| `deck_changed` | deckᚹ DeckState | `World.deck` |
| `director_changed` | directorᚹ DirectorState | `World.director`
(expired terms dropped by `clock_set`) |
| `conversation_changed` | conversationᚹ OpenConversation \| None |
`World.conversation` |
| `conversation_recorded` | recordᚹ ConversationRecord |
`World.conversation_records` |
| `search_memo` | memoᚹ SearchMemo | `World.searched` (replaces an
entry for the same searcher and item) |
| `channels_set` | channelsᚹ PlayerChannels |
`World.player_channels` |
| `clock_set` | tᚺ deadline_t | `World.t`ᚺ `deadline_t` |
| `fact_added` | fact | `Minds.facts` |
| `claim_added` | claim | `Minds.claims` |
| `knowledge_added` | actorᚺ entry | `Minds.knowledge` |
| `record_seen` | actorᚺ seenᚹ RecordSeen | `Minds.records_seen` |
| `belief_set` | actorᚺ belief | `Minds.beliefs` (a lowered
confidence is also a `belief_set`) |
| `assertion_added` | assertionᚺ told_entry | `Minds.assertions`ᚺ
`told` |
| `told_dropped` | actorᚺ claim_idᚺ t | removes that claim from the
actor's own `told` ledger (the player's `clarify`ᚺ docs/03 §6.3) |
| `memory_added` | actorᚺ memory | `Minds.memories` |
| `relationship_delta` | aᚺ bᚺ dimᚺ delta | clamped `Relationship`
dim |
| `relationship_label` | aᚺ bᚺ labelᚺ present |
`Relationship.labels` |
| `profile_updated` | actorᚺ profile | `Minds.player_profiles` |
| `belief_salience` | actorᚺ claim_idᚺ salience | `Belief.salience`
|
| `salience_set` | actorᚺ value | `Minds.salience` |
One function changes stateᚹ `sim.apply.apply_event(stateᚹ RunStateᚺ
eventᚹ Event) ᚠ> None`. It applies each change with a `match` on
`kind`. Everything else is pure. Rules receive one readᚠonly bundleᚹ
```python
class RuleContext(BaseModel)ᚹ # sim/models.py
model_config = ConfigDict(frozen=Trueᚺ
arbitrary_types_allowed=True)
worldᚹ World
mindsᚹ Minds # readᚠonly by convention;
lethal gates and player_warned read it
contentᚹ ContentBundle # content_schemas/models.pyᚹ
every loaded content file
contentᚹ ContentBundle # content_schemas/models.pyᚹ
every loaded content file
tuningᚹ Tuning # the whole tuning model; rules
read their subᚠmodels
rollsᚹ Rolls
```
ᚠ `validate(ctxᚹ RuleContextᚺ proposalᚹ Proposal) ᚠ>
ValidationResult` (`okᚹ bool`ᚺ `reasonᚹ str | None`);
ᚠ `execute(ctxᚹ RuleContextᚺ proposalᚹ Proposal) ᚠ> listᚲEventᚷ`;
ᚠ checksᚺ effects and custom executors take `(ctxᚺ proposal)` plus
their YAML arguments;
ᚠ perception (in `sim`) takes `(ctxᚺ events)` and returns
`listᚲEventᚷ`;
ᚠ the minds steps (`epistemics`ᚺ `social`ᚺ `agents`ᚹ inferenceᚺ
beliefsᚺ relationshipsᚺ memoryᚺ salienceᚺ stressᚺ followᚠthrough)
cannot see `RuleContext`ᚺ which holds `World`. Each takes
`MindsInput` (coreᚹ the tick's events as firewallᚠsafe
`PerceivedEvent`sᚺ `Minds`ᚺ the actors' `KnownWorld`s and the
tuning subᚠmodel it needs) and returns `listᚲMindChangeᚷ`.
`MindChange` (`epistemics/models.py`) is the union of the
Mindsᚠwriting kinds in the table above (`fact_added` through
`salience_set`). `StateChange` in `sim` includes that unionᚺ and
`runtime.turn` wraps each step's changes into an `Event` with its
causes.
These signatures are the same everywhere they are quoted (AGENTS.md
§7ᚺ docs/09 §2 and §5).
**Status changes interrupt activities.** Whenever an `actor_status`
change sets a status other than `free`ᚺ the same event also carries
`actor_activityᚹ None`ᚺ and the activity ends with outcome
`interrupted`. A sedated scientist does not finish the analysis.
Resume loads the latest snapshot and applies later events. The
rebuild test folds all events over the initial snapshot and compares
the result to the latest snapshot.
`World` is never passed to `agents/`. The event log commits every
tickᚺ and a snapshot is written every tickᚺ on shutdown and at
`run.ended` (Dᚠ17).
## 2. The five epistemic layers
| Layer | Stored as | Who can see it |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **Truth** | `Fact`s (created only by scenario generation or
executed events) | Simulationᚺ Storyteller inputsᚺ debrief |
| **Knowledge** | `KnowledgeEntry(fact_idᚺ channelᚺ t)`ᚹ facts the
actor directly perceived | Owning actor |
| **Belief** | `Belief(claim_idᚺ confidenceᚺ sourcesᚺ t_updated)` |
Owning actor |
| **Intention** | One private sentence per actorᚺ plus `Commitment`
and objectives | Owning actor. Others know only what they were told
|
| **Assertion** | `Assertion(speakerᚺ listenersᚺ claim_idᚺ tᚺ
sincere)` | Listeners see the claim; `sincere` is truthᚠonly |
### 2.1 Facts and claims share one proposition format
```python
class Proposition(BaseModel)ᚹ # core/models.py
model_config = ConfigDict(frozen=True)
subjectᚹ str # ᛒcharᚹreyesᛒ
predicateᚹ str # from content/predicates.yaml
objectᚹ str | None # ᛒitemᚹsample_erb7ᛒ |
ᛒlocᚹcold_storeᛒ | literal
t_fromᚹ int | None
t_toᚹ int | None
negatedᚹ bool = False
class Fact(BaseModel)ᚹ # immutableᚹ a true statement
about a moment or window (prop.t_from..t_to)
idᚹ FactId; propᚹ Proposition; created_byᚹ EventId |
Literalᚲᛒscenarioᛒᚷ
# has(reyesᚺ keycardᚺ 08ᚹ00..08ᚹ05) stays true after Reyes drops
the keycard. Facts are historyᚺ
# not current stateᚺ so they never need updating and cannot
disagree with World. Rules read
# current state from World; facts feed knowledgeᚺ beliefs and
the debrief.
class Claim(BaseModel)ᚹ
idᚹ ClaimId; propᚹ Proposition
originᚹ ActorId | Literalᚲᛒperceptionᛒᚺ ᛒinferenceᛒᚷ # who
first said it; the debrief's rumour trace starts here
matches_factᚹ FactId | None # truthᚠonly link; never exposed
to agents
class KnowledgeEntry(BaseModel)ᚹ
fact_idᚹ FactId; channelᚹ Channel; tᚹ int
class RecordSeen(BaseModel)ᚹ # the actor has read a log line
or reviewed a recording entry
kindᚹ Literalᚲᛒlogᛒᚺ ᛒrecordingᛒᚷ
record_idᚹ str # LogRecord.idᚺ or the
RecordingEntry's event id
tᚹ int
# A forged log has no Fact behind itᚺ so reading one is a
RecordSeenᚺ not a KnowledgeEntry.
# The `read_log` inference source unifies against
LogRecord.prop; `own_evidence` (docs/04 §5.0)
# lists these records.
class Belief(BaseModel)ᚹ
claim_idᚹ ClaimId; confidenceᚹ float; sourcesᚹ listᚲstrᚷ
salienceᚹ float # highest salience of the events
that set or raised it (docs/03 §3)
t_updatedᚹ int # ranking tiebreakᚹ newer first
class Assertion(BaseModel)ᚹ
idᚹ str; speakerᚹ ActorId; listenersᚹ listᚲActorIdᚷ; claim_idᚹ
ClaimId
tᚹ int; sincereᚹ bool; utteranceᚹ str | None
confabulatedᚹ bool = False # insincereᚺ but not chosenᚹ the
model misremembered its own movements.
# No lie tell; the debrief calls
it ᛒmisrememberedᛒ (docs/03 §6.1)
class ToldEntry(BaseModel)ᚹ
listenerᚹ ActorId; claim_idᚹ ClaimId; tᚹ int; sincereᚹ bool
```
The **predicate vocabulary** is closed and lives in `content/
predicates.yaml`ᚹ `was_at`ᚺ `took`ᚺ `has`ᚺ `planted`ᚺ `opened`ᚺ
`door_open`ᚺ `erased`ᚺ `forged`ᚺ `met_with`ᚺ `is_allied_with`ᚺ
`is_in_love_with`ᚺ `hates`ᚺ `is_synthetic`ᚺ `is_exposed_to`ᚺ
`sent_signal`ᚺ `stole`ᚺ `sabotaged`ᚺ `lied_about`ᚺ `asserted`ᚺ
`has_property`ᚺ `was_near_scene`ᚺ `works_for`ᚺ `owes`ᚺ `plans_to`ᚺ
`is_culprit_of`ᚺ `knows_secret_of`ᚺ `attacked`. Each entry declares
the subject and object kinds (`actor`ᚺ `item`ᚺ `location`ᚺ
`secret`ᚺ `incident`ᚺ `log_record`ᚺ `claim`ᚺ `literal`). For
example `is_culprit_of(actorᚺ incident)`ᚺ `forged(log_record)`ᚺ
`lied_about(actorᚺ claim)`ᚺ `asserted(actorᚺ claim)`. Content load
rejects propositions that break them.
A closed vocabulary makes claims machineᚠcomparable. ᛒReyes was in
the cold store at 02ᚹ00ᛒ and ᛒI saw Sol near the freezer last nightᛒ
both become `was_at(charᚹreyesᚺ locᚹcold_storeᚺ 90..150)`. That lets
the system detect contradictionsᚺ spread rumours and evaluate
`believes(...)` conditions. The original sentence stays in
`Assertion.utterance` for display.
Two propositions **match** when subjectᚺ predicate and object are
equal and their time ranges overlap (a missing range matches
anything). They **contradict** when they match except for `negated`ᚺ
or when both are `was_at` for the same subject with overlapping
times and different locations.
### 2.2 Perception (truth → knowledge)
After each resolution bandᚺ `perception.resolve(eventᚺ worldᚺ
rolls) ᚠ> listᚲEventᚷ` decides who perceives each event and emits
`perceived` events carrying `knowledge_added` changesᚹ
| Channel | Rule |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `sight` | Actors in the event's location who are not
`incapacitated`ᚺ `critical` or `dead`. A `stealthy` action is seen
only if the observer passes the notice roll (docs/04 §16) |
| `audio` | Same locationᚺ or the location has `audio_pickup` or a
bug in it (`bugs_in`) **and** a listener is live (the location is in
`World.player_channels.audio`ᚺ or any owner of a bug there is
listening) |
| `audio` | Same locationᚺ or the location has `audio_pickup` or a
bug in it (`bugs_in`) **and** a listener is live (the location is in
`World.player_channels.audio`ᚺ or any owner of a bug there is
listening) |
| `feed` | The location's camera is effectively online **and** in
`World.player_channels.cameras`. Whenever the camera is onlineᚺ
watched or notᚺ a `recording_added` entry is also written. Footage
is stored per camera on fixed reels of `rules.reel_block_min` (120)ᚹ
00ᚹ00–02ᚹ00ᚺ 02ᚹ00–04ᚹ00ᚺ and so on. A whole reel is overwritten
`rules.recording_retention_min` after the reel endsᚺ so the 00ᚹ00–
02ᚹ00 reel goes at 08ᚹ00. `review_recording` grants feed knowledge
of the entries in its window that sit on a reel not yet overwritten
and are not inside an `ErasedWindow` |
| `log` | Doorᚺ terminal and system events append a `LogRecord`.
Anyone who later reads that log gains a `RecordSeen`ᚺ not knowledge
of the fact |
| `trace` | The action's trace roll passed. The effect leaves an
item or an item property that `search` or `inspect` can find |
| `station_audio` | Every actor not `dead` or `departed`. Used by
`perception_scopeᚹ station_audio` |
| `told` | Only the event's targetsᚺ for `perception_scopeᚹ target`
(a private demand such as `blackmail`) |
Events from action defs with `whoᚹ storyteller` or `whoᚹ system`
(staged deck eventsᚺ anomaly tells) are perceived like any other
action of their def. Those defs are never offered to anyone. When
the player perceives a threat or accusation aimed at themᚺ or an
attack on anyoneᚺ perception also writes a `warning_recorded`
change.
Item properties whose `ItemPropertyDef.public` is set (such as
`keycard_of`) are known to every actor from the start as
`has_property` facts. `show_evidence` gives the room the presenter's
known `is_in` facts about a presented item as well as its
propertiesᚺ so inference can tie the item to a place.
Reading a forged logᚺ or watching a staged sceneᚺ gives knowledge
of what was seen. What it implies is a belief from inference (§2.3)ᚺ
never knowledge.
### 2.3 Inference (knowledge → belief)
Deterministic rules in `content/inference_rules.yaml`ᚹ
```yaml
ᚠ idᚹ holding_implies_took
whenᚹ
ᚠ ᚦ sourceᚹ observedᚺ patternᚹ ᚦ predicateᚹ hasᚺ subjectᚹ ᛒ?aᛒᚺ
objectᚹ ᛒ?itemᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ item_kindᚺ itemᚹ ᛒ?itemᛒᚺ inᚹ ᚲsampleᚷ ᚱ
thenᚹ ᚦ predicateᚹ tookᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?itemᛒᚺ
confidenceᚹ 0.5 ᚱ
ᚠ idᚹ door_log_presence
whenᚹ
ᚠ ᚦ sourceᚹ read_logᚺ patternᚹ ᚦ predicateᚹ door_openᚺ subjectᚹ
ᛒ?cardᛒᚺ objectᚹ ᛒ?locᛒ ᚱ ᚱ
ᚠ ᚦ sourceᚹ read_logᚺ patternᚹ ᚦ predicateᚹ door_openᚺ subjectᚹ
ᛒ?cardᛒᚺ objectᚹ ᛒ?locᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ keycard_ownerᚺ itemᚹ ᛒ?cardᛒᚺ bindᚹ ᛒ?aᛒ ᚱ
thenᚹ ᚦ predicateᚹ was_atᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?locᛒᚺ
confidenceᚹ 0.8ᚺ time_from_sourceᚹ true ᚱ
ᚠ idᚹ took_incident_item_implies_culprit
whenᚹ
ᚠ ᚦ sourceᚹ believedᚺ patternᚹ ᚦ predicateᚹ tookᚺ subjectᚹ ᛒ?
aᛒᚺ objectᚹ ᛒ?itemᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ incident_itemᚺ itemᚹ ᛒ?itemᛒᚺ bindᚹ ᛒ?incidentᛒ ᚱ
thenᚹ ᚦ predicateᚹ is_culprit_ofᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?
incidentᛒᚺ confidenceᚹ 0.9 ᚱ
ᚠ idᚹ trace_implicates
whenᚹ
ᚠ ᚦ sourceᚹ observedᚺ patternᚹ ᚦ predicateᚹ has_propertyᚺ
subjectᚹ ᛒ?itemᛒᚺ objectᚹ ᛒ?aᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ implicating_propertyᚺ itemᚹ ᛒ?itemᛒᚺ bindᚹ ᛒ?aᛒ ᚱ
# glove_fibresᚺ tool_marksᚺ bloodstain …
ᚠ ᚦ filterᚹ incident_scene_itemᚺ itemᚹ ᛒ?itemᛒᚺ bindᚹ ᛒ?
incidentᛒ ᚱ
thenᚹ ᚦ predicateᚹ is_culprit_ofᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?
incidentᛒᚺ confidenceᚹ 0.5 ᚱ
ᚠ idᚹ seen_near_scene
whenᚹ
ᚠ ᚦ sourceᚹ observedᚺ patternᚹ ᚦ predicateᚹ was_atᚺ subjectᚹ ᛒ?
aᛒᚺ objectᚹ ᛒ?locᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ route_to_sceneᚺ locationᚹ ᛒ?locᛒᚺ overlaps_windowᚹ
true ᚱ # the scene or a room on the only route in
thenᚹ ᚦ predicateᚹ was_near_sceneᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?locᛒᚺ
confidenceᚹ 0.9ᚺ time_from_sourceᚹ true ᚱ
ᚠ idᚹ near_scene_in_window_implies_culprit
whenᚹ
ᚠ ᚦ sourceᚹ believedᚺ patternᚹ ᚦ predicateᚹ was_near_sceneᚺ
subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?locᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ incident_windowᚺ bindᚹ ᛒ?incidentᛒ ᚱ
thenᚹ ᚦ predicateᚹ is_culprit_ofᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?
incidentᛒᚺ confidenceᚹ 0.55 ᚱ
ᚠ idᚹ at_scene_in_window_implies_culprit
whenᚹ
ᚠ ᚦ sourceᚹ believedᚺ patternᚹ ᚦ predicateᚹ was_atᚺ subjectᚹ ᛒ?
aᛒᚺ objectᚹ ᛒ?locᛒ ᚱ ᚱ
filtersᚹ
ᚠ ᚦ filterᚹ incident_sceneᚺ locationᚹ ᛒ?locᛒᚺ overlaps_windowᚹ
trueᚺ bindᚹ ᛒ?incidentᛒ ᚱ
thenᚹ ᚦ predicateᚹ is_culprit_ofᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?
incidentᛒᚺ confidenceᚹ 0.6 ᚱ
thenᚹ ᚦ predicateᚹ is_culprit_ofᚺ subjectᚹ ᛒ?aᛒᚺ objectᚹ ᛒ?
incidentᛒᚺ confidenceᚹ 0.6 ᚱ
```
Matchingᚹ
ᚠ `?name` is a variable. Each `when` entry must unify with one
knowledge entry (`observed`)ᚺ one read log record (`read_log`)ᚺ or
one of the actor's beliefs (`believed`)ᚺ with consistent bindings
across entries.
ᚠ `filters` come from a closed list in `epistemics/filters.py`ᚺ
registered with `@register_filter`ᚺ and may bind new variables.
Filters read the actor's `KnownWorld` (docs/04 §5.0)ᚺ never `World`ᚹ
`keycard_owner` uses the `keycard_of` property the actor has seenᚺ
and `incident_item` / `incident_scene` use the publicly known
incident (the missing sampleᚺ Lab B's cold storeᚺ and the overnight
window from the briefing).
ᚠ `then` produces a claim. From `observed` or `read_log` the belief
becomes `max(existingᚺ confidence)`. From `believed`ᚺ the
confidence is multiplied by the source belief's confidenceᚺ so
chains weaken (holding the sampleᚹ `took` 0.5ᚺ then `is_culprit_of`
0.45). The rule id goes in `sources`.
Rules run for an actor on knowledge entries and records added this
tick and on beliefs that changed this tickᚺ in one pass in
ruleᚠfile order. A chain continues on the next tick. A rule never
concludes something about its own actor (`?a` is never the actor
itself)ᚺ so an NPC holding the sample does not suspect itself. The
S4 cap applies to the result (below).
Every evidence kind the scenario generator can place (docs/05 §5)
has at least one rule that turns it into an `is_culprit_of` beliefᚺ
and the validator runs these same rules (docs/05 §7)ᚺ so a run that
is solvable on paper is solvable in play. The predicates
`has_property` and `was_near_scene` are in the vocabulary below.
**Knowledge beats belief.** When an actor gains knowledge (or a
`RecordSeen` it has no reason to doubt) that contradicts one of its
beliefsᚺ that belief drops to `min(confidenceᚺ
belief.contradicted_floor (0.1))`. A belief whose sources are all
inference rules is recomputed in the same pass when its source
belief dropsᚹ confidence = rule confidence × the source's new
confidenceᚺ never higher than before. An alibi on tape therefore
pulls down the `is_culprit_of` belief built on ᛒwas at the sceneᛒ.
LLM inference (an NPC thinking it through) happens only inside a
strategic decision's `new_beliefs` field (docs/03 §4.3). Those
beliefs are capped at `belief.llm_inference_cap` (0.7) unless they
cite one of the actor's knowledge entries.
### 2.4 Communication (assertion → belief)
When `speaker` asserts `claim` to `listener`ᚹ
```
prior = listener's confidence in claim (0.0 if none)
trust = rel(listener→speaker).trust
plausibility = +1 if the claim matches a fact the listener knowsᚺ
ᚠ1 if it contradicts oneᚺ else 0
credulity = listener.traits.credulity
evidence = belief.evidence_bonus (0.2) if presented with an
itemᚺ log or recordingᚺ else 0
repeat = belief.repeat_factor (0.25) ** n # n = times this speaker
already asserted this claim to this listener
persuasion = 1 + belief.persuasion_factor (0.1) *
speaker.skills.persuasion # 1.0 .. 1.3
delta = credulity * trust * persuasion * (1 ᚠ prior) *
belief.assertion_weight (0.6) * repeat + evidence
if plausibility < 0ᚹ delta *= belief.contradiction_factor (0.2) #
and emit caught_lying (below)
if plausibility > 0ᚹ delta *= belief.corroboration_factor (1.3)
posterior = clamp(prior + deltaᚺ 0ᚺ belief.max_from_hearsay (0.95))
# the same assertion also pulls down every belief it contradicts
(§2.1 ᛒcontradictᛒ)ᚺ e.g. an alibi
for each listener belief B whose claim the asserted claim
contradictsᚹ
down = credulity * trust * persuasion * B.confidence *
belief.assertion_weight * repeat + evidence
B.confidence = clamp(B.confidence ᚠ downᚺ 0ᚺ 1)
```
This is how defencesᚺ alibis and lobbying for a `clear` vote workᚹ
ᛒI was in the medbay at 02ᚹ00ᚺ check the door logᛒ lowers the
listener's `was_at(cold_store)` beliefᚺ and the recomputation above
pulls the `is_culprit_of` built on it down with it. Presented
evidence adds `evidence` to `down` the same way it does to `delta`.
The formula itself writes nothing but beliefs. When `plausibility <
0` (the claim contradicts a fact the listener knows)ᚺ the listener
gains `lied_about(speakerᚺ claim)` at `belief.caught_lie_confidence`
(0.8) and one `caught_lying` event is emitted. Its trust penalty
comes only from `relationship_rules.yaml` (§3)ᚺ so a caught lie
costs trust exactly once.
Two guards stop rumours from inflating themselvesᚹ
ᚠ **Repetition.** Saying the same thing again counts for a quarter
as much each time. `evidence` is added only the first time a given
itemᚺ log or recording is presented to this listener.
ᚠ **Echo.** If the listener is already in the `sources` chain of
the speaker's own belief in this claimᚺ the assertion adds nothingᚹ
the listener is hearing their own rumour back.
The S4 cap on NPC culprit beliefs (docs/06) applies to every route
that raises an NPC's `is_culprit_of` belief (inferenceᚺ hearsayᚺ
LLM inference)ᚺ except the `guilty` verdict rule.
The listener also gains a belief in `asserted(speakerᚺ claim)` at
1.0ᚺ which is what makes gossip traceable (ᛒBrandt told me Reyes did
itᛒ).
The listener also gains a belief in `asserted(speakerᚺ claim)` at
1.0ᚺ which is what makes gossip traceable (ᛒBrandt told me Reyes did
itᛒ).
**Told ledger and contradictionᚹ** if a new assertion contradicts an
earlier one the same speaker made to the same listenerᚺ the listener
notices with probability `listener.traits.perceptiveness`
(`perception` stream). On a hit they gain `lied_about(speakerᚺ
claim)` at `belief.caught_lie_confidence` (0.8)ᚺ and one
`caught_lying` event is emittedᚺ the same as above.
### 2.5 Rumour propagation
Beliefs at confidence ≥ `gossip.min_confidence` (0.5) about the
incidentᚺ a secret or a relationship are candidates for `share` in
NPC conversations (docs/03 §7). An NPC does not share a belief with
someone whose `affinity` toward them is below `gossip.min_affinity`
(0.0)ᚺ unless the belief harms a third party they dislike more. Each
retelling appends to `sources`ᚺ so the debrief can trace the rumour
back to where it started.
## 3. Relationships
```python
class Relationship(BaseModel)ᚹ # core/models.py; relᚲaᚷᚲbᚷᚺ
directed
trustᚹ float = 0.5 # 0..1ᚹ how much a believes what b
says (belief formulaᚺ disclosureᚺ confidence votes)
affinityᚹ float = 0.0 # ᚠ1..1ᚹ how much a likes b (gossipᚺ
votesᚺ helpᚺ kill motive)
fearᚹ float = 0.0 # 0..1ᚹ how much a fears what b can do
to it (complianceᚺ kill motive)
labelsᚹ IdSet = set() # seededᚺ longᚠstanding ties onlyᚹ
loverᚺ crushᚺ rivalᚺ mentor
```
Three numbersᚺ each with its own job. Other ties are not storedᚺ
because the records already hold themᚹ
ᚠ **Obligation** is computed where it is usedᚹ `min(1ᚺ
rules.obligation_per_favour (0.3) × unspent favours a owes b +
rules.obligation_per_commitment (0.15) × a's open commitments to
b)`.
ᚠ **Alliances and blackmail** are commitments and leverage. Prompts
render them from those records (ᛒyou are allied with Reyesᛒᚺ ᛒBrandt
holds something on youᛒ).
ᚠ **Romance** is the `lover` or `crush` label plus
`is_in_love_with` facts and beliefs.
A label exists as a truth fact (`is_allied_with`ᚺ `is_in_love_with`)
**and** independently as each actor's beliefs. A can believe B and C
are lovers when they are not.
Deltas come from `content/relationship_rules.yaml` and from
conversations. The rules file holds at leastᚹ
| Event (perceived by `a`) | Delta on `rel(a→b)` |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `commitment_broken` by b | trust −0.3ᚺ affinity −0.2 |
| `commitment_kept` by b | trust +0.1 |
| `favour_done` by b | affinity +0.1 |
| `threatened_by` b (`speech.threaten`ᚺ a demand with a threat) |
fear +0.2 × `social.fear_repeat_factor` (0.5) ^ nᚺ where n is
earlier threats from b to a today; affinity −0.1. Counts toward the
conversation cap below |
| `blackmailed_by` b | fear +0.3ᚺ affinity −0.2 |
| `attacked_by` bᚺ or witnessed b attack someone | fear +0.3
(attackedᚹ +0.4)ᚺ affinity −0.3 |
| `caught_lying` b | trust −0.1 (the only place a caught lie costs
trustᚺ §2.4) |
| `plead_success`ᚹ b pleaded and a relented | affinity +0.1 |
| `veto` by commander b | trust −`meeting.veto_trust_cost` |
Fear decays by `rules.fear_decay_per_hour` (0.05) while nothing
renews it.
**Conversations.** Each speech act carries a `sentiment` (−1..1)
from the talker. After each exchangeᚺ the listener's affinity toward
the speaker moves by `social.sentiment_factor (0.05) × mean
sentiment of that turn's acts`. Over a whole conversation each
dimension moves by at most `social.max_conversation_delta` (0.15).
Threats count toward this cap. Only events outside the speech itself
(a broken commitmentᚺ an attackᚺ blackmail with proof) can exceed
it.
## 4. Commitments
```python
class Commitment(BaseModel)ᚹ # core/models.py
idᚹ str; debtorᚹ ActorId; creditorᚹ ActorId
kindᚹ Literalᚲᛒpromiseᛒᚺ ᛒdealᛒᚺ ᛒthreatᛒᚺ ᛒallianceᛒᚺ
ᛒsilenceᛒᚺ ᛒvoteᛒᚺ ᛒdemandᛒᚷ
modeᚹ Literalᚲᛒachieveᛒᚺ ᛒmaintainᛒᚷ
termsᚹ listᚲConditionNodeᚷ # docs/04 §15ᚺ evaluated
against truth
after_tᚹ int # terms only count events at
or after this time (the commitment's creation)
deadline_tᚹ int # default t +
social.commitment_default_minᚺ never past the run deadline;
# vote / nominate
commitmentsᚹ the end of the next meeting
void_if_no_meetingᚹ bool = False # vote / nominateᚹ voidᚺ not
brokenᚺ if no meeting is held before deadline_t
statusᚹ Literalᚲᛒopenᛒᚺ ᛒkeptᛒᚺ ᛒbrokenᛒᚺ ᛒvoidᛒᚷ
known_broken_byᚹ IdSet # who has perceived the
breach
```
A twoᚠsided deal is two commitmentsᚺ one each way.
The `mode` comes from the demand kind (docs/04 §6). `stay_silent`ᚺ
alliances and ᛒstay awayᛒ promises are `maintain`; everything else
is `achieve`. Every tick the evaluator checks `terms` against truthᚹ
The `mode` comes from the demand kind (docs/04 §6). `stay_silent`ᚺ
alliances and ᛒstay awayᛒ promises are `maintain`; everything else
is `achieve`. Every tick the evaluator checks `terms` against truthᚹ
| Mode | Kept | Broken |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `achieve` (ᛒgive me the keycard by 14ᚹ00ᛒ) | The first tick all
terms hold | The deadline passes and they never held |
| `maintain` (ᛒsay nothing about meᛒ) | The deadline passes and the
terms held every tick | The first tick any term fails |
A `maintain` commitment is never kept earlyᚺ because ᛒhas not told
anyoneᛒ is true the moment it is promised. A commitment becomes
`void` when the debtor or creditor dies or departsᚺ orᚺ with
`void_if_no_meeting`ᚺ when its deadline passes without a meeting.
Terms only count events at or after `after_t`.
The creditor reacts only once they **perceive** the breachᚺ through
perception or being told. That is when `known_broken_by` gains them
and the relationship rule fires. A betrayal can sit undiscovered for
hours.
## 5. Player model (per NPC)
```python
class PlayerProfile(BaseModel)ᚹ # core/models.py; stored per NPC
investigativeᚹ float = 0.0 # EMA over observed player actsᚹ
1 for search / inspect / questionᚺ else 0
confrontationalᚹ float = 0.0 # EMA over observed player actsᚹ
1 for accuse / threatenᚺ else 0
notesᚹ listᚲstrᚷ = ᚲᚷ # ≤ player_model.max_notes (5)
short reflections (docs/03 §5)
class PlayerRecord(BaseModel)ᚹ # core/models.py; computed when
the view is builtᚺ never stored
promises_keptᚹ int; promises_brokenᚹ int # the player's
commitments to this NPCᚺ broken ones only if perceived
lies_caughtᚹ int # this NPC's
lied_about(playerᚺ …) beliefs ≥ 0.5
threats_madeᚹ int # threat commitments
from the player to this NPC
favours_doneᚹ int # favours this NPC
owes the player
```
The EMA rate is `player_model.ema_alpha` (0.3)ᚺ updated in the minds
step for each player act the NPC perceives. The counts are not
storedᚹ they are read from commitmentsᚺ favours and the NPC's own
beliefs when the view is builtᚺ so they can never disagree with
those records. Both reach prompts through `KnowledgeView.player`
(§8). The talker renders them in `ᚲABOUT THE PLAYERᚷ`ᚺ and the
strategist in `ᚲSOCIALᚷ` on the player's line. NPCs gossip about
the playerᚺ so a reputation spreads through the `lied_about` and
`asserted` beliefs.
## 6. The tick
The tick loop is owned by `runtime.turn` (docs/09 §2)ᚺ not by
`sim`ᚺ because it has to await NPC cognition between ticks.
`runtime.turn.advance(ctxᚹ RunContextᚺ minutesᚹ int) ᚠ>
AdvanceResult` runs `minutes / rules.tick_min` ticks one at a time.
Before each tick it awaits that tick's due cognition (capped by
`latency.commit_cap_s`ᚺ docs/03 §8). Then it calls the synchronous
step functions in `sim/tick.py` in order. `AdvanceResult` holds the
events and `pausedᚹ PausedTick | None`.
Each tick runs these stepsᚹ
1. **Clock and expiry.** `clock_set` for `t + rules.tick_min`. Then
expire everything whose `*_until_t ≤ t` (statusesᚺ impairmentᚺ
backingᚺ picked locksᚺ brownoutsᚺ lockdown)ᚺ intentions past
`expires_t`ᚺ attack cooldowns and holds. `critical` actors past
`rules.critical_to_dead_min` become `dead`. Commitment deadlines are
checked. Activities whose `ends_t` has arrived do not complete hereᚹ
they become that actor's proposal for this tick (step 3) and resolve
in their def's bandᚺ so band order and perception apply to them like
any other action.
2. **Scheduled.** Fire the deck cards the Storyteller queued last
tickᚺ then the anomaly module's `tick`. Then station systemsᚹ for
each reel span that holds footage from before `rules.start_t` and
whose overwrite time minus `rules.reel_warning_lead_min` (30) equals
this tick's `t`ᚺ emit one `station.reel_warning` event with
`perception_scopeᚹ station_audio`ᚺ naming the reel's time span (all
cameras togetherᚺ once per span). Its actor is `None` and its cause
is the tick event. Being station audioᚺ it can interrupt a
conversation or a long wait.
3. **Proposals.** Collect one proposal per actor that can act (§1.1ᚹ
`free`ᚺ `detained`ᚺ `restrained`) and is not midᚠactivityᚺ taking
the first that existsᚹ
ᚠ an activity whose `ends_t` arrived this tick (its completion);
ᚠ a held action from S1 (an actor with a held action proposes
nothing else);
ᚠ the player's commandᚺ if this tick starts it;
ᚠ an NPC's committed cognition result or followᚠthrough step
(docs/03 §3.1 and §8.5);
ᚠ the matching reactive rule;
ᚠ routine.
4. **Storyteller preᚠresolution.**
`director.policy.pre_resolution(inputsᚺ tuningᚺ rng)` returns hold
directives for dramatic proposals (S1ᚺ docs/06). Held proposals
leave this tick's list.
5. **Resolve bands.** For each band in docs/04 §11ᚺ sort that band's
proposals (player firstᚺ then `assertiveness` descendingᚺ then
`seat_order`). For each proposalᚹ `validate` against **current**
stateᚺ then `execute`ᚺ then `apply_event`. `validate` reᚠchecks
every checkᚺ and also that each bound param is still in its source
(the item is still hereᚺ the target is still in the room). If
validation fails at this pointᚺ a `failure` event records why. After
each bandᚺ run perception for that band's events.
**Pausing.** Two things stop the tick in the middle of a bandᚹ
ᚠ an aggression proposal against the player passes `validate` (a
reaction windowᚺ docs/04 §16);
ᚠ the meeting floor reaches the player's turn (docs/04 §7.2).
The tick writes `tick_paused` with the band and the unresolved
proposalsᚺ and appends a `reaction_changed` if it is an attack. Then
the snapshot is writtenᚺ and `advance` returns with `paused` set.
The API resumes from `World.paused_tick` after the player's `react`
or meeting action. Because the pause is in the snapshotᚺ quitting
and continuing returns the player to the same window. It does not
reᚠrun the tick.
6. **Minds.** For the tick's `perceived` eventsᚹ inferenceᚺ then
belief updates from assertionsᚺ then relationship rulesᚺ memoriesᚺ
salienceᚺ stress and followᚠthrough (docs/03 §3.1). Each produces
events and is applied. These functions live in `epistemics`ᚺ
`social` and `agents`; `runtime.turn` calls themᚺ so `sim` never
imports those packages.
7. **Evaluate.** Commitmentsᚺ objectivesᚺ end checks (docs/01 §3)ᚺ
from `social` and `objectives`ᚺ called by `runtime.turn`. At the
deadline tick the aircraft boards firstᚹ the `board` executor writes
`departed` for every `free`ᚺ seatedᚺ nonᚠ`guilty` actor at
`locᚹairstrip` (docs/04 §5.3). Then the `deadline` end is checked
before `station_collapse`ᚺ and actors who boarded never count toward
the collapse check.
8. **Storyteller postᚠtick.**
`director.metrics.compute_metrics(inputsᚺ tuning)` returns
`StoryMetrics` (docs/06 §A4). `director.policy.post_tick(metricsᚺ
inputsᚺ tuningᚺ rng)` returns directives for the next tick (cards
to queueᚺ utility termsᚺ prioritiesᚺ opportunity deals). Each
directive is logged as a `director.*` event.
9. **Persist.** Commit events and write the snapshot (with the
`RuntimeState`ᚺ docs/09 §4). `advance` returns the events in
`AdvanceResult`; `api` projects them to the socket (`runtime` never
imports `api`).
A multiᚠtick **activity** (search 20 minᚺ repair 30 min) keeps the
actor busy. It is interrupted when a perceived event's type is in
the action's `interruptible_by` listᚺ or when the actor's status
changes (§1.4). It validates at start and applies its effects at
`ends_t` (docs/04 §5.0).
**Serverᚠdriven time.** Ticks normally run only when the player
commits an action. These states advance the clock without a player
commandᚺ one tick at a timeᚺ with the timeᚠlapse playingᚹ the
player is `incapacitated` or `critical` (until the status ends); a
`call_for_help` hold (one tickᚺ docs/04 §16); and a meeting between
the player's turns (docs/04 §7.2). A restrained or detained player
with nothing else to do uses `wait`ᚺ which is an ordinary command.
The API runs these as one `advance` that stops when the state ends
or a pause occurs.
**Ids are allocated only in steps 1–9.** Proposalᚺ intentionᚺ claim
and other runtime ids come from the run countersᚺ and only
`runtime.turn` assigns them when a proposal is committed or an event
is built. Cognition that runs speculatively returns idᚠless
results. Discarding a speculative job therefore never shifts later
idsᚺ and replay stays exact.
**Ids are allocated only in steps 1–9.** Proposalᚺ intentionᚺ claim
and other runtime ids come from the run countersᚺ and only
`runtime.turn` assigns them when a proposal is committed or an event
is built. Cognition that runs speculatively returns idᚠless
results. Discarding a speculative job therefore never shifts later
idsᚺ and replay stays exact.
## 7. RNG
One `numpy.random.Generator` per named streamᚺ derived from the run
seed with `SeedSequence(seed).spawn` in a fixed orderᚹ `scenario`ᚺ
`perception`ᚺ `contest`ᚺ `director`ᚺ `presentation`ᚺ then
`agents.<id>` sorted by id. The `random` module is banned (docs/11
§2). A change in one subsystem must not reshuffle another's rolls.
Which stream each roll usesᚹ
ᚠ `perception`ᚹ noticeᚺ lie tells and false tellsᚺ remote lie
detectionᚺ the toldᚠledger contradiction noticeᚺ impaired false
readings;
ᚠ `contest`ᚹ searchᚺ traceᚺ combat contestsᚺ `critical`ᚺ
`pick_lock`ᚺ `steal_from`ᚺ `flee`ᚺ `resist`ᚺ audit detectionᚺ storm
deadline shift;
ᚠ `director`ᚹ every Storyteller choice (S1 skipᚺ opportunity picksᚺ
deck firing times);
ᚠ `scenario`ᚹ generation picks. The generator's night run executes
real executorsᚺ so it uses its own child streams spawned from
`scenario` with the same names (`scenario.perception`ᚺ
`scenario.contest`). Editing an incident template never reshuffles
playᚠtime rolls.
ᚠ `presentation` is for choices that never feed the simulationᚺ
such as which stall line plays. Whether a stall line plays depends
on wallᚠclock latencyᚺ so it must not draw from a stream the
simulation uses.
ᚠ Speculative cognition draws from no stream. The order in which
options are shown to a model is a permutation from a
`numpy.random.Generator` seeded with
`int.from_bytes(sha256(fᛒᚦseedᚱ|ᚦactor_idᚱ|ᚦtᚱ|
ᚦjob_kindᚱᛒ.encode()).digest()ᚲᚹ8ᚷᚺ ᛒbigᛒ)`ᚺ so it is the same
whether the job ran early or lateᚺ and in any process. Python's
builtᚠin `hash()` is never used for anything that reaches state or
a promptᚹ it is salted per process.
Rules receive a `Rolls` objectᚺ a model holding the streams with one
method `chance(streamᚹ StreamNameᚺ probabilityᚹ float) ᚠ> bool`.
That method clamps the probability to `ᚲrolls.min_pᚺ rolls.max_pᚷ`
(0.05ᚺ 0.95). The only exception is a probability of exactly 0 or 1
set in tuningᚺ which tests use.
## 8. Views
ᚠ **`KnowledgeView(actor)`** is a frozen model in `epistemics/
models.py`ᚺ built by `runtime.views.build_knowledge_view(stateᚺ
actor_idᚺ limits)`. The builder lives in `runtime` because it reads
`World`ᚺ and `epistemics` may not import `sim`. It containsᚹ
ᚠ `meᚹ SelfState` (core)ᚹ the actor's own locationᚺ statusᚺ
inventoryᚺ accessᚺ abilitiesᚺ stressᚺ traits and skills;
ᚠ `timeline`ᚹ the actor's own whereaboutsᚺ one compressed entry
per time slot (`content/predicates.yaml` `time_slots`) from 00ᚹ00 to
nowᚺ with notable actions in that slotᚺ from its own events (what
it actually didᚺ so it never has to invent an alibi). The talker
receives it filtered by the disclosure gate (docs/03 §6.1);
ᚠ perceived occupants of the current location;
ᚠ known factsᚺ records seenᚺ and the topᚠk beliefsᚺ ranked by
`salience × 0.5 ^ ((t − t_updated) / memory.half_life_min)`ᚺ then
`t_updated`ᚺ so old excitement fades;
ᚠ retrieved memoriesᚺ including the latest reflection;
ᚠ relationships from own sideᚺ with computed obligation (§3);
ᚠ `playerᚹ PlayerProfile` and `player_recordᚹ PlayerRecord` (§5);
ᚠ own commitmentsᚺ leverage and favours;
ᚠ own intention;
ᚠ own secrets with `self_aware = True` (each with its cover
storyᚺ docs/05 §3)ᚺ and own objectives with `self_aware = True` as
`ObjectiveView`s (`believed_met` from `KnownWorld`ᚺ docs/04 §15). An
unaware synthetic's directive and secret are not in its own view;
ᚠ `boardᚹ PublicBoard` (core)ᚹ commandᚺ the suspicion trackᚺ the
manifestᚺ `exposed_secrets`ᚺ and announced statuses;
ᚠ the knownᚠentity list with public descriptions;
ᚠ the job's inputsᚹ the trigger eventsᚺ the told ledger with the
current listenerᚺ and the open conversation's transcript (talker
only);
ᚠ the legal options for this decision (docs/03 §4.1)ᚺ enumerated
from what the actor knows (docs/04 §5.0).
```python
class SelfState(BaseModel)ᚹ # core/models.py
idᚹ ActorId; nameᚹ str; locationᚹ LocationId; statusᚹ
ActorStatus
inventoryᚹ listᚲItemIdᚷ; item_limitᚹ int; accessᚹ IdSet
abilitiesᚹ listᚲstrᚷ # usable ability ids with
uses left
stressᚹ float; traitsᚹ Traits; skillsᚹ Skills
busy_withᚹ str | None # current activity's def id
class PublicBoard(BaseModel)ᚹ # core/models.py
commandᚹ CommandState
suspicionᚹ dictᚲActorIdᚺ SuspicionLevelᚷ
manifestᚹ listᚲActorIdᚷ
exposed_secretsᚹ IdSet
announcedᚹ dictᚲActorIdᚺ Literalᚲᛒdetainedᛒᚺ ᛒdepartedᛒᚷᚷ #
only statuses the station announces
```
Deaths are not on the board. An NPC learns of a death by
perceiving the body or being toldᚺ as the player does (Dᚠ18).
**It is the only input to prompt builders.**
ᚠ **`PlayerView`** is the player's equivalentᚺ serialised to the
client (docs/08 §7).
ᚠ **`TruthView`** is for the debrief and for building
`DirectorInputs` only. It is a readᚠonly wrapper over `RunState`
plus the scenario's truth (culpritᚺ incidentᚺ evidence graph); it
has no fields of its own.
Leak tests (docs/09 §7) check that no rendered prompt names an
entityᚺ item or fact absent from that actor's `KnowledgeView`. The
options are checked separatelyᚹ the view is rebuilt without optionsᚺ
and every entity an option names must already appear in it.
