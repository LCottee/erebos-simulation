# 02 — Simulation Model
The simulation is synchronous and event-sourced, and its rules code
is deterministic: the same state and the same inputs give the same
result. A live run is **not** predictable, by design:
- NPC decisions come from an LLM sampled at temperature > 0, and
from remote providers or GPU batching that are not repeatable
anyway;
- the player's actions change everything downstream.
The same seed played twice produces two different stories.
What is guaranteed is **replay** (docs/09 §3.5). The two
unpredictable inputs, player commands and LLM responses, are
recorded as they happen. Seed, content, those commands and those
responses reproduce the same event log, which is what tests, bug
reports and the debrief rely on. Dice rolls (search, notice,
contests) are random during play but come from seeded streams (§7).
Random in play, repeatable in replay.
All models below live in the `models.py` of the named package (docs/
11 §3). Field lists are complete for the prototype. Add a field only
with the doc change in the same commit.
## 1. State
### 1.1 Shared aliases (`hidden_agenda/core/ids.py`, `core/
models.py`)
`core` holds the types that both sides of the epistemic firewall, or
several packages, need: these aliases, `Traits`, `Skills`,
`Proposition`, `PropositionRef`, `DemandRef` and `TurnDecision`
(docs/03 §4.3, §6.2), `PerceivedEvent` (§1.4), `ConditionSource`
(the protocol the condition evaluator reads, docs/09 §2),
`ActionParams`, `ActionOption`, `Proposal`, `Demand`, `Charge`,
`Intention` (docs/04 §14), `ConditionNode` and its node types (docs/
04 §15), `CommandState`, `PublicBoard`, `SelfState`, `KnownWorld`
(§8), `Relationship` (§3), `Commitment` (§4), `PlayerProfile` (§5),
`Memory` (docs/03 §5), `ObjectiveState` (docs/04 §15),
`ConversationRecord` (docs/03 §7), `HeldAction`, `DeckState`,
`DirectorState` (docs/06 §A5b) and `PendingReaction` (docs/04 §16).
It imports nothing else from the package. Because `Minds` holds only
`core` types, `epistemics` can own it without importing `social` or
`agents`.
Every id has one pattern: `^{prefix}:[a-z0-9_]+(\.[a-z0-9_]+)?$`.
The optional dotted part is for sub-ids such as `spot:lab_b.bench`.
Prefixes: `char`, `loc`, `spot`, `item`, `cont`, `door`, `cam`,
`secret`, `obj`, `role`, `incident`, `deck`, `opp`, `evt`,
`action`, `intent`, `claim`, `fact`, `assert`, `commit`, `lev`,
`fav`, `msg`, `order`, `meet`, `mem`, `conv`, `log`, `run`, `aff`.
Content ids use the same form (`secret:erased`, `obj:take_command`,
`deck:storm_front`).
```python
ActorId = Annotated[str, StringConstraints(pattern=r"^char:[a-z0-9_]+$")]
LocationId = Annotated[str, StringConstraints(pattern=r"^loc:[a-z0-9_]+$")]
(
    ItemId,
    ContainerId,
    CameraId,
    DoorId,
    SpotId,
    SecretId,
)
ObjectiveId, EventId, ClaimId, FactId  # same pattern, own prefix
HolderId = ActorId | LocationId | ContainerId
IdSet = Annotated[
    set[str], PlainSerializer(sorted, return_type=list[str])
]  # every set field uses this
ActorStatus = Literal[
    "free", "restrained", "incapacitated", "critical", "detained", "dead", "departed"
]
SuspicionLevel = Literal["clear", "suspect", "guilty"]
Channel = Literal["sight", "audio", "feed", "log", "trace", "told", "station_audio"]
```
`busy` is not a status. An actor is busy when `activity is not
None`. `impaired` is a separate flag, because an impaired actor can
still act.
**Who can act.** `free` actors can use any action. `detained` actors
can use only defs that list `detained` in `allowed_statuses` (`say`,
`converse` with visitors, `send_message` from the isolation
terminal, `pick_lock` on the isolation door, `escape` after a
successful pick, `wait`). `restrained` actors can only speak
(`converse`, `say`, `wait`) and answer a reaction window with
`call_for_help` or `plead`. `incapacitated`, `critical`, `dead` and
`departed` actors propose nothing, and no aggression against an
`incapacitated` or `critical` player passes validation (docs/04
§16). Each `ActionDef` lists `allowed_statuses`, default `[free]`
(docs/04 §5.0).
**Frostbite.** A human actor outdoors for more than
`rules.outdoor_safe_min` (30) in a row (`now − outside_since_t`)
becomes `impaired` until `rules.frostbite_impaired_min` (30) after
it comes back inside, and the outdoor log records a frostbite line.
A synthetic, aware or not, never gets frostbite (an aware one knows
it, which is what its `cold_immunity` card says), so a missing
frostbite line after a long spell outside is evidence.
**Expiry convention.** Every `*_until_t` field means "in effect
while `t < until_t`". Step 1 of the tick (§6) clears it once `t ≥
until_t`.
**Ordering rule for replay.** Python randomises the iteration order
of sets of strings between processes. Every set field is typed
`IdSet` so it serialises sorted, and every prompt renderer, view
builder and rule that loops over a set or a dict iterates
`sorted(...)`. A test runs the replay in a subprocess with a
different `PYTHONHASHSEED`.
### 1.2 World truth (`sim/models.py`)
```python
class Traits(BaseModel): # core/models.py; all 0..1.
Where each is read: the table below
caution: float; ambition: float; empathy: float; loyalty: float;
credulity: float
perceptiveness: float; assertiveness: float; volatility: float;
vindictiveness: float; honesty: float
class Skills(BaseModel): # core/models.py; all 0..3
medical: int = 0; technical: int = 0; persuasion: int = 0
stealth: int = 0; science: int = 0; combat: int = 0
```
Every trait and skill drives at least one rule, so personality shows
in what NPCs do, not only in how they talk. The persona text in
prompts is written from the same numbers (docs/03 §10).
| Field | Rules that read it |
|---|---|
| `caution` | Utility risk term (docs/03 §4.1); scales the S1
camera-route bonus down (docs/06) |
| `ambition` | Trait term on `command` and objective-advancing
options (docs/03 §4.1); kill gate's ruthless clause (docs/04 §16) |
| `empathy` | Trait term on `helping` options (`give`, `stabilise`,
answering `call_for_help`); plea disposition (docs/04 §16); kill
gate's ruthless clause |
| `loyalty` | Trait term: penalty on `betrays_ally` options
(breaking an own commitment, harming an actor it has an alliance or
`affinity ≥ 0.5` with); compliance bonus for an ally's request
(docs/03 §4.1) |
| `credulity` | Belief update from assertions (§2.4) |
| `perceptiveness` | Notice, search, lie tells, catching
contradictions (§2.4, docs/04 §16) |
| `assertiveness` | Resolution order tiebreak; trait term on
`confront` options (accuse, demand, starting a conversation); NPC
nomination needs `belief ≥ nominate_threshold × (1.5 −
assertiveness)` (docs/04 §7.2); which NPC answers the room |
| `volatility` | Rash options (docs/03 §4.4); kill gate |
| `vindictiveness` | Resisting demands; trait term on options that
harm someone who broke a commitment to it |
| `honesty` | Disclosure: whether it lies, evades or reveals, to
NPCs and to the player (docs/03 §7) |
| `medical` | `stabilise`, `medical_scan` |
| `technical` | `pick_lock`, `audit_logs`, direction-finding |
| `persuasion` | Speaker factor in the belief update (§2.4) |
| `stealth` | Notice (as the actor being noticed), `steal_from` |
| `science` | Required for `analyse_sample` and `read_research_logs`
(`skill_at_least`), and adds to their result |
| `combat` | `incapacitate`, `resist` |
```python
class AbilityState(BaseModel): # one card ability an actor
holds (docs/04 §4)
ability_id: str # id in content/abilities.yaml
uses_left: int | None # None = unlimited
unlocked: bool # reveal powers start False and
unlock on `confess`
ready_t: int | None = None # a cooldown ability
(sense_sample) is usable again from this time
class Activity(BaseModel): # a multi-tick action in
progress (docs/04 §5.0 "Activities")
action_id: str # "action:{n}", the proposal id
(docs/09 §5)
action_def_id: str # "search"
params: ActionParams # docs/04 §5.0
started_t: int
ends_t: int # effects apply at this tick,
after a second validate
class Actor(BaseModel): # a person on the station: an
NPC or the player
id: ActorId
name: str
controller: Literal["human", "llm", "script"] # who proposes
its actions; rules treat all three alike
seat_order: int # initiative tiebreak, from
content
location: LocationId
spot: SpotId | None # where in the room it stands,
for feeds and scenes
status: ActorStatus
status_until_t: int | None # incapacitated / restrained
expiry; always set for those two statuses
critical_since_t: int | None # dies at this +
rules.critical_to_dead_min unless stabilised
impaired_until_t: int | None # docs/04 §12; None = not
impaired (except anomaly exposure, derived)
access: IdSet # access tags: "science",
"systems", "security" ... (command is not a tag)
item_limit: int # how many items it may carry;
what it carries is derived (below)
activity: Activity | None
traits: Traits
skills: Skills
stress: float # 0..1; the only stored affect
value (prompts render it as a word, docs/03 §6)
abilities: list[AbilityState]
suspicion: SuspicionLevel # the public suspicion track
(docs/04 §7.1)
exposure_level: int # sample anomaly only, else 0
exposure_minutes: int = 0 # sample anomaly: minutes near
the uncased sample toward the next level (docs/05 §6.2)
outside_since_t: int | None = None # set when the actor moves
outdoors, cleared indoors; read by the frostbite rule
class Door(BaseModel): # a door between two adjacent
locations; static except lock state
id: DoorId; a: LocationId; b: LocationId
locked: bool # the base lock; see "Derived
state" for the effective one
required_access: str | None # access tag that opens it when
locked
logged: bool # passing through writes a door
log line
fail_safe: bool # unlocks during a brownout
restricted: bool = False # only its required_access tag
opens it; `systems` door control cannot (isolation, cold store)
picked_by: ActorId | None; picked_until_t: int | None # a
successful pick_lock holds it open briefly
class Camera(BaseModel): # one CCTV camera; each covers
exactly one location
id: CameraId; location: LocationId; label: str # "CAM-04 LAB
B"
online: bool # switched on or off at a
terminal (camera_toggle)
broken: bool # jury-rigged; only `repair`
clears it
class Container(BaseModel): # a place an item can be hidden
or stored: locker, freezer, duct
id: ContainerId; location: LocationId
required_access: str | None # None = anyone in the room can
open it
class Location(BaseModel): # a room or outdoor area; the
graph the actors move on
id: LocationId; name: str
adjacent: list[LocationId] # content; must agree with the
doors (checked at content load)
spots: list[SpotId]
camera: CameraId | None # content; must agree with
Camera.location (checked at content load)
audio_pickup: bool # a built-in microphone the
player can listen to
outdoor: bool # travel is
rules.outdoor_move_min; writes outdoor log lines
has_terminal: bool # terminal actions are possible
here
class ItemProperty(BaseModel): # a physical trace on an item;
key from content/item_properties.yaml
key: str # "bloodstain", "keycard_of",
"anomaly_flag"
value: str # "char:reyes", "true"
class Item(BaseModel): # a physical object, including
evidence and bodies
id: ItemId; kind: str; name: str
holder: HolderId # the ONLY record of where it
is: an actor, a container or a location
concealment: int # 0 plain sight .. 3 well
hidden; search rolls against it
properties: list[ItemProperty]
tags: IdSet # "lethal", "means:sedative",
"proof:secret:debt", "indestructible"
destroyed: bool # destroyed items stay in
World.items for the debrief
class LogRecord(BaseModel): # one line in a station system
log (door, terminal, radio ...)
id: str; t: int
source: Literal["door", "camera", "terminal", "radio", "alarm",
"environment"]
prop: Proposition # what the record says, e.g.
door_open(item:keycard_hale, loc:cold_store)
text_key: str # template id for rendering
forged: bool # truth only: written by
forge_log, so what it says may be false
erased: bool # hidden from read_logs; still
in truth for the debrief
class RecordingEntry(BaseModel): # one event a camera captured on
tape; appended by perception when online
camera: CameraId; t: int; event_id: EventId; audio: bool
class ErasedWindow(BaseModel): # a stretch of tape someone
wiped with erase_footage
camera: CameraId
t_from: int; t_to: int # recordings from this camera in
[t_from, t_to) no longer play back;
# review_recording shows the gap
as static
by: ActorId # truth only: who erased it
logged: bool # True if the erasure wrote a
terminal log line (anyone without admin);
# an admin erasure leaves only
the gap itself
class CommandState(BaseModel): # core/models.py; who runs the
station (docs/04 §9)
commander: ActorId | None # None only while nobody has
assumed command after the commander was lost
backed_successor: ActorId | None # named by security or a
passed no_confidence vote
backing_expires_t: int | None
security_assents: bool # security has backed the
successor
veto_used: bool # the commander's one meeting
veto per run
lockdown_used: bool # the commander's one lockdown
per run
class StationFlags(BaseModel): # station-wide switches written
by actions and deck cards
lockdown: bool = False
lockdown_until_t: int | None = None
martial_law: bool = False
radio_up: bool = True # False after sabotage_radio:
the aircraft cannot be contacted
power: Literal["normal", "brownout"] = "normal"
power_restore_t: int | None = None
brownout_cameras: list[CameraId] = [] # cameras the brownout
darkens; content, not a write to Camera.online
outdoor_visibility: Literal["good", "low"] = "good"
project_leaked: bool = False
meeting_cooldown_until: int | None = None
alarm_cooldown_until: int | None = None # trigger_alarm is
station-wide on cooldown until then
# the death count is derived (actors with status dead), capped
by lethal.max_deaths_per_run
class SecretState(BaseModel): # one secret dealt to one actor
this run; the text is in SecretDef
id: SecretId; holder: ActorId
self_aware: bool # False for an unaware synthetic
or a forgotten act: never in the holder's view
cover: list[Proposition] = [] # the holder's prepared
account, generated with the scenario (docs/05 §3);
# consistent with the logs the
holder knows exist; the talker sees this,
# not the secret, unless
disclosure mode is reveal (docs/03 §6.1)
class AttackCooldown(BaseModel): # after a failed or pleaded
attack, the attacker may not retry this target
attacker: ActorId; target: ActorId; until_t: int
class PausedTick(BaseModel): # a tick stopped for a reaction
window or the player's meeting turn
reason: Literal["reaction", "meeting_turn"] # meeting_turn
covers the player's nominate, vote and address turns
awaiting: Literal["nominate", "vote", "address"] | None = None
# meeting_turn: which (MeetingSlice.awaiting_player)
band: int # docs/04 §11 band being
resolved
remaining: list[Proposal] # unresolved proposals of this
band and later bands, in order
class Leverage(BaseModel): # proof one actor holds of
another's secret (docs/04 §6)
id: str; holder: ActorId; about: ActorId; secret_id: SecretId
proof_ids: list[str] # the items or log records that
prove it
spent: bool # used for blackmail or expose
class Favour(BaseModel): # a debt: the debtor owes the
creditor one (docs/04 §6)
id: str; creditor: ActorId; debtor: ActorId; spent: bool
class Order(BaseModel): # an instruction from the
commander; obeying is the target's choice
id: str; issuer: ActorId; target: ActorId; text: str; t: int
class Message(BaseModel): # a terminal message
id: str; t: int; sender: ActorId
shown_sender: ActorId # differs from sender when
spoofed (admin password)
recipient: ActorId
text: str; claims: list[ClaimId]; read: bool
class PlayerChannels(BaseModel): # what the player is watching or
listening to right now
cameras: list[CameraId] = [] # feeds on the monitor wall, at
most 4; written by watch_feed and monitor_feeds
audio: list[LocationId] = [] # rooms whose pickup or bug the
player is listening to
# cleared when the player leaves loc:control (feeds can only be
watched from there)
class SearchMemo(BaseModel): # a search roll is made once per
searcher and item (docs/04 §16)
searcher: ActorId; item: ItemId
concealment: int; holder: HolderId # where the item was when
rolled; a move or re-hide allows a new roll
found: bool
class TranscriptLine(BaseModel): # one line of the player's open
conversation
t: int; speaker: ActorId; text: str
taken_as: list[str] # readable summary of the
interpreted acts ("accused Hale"), shown to the player
class OpenConversation(BaseModel): # the player's current
conversation (docs/03 §6)
id: str; partner: ActorId; channel: Literal["in_person",
"intercom", "radio"]
started_t: int; transcript: list[TranscriptLine]
patience: float # 0..1; at 0 the NPC ends it
(docs/03 §6)
topics_asked: dict[str, int] # topic key (entity id) → times
the player pressed it this conversation
disclosure: dict[SecretId, Literal["conceal", "cover", "evade",
"reveal"]] # the rules' decision this turn
class World(BaseModel): # all physical and institutional
truth; never passed to agents/
t: int
deadline_t: int
actors: dict[ActorId, Actor]
locations: dict[LocationId, Location]
doors: dict[DoorId, Door]
cameras: dict[CameraId, Camera]
containers: dict[ContainerId, Container]
items: dict[ItemId, Item]
logs: list[LogRecord]
recordings: list[RecordingEntry] # events captured by an
online camera
erased: list[ErasedWindow] # wiped stretches of tape;
recordings inside them do not play back
command: CommandState
flags: StationFlags
manifest: list[ActorId] # who has a seat on the
aircraft; max seats from tuning (6)
secrets: dict[SecretId, SecretState]
exposed_secrets: IdSet # secrets now public; the only
record of exposure
leverage: dict[str, Leverage]
favours: dict[str, Favour]
commitments: dict[str, Commitment] # §4
intentions: dict[ActorId, Intention] # docs/04 §14; the only
store of intentions (Actor has no copy)
orders: list[Order]
messages: list[Message]
meeting: Meeting | None # docs/04 §7.2
past_meetings: list[Meeting] # resolved meetings;
`voted` / `nominated` conditions and void_if_no_meeting read them
objectives: dict[ActorId, list[ObjectiveState]]
pending_reactions: list[PendingReaction] # docs/04 §16; one
is shown at a time, in order
paused_tick: PausedTick | None
attack_cooldowns: list[AttackCooldown]
warnings: list[PlayerWarning] # threats, accusations and
attacks the player perceived (docs/04 §16); `player_warned` and the
alerts slice read them
pick_failures: list[PickFailure] # read by the
`no_pick_retry` check
radio_used: IdSet # scripted radio replies
already played (P-16)
radio_log: list[RadioEntry] # outside transmissions
the station received
signal_log: list[SignalEntry] # signal module only:
transmissions and who could hear them (docs/05 §6.3)
avoiding: dict[ActorId, int] # NPC → minute until which
it refuses the player's conversations (docs/03 §6.1)
deck: DeckState # docs/06 §A3: cards
drawn at generation, fired, queued and dealt
director: DirectorState # docs/06 §A5b:
utility terms, priorities and S1 held actions
conversation: OpenConversation | None # the player's open
conversation
conversation_records: list[ConversationRecord] # NPC↔NPC
exchanges (docs/03 §7)
searched: list[SearchMemo]
player_channels: PlayerChannels # stored because
perception depends on it (§2.2)
```
**One source of truth.** Each piece of state has exactly one stored
home. Anything that could be read from two places is derived
instead, by a function in `sim/derived.py`, so two copies can never
disagree:
| Value | Stored only in | Derived as |
|---|---|---|
| What an actor carries | `Item.holder` | `inventory(world, actor)`:
non-destroyed items whose holder is the actor, sorted by id |
| Who has bugged a room | the planted mic `Item`s (property
`bug_of`) | `bugs_in(world, location)`: owners of non-destroyed bug
items held by that location. Taking or destroying the mic removes
the bug |
| Who guards an actor | the guard's `Activity` | `guard_of(world,
actor)`: a `free` actor in the same room whose activity is `guard`
with that target |
| Who is in the player's conversation | `World.conversation` |
`in_player_conversation(world, actor)`; routine and follow-through
skip them |
| Who holds command | `World.command.commander` | commander powers
(door passes during lockdown, `who: commander` defs) are read from
`commander`; command is not an access tag and cannot be granted |
| A body | the dead `Actor` (location, status `dead`) | there is no
body item; `search`, `inspect` and perception act on the dead
actor, and items it held stay with it |
| Who is at a meeting | actor locations | `present(meeting)`: free
actors at `meeting.location`, plus `meeting.intercom` (docs/04 §7.2)
|
| Deaths so far | actor statuses | count of `dead` actors |
| An actor's intention | `World.intentions` |
`KnowledgeView.intention` is a read-only copy built for one prompt
and then discarded |
| The public board | `Actor.suspicion`, `World.command`,
`manifest`, `exposed_secrets` | `PublicBoard` is built per view (§8)
|
| Obligation | `World.favours`, `World.commitments` | §3 formula |
Content-only duplicates (`Location.adjacent` against the doors,
`Location.camera` against `Camera.location`) are never written
during a run and are checked for agreement at content load. Views
(`KnowledgeView`, `KnownWorld`, `PlayerView`, `DirectorInputs`) are
snapshots built from `World` and `Minds` for one use. Nothing writes
to them, and they are never stored back.
`Meeting`, `Nomination`, `PendingReaction`, `HeldAction`,
`DeckState` and `ObjectiveState` are defined next to the rules that
use them: `Meeting` and `Nomination` in docs/04 §7.2,
`PendingReaction` in docs/04 §16, `HeldAction` and `DeckState` in
docs/06 §A5b, `ObjectiveState` in docs/04 §15. The ones `World`
needs from other packages live in `core` (§1.1), so `sim` never
imports `director`.
`Meeting`, `Nomination`, `PendingReaction`, `HeldAction`,
`DeckState` and `ObjectiveState` are defined next to the rules that
use them: `Meeting` and `Nomination` in docs/04 §7.2,
`PendingReaction` in docs/04 §16, `HeldAction` and `DeckState` in
docs/06 §A5b, `ObjectiveState` in docs/04 §15. The ones `World`
needs from other packages live in `core` (§1.1), so `sim` never
imports `director`.
**Derived state.** Temporary overrides never overwrite the base
value, so restoring one cannot clobber another write:
- A door is effectively locked for an actor when (`locked` or
`flags.lockdown`) and not (now < `picked_until_t`) and not
(`fail_safe` and power is `brownout`). During a lockdown, the
commander still passes any door. A lockdown lifts by `lift_lockdown`
or at `flags.lockdown_until_t` (`rules.lockdown_max_min`, 60, after
it started).
- A camera is effectively online when `online` and not `broken` and
not (power is `brownout` and the camera is in `brownout_cameras`).
`sim/derived.py` holds these two functions. Rules, perception and
views call them instead of reading `locked` or `online` directly.
### 1.3 Minds (`epistemics/models.py`, `social/models.py`)
Everything an actor knows, believes, remembers and feels lives in
`Minds`, kept separate from `World` so the firewall is a type
boundary.
```python
class Minds(BaseModel):
facts: dict[FactId, Fact] # truth
propositions
claims: dict[ClaimId, Claim]
knowledge: dict[ActorId, list[KnowledgeEntry]]
records_seen: dict[ActorId, list[RecordSeen]]
beliefs: dict[ActorId, dict[ClaimId, Belief]]
assertions: list[Assertion]
told: dict[ActorId, list[ToldEntry]] # §2.4 told ledger
memories: dict[ActorId, list[Memory]] # docs/03 §5
relationships: dict[ActorId, dict[ActorId, Relationship]]
player_profiles: dict[ActorId, PlayerProfile]
salience: dict[ActorId, float] # accumulated,
docs/03 §3
class RunState(BaseModel):
world: World
minds: Minds
```
### 1.4 Events and the only mutation
```python
class Event(BaseModel):
id: EventId
t: int
type: str # action def id, or a system
type: "tick", "perceived", "deck_card", "director.hold" ...
actor: ActorId | None
targets: list[str]
location: LocationId | None
outcome: Literal["success", "failure", "partial",
"interrupted"]
causes: list[EventId] # never empty for an actor's
event (see below)
intent_id: str | None # actor's intention when the
action was chosen; None if it had none
rationale: str | None # private reason, debrief only
utility_breakdown: dict[str, float] | None # agent-chosen
actions and votes: each utility or vote term
# (gain, intent, trait,
storyteller, compliance ...); the debrief explains choices from it
text: str | None # text_param, if the action had
one
changes: list[StateChange] # every state write this event
makes
perceived_by: list[Perception] # filled by the perception step
class Perception(BaseModel):
actor: ActorId; channel: Channel
```
**Causes.** Every event with an `actor` lists at least one cause:
- a strategic or follow-through action lists the trigger events of
its job;
- a reactive action lists the perceived event that matched the
rule;
- a routine action lists the current tick's `tick` event;
- a player action lists the `command` event the API recorded for
it.
`intent_id` is set when the proposal came from the actor's
strategist, a follow-through step or a talker decision, and names
the intention current at that moment. Routine, reactive, script and
Storyteller-forced proposals carry `intent_id = None`, so the
debrief does not sweep an NPC's routine walks or a staged
`drop_item` into its plan. A Storyteller-forced event lists the
deck card's event in `causes`. The player's intention is always
`None`.
`StateChange` is a discriminated union on `kind`. Each variant names
exactly what it writes:
| kind | Fields | Writes |
|---|---|---|
| `actor_moved` | actor, location, spot | `Actor.location`, `spot`,
and `outside_since_t` (set on entering an outdoor location, cleared
on leaving one) |
| `actor_status` | actor, status, until_t | `status`,
`status_until_t`, `critical_since_t` |
| `actor_impaired` | actor, until_t | `impaired_until_t` |
| `actor_activity` | actor, activity \| None | `activity` |
| `actor_access` | actor, tag, granted | `access` |
| `actor_suspicion` | actor, level | `suspicion` |
| `actor_stress` | actor, stress | `stress` |
| `actor_exposure` | actor, level, minutes, traits: Traits |
`exposure_level`, `exposure_minutes`, `traits` (sample anomaly) |
| `ability_used` | actor, ability_id | `uses_left -= 1` |
| `ability_unlocked` | actor, ability_id | `unlocked = True` |
| `ability_granted` | actor, ability: AbilityState | appends to
`abilities` |
| `ability_state_set` | actor, ability_id, uses_left: int \| None,
ready_t: int \| None | `uses_left` (a reveal power lifting a limit),
`ready_t` (a cooldown) |
| `item_created` | item: Item | `World.items` (traces, remnants,
bodies) |
| `item_moved` | item, holder, concealment | `Item.holder`,
`concealment` |
| `item_property_added` | item, property: ItemProperty |
`Item.properties` |
| `item_destroyed` | item | `destroyed = True` (it drops out of the
derived inventory) |
| `door_locked` | door, locked | `Door.locked` |
| `door_picked` | door, by, until_t | `picked_by`, `picked_until_t`
|
| `camera_online` | camera, online | `Camera.online` |
| `camera_broken` | camera, broken | `Camera.broken` |
| `recording_added` | entry: RecordingEntry | `World.recordings` |
| `footage_erased` | window: ErasedWindow | `World.erased` |
| `log_appended` | record: LogRecord | `World.logs` |
| `log_erased` | record_id | `LogRecord.erased = True` |
| `message_read` | message_id | `Message.read = True` |
| `flag_set` | flag: StationFlagName (every `StationFlags` field
name), value: bool \| int \| str \| list[str] \| None | one
`StationFlags` field |
| `command_changed` | command: CommandState | `World.command` |
| `manifest_changed` | actor, seated | `World.manifest` |
| `secret_exposed` | secret_id | `exposed_secrets` |
| `secret_assigned` | secret: SecretState | `World.secrets[id]`
(also when an unaware holder learns it: `self_aware = True`) |
| `leverage_changed` | leverage: Leverage | `World.leverage[id]` |
| `favour_changed` | favour: Favour | `World.favours[id]` |
| `commitment_changed` | commitment: Commitment |
`World.commitments[id]` |
| `intention_set` | actor, intention: Intention \| None |
`World.intentions[actor]`; None drops it (strategist `""` or
expiry) |
| `order_issued` / `message_sent` | order / message | lists |
| `meeting_archived` | meeting: Meeting | appends to
`World.past_meetings` |
| `warning_recorded` | warning: PlayerWarning | `World.warnings` |
| `pick_failed` | failure: PickFailure | `World.pick_failures` |
| `actor_escaped` | actor | `Actor.escaped` (one escape per
detention, docs/04 §7.3) |
| `radio_used` / `radio_received` | script_id / entry: RadioEntry |
`World.radio_used`, `World.radio_log` |
| `signal_received` | entry: SignalEntry | `World.signal_log` |
| `avoid_set` | actor, until_t | `World.avoiding` |
| `conversation_prose` | record_id, prose: list[ProseLine] | that
record's `prose` (rendered lazily, docs/03 §7) |
| `conversation_prose` | record_id, prose: list[ProseLine] | that
record's `prose` (rendered lazily, docs/03 §7) |
| `meeting_changed` | meeting: Meeting \| None | `World.meeting` |
| `objective_changed` | actor, objective_id, status,
resolved_by_event: EventId \| None | that `ObjectiveState` |
| `objective_added` | actor, state: ObjectiveState | appends to
`World.objectives[actor]` (S10, situational proposals) |
| `reaction_changed` | pending list | `pending_reactions` |
| `tick_paused` | paused: PausedTick \| None | `World.paused_tick` |
| `cooldown_set` | cooldown: AttackCooldown |
`World.attack_cooldowns` (expired entries dropped by `clock_set`) |
| `deck_changed` | deck: DeckState | `World.deck` |
| `director_changed` | director: DirectorState | `World.director`
(expired terms dropped by `clock_set`) |
| `conversation_changed` | conversation: OpenConversation \| None |
`World.conversation` |
| `conversation_recorded` | record: ConversationRecord |
`World.conversation_records` |
| `search_memo` | memo: SearchMemo | `World.searched` (replaces an
entry for the same searcher and item) |
| `channels_set` | channels: PlayerChannels |
`World.player_channels` |
| `clock_set` | t, deadline_t | `World.t`, `deadline_t` |
| `fact_added` | fact | `Minds.facts` |
| `claim_added` | claim | `Minds.claims` |
| `knowledge_added` | actor, entry | `Minds.knowledge` |
| `record_seen` | actor, seen: RecordSeen | `Minds.records_seen` |
| `belief_set` | actor, belief | `Minds.beliefs` (a lowered
confidence is also a `belief_set`) |
| `assertion_added` | assertion, told_entry | `Minds.assertions`,
`told` |
| `told_dropped` | actor, claim_id, t | removes that claim from the
actor's own `told` ledger (the player's `clarify`, docs/03 §6.3) |
| `memory_added` | actor, memory | `Minds.memories` |
| `relationship_delta` | a, b, dim, delta | clamped `Relationship`
dim |
| `relationship_label` | a, b, label, present |
`Relationship.labels` |
| `profile_updated` | actor, profile | `Minds.player_profiles` |
| `belief_salience` | actor, claim_id, salience | `Belief.salience`
|
| `salience_set` | actor, value | `Minds.salience` |
One function changes state: `sim.apply.apply_event(state: RunState,
event: Event) -> None`. It applies each change with a `match` on
`kind`. Everything else is pure. Rules receive one read-only bundle:
```python
class RuleContext(BaseModel): # sim/models.py
model_config = ConfigDict(frozen=True,
arbitrary_types_allowed=True)
world: World
minds: Minds # read-only by convention;
lethal gates and player_warned read it
content: ContentBundle # content_schemas/models.py:
every loaded content file
content: ContentBundle # content_schemas/models.py:
every loaded content file
tuning: Tuning # the whole tuning model; rules
read their sub-models
rolls: Rolls
```
- `validate(ctx: RuleContext, proposal: Proposal) ->
ValidationResult` (`ok: bool`, `reason: str | None`);
- `execute(ctx: RuleContext, proposal: Proposal) -> list[Event]`;
- checks, effects and custom executors take `(ctx, proposal)` plus
their YAML arguments;
- perception (in `sim`) takes `(ctx, events)` and returns
`list[Event]`;
- the minds steps (`epistemics`, `social`, `agents`: inference,
beliefs, relationships, memory, salience, stress, follow-through)
cannot see `RuleContext`, which holds `World`. Each takes
`MindsInput` (core: the tick's events as firewall-safe
`PerceivedEvent`s, `Minds`, the actors' `KnownWorld`s and the
tuning sub-model it needs) and returns `list[MindChange]`.
`MindChange` (`epistemics/models.py`) is the union of the
Minds-writing kinds in the table above (`fact_added` through
`salience_set`). `StateChange` in `sim` includes that union, and
`runtime.turn` wraps each step's changes into an `Event` with its
causes.
These signatures are the same everywhere they are quoted (AGENTS.md
§7, docs/09 §2 and §5).
**Status changes interrupt activities.** Whenever an `actor_status`
change sets a status other than `free`, the same event also carries
`actor_activity: None`, and the activity ends with outcome
`interrupted`. A sedated scientist does not finish the analysis.
Resume loads the latest snapshot and applies later events. The
rebuild test folds all events over the initial snapshot and compares
the result to the latest snapshot.
`World` is never passed to `agents/`. The event log commits every
tick, and a snapshot is written every tick, on shutdown and at
`run.ended` (D-17).
## 2. The five epistemic layers
| Layer | Stored as | Who can see it |
|---|---|---|
| **Truth** | `Fact`s (created only by scenario generation or
executed events) | Simulation, Storyteller inputs, debrief |
| **Knowledge** | `KnowledgeEntry(fact_id, channel, t)`: facts the
actor directly perceived | Owning actor |
| **Belief** | `Belief(claim_id, confidence, sources, t_updated)` |
Owning actor |
| **Intention** | One private sentence per actor, plus `Commitment`
and objectives | Owning actor. Others know only what they were told
|
| **Assertion** | `Assertion(speaker, listeners, claim_id, t,
sincere)` | Listeners see the claim; `sincere` is truth-only |
### 2.1 Facts and claims share one proposition format
```python
class Proposition(BaseModel): # core/models.py
model_config = ConfigDict(frozen=True)
subject: str # "char:reyes"
predicate: str # from content/predicates.yaml
object: str | None # "item:sample_erb7" |
"loc:cold_store" | literal
t_from: int | None
t_to: int | None
negated: bool = False
class Fact(BaseModel): # immutable: a true statement
about a moment or window (prop.t_from..t_to)
id: FactId; prop: Proposition; created_by: EventId |
Literal["scenario"]
# has(reyes, keycard, 08:00..08:05) stays true after Reyes drops
the keycard. Facts are history,
# not current state, so they never need updating and cannot
disagree with World. Rules read
# current state from World; facts feed knowledge, beliefs and
the debrief.
class Claim(BaseModel):
id: ClaimId; prop: Proposition
origin: ActorId | Literal["perception", "inference"] # who
first said it; the debrief's rumour trace starts here
matches_fact: FactId | None # truth-only link; never exposed
to agents
class KnowledgeEntry(BaseModel):
fact_id: FactId; channel: Channel; t: int
class RecordSeen(BaseModel): # the actor has read a log line
or reviewed a recording entry
kind: Literal["log", "recording"]
record_id: str # LogRecord.id, or the
RecordingEntry's event id
t: int
# A forged log has no Fact behind it, so reading one is a
RecordSeen, not a KnowledgeEntry.
# The `read_log` inference source unifies against
LogRecord.prop; `own_evidence` (docs/04 §5.0)
# lists these records.
class Belief(BaseModel):
claim_id: ClaimId; confidence: float; sources: list[str]
salience: float # highest salience of the events
that set or raised it (docs/03 §3)
t_updated: int # ranking tiebreak: newer first
class Assertion(BaseModel):
id: str; speaker: ActorId; listeners: list[ActorId]; claim_id:
ClaimId
t: int; sincere: bool; utterance: str | None
confabulated: bool = False # insincere, but not chosen: the
model misremembered its own movements.
# No lie tell; the debrief calls
it "misremembered" (docs/03 §6.1)
class ToldEntry(BaseModel):
listener: ActorId; claim_id: ClaimId; t: int; sincere: bool
```
The **predicate vocabulary** is closed and lives in `content/
predicates.yaml`: `was_at`, `took`, `has`, `planted`, `opened`,
`door_open`, `erased`, `forged`, `met_with`, `is_allied_with`,
`is_in_love_with`, `hates`, `is_synthetic`, `is_exposed_to`,
`sent_signal`, `stole`, `sabotaged`, `lied_about`, `asserted`,
`has_property`, `was_near_scene`, `works_for`, `owes`, `plans_to`,
`is_culprit_of`, `knows_secret_of`, `attacked`. Each entry declares
the subject and object kinds (`actor`, `item`, `location`,
`secret`, `incident`, `log_record`, `claim`, `literal`). For
example `is_culprit_of(actor, incident)`, `forged(log_record)`,
`lied_about(actor, claim)`, `asserted(actor, claim)`. Content load
rejects propositions that break them.
A closed vocabulary makes claims machine-comparable. "Reyes was in
the cold store at 02:00" and "I saw Sol near the freezer last night"
both become `was_at(char:reyes, loc:cold_store, 90..150)`. That lets
the system detect contradictions, spread rumours and evaluate
`believes(...)` conditions. The original sentence stays in
`Assertion.utterance` for display.
Two propositions **match** when subject, predicate and object are
equal and their time ranges overlap (a missing range matches
anything). They **contradict** when they match except for `negated`,
or when both are `was_at` for the same subject with overlapping
times and different locations.
### 2.2 Perception (truth → knowledge)
After each resolution band, `perception.resolve(event, world,
rolls) -> list[Event]` decides who perceives each event and emits
`perceived` events carrying `knowledge_added` changes:
| Channel | Rule |
|---|---|
| `sight` | Actors in the event's location who are not
`incapacitated`, `critical` or `dead`. A `stealthy` action is seen
only if the observer passes the notice roll (docs/04 §16) |
| `audio` | Same location, or the location has `audio_pickup` or a
bug in it (`bugs_in`) **and** a listener is live (the location is in
`World.player_channels.audio`, or any owner of a bug there is
listening) |
| `audio` | Same location, or the location has `audio_pickup` or a
bug in it (`bugs_in`) **and** a listener is live (the location is in
`World.player_channels.audio`, or any owner of a bug there is
listening) |
| `feed` | The location's camera is effectively online **and** in
`World.player_channels.cameras`. Whenever the camera is online,
watched or not, a `recording_added` entry is also written. Footage
is stored per camera on fixed reels of `rules.reel_block_min` (120):
00:00–02:00, 02:00–04:00, and so on. A whole reel is overwritten
`rules.recording_retention_min` after the reel ends, so the 00:00–
02:00 reel goes at 08:00. `review_recording` grants feed knowledge
of the entries in its window that sit on a reel not yet overwritten
and are not inside an `ErasedWindow` |
| `log` | Door, terminal and system events append a `LogRecord`.
Anyone who later reads that log gains a `RecordSeen`, not knowledge
of the fact |
| `trace` | The action's trace roll passed. The effect leaves an
item or an item property that `search` or `inspect` can find |
| `station_audio` | Every actor not `dead` or `departed`. Used by
`perception_scope: station_audio` |
| `told` | Only the event's targets, for `perception_scope: target`
(a private demand such as `blackmail`) |
Events from action defs with `who: storyteller` or `who: system`
(staged deck events, anomaly tells) are perceived like any other
action of their def. Those defs are never offered to anyone. When
the player perceives a threat or accusation aimed at them, or an
attack on anyone, perception also writes a `warning_recorded`
change.
Item properties whose `ItemPropertyDef.public` is set (such as
`keycard_of`) are known to every actor from the start as
`has_property` facts. `show_evidence` gives the room the presenter's
known `is_in` facts about a presented item as well as its
properties, so inference can tie the item to a place.
Reading a forged log, or watching a staged scene, gives knowledge
of what was seen. What it implies is a belief from inference (§2.3),
never knowledge.
### 2.3 Inference (knowledge → belief)
Deterministic rules in `content/inference_rules.yaml`:
```yaml
- id: holding_implies_took
when:
- { source: observed, pattern: { predicate: has, subject: "?a",
object: "?item" } }
filters:
- { filter: item_kind, item: "?item", in: [sample] }
then: { predicate: took, subject: "?a", object: "?item",
confidence: 0.5 }
- id: door_log_presence
when:
- { source: read_log, pattern: { predicate: door_open, subject:
"?card", object: "?loc" } }
- { source: read_log, pattern: { predicate: door_open, subject:
"?card", object: "?loc" } }
filters:
- { filter: keycard_owner, item: "?card", bind: "?a" }
then: { predicate: was_at, subject: "?a", object: "?loc",
confidence: 0.8, time_from_source: true }
- id: took_incident_item_implies_culprit
when:
- { source: believed, pattern: { predicate: took, subject: "?
a", object: "?item" } }
filters:
- { filter: incident_item, item: "?item", bind: "?incident" }
then: { predicate: is_culprit_of, subject: "?a", object: "?
incident", confidence: 0.9 }
- id: trace_implicates
when:
- { source: observed, pattern: { predicate: has_property,
subject: "?item", object: "?a" } }
filters:
- { filter: implicating_property, item: "?item", bind: "?a" }
# glove_fibres, tool_marks, bloodstain …
- { filter: incident_scene_item, item: "?item", bind: "?
incident" }
then: { predicate: is_culprit_of, subject: "?a", object: "?
incident", confidence: 0.5 }
- id: seen_near_scene
when:
- { source: observed, pattern: { predicate: was_at, subject: "?
a", object: "?loc" } }
filters:
- { filter: route_to_scene, location: "?loc", overlaps_window:
true } # the scene or a room on the only route in
then: { predicate: was_near_scene, subject: "?a", object: "?loc",
confidence: 0.9, time_from_source: true }
- id: near_scene_in_window_implies_culprit
when:
- { source: believed, pattern: { predicate: was_near_scene,
subject: "?a", object: "?loc" } }
filters:
- { filter: incident_window, bind: "?incident" }
then: { predicate: is_culprit_of, subject: "?a", object: "?
incident", confidence: 0.55 }
- id: at_scene_in_window_implies_culprit
when:
- { source: believed, pattern: { predicate: was_at, subject: "?
a", object: "?loc" } }
filters:
- { filter: incident_scene, location: "?loc", overlaps_window:
true, bind: "?incident" }
then: { predicate: is_culprit_of, subject: "?a", object: "?
incident", confidence: 0.6 }
then: { predicate: is_culprit_of, subject: "?a", object: "?
incident", confidence: 0.6 }
```
Matching:
- `?name` is a variable. Each `when` entry must unify with one
knowledge entry (`observed`), one read log record (`read_log`), or
one of the actor's beliefs (`believed`), with consistent bindings
across entries.
- `filters` come from a closed list in `epistemics/filters.py`,
registered with `@register_filter`, and may bind new variables.
Filters read the actor's `KnownWorld` (docs/04 §5.0), never `World`:
`keycard_owner` uses the `keycard_of` property the actor has seen,
and `incident_item` / `incident_scene` use the publicly known
incident (the missing sample, Lab B's cold store, and the overnight
window from the briefing).
- `then` produces a claim. From `observed` or `read_log` the belief
becomes `max(existing, confidence)`. From `believed`, the
confidence is multiplied by the source belief's confidence, so
chains weaken (holding the sample: `took` 0.5, then `is_culprit_of`
0.45). The rule id goes in `sources`.
Rules run for an actor on knowledge entries and records added this
tick and on beliefs that changed this tick, in one pass in
rule-file order. A chain continues on the next tick. A rule never
concludes something about its own actor (`?a` is never the actor
itself), so an NPC holding the sample does not suspect itself. The
S4 cap applies to the result (below).
Every evidence kind the scenario generator can place (docs/05 §5)
has at least one rule that turns it into an `is_culprit_of` belief,
and the validator runs these same rules (docs/05 §7), so a run that
is solvable on paper is solvable in play. The predicates
`has_property` and `was_near_scene` are in the vocabulary below.
**Knowledge beats belief.** When an actor gains knowledge (or a
`RecordSeen` it has no reason to doubt) that contradicts one of its
beliefs, that belief drops to `min(confidence,
belief.contradicted_floor (0.1))`. A belief whose sources are all
inference rules is recomputed in the same pass when its source
belief drops: confidence = rule confidence × the source's new
confidence, never higher than before. An alibi on tape therefore
pulls down the `is_culprit_of` belief built on "was at the scene".
LLM inference (an NPC thinking it through) happens only inside a
strategic decision's `new_beliefs` field (docs/03 §4.3). Those
beliefs are capped at `belief.llm_inference_cap` (0.7) unless they
cite one of the actor's knowledge entries.
### 2.4 Communication (assertion → belief)
When `speaker` asserts `claim` to `listener`:
```
prior = listener's confidence in claim (0.0 if none)
trust = rel(listener→speaker).trust
plausibility = +1 if the claim matches a fact the listener knows,
-1 if it contradicts one, else 0
credulity = listener.traits.credulity
evidence = belief.evidence_bonus (0.2) if presented with an
item, log or recording, else 0
repeat = belief.repeat_factor (0.25) ** n # n = times this speaker
already asserted this claim to this listener
persuasion = 1 + belief.persuasion_factor (0.1) *
speaker.skills.persuasion # 1.0 .. 1.3
delta = credulity * trust * persuasion * (1 - prior) *
belief.assertion_weight (0.6) * repeat + evidence
if plausibility < 0: delta *= belief.contradiction_factor (0.2) #
and emit caught_lying (below)
if plausibility > 0: delta *= belief.corroboration_factor (1.3)
posterior = clamp(prior + delta, 0, belief.max_from_hearsay (0.95))
# the same assertion also pulls down every belief it contradicts
(§2.1 "contradict"), e.g. an alibi
for each listener belief B whose claim the asserted claim
contradicts:
down = credulity * trust * persuasion * B.confidence *
belief.assertion_weight * repeat + evidence
B.confidence = clamp(B.confidence - down, 0, 1)
```
This is how defences, alibis and lobbying for a `clear` vote work:
"I was in the medbay at 02:00, check the door log" lowers the
listener's `was_at(cold_store)` belief, and the recomputation above
pulls the `is_culprit_of` built on it down with it. Presented
evidence adds `evidence` to `down` the same way it does to `delta`.
The formula itself writes nothing but beliefs. When `plausibility <
0` (the claim contradicts a fact the listener knows), the listener
gains `lied_about(speaker, claim)` at `belief.caught_lie_confidence`
(0.8) and one `caught_lying` event is emitted. Its trust penalty
comes only from `relationship_rules.yaml` (§3), so a caught lie
costs trust exactly once.
Two guards stop rumours from inflating themselves:
- **Repetition.** Saying the same thing again counts for a quarter
as much each time. `evidence` is added only the first time a given
item, log or recording is presented to this listener.
- **Echo.** If the listener is already in the `sources` chain of
the speaker's own belief in this claim, the assertion adds nothing:
the listener is hearing their own rumour back.
The S4 cap on NPC culprit beliefs (docs/06) applies to every route
that raises an NPC's `is_culprit_of` belief (inference, hearsay,
LLM inference), except the `guilty` verdict rule.
The listener also gains a belief in `asserted(speaker, claim)` at
1.0, which is what makes gossip traceable ("Brandt told me Reyes did
it").
The listener also gains a belief in `asserted(speaker, claim)` at
1.0, which is what makes gossip traceable ("Brandt told me Reyes did
it").
**Told ledger and contradiction:** if a new assertion contradicts an
earlier one the same speaker made to the same listener, the listener
notices with probability `listener.traits.perceptiveness`
(`perception` stream). On a hit they gain `lied_about(speaker,
claim)` at `belief.caught_lie_confidence` (0.8), and one
`caught_lying` event is emitted, the same as above.
### 2.5 Rumour propagation
Beliefs at confidence ≥ `gossip.min_confidence` (0.5) about the
incident, a secret or a relationship are candidates for `share` in
NPC conversations (docs/03 §7). An NPC does not share a belief with
someone whose `affinity` toward them is below `gossip.min_affinity`
(0.0), unless the belief harms a third party they dislike more. Each
retelling appends to `sources`, so the debrief can trace the rumour
back to where it started.
## 3. Relationships
```python
class Relationship(BaseModel): # core/models.py; rel[a][b],
directed
trust: float = 0.5 # 0..1: how much a believes what b
says (belief formula, disclosure, confidence votes)
affinity: float = 0.0 # -1..1: how much a likes b (gossip,
votes, help, kill motive)
fear: float = 0.0 # 0..1: how much a fears what b can do
to it (compliance, kill motive)
labels: IdSet = set() # seeded, long-standing ties only:
lover, crush, rival, mentor
```
Three numbers, each with its own job. Other ties are not stored,
because the records already hold them:
- **Obligation** is computed where it is used: `min(1,
rules.obligation_per_favour (0.3) × unspent favours a owes b +
rules.obligation_per_commitment (0.15) × a's open commitments to
b)`.
- **Alliances and blackmail** are commitments and leverage. Prompts
render them from those records ("you are allied with Reyes", "Brandt
holds something on you").
- **Romance** is the `lover` or `crush` label plus
`is_in_love_with` facts and beliefs.
A label exists as a truth fact (`is_allied_with`, `is_in_love_with`)
**and** independently as each actor's beliefs. A can believe B and C
are lovers when they are not.
Deltas come from `content/relationship_rules.yaml` and from
conversations. The rules file holds at least:
| Event (perceived by `a`) | Delta on `rel(a→b)` |
|---|---|
| `commitment_broken` by b | trust −0.3, affinity −0.2 |
| `commitment_kept` by b | trust +0.1 |
| `favour_done` by b | affinity +0.1 |
| `threatened_by` b (`speech.threaten`, a demand with a threat) |
fear +0.2 × `social.fear_repeat_factor` (0.5) ^ n, where n is
earlier threats from b to a today; affinity −0.1. Counts toward the
conversation cap below |
| `blackmailed_by` b | fear +0.3, affinity −0.2 |
| `attacked_by` b, or witnessed b attack someone | fear +0.3
(attacked: +0.4), affinity −0.3 |
| `caught_lying` b | trust −0.1 (the only place a caught lie costs
trust, §2.4) |
| `plead_success`: b pleaded and a relented | affinity +0.1 |
| `veto` by commander b | trust −`meeting.veto_trust_cost` |
Fear decays by `rules.fear_decay_per_hour` (0.05) while nothing
renews it.
**Conversations.** Each speech act carries a `sentiment` (−1..1)
from the talker. After each exchange, the listener's affinity toward
the speaker moves by `social.sentiment_factor (0.05) × mean
sentiment of that turn's acts`. Over a whole conversation each
dimension moves by at most `social.max_conversation_delta` (0.15).
Threats count toward this cap. Only events outside the speech itself
(a broken commitment, an attack, blackmail with proof) can exceed
it.
## 4. Commitments
```python
class Commitment(BaseModel): # core/models.py
id: str; debtor: ActorId; creditor: ActorId
kind: Literal["promise", "deal", "threat", "alliance",
"silence", "vote", "demand"]
mode: Literal["achieve", "maintain"]
terms: list[ConditionNode] # docs/04 §15, evaluated
against truth
after_t: int # terms only count events at
or after this time (the commitment's creation)
deadline_t: int # default t +
social.commitment_default_min, never past the run deadline;
# vote / nominate
commitments: the end of the next meeting
void_if_no_meeting: bool = False # vote / nominate: void, not
broken, if no meeting is held before deadline_t
status: Literal["open", "kept", "broken", "void"]
known_broken_by: IdSet # who has perceived the
breach
```
A two-sided deal is two commitments, one each way.
The `mode` comes from the demand kind (docs/04 §6). `stay_silent`,
alliances and "stay away" promises are `maintain`; everything else
is `achieve`. Every tick the evaluator checks `terms` against truth:
The `mode` comes from the demand kind (docs/04 §6). `stay_silent`,
alliances and "stay away" promises are `maintain`; everything else
is `achieve`. Every tick the evaluator checks `terms` against truth:
| Mode | Kept | Broken |
|---|---|---|
| `achieve` ("give me the keycard by 14:00") | The first tick all
terms hold | The deadline passes and they never held |
| `maintain` ("say nothing about me") | The deadline passes and the
terms held every tick | The first tick any term fails |
A `maintain` commitment is never kept early, because "has not told
anyone" is true the moment it is promised. A commitment becomes
`void` when the debtor or creditor dies or departs, or, with
`void_if_no_meeting`, when its deadline passes without a meeting.
Terms only count events at or after `after_t`.
The creditor reacts only once they **perceive** the breach, through
perception or being told. That is when `known_broken_by` gains them
and the relationship rule fires. A betrayal can sit undiscovered for
hours.
## 5. Player model (per NPC)
```python
class PlayerProfile(BaseModel): # core/models.py; stored per NPC
investigative: float = 0.0 # EMA over observed player acts:
1 for search / inspect / question, else 0
confrontational: float = 0.0 # EMA over observed player acts:
1 for accuse / threaten, else 0
notes: list[str] = [] # ≤ player_model.max_notes (5)
short reflections (docs/03 §5)
class PlayerRecord(BaseModel): # core/models.py; computed when
the view is built, never stored
promises_kept: int; promises_broken: int # the player's
commitments to this NPC, broken ones only if perceived
lies_caught: int # this NPC's
lied_about(player, …) beliefs ≥ 0.5
threats_made: int # threat commitments
from the player to this NPC
favours_done: int # favours this NPC
owes the player
```
The EMA rate is `player_model.ema_alpha` (0.3), updated in the minds
step for each player act the NPC perceives. The counts are not
stored: they are read from commitments, favours and the NPC's own
beliefs when the view is built, so they can never disagree with
those records. Both reach prompts through `KnowledgeView.player`
(§8). The talker renders them in `[ABOUT THE PLAYER]`, and the
strategist in `[SOCIAL]` on the player's line. NPCs gossip about
the player, so a reputation spreads through the `lied_about` and
`asserted` beliefs.
## 6. The tick
The tick loop is owned by `runtime.turn` (docs/09 §2), not by
`sim`, because it has to await NPC cognition between ticks.
`runtime.turn.advance(ctx: RunContext, minutes: int) ->
AdvanceResult` runs `minutes / rules.tick_min` ticks one at a time.
Before each tick it awaits that tick's due cognition (capped by
`latency.commit_cap_s`, docs/03 §8). Then it calls the synchronous
step functions in `sim/tick.py` in order. `AdvanceResult` holds the
events and `paused: PausedTick | None`.
Each tick runs these steps:
1. **Clock and expiry.** `clock_set` for `t + rules.tick_min`. Then
expire everything whose `*_until_t ≤ t` (statuses, impairment,
backing, picked locks, brownouts, lockdown), intentions past
`expires_t`, attack cooldowns and holds. `critical` actors past
`rules.critical_to_dead_min` become `dead`. Commitment deadlines are
checked. Activities whose `ends_t` has arrived do not complete here:
they become that actor's proposal for this tick (step 3) and resolve
in their def's band, so band order and perception apply to them like
any other action.
2. **Scheduled.** Fire the deck cards the Storyteller queued last
tick, then the anomaly module's `tick`. Then station systems: for
each reel span that holds footage from before `rules.start_t` and
whose overwrite time minus `rules.reel_warning_lead_min` (30) equals
this tick's `t`, emit one `station.reel_warning` event with
`perception_scope: station_audio`, naming the reel's time span (all
cameras together, once per span). Its actor is `None` and its cause
is the tick event. Being station audio, it can interrupt a
conversation or a long wait.
3. **Proposals.** Collect one proposal per actor that can act (§1.1:
`free`, `detained`, `restrained`) and is not mid-activity, taking
the first that exists:
- an activity whose `ends_t` arrived this tick (its completion);
- a held action from S1 (an actor with a held action proposes
nothing else);
- the player's command, if this tick starts it;
- an NPC's committed cognition result or follow-through step
(docs/03 §3.1 and §8.5);
- the matching reactive rule;
- routine.
4. **Storyteller pre-resolution.**
`director.policy.pre_resolution(inputs, tuning, rng)` returns hold
directives for dramatic proposals (S1, docs/06). Held proposals
leave this tick's list.
5. **Resolve bands.** For each band in docs/04 §11, sort that band's
proposals (player first, then `assertiveness` descending, then
`seat_order`). For each proposal: `validate` against **current**
state, then `execute`, then `apply_event`. `validate` re-checks
every check, and also that each bound param is still in its source
(the item is still here, the target is still in the room). If
validation fails at this point, a `failure` event records why. After
each band, run perception for that band's events.
**Pausing.** Two things stop the tick in the middle of a band:
- an aggression proposal against the player passes `validate` (a
reaction window, docs/04 §16);
- the meeting floor reaches the player's turn (docs/04 §7.2).
The tick writes `tick_paused` with the band and the unresolved
proposals, and appends a `reaction_changed` if it is an attack. Then
the snapshot is written, and `advance` returns with `paused` set.
The API resumes from `World.paused_tick` after the player's `react`
or meeting action. Because the pause is in the snapshot, quitting
and continuing returns the player to the same window. It does not
re-run the tick.
6. **Minds.** For the tick's `perceived` events: inference, then
belief updates from assertions, then relationship rules, memories,
salience, stress and follow-through (docs/03 §3.1). Each produces
events and is applied. These functions live in `epistemics`,
`social` and `agents`; `runtime.turn` calls them, so `sim` never
imports those packages.
7. **Evaluate.** Commitments, objectives, end checks (docs/01 §3),
from `social` and `objectives`, called by `runtime.turn`. At the
deadline tick the aircraft boards first: the `board` executor writes
`departed` for every `free`, seated, non-`guilty` actor at
`loc:airstrip` (docs/04 §5.3). Then the `deadline` end is checked
before `station_collapse`, and actors who boarded never count toward
the collapse check.
8. **Storyteller post-tick.**
`director.metrics.compute_metrics(inputs, tuning)` returns
`StoryMetrics` (docs/06 §A4). `director.policy.post_tick(metrics,
inputs, tuning, rng)` returns directives for the next tick (cards
to queue, utility terms, priorities, opportunity deals). Each
directive is logged as a `director.*` event.
9. **Persist.** Commit events and write the snapshot (with the
`RuntimeState`, docs/09 §4). `advance` returns the events in
`AdvanceResult`; `api` projects them to the socket (`runtime` never
imports `api`).
A multi-tick **activity** (search 20 min, repair 30 min) keeps the
actor busy. It is interrupted when a perceived event's type is in
the action's `interruptible_by` list, or when the actor's status
changes (§1.4). It validates at start and applies its effects at
`ends_t` (docs/04 §5.0).
**Server-driven time.** Ticks normally run only when the player
commits an action. These states advance the clock without a player
command, one tick at a time, with the time-lapse playing: the
player is `incapacitated` or `critical` (until the status ends); a
`call_for_help` hold (one tick, docs/04 §16); and a meeting between
the player's turns (docs/04 §7.2). A restrained or detained player
with nothing else to do uses `wait`, which is an ordinary command.
The API runs these as one `advance` that stops when the state ends
or a pause occurs.
**Ids are allocated only in steps 1–9.** Proposal, intention, claim
and other runtime ids come from the run counters, and only
`runtime.turn` assigns them when a proposal is committed or an event
is built. Cognition that runs speculatively returns id-less
results. Discarding a speculative job therefore never shifts later
ids, and replay stays exact.
**Ids are allocated only in steps 1–9.** Proposal, intention, claim
and other runtime ids come from the run counters, and only
`runtime.turn` assigns them when a proposal is committed or an event
is built. Cognition that runs speculatively returns id-less
results. Discarding a speculative job therefore never shifts later
ids, and replay stays exact.
## 7. RNG
One `numpy.random.Generator` per named stream, derived from the run
seed with `SeedSequence(seed).spawn` in a fixed order: `scenario`,
`perception`, `contest`, `director`, `presentation`, then
`agents.<id>` sorted by id. The `random` module is banned (docs/11
§2). A change in one subsystem must not reshuffle another's rolls.
Which stream each roll uses:
- `perception`: notice, lie tells and false tells, remote lie
detection, the told-ledger contradiction notice, impaired false
readings;
- `contest`: search, trace, combat contests, `critical`,
`pick_lock`, `steal_from`, `flee`, `resist`, audit detection, storm
deadline shift;
- `director`: every Storyteller choice (S1 skip, opportunity picks,
deck firing times);
- `scenario`: generation picks. The generator's night run executes
real executors, so it uses its own child streams spawned from
`scenario` with the same names (`scenario.perception`,
`scenario.contest`). Editing an incident template never reshuffles
play-time rolls.
- `presentation` is for choices that never feed the simulation,
such as which stall line plays. Whether a stall line plays depends
on wall-clock latency, so it must not draw from a stream the
simulation uses.
- Speculative cognition draws from no stream. The order in which
options are shown to a model is a permutation from a
`numpy.random.Generator` seeded with
`int.from_bytes(sha256(f"{seed}|{actor_id}|{t}|
{job_kind}".encode()).digest()[:8], "big")`, so it is the same
whether the job ran early or late, and in any process. Python's
built-in `hash()` is never used for anything that reaches state or
a prompt: it is salted per process.
Rules receive a `Rolls` object, a model holding the streams with one
method `chance(stream: StreamName, probability: float) -> bool`.
That method clamps the probability to `[rolls.min_p, rolls.max_p]`
(0.05, 0.95). The only exception is a probability of exactly 0 or 1
set in tuning, which tests use.
## 8. Views
- **`KnowledgeView(actor)`** is a frozen model in `epistemics/
models.py`, built by `runtime.views.build_knowledge_view(state,
actor_id, limits)`. The builder lives in `runtime` because it reads
`World`, and `epistemics` may not import `sim`. It contains:
- `me: SelfState` (core): the actor's own location, status,
inventory, access, abilities, stress, traits and skills;
- `timeline`: the actor's own whereabouts, one compressed entry
per time slot (`content/predicates.yaml` `time_slots`) from 00:00 to
now, with notable actions in that slot, from its own events (what
it actually did, so it never has to invent an alibi). The talker
receives it filtered by the disclosure gate (docs/03 §6.1);
- perceived occupants of the current location;
- known facts, records seen, and the top-k beliefs, ranked by
`salience × 0.5 ^ ((t − t_updated) / memory.half_life_min)`, then
`t_updated`, so old excitement fades;
- retrieved memories, including the latest reflection;
- relationships from own side, with computed obligation (§3);
- `player: PlayerProfile` and `player_record: PlayerRecord` (§5);
- own commitments, leverage and favours;
- own intention;
- own secrets with `self_aware = True` (each with its cover
story, docs/05 §3), and own objectives with `self_aware = True` as
`ObjectiveView`s (`believed_met` from `KnownWorld`, docs/04 §15). An
unaware synthetic's directive and secret are not in its own view;
- `board: PublicBoard` (core): command, the suspicion track, the
manifest, `exposed_secrets`, and announced statuses;
- the known-entity list with public descriptions;
- the job's inputs: the trigger events, the told ledger with the
current listener, and the open conversation's transcript (talker
only);
- the legal options for this decision (docs/03 §4.1), enumerated
from what the actor knows (docs/04 §5.0).
```python
class SelfState(BaseModel): # core/models.py
id: ActorId; name: str; location: LocationId; status:
ActorStatus
inventory: list[ItemId]; item_limit: int; access: IdSet
abilities: list[str] # usable ability ids with
uses left
stress: float; traits: Traits; skills: Skills
busy_with: str | None # current activity's def id
class PublicBoard(BaseModel): # core/models.py
command: CommandState
suspicion: dict[ActorId, SuspicionLevel]
manifest: list[ActorId]
exposed_secrets: IdSet
announced: dict[ActorId, Literal["detained", "departed"]] #
only statuses the station announces
```
Deaths are not on the board. An NPC learns of a death by
perceiving the body or being told, as the player does (D-18).
**It is the only input to prompt builders.**
- **`PlayerView`** is the player's equivalent, serialised to the
client (docs/08 §7).
- **`TruthView`** is for the debrief and for building
`DirectorInputs` only. It is a read-only wrapper over `RunState`
plus the scenario's truth (culprit, incident, evidence graph); it
has no fields of its own.
Leak tests (docs/09 §7) check that no rendered prompt names an
entity, item or fact absent from that actor's `KnowledgeView`. The
options are checked separately: the view is rebuilt without options,
and every entity an option names must already appear in it.
