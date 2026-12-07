# 08 — API Protocol
Normative contract between the Unity client and the local backend.
DTOs in `hidden_agenda/api/dto/` are the source of truth; `schemas/
v1/` is generated from them and committed (docs/09 §5). The client
never computes availability, cost, or outcomes.
## 1. Rules
1. Bind **`127.0.0.1` only**. The process refuses `--host` other
than loopback unless `--dev --allow-non-loopback` are both set.
That flag concerns the listening address only, not the remote model
provider (§9).
2. Every request, including `/v1/health` and the WebSocket upgrade,
carries `Authorization: Bearer <token>`. The token is a 128-bit
random value the client generated at launch and passed in the
`HA_TOKEN` environment variable (docs/07 §7). Missing or wrong token
→ `401`. The one exception: with `--dev`, paths under `/v1/dev/`
also accept `?token=` so the trace viewer opens in a browser. No
other route ever reads the query token.
3. JSON is **snake_case**. Enums are strings. Game time is an
integer **minute since 00:00 on Day 1** (`t`). The client formats
`HH:MM` itself.
3. JSON is **snake_case**. Enums are strings. Game time is an
integer **minute since 00:00 on Day 1** (`t`). The client formats
`HH:MM` itself.
4. Unknown JSON fields are ignored by both sides. Removing or
retyping a field bumps `protocol`.
5. During `status: active`, player-facing bodies contain a
`PlayerView` (or a slice of one). They do not contain other actors'
secrets, beliefs, intentions, rationales, relationship scalars, or
the `sincere` flag. Two coarse words are deliberate exceptions,
because the player could read them from body language:
`ConversationSlice.partner_patience` and the `plead` odds word.
Truth is served only by the debrief routes after `run.ended`, and by
`/v1/dev/*` when the process was started with `--dev`.
6. The client sends an **affordance id**, never a verb (P-13). The
server maps the id to an action. A verb field on the request is
ignored.
7. Commands are idempotent on `client_cmd_id`. A retry returns the
original result and does not advance time again.
9. Wire constants (ping interval, silence timeout, delta size
limit, replay buffer length, input length) live in one
`ProtocolSettings` model in `api/settings.py`, not as literals in
routes.
8. Rejection text is player-safe. "That door needs a command key."
is legal. "Vahl changed the code after you left" is not, unless the
player already knows it.
`protocol` for this document is **1**.
## 2. Player mode
The run is in exactly one player mode. It is on the clock slice so
the client can disable input.
| Mode | Legal commands |
|---|---|
| `generating` | none (scenario setup in progress). `GET /view`
returns `409 wrong_mode` until `run.ready` |
| `free` | any current affordance |
| `resolving` | none, until `action.completed` or
`action.interrupted` |
| `in_conversation` | `say`, `clarify`, `end_conversation`, and the
in-conversation exchanges `present_evidence`, `give`, `blackmail` |
| `in_meeting` | meeting affordances only (`address_room`,
`address_person`, `pass_turn`, `move` to leave, `nominate`, `vote`,
`present_evidence`, `expose`, `confess`, plus `veto` / `adjourn` if
the player holds command) |
| `reacting` | `react` only. Entered when an attack, restraint or
detention on the player passes validation (docs/04 §16). The tick is
paused and saved (docs/02 §6). `react` returns `status: accepted`,
and the mode is `resolving` while the paused tick finishes (a plea
needs a model call) |
| `ended` | none; debrief and notes only |
**Player status and mode.** `me.status` and the mode together tell
the client what the player can do:
| `me.status` | Mode | What happens |
|---|---|---|
| `free` | any of the above | Normal play |
| `detained` | `free` | A reduced affordance list: the defs whose
`allowed_statuses` include `detained` (`say`, `converse` with
visitors, `send_message` from the isolation terminal, `pick_lock`,
`escape` once the door is picked, `wait`) (docs/04 §7.3) |
| `restrained` | `free` | Only speech defs and `wait`. If no one is
in the room, the list is just `wait`; each `wait` is one tick |
| `incapacitated`, `critical` | `resolving` | No commands. The
server advances ticks on its own (server-driven time, docs/02 §6)
and streams only what the player can hear (docs/07). The mode
returns to `free` when the status changes |
| `departed` | `ended` | The player escaped by snowcat (`run.ended`
reason `player_departed`). Boarding happens at the deadline tick and
ends the run with `deadline` |
| `dead` | `ended` | `run.ended` reason `you_died` |
Between meeting turns the server also advances time on its own, with
the mode `in_meeting` and no command needed.
A second command in `resolving` returns `409 action_in_progress`
with the current `action_id`. No state changes.
## 3. HTTP catalogue
| Method | Path | Success | Purpose |
|---|---|---|---|
| GET | `/v1/health` | 200 | Process and model status |
| GET | `/v1/system/models` | 200 | Packaged local models and the
active provider (no secrets) |
| PUT | `/v1/system/provider` | 200 | Select a packaged model, or
save a remote endpoint. Refused while a run is active |
| POST | `/v1/system/shutdown` | 202 | Stop llama-server, flush
snapshot, exit |
| POST | `/v1/runs` | 202 | Start generation |
| GET | `/v1/runs` | 200 | Resumable runs, metadata only |
| GET | `/v1/runs/{run_id}` | 200 | One run's metadata |
| POST | `/v1/runs/{run_id}/resume` | 200 | Load the latest snapshot
(or attach to the run if it is already loaded), open the stream |
| GET | `/v1/runs/{run_id}/view` | 200 | Full `PlayerView` |
| GET | `/v1/runs/{run_id}/view?since={seq}` | 200 | Every envelope
with `seq > since`, or a snapshot if the gap is too old |
| POST | `/v1/runs/{run_id}/actions` | 202 | Submit a command |
| PUT | `/v1/runs/{run_id}/notes` | 200 | Replace player annotations
|
| GET | `/v1/runs/{run_id}/debrief` | 200 / 409 | Manifest once the
run has ended |
| GET | `/v1/runs/{run_id}/debrief/sections/{section_id}` | 200 /
404 | One section |
| WS | `/v1/runs/{run_id}/stream` | 101 | Event stream |
Dev-only, mounted **only** with `--dev`. Otherwise the path is
`404`, same as an unknown route:
Dev-only, mounted **only** with `--dev`. Otherwise the path is
`404`, same as an unknown route:
| GET | `/v1/dev/runs/{run_id}/truth` | Full truth snapshot |
| GET | `/v1/dev/runs/{run_id}/actors/{actor_id}` | That actor's
knowledge, beliefs, intention |
| GET | `/v1/dev/runs/{run_id}/llm` | Prompt/response log |
| GET | `/v1/dev/trace` | Trace viewer HTML |
## 4. Shared shapes
```python
class ErrorBody(BaseModel):
error: ErrorDetail
class ErrorDetail(BaseModel):
code: str # stable, see §11
message: str # player-safe where the route is
player-facing
action_id: str | None = None
affordances: list[Affordance] | None = None #
stale_affordance: the current list
class CostSpec(BaseModel):
"""Fixed cost, or a preview formula. The server recomputes and
its value wins."""
minutes: int | None = None
per_minutes: int | None = None # e.g. 30
param: Literal["window", "minutes"] | None = None # "window"
= t_to - t_from
each: int | None = None # e.g. 10 → cost = each *
ceil(param value / per_minutes)
class ParamSpec(BaseModel):
"""One input the player must supply for an affordance."""
name: Literal["target", "item", "record", "location",
"container", "door", "cameras", "secret",
"leverage", "demand", "charge", "successor",
"vote_yes", "minutes", "t_from", "t_to", "text", "choice"]
kind: Literal["id", "id_list", "int", "bool", "text", "choice",
"demand"]
options: list[ParamOption] = [] # for id, id_list, choice
and int: the legal values only (int as decimal strings)
demand_kinds: list[DemandSpec] = [] # kind demand: each legal
demand kind with the legal values per field
max_span: int | None = None # t_from / t_to windows:
the largest allowed t_to − t_from
min_value: int | None = None
max_value: int | None = None
max_length: int | None = None # text
max_items: int | None = None # id_list
required: bool = True
class ParamOption(BaseModel):
value: str
label: str
class DemandSpec(BaseModel):
kind: str # a docs/04 §6 demand kind
label: str # "Give me an item"
fields: list[ParamSpec] # e.g. target and item,
each with its legal options
class DemandDto(BaseModel): # what the client sends;
same fields as docs/04 Demand
kind: str
target: str | None = None; item: str | None = None; location:
str | None = None
door: str | None = None; access_tag: str | None = None; secret:
str | None = None
vote_yes: bool | None = None
charge: Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"] | None = None
class Affordance(BaseModel):
id: str # "aff:" + first 16 hex
chars of sha256(def id + canonical bound params);
# opaque, and the same
while the same option stays legal
verb: str # informational, matches
content action id
label: str # diegetic, client prints
it
target_id: str | None = None # hotspot / feed / actor
the UI binds to
cost: CostSpec
params: list[ParamSpec] = [] # empty = no input needed
preview: str | None = None # "Locks CAM-04. This is
logged."
risk: Literal["none", "logged", "restricted", "irreversible"] =
"none"
class CommandParams(BaseModel):
"""Values for an affordance's ParamSpecs. Field names match
ParamSpec.name."""
model_config = ConfigDict(extra="forbid")
target: str | None = None
item: str | None = None
record: str | None = None # a log line or recording
id the player holds as evidence
location: str | None = None
container: str | None = None
door: str | None = None
cameras: list[str] = []
secret: str | None = None
leverage: str | None = None
demand: DemandDto | None = None # same fields as docs/04
Demand
charge: Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"] | None = None
charge: Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"] | None = None
successor: str | None = None # no_confidence nominations
vote_yes: bool | None = None
minutes: int | None = None
t_from: int | None = None
t_to: int | None = None
text: str | None = None
choice: str | None = None # react: flee | resist |
call_for_help | plead; converse: in_person | intercom | radio
class Command(BaseModel):
client_cmd_id: str # client UUID, unique per
attempt
affordance_id: str
params: CommandParams = CommandParams()
class CommandAccepted(BaseModel):
action_id: str # the simulation's proposal
id, "action:{n}" from the run counter
client_cmd_id: str
status: Literal["accepted", "completed"]
cost_min: int # server-computed
result_seq: int | None = None # set when status is
completed
```
`client_cmd_id` is stored in `command_log` with the raw request body
(the affordance id as sent, plus params), the resolved def and
params, `t`, and the id of the last event before it (docs/09 §4). A
repeat of the same id with the same body returns the stored
`CommandAccepted`. The same id with a different body → `409
command_mismatch`.
## 5. Runs
### POST `/v1/runs`
```python
class CreateRun(BaseModel):
seed: int | None = None # omit for a random seed;
first-run tutorial uses the fixed seed from content
player_name: str # 1..24 chars (D-16)
abandon_active: bool = False # D-17 has one slot:
required to start over while a run is active
```
`202`:
```python
class RunCreated(BaseModel):
run_id: str # "run:{ulid}", lowercase
seed: int
status: Literal["generating"]
```
Generation (docs/05 §3) emits `run.progress` then `run.ready` on the
socket that connects to this id. The client opens the socket
immediately; the socket accepts connections in `generating`. On
validator exhaustion: `run.failed`, HTTP stays 202, the body of the
WS event carries a player-safe reason ("The station log could not
be compiled. Start again.").
`POST /v1/runs` while another run is `active` returns `409
run_active` unless `abandon_active` is true. Then the old run is
marked `abandoned` and is no longer resumable; its file is kept for
the dev trace.
`GET /v1/runs` returns `{ runs: [RunMeta] }` with the one `active`
run, if any (D-17: continue only, one slot, no list of ended runs).
`RunMeta` is a model with `run_id: str`, `seed: int`, `status:
Literal["generating", "active", "ended", "abandoned", "failed"]`
(`failed`: generation exhausted the validator), `t: int`,
`player_name: str`, `updated_at: datetime`, `provider_kind:
Literal["none", "remote", "local"]` and `model_label: str | None`
(§9). No objectives, no secrets, no anomaly id. Each save writes
these fields into the run file's meta table, so after a restart the
server still finds and lists the one `active` run in `data_dir`.
Abandoning it rewrites its status to `abandoned`.
`POST /runs/{id}/resume` reloads the latest snapshot and returns the
full `PlayerView`. The mode comes from the snapshot: `reacting` or
`in_meeting` if `World.paused_tick` is set (docs/02 §6),
`in_conversation` if `World.conversation` is set, `resolving` if the
player is `incapacitated` or `critical` (server-driven time
resumes), otherwise `free`. A paused reaction is never re-rolled by
quitting.
The run's SQLite file is `{data_dir}/{ulid}.sqlite`, named from the
run id without its `run:` prefix, because `:` is not allowed in
Windows file names (docs/09 §4).
## 6. Actions
`POST /v1/runs/{run_id}/actions` with a `Command`.
Validation is synchronous and cheap, in this order:
| Check | Failure |
|---|---|
| Idempotency key (checked first, so a retry after the view moved on
still returns the original result) | replay or `409
command_mismatch` |
| Mode allows it | `409 wrong_mode` |
| `affordance_id` is in the current set | `409 stale_affordance`
(`ErrorDetail.affordances` carries the current list) |
| `params` match the affordance's `ParamSpec`s (required present,
values in `options`, ranges, lengths, `max_span`) | `422
invalid_params` |
| Moderation hard-block (D-19) | `422 content_refused`, **no time
advance**, text is not delivered |
On success the row is committed as `accepted` **before** any tick,
then:
- **Instant-band actions** (docs/04 §11; cost 0, no tick and no
model call: switch feed, read dossier, `clarify`): apply, push the
WS delta, return `202` with `status: "completed"` and `result_seq`.
- **Anything else**: return `202` with `status: "accepted"` and
`cost_min` immediately. Ticks, LLM calls and the time-lapse follow
on the socket.
The client treats `cost_min` from this body as authoritative if it
differs from the preview.
### Clock and interruption
Multi-minute actions (`search` = 20, `monitor_feeds` = 15/30/60,
travel = 5 per hop, 10 outdoors) move the run to `resolving` and
advance 5-minute ticks until the cost is paid.
- Each tick's **player-perceived** events become `timelapse.line`
messages.
- An event whose perception includes the player and whose type is
in the action's `interruptible_by` list (`trigger_alarm`,
`incoming_call` and any station-audio event always qualify) emits
`action.interrupted`, refunds the unpaid minutes, and returns the
mode to `free`. Partial results are kept (`search` reveals what it
found so far).
- Otherwise `action.completed` fires at the end.
Conversation time is different (docs/01 §4, D-34). Each `say`
exchange adds `rules.conversation_exchange_min` (**5**) to
`clock.pending_min`. That debt is spent as ticks, but the ticks run
in the background while the conversation stays open: the player does
not wait for them. Their events are held back from the player,
except that a perceived event in the conversation's
`interruptible_by` list (the `converse` def's list:
`@station_audio`) ends the conversation: the partner closes it and
the event arrives as the `action.interrupted` alert, with
`refunded_min: 0`. When the conversation ends, the held events play
as a normal time-lapse. A spoken line is never refunded. The refund
rule applies to activities, not to dialogue.
On the wire, a `say` sends `dialogue.line` first, then a
`view.delta` with `clock.pending_min` set and the mode still
`in_conversation`, then `action.completed` (or `action.interrupted`)
once the background tick is done. A command sent while that tick
runs waits for it rather than returning `409 action_in_progress`.
`monitor_feeds` is the explicit wait: `cameras` (1–4 ids) and
`minutes` (kind `int`, options `"15"`, `"30"`, `"60"`, sent as an
integer). While it resolves, feed cues for those cameras are part of
the time-lapse.
`monitor_feeds` is the explicit wait: `cameras` (1–4 ids) and
`minutes` (kind `int`, options `"15"`, `"30"`, `"60"`, sent as an
integer). While it resolves, feed cues for those cameras are part of
the time-lapse.
### Verb ids
Affordances use the action ids from docs/04. Player-facing ones in
the prototype:
`watch_feed`, `monitor_feeds`, `review_recording`, `read_logs`,
`audit_logs`, `read_dossier`, `converse`, `send_message`,
`public_statement`, `door_lock`, `door_unlock`, `camera_toggle`,
`radio_contact`, `bug_room`, `move`, `search`, `inspect`, `take`,
`give`, `plant_item`, `hide_item`, `destroy_item`, `pick_lock`,
`escape`, `steal_from`, `guard`, `restrain`, `release`, `detain`,
`incapacitate`, `stabilise`, `kill`, `escape_on_snowcat`,
`erase_footage`, `forge_log`, `sabotage_radio`, `repair_radio`,
`sabotage_power`, `trigger_alarm`, `confess`, `present_evidence`,
`call_in_favour`, `blackmail`, `expose`, `call_meeting`,
`nominate`, `vote`, `back_successor`, `assent_martial_law`,
`assume_command`, `say`, `clarify`, `end_conversation`,
`address_room`, `address_person`, `pass_turn`, `react`, `wait`; the
commander verbs when the player holds command (`lockdown`,
`lift_lockdown`, `order`, `veto`, `adjourn`, `assign_seat`,
`strike_seat`, `hand_over_command`, `declare_martial_law`,
`grant_access`, `revoke_access`); plus any card or reveal ability
the player holds (docs/04 §4), which is its own def. `board` is not
a verb: boarding is automatic at the deadline (docs/04 §5.3).
Every one of these is an action def in docs/04 §5 (§5.4 covers the
interface verbs). The server lists only what the player can legally
do now, using what the player knows (docs/04 §5.0). Kill and
incapacitate appear only when their gates pass. An intercom call is
`converse` with `choice: intercom`.
The server lists one `react` affordance per available choice
(`flee`, `resist`, `call_for_help`, `plead`), with the choice fixed
inside it. The only params are `location` for `flee` and `text` (≤
200 characters) for `plead`.
`radio_contact` uses `choice` (`hq` | `aircraft`). The reply is
chosen from `content/scenarios/erebus/radio.yaml` by deterministic
conditions. HQ and the aircraft are not agents (P-16).
`review_recording` uses `cameras` (exactly 1), `t_from` and `t_to`,
with `max_span: 120`. Cost preview: 10 minutes per 30 minutes of
footage. `read_logs` takes a window of at most 120 minutes.
## 7. PlayerView
`GET /view` returns the whole view. Deltas replace named slices in
full. A slice the client does not recognise is ignored.
```python
PlayerMode = Literal["generating", "free", "resolving",
"in_conversation", "in_meeting", "reacting", "ended"]
class PlayerView(BaseModel):
protocol: int
seq: int
run_id: str
mode: PlayerMode
clock: ClockSlice
me: SelfSlice # the player's own state
station_record: StationRecord # public board: everyone at
Erebus can see this
reaction: ReactionSlice | None # set only in mode "reacting"
feeds: list[FeedSlice]
occupancy: list[Presence] # what the PLAYER has
perceived, which may be stale
logs_read: list[LogLine]
messages: list[Message]
dossiers: list[Dossier]
evidence: list[EvidenceCard] # items and records the
player has actually inspected
testimony: list[TestimonyEntry] # every claim an NPC made to
the player, or in the player's hearing
journal: list[JournalEntry] # what the player saw happen
(from time-lapse lines and feeds)
overheard: list[OverheardLine] # NPC conversation lines
heard live, through a bug, or on a recording
radio_log: list[RadioLine] # scripted outside replies,
kept for resume
signal_log: list[SignalFragment] # signal module only:
transcripts the player has received
reels: list[ReelStatus] # recordings and when they
are overwritten (D-35)
affordances: list[Affordance]
conversation: ConversationSlice | None
meeting: MeetingSlice | None
alerts: list[Alert]
notes: PlayerNotes
class ClockSlice(BaseModel):
t: int
pending_min: int # conversation minutes not
yet ticked (below one tick)
deadline_t: int # mutable, default 18:00 =
1080
deadline_label: str # "18:00 relief aircraft" —
server text, client prints it
class SelfSlice(BaseModel):
id: str # "char:player"
name: str
location: str
status: str
access: list[str]
inventory: list[ItemCard] # own inventory only
secrets: list[SecretCard] # the player's OWN secrets
objectives: list[ObjectiveCard] # the player's OWN
objectives; status only as the player would know it
abilities: list[AbilityCard]
leverage: list[LeverageCard] # cards the player holds
over others
favours_owed_to_me: list[str] # actor ids
commitments: list[CommitmentCard] # open promises the player
made or was made, as the player knows them
impaired: bool # the player is always told
(docs/06 S7)
briefing: str # the flavour pass's morning
briefing (docs/05 §3 step 11), or the content fallback
class ItemCard(BaseModel):
id: str; name: str; kind: str; description: str
class SecretCard(BaseModel):
id: str; text: str; exposed: bool
class ObjectiveCard(BaseModel):
id: str; text: str
kind: Literal["core", "secondary", "situational"]
status: Literal["open", "succeeded", "failed"]
currently_met: bool | None # evaluated against the
player's own KnownWorld when the view is built;
# None when a term needs
something the player cannot know. `fail_if` is never shown
class AbilityCard(BaseModel):
id: str; name: str; text: str; uses_left: int | None; unlocked:
bool
class CommitmentCard(BaseModel):
id: str
debtor_id: str; creditor_id: str
text: str # "Brandt promised to give
you the medbay key"
due_t: int | None
status: Literal["open", "kept", "broken"] # as the player
perceived it
class LeverageCard(BaseModel):
id: str; about_id: str; summary: str # "Proof of Quinlan's
stimulant use"
class SuspicionEntry(BaseModel):
actor_id: str
level: Literal["clear", "suspect", "guilty"]
class StationRecord(BaseModel):
commander_id: str
suspicion: list[SuspicionEntry] # every actor, public
detained: list[str]
manifest: list[str] # seats, max 6
lockdown: bool
martial_law: bool
meeting_cooldown_until: int | None
veto_used: bool
class ReactionOption(BaseModel):
choice: Literal["flee", "resist", "call_for_help", "plead"]
odds: Literal["low", "medium", "high"] # plead: the
attacker's disposition word, docs/04 §16
class ReactionSlice(BaseModel):
attacker_id: str | None # None if the player did not
see who
action: Literal["kill", "incapacitate", "restrain", "detain"]
location: str
options: list[ReactionOption]
flee_destinations: list[str]
class Presence(BaseModel):
actor_id: str
location: str
spot: str | None
t_seen: int
channel: Literal["sight", "audio", "feed"] # a log line shows
a keycard, not a person, so it gives no Presence
live: bool # true only while the player
is there or watching that feed
class FeedSlice(BaseModel):
camera: str # "cam:04"
location: str
online: bool # as last seen; frozen while
the player has no systems access
watching: bool
audio: bool
label: str # "CAM-04 LAB B"
class LogLine(BaseModel):
id: str
t: int
text: str # already rendered,
player-safe
source: Literal["door", "camera", "terminal", "radio", "alarm",
"environment", "timelapse"]
forged_known: bool # true only if the PLAYER has
reason to know it was forged
unreliable: bool = False # read while impaired (docs/
06 S7); the line may be wrong
class Dossier(BaseModel):
actor_id: str
name: str
public_role: str
public_bio: str # flavour text from
generation step 11
public_bio: str # flavour text from
generation step 11
access_public: list[str]
class EvidenceCard(BaseModel):
id: str
kind: str
title: str
detail: str
t_found: int
unreliable: bool = False # found or read while
impaired (docs/06 S7)
class Message(BaseModel):
id: str; t: int
from_id: str # the shown sender, which may
be spoofed
text: str
read: bool
class TestimonyEntry(BaseModel):
"""One claim as the player heard it. The player-side record of
who said what."""
id: str; t: int
speaker_id: str
channel: Literal["in_person", "intercom", "radio", "meeting",
"pa", "message", "overheard"]
line: str # the words as spoken
about_ids: list[str] # entities the claim names,
for filtering by person or topic
claim_text: str # the parsed claim in plain
words: "Reyes was in the cold store, 02:00–02:30"
tell: bool # a portrait tell was shown
on this line (not proof of a lie)
class JournalEntry(BaseModel):
id: str; t: int
text: str # "Hale left Lab B carrying a
case (CAM-04)"
actor_ids: list[str]
source: Literal["sight", "feed", "audio", "log", "recording"]
class OverheardLine(BaseModel):
conversation_id: str; t: int
speaker_id: str
text: str
via: Literal["live_audio", "bug", "recording"]
class RadioLine(BaseModel):
t: int; party: Literal["hq", "aircraft"]; text: str
class SignalFragment(BaseModel):
t: int; text: str; frequency_label: str
class ReelStatus(BaseModel):
camera: str
t_from: int; t_to: int # the reel's span
(rules.reel_block_min, docs/02 §2.2)
overwrites_t: int # when the whole reel is
overwritten
class ConversationSlice(BaseModel):
id: str
channel: Literal["in_person", "intercom", "radio"]
partner_id: str
partner_name: str
show_portrait: bool # false for intercom/radio
lines: list[DialogueLine]
input_max_chars: int # 400
partner_patience: Literal["patient", "short", "leaving"] | None
# body language; None when show_portrait is false
class MeetingSlice(BaseModel):
id: str
location: str
kind: Literal["briefing", "called", "boarding"]
phase: Literal["assembling", "open", "nomination", "voting",
"resolved", "ended"]
present: list[str]
floor: str | None
awaiting_player: Literal["nominate", "vote", "address"] | None
# set while the meeting is paused on the player's turn
nominated_by_me: bool
nomination: Nomination | None
passed: list[Nomination] # this meeting; the highest
yes count wins
resolution: str | None
class Nomination(BaseModel):
nominator_id: str
nominee_id: str
charge: Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"]
successor_id: str | None # no_confidence only
votes_yes: list[str] # votes are public, in order
votes_no: list[str]
threshold: int
class Alert(BaseModel):
id: str
t: int
severity: Literal["info", "warn", "alarm", "threat"] #
threat: a perceived warning (docs/04 §16)
text: str
actor_id: str | None = None # threat: who it came from
class PlayerNotes(BaseModel):
text: str # NOTES app
board: list[BoardEdge] # evidence-board strings;
annotation only
board: list[BoardEdge] # evidence-board strings;
annotation only
class BoardEdge(BaseModel):
a: str
b: str
```
`testimony` is built from assertions whose listeners include the
player. Each entry carries the parsed claim, so the client can line
up two people's accounts of 02:00 side by side, and the evidence
board can pin testimony cards. It never says whether a claim is true
or sincere. `journal` keeps every `timelapse.line` and feed
observation, so the player does not have to remember what flashed
past. Both are append-only and are sent as deltas with only the new
entries appended (`append` in `PlayerViewPatch`).
`reels` lists each camera's reels that are not yet overwritten.
Reels are blocks of `rules.reel_block_min` from 00:00, and
`overwrites_t = t_to + rules.recording_retention_min`. A reel whose
`overwrites_t` is within 60 minutes shows a countdown in the CAMNET
app (a client display setting), and the PA announces each night
reel's overwrite `rules.reel_warning_lead_min` (30) minutes ahead
(docs/02 §6 step 2, D-35).
`alerts` holds a `threat` alert for each warning the player
perceived (docs/04 §16) while it is younger than
`storyteller.warning_valid_min`, and drops it when it lapses. Alert
text comes from the `alert_<def id>` and `alert_<warning kind>`
templates in `log_text.yaml`; an alarm names who raised it only if
the player saw them.
Occupancy is updated when perception gives the player `sight`,
`feed` or `audio`. Leaving a feed stops live updates for that room;
the last `Presence` remains with `live: false`. The server does not
push a location for someone the player is not perceiving.
`ObjectiveCard.status` for the player flips only when the player
would know (they boarded, they were detained, their secret was
exposed in front of them). Hidden progress is not revealed until the
debrief.
`forged_known` defaults false. A forged log looks like a normal log
until the player has evidence it was forged.
### Deltas
```python
class PlayerViewPatch(BaseModel):
"""Every PlayerView slice as optional. A set field replaces that
slice in full."""
mode: PlayerMode | None = None
clock: ClockSlice | None = None
me: SelfSlice | None = None
station_record: StationRecord | None = None
reaction: ReactionSlice | None = None
feeds: list[FeedSlice] | None = None
occupancy: list[Presence] | None = None
logs_read: list[LogLine] | None = None
messages: list[Message] | None = None
dossiers: list[Dossier] | None = None
evidence: list[EvidenceCard] | None = None
affordances: list[Affordance] | None = None
conversation: ConversationSlice | None = None
meeting: MeetingSlice | None = None
alerts: list[Alert] | None = None
reels: list[ReelStatus] | None = None
cleared: list[Literal["reaction", "conversation", "meeting"]] =
[] # nullable slices set to None
append: AppendPatch | None = None # new entries for the
append-only slices
class AppendPatch(BaseModel):
testimony: list[TestimonyEntry] = []
journal: list[JournalEntry] = []
overheard: list[OverheardLine] = []
radio_log: list[RadioLine] = []
signal_log: list[SignalFragment] = []
class ViewDelta(BaseModel):
seq: int
t: int
patch: PlayerViewPatch
invalidate: list[str] = [] # slice names to refetch
with GET /view
class ViewSince(BaseModel):
"""Response of GET /view?since=."""
gap: bool # true: the envelopes are
gone, use `view`
envelopes: list[Envelope] = [] # every envelope type, in
seq order, when gap is false
view: PlayerView | None = None # when gap is true
```
Every envelope takes the next `seq`, except `system.ping` and
`dialogue.token`, which carry `seq: null`: they are transient, never
replayed, and a missed one needs no catch-up. The server keeps the
last `ProtocolSettings.replay_buffer` (1024) sequenced envelopes in
memory; `?since=` older than that returns `gap: true`. The client
handles a sequenced envelope only if `seq == last_seq + 1`. Any
other seq triggers `GET /view?since=last_seq`, which returns a
`ViewSince`; the client replays its envelopes in order, as if they
had arrived on the socket. If `gap` is true, discard local state and
apply `view`. Slices are small. A delta over 64 KB instead sends an
empty patch with `invalidate: ["logs_read"]`, and the client
refetches.
`PUT /notes` replaces `notes`. The body is `PlayerNotes`. Notes
never enter NPC knowledge. The debrief may quote them under "Your
theory".
`PUT /notes` replaces `notes`. The body is `PlayerNotes`. Notes
never enter NPC knowledge. The debrief may quote them under "Your
theory".
## 8. WebSocket
`GET /v1/runs/{run_id}/stream` with the bearer header (Unity
`ClientWebSocket` can set it). One client in the prototype; a second
connection receives the same stream.
Envelope:
```python
class Envelope(BaseModel):
seq: int | None # monotonic per run, starts
at 1, shared with PlayerView.seq; None for ping and token
t: int
type: EnvelopeType # Literal of every type in
the table below
payload: EnvelopePayload
```
`EnvelopePayload` is a union of one model per row below, each named
`<Type>Payload` (`RunProgressPayload`, `ActionCompletedPayload`,
…). A row whose payload is already a model (`ViewDelta`, `LogLine`,
`FeedCue`, `DialogueLine`, `Nomination`, `ReactionSlice`, `Alert`)
uses that model directly. The server builds the envelope with the
matching payload class. C# codegen gets one class per payload, and
the client switches on `type`.
Server sends `system.ping` every 15 s with the current seq in its
payload. The client reconnects if it hears nothing for 40 s, then
catches up with `?since=`.
| type | payload | Who |
|---|---|---|
| `run.progress` | `{ phase, detail }` both player-safe ("Assigning
quarters") | generation |
| `run.ready` | `{ view: PlayerView }` the briefing view, includes
sealed orders inside `me` | generation |
| `run.failed` | `{ message }` | generation |
| `view.delta` | `ViewDelta` | always |
| `action.accepted` | `{ action_id, cost_min }` | after 202, so the
UI can start the clock spin even if HTTP is slow |
| `timelapse.line` | `LogLine` | resolving |
| `feed.cue` | `FeedCue` | only cameras the player is watching, or
inside a recording review |
| `action.completed` | `{ action_id, t, outcome }` | resolving |
| `action.interrupted` | `{ action_id, t, refunded_min, alert }` |
resolving |
| `dialogue.token` | `{ conversation_id, speaker_id, index, token
}` | streaming preview |
| `dialogue.line` | `DialogueLine` | authoritative line; replaces
the streamed preview |
| `dialogue.emotion` | `{ conversation_id, speaker_id, emotion }` |
portrait. Omitted on intercom/radio |
| `dialogue.emotion` | `{ conversation_id, speaker_id, emotion }` |
portrait. Omitted on intercom/radio |
| `meeting.turn` | `{ meeting_id, floor }` | group scenes |
| `meeting.nomination` | `Nomination` | group scenes |
| `meeting.vote` | `{ meeting_id, voter_id, yes }` | one per voter,
in seat order, for the vote reveal |
| `meeting.resolution` | `{ meeting_id, text }` | public outcome |
| `reaction.prompt` | `ReactionSlice` | mode becomes `reacting`. The
client shows the threat and the four choices |
| `radio.reply` | `RadioLine` | scripted outside reply; also
appended to `radio_log` |
| `overheard.line` | `OverheardLine` | NPC conversation prose the
player can hear (live audio, bug, recording review); also appended
to `overheard` |
| `alert` | `Alert` | alarms, PA |
| `run.ended` | `{ reason, t }` | see below |
| `debrief.section_ready` | `{ section_id }` | ended |
| `system.ping` | `{ seq }` | |
| `system.status` | `{ llama: LlamaStatus }` | model load, resync |
| `system.resync` | `{ message }` | diegetic "SYSTEM RESYNC" when
llama-server restarts |
```python
class FeedCue(BaseModel):
t: int
camera: str
actor_id: str
spot: str | None
anim: Literal["idle", "walk", "talk", "gesture", "sit", "work",
"search", "carry", "struggle", "lie_down", "die"]
carry_desc: str | None = None # what it looks like ("a
metal case"), from the item's `carried_look`;
# never an item id, so a feed
cannot name a hidden item
class DialogueLine(BaseModel):
conversation_id: str
speaker_id: str
text: str
emotion: Literal["neutral", "smile", "frown", "fear", "anger",
"shock"] | None
voice_id: str
channel: str
taken_as: list[str] = [] # the player's own lines
only: "Brandt heard: you accused Hale" (docs/03 §6.3)
```
A cue comes from an event the player perceived on the `feed`
channel, or from a recorded event inside a `review_recording` the
player just ran. `anim` is the action def's `anim` (default `work`);
a walking actor who carries an item with a `carried_look` gets
`carry`. A def with `target_anim` (kill → `die`, incapacitate →
`lie_down`, restrain → `struggle`) also cues each target. `spot` is
the actor's spot when the batch streams. `radio.reply` is sent for
each outside reply received, and `overheard.line` for each line of
an NPC exchange the player heard.
player just ran. `anim` is the action def's `anim` (default `work`);
a walking actor who carries an item with a `carried_look` gets
`carry`. A def with `target_anim` (kill → `die`, incapacitate →
`lie_down`, restrain → `struggle`) also cues each target. `spot` is
the actor's spot when the batch streams. `radio.reply` is sent for
each outside reply received, and `overheard.line` for each line of
an NPC exchange the player heard.
`dialogue.token` is a preview. The client commits the line only from
`dialogue.line`. That way a post-process trim cannot leave the
player with different words than the simulation recorded.
`decisions`, `disclosure` modes and `sincere` are not fields on this
socket.
The player's line comes back as a `dialogue.line` with `taken_as`
filled. Until the next `say` or `end_conversation`, the player may
`clarify` with `choice` set to the index of one `taken_as` entry.
That drops it from the player's own records only; the NPC heard what
it heard (docs/03 §6.3).
`run.ended.reason` is one of: `deadline`, `stranded`, `you_died`,
`player_departed`, `decisive_objective`, `station_collapse` (docs/
01 §3). `you_died` is sent when a `kill` on the player resolves; the
perceiving client has already received the `die` cue or the
aftermath trace. `decisive_objective` says only that someone's plan
ended the day early; whose, and which objective, is in the debrief.
Detention and incapacitation are not end reasons (D-32).
`director.*` events stay in the event log and the dev trace. They
are not a WS type. Their observable effects arrive as ordinary
alerts, feed cues and log lines.
## 9. Models and lifecycle
```python
class Health(BaseModel):
protocol: int
status: Literal["starting", "ready"] # every other route
returns 503 starting until ready
version: str # backend semver
llama: LlamaStatus
class LlamaStatus(BaseModel):
status: Literal["missing", "loading", "ready", "error"]
model_id: str | None
error: str | None # player-safe, e.g. "Weights
failed the checksum"
class ModelInventory(BaseModel):
models: list[ModelSpec] # every packaged model in
models/manifest.json (D-26)
bytes_on_disk: int
class ModelSpec(BaseModel):
model_id: str
label: str
filename: str
sha256: str
size_bytes: int
matches: bool # packaged file exists and
the hash agrees
matches: bool # packaged file exists and
the hash agrees
min_vram_gb: int
class ProviderPublic(BaseModel):
kind: Literal["local", "remote"]
local_model_id: str | None
remote_base_url: str | None
remote_model: str | None
key_saved: bool # never the key itself
class ProviderUpdate(BaseModel):
kind: Literal["local", "remote"]
local_model_id: str | None = None
remote_base_url: str | None = None
remote_model: str | None = None
api_key: str | None = None # write-only; omitted leaves
a saved key untouched
```
`/v1/health` returns `status: "ready"` as soon as routes are up,
while `llama.status` is still `loading` during the GGUF hash check.
The client's 30 s boot timeout is about the API, not the weights
(docs/07 §7). A checksum miss on a packaged file is an install fault
for that file. The API has no download route.
`PUT /v1/system/provider` while a run is `generating` or `active`
returns `409 run_still_active`. A remote `base_url` must be `https`,
unless its host is loopback (a local server the player runs). A
local id must be in the manifest. A remote config is probed with one
tiny JSON-schema call; failure returns `422 provider_rejected` and
does not replace the saved provider. Public choice fields are saved
in `{data_dir}/provider.json`, readable by the owner only (mode
0600); the key is saved in the operating-system credential store and
loaded at boot ahead of the environment settings.
Without a data dir the choice lasts for the process only. A local
choice starts llama-server in the background; its progress shows in
`/v1/health`. The key is stored outside the run database, is not
written to `llm_calls`, logs, or the debrief, and is sent only as
the bearer token to `remote_base_url`. The settings screen states
that a remote run sends prompts, including what characters know, to
that host.
`POST /v1/system/shutdown` flushes the snapshot, stops llama-server
if it is running, and exits with code 0. The client waits 5 s, then
kills the process tree.
`RunMeta` also carries `provider_kind` and `model_label`, so the
continue screen can say which model the run was played with.
Resuming under a different provider is allowed and logged; resuming
a run whose content or schema version differs from this build
returns `409 run_incompatible`.
Until startup finishes, every route but health returns `503
starting`. Any request whose `X-HA-Protocol` header is not `1` gets
`409 protocol_mismatch` (the header may be omitted).
Boot order inside the process: bind port → serve health as
`starting` → routes up, health `ready` with `llama.status: loading`
→ hash the packaged GGUFs → `llama.status` becomes `ready`,
`missing` or `error`. `POST /runs` waits for that last step, and
returns `503 model_unavailable` if the active provider is local and
`llama.status` ended `missing` or `error`. Load llama-server only
when the active provider is local and the selected file matches. A
remote provider leaves llama-server unloaded.
## 10. Debrief
`GET /debrief` before `run.ended` → `409 run_still_active` with an
empty body aside from the error. No partial truth.
After the end:
```python
class DebriefManifest(BaseModel):
run_id: str
headline: str # Station Outcome sentence
sections: list[DebriefSectionRef]
class DebriefSectionRef(BaseModel):
id: str # outcome | night | anomaly |
personnel | threads | you | missed | share
title: str
ready: bool
```
Section bodies match docs/06 Part B and share one shape, so the
client needs one renderer:
```python
class TimelineEntry(BaseModel):
t: int
text: str
actor_ids: list[str]
event_ids: list[str] # dev client links; the
player client ignores them
class DebriefBlock(BaseModel):
title: str
prose: str # [evt:…] markers already
stripped
portrait_ids: list[str]
timeline: list[TimelineEntry]
outcome_marks: list[OutcomeMark] # personnel section:
objective text plus ✓ / ✗
class OutcomeMark(BaseModel):
text: str
status: Literal["succeeded", "failed"]
class DebriefSection(BaseModel):
id: Literal["outcome", "night", "anomaly", "personnel",
"threads", "you", "missed", "share"]
title: str
blocks: list[DebriefBlock] # threads: one block per
thread; personnel: one per character
share: ShareCard | None = None # only on the share section
```
`share` is data, not pixels (P-14):
```python
class ShareCard(BaseModel):
headline: str
twists: list[str] # exactly 3, each ≤ 80 chars
portrait_ids: list[str] # 3 characters most central
to the top threads
```
The client composites the PNG. Sections still rendering have `ready:
false`; the socket emits `debrief.section_ready` as the P3 queue
finishes them. The client shows the diegetic decrypting state per
section.
## 11. Error codes
| HTTP | code | Meaning |
|---|---|---|
| 401 | `unauthorized` | Token missing or wrong |
| 404 | `not_found` | Unknown run, section or route (including dev
routes when `--dev` is off) |
| 409 | `wrong_mode` | Command illegal in the current mode |
| 409 | `action_in_progress` | Already resolving |
| 409 | `stale_affordance` | Id not in the current list; body also
carries `affordances` |
| 409 | `command_mismatch` | `client_cmd_id` reused with a different
body |
| 409 | `run_still_active` | Debrief requested early, or provider
change during a run |
| 409 | `run_active` | `POST /runs` while a run is active, without
`abandon_active` |
| 409 | `protocol_mismatch` | Client sent `X-HA-Protocol` and it is
not 1 |
| 409 | `run_incompatible` | Resume of a run made by a different
content or schema version |
| 422 | `invalid_params` | Params failed the affordance schema |
| 422 | `content_refused` | Narrow moderation block. Message is
always "The channel rejects the transmission." |
| 422 | `provider_rejected` | The remote endpoint did not return
schema-valid JSON on the probe, or its URL is not https |
| 422 | `invalid_request` | The body failed DTO validation. A custom
handler replaces FastAPI's default 422 body with `ErrorBody` |
| 503 | `starting` | Any route but health before the process is
ready |
| 503 | `model_unavailable` | `POST /runs` with a local provider
whose model is missing or failed |
| 500 | `internal` | Logged server-side; client shows SYSTEM RESYNC
if llama is the cause, otherwise a fault screen |
The client sends `X-HA-Protocol: 1` on every request. A mismatch is
a hard stop, not a warning.
## 12. Truth firewall on the wire
- Player routes import `api.dto.player` only. That package's models
have no field for `Fact`, `Belief`, another actor's `Intention`,
`rationale`, `sincere`, `stress` of other actors, or relationship
dimensions.
- A test instantiates every player response model and asserts those
names do not appear in the JSON schema (docs/09 §7, invariant 3).
- WS payloads for player sockets are built by
`api.project.project_event(event, player_view) -> Envelope | None`.
`None` means "not perceived; send nothing". There is no redaction
stub.
- Dev routers live in `api.dev` and are included only when
`settings.dev` is true. The test boots the app without `--dev` and
asserts `GET /v1/dev/runs/x/truth` is 404.
- Error messages on player routes are format strings from `api/
errors.yaml`, not `str(exception)`.
## 13. Worked example
Just after the morning briefing. `t = 390` (06:30). The player is
still in the mess, knows their own sealed orders, and has not
learned who took ERB-7. (`run.ready` itself arrives at `t = 360` in
the control room, with the briefing's `meeting` slice `assembling`.)
```json
{
"protocol": 1,
"seq": 12,
"run_id": "run:01j...",
"mode": "free",
"clock": { "t": 390, "pending_min": 0, "deadline_t": 1080,
"deadline_label": "18:00 relief aircraft" },
"me": {
"id": "char:player",
"name": "Alex Quinn",
"location": "loc:mess",
"status": "free",
"access": ["crew", "systems"],
"inventory": [],
"secrets": [{ "id": "secret:erased", "text": "You erased CAM-03
footage from 01:40 to 02:20 last night.", "exposed": false }],
"objectives": [{ "id": "obj:keep_secret", "text": "Keep that
erasure undiscovered until the aircraft leaves.", "kind": "core",
"status": "open" }],
"abilities": [{ "id": "bug_room", "name": "Spare mic", "text":
"Add an audio pickup to a room.", "uses_left": 1, "unlocked": true
}],
"abilities": [{ "id": "bug_room", "name": "Spare mic", "text":
"Add an audio pickup to a room.", "uses_left": 1, "unlocked": true
}],
"leverage": [],
"favours_owed_to_me": [],
"commitments": [],
"impaired": false
},
"station_record": {
"commander_id": "char:vahl",
"suspicion": [{ "actor_id": "char:player", "level": "clear" }, {
"actor_id": "char:reyes", "level": "clear" }],
"detained": [], "manifest": ["char:player", "char:vahl",
"char:okafor", "char:quinlan", "char:brandt", "char:reyes"],
"lockdown": false, "martial_law": false,
"meeting_cooldown_until": null, "veto_used": false
},
"feeds": [{ "camera": "cam:04", "location": "loc:lab_b", "online":
true, "watching": false, "audio": true, "label": "CAM-04 LAB B" }],
"occupancy": [
{ "actor_id": "char:vahl", "location": "loc:mess", "spot":
"spot:mess.head", "t_seen": 390, "channel": "sight", "live": true }
],
"affordances": [
{
"id": "aff:01jmove",
"verb": "move",
"label": "Return to Control",
"target_id": "loc:control",
"cost": { "minutes": 5 },
"params": [],
"preview": "Five minutes. You will be on the corridor
camera.",
"risk": "logged"
}
]
}
```
Empty slices (`logs_read`, `messages`, `dossiers`, `evidence`,
`testimony`, `journal`, `overheard`, `radio_log`, `signal_log`,
`reels`, `alerts`, `notes`) and null `conversation` / `meeting` /
`reaction` are omitted above for length. The suspicion list is
shortened. A real response includes every field in `PlayerView`.
A command:
```json
POST /v1/runs/run:01j.../actions
{ "client_cmd_id": "c8b1...", "affordance_id": "aff:01jmove",
"params": {} }
```
```json
202
{ "action_id": "action:000042", "client_cmd_id": "c8b1...",
"status": "accepted", "cost_min": 5 }
```
Then on the socket, in order: `action.accepted`, zero or more
`timelapse.line` / `feed.cue`, `view.delta` slices for `clock`,
`me`, `occupancy`, `affordances`, then `action.completed`.
## 14. Compatibility and codegen
- Source of truth: Pydantic models under `hidden_agenda/api/dto/`.
- `python -m hidden_agenda.tools.export_schemas` writes `schemas/
v1/*.json`.
- DTOs follow docs/11. No `dict[str, Any]`, no untyped `dict`
payloads. Keyed data is a list of entry models (`SuspicionEntry`),
because that generates clean C#.
- `tools/codegen_csharp.sh` runs pinned `quicktype` into `client/
Assets/HiddenAgenda/Core/Generated/` with Newtonsoft attributes and
a `// <auto-generated>` header. Those files are not hand-edited.
- CI fails if `schemas/v1/` is stale. Unity generation is checked
when the client exists (M4+); M0 checks the JSON schemas only.
- Additive optional fields do not bump `protocol`. Anything else
does, and the client refuses to talk to a different protocol.
