# 08 — API Protocol
Normative contract between the Unity client and the local backend.
DTOs in `hidden_agenda/api/dto/` are the source of truth; `schemas/
v1/` is generated from them and committed (docs/09 §5). The client
never computes availabilityᚺ costᚺ or outcomes.
## 1. Rules
1. Bind **`127.0.0.1` only**. The process refuses `ᚠᚠhost` other
than loopback unless `ᚠᚠdev ᚠᚠallowᚠnonᚠloopback` are both set.
That flag concerns the listening address onlyᚺ not the remote model
provider (§9).
2. Every requestᚺ including `/v1/health` and the WebSocket upgradeᚺ
carries `Authorizationᚹ Bearer <token>`. The token is a 128ᚠbit
random value the client generated at launch and passed in the
`HA_TOKEN` environment variable (docs/07 §7). Missing or wrong token
→ `401`. The one exceptionᚹ with `ᚠᚠdev`ᚺ paths under `/v1/dev/`
also accept `?token=` so the trace viewer opens in a browser. No
other route ever reads the query token.
3. JSON is **snake_case**. Enums are strings. Game time is an
integer **minute since 00ᚹ00 on Day 1** (`t`). The client formats
`HHᚹMM` itself.
3. JSON is **snake_case**. Enums are strings. Game time is an
integer **minute since 00ᚹ00 on Day 1** (`t`). The client formats
`HHᚹMM` itself.
4. Unknown JSON fields are ignored by both sides. Removing or
retyping a field bumps `protocol`.
5. During `statusᚹ active`ᚺ playerᚠfacing bodies contain a
`PlayerView` (or a slice of one). They do not contain other actors'
secretsᚺ beliefsᚺ intentionsᚺ rationalesᚺ relationship scalarsᚺ or
the `sincere` flag. Two coarse words are deliberate exceptionsᚺ
because the player could read them from body languageᚹ
`ConversationSlice.partner_patience` and the `plead` odds word.
Truth is served only by the debrief routes after `run.ended`ᚺ and by
`/v1/dev/*` when the process was started with `ᚠᚠdev`.
6. The client sends an **affordance id**ᚺ never a verb (Pᚠ13). The
server maps the id to an action. A verb field on the request is
ignored.
7. Commands are idempotent on `client_cmd_id`. A retry returns the
original result and does not advance time again.
9. Wire constants (ping intervalᚺ silence timeoutᚺ delta size
limitᚺ replay buffer lengthᚺ input length) live in one
`ProtocolSettings` model in `api/settings.py`ᚺ not as literals in
routes.
8. Rejection text is playerᚠsafe. ᛒThat door needs a command key.ᛒ
is legal. ᛒVahl changed the code after you leftᛒ is notᚺ unless the
player already knows it.
`protocol` for this document is **1**.
## 2. Player mode
The run is in exactly one player mode. It is on the clock slice so
the client can disable input.
| Mode | Legal commands |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `generating` | none (scenario setup in progress). `GET /view`
returns `409 wrong_mode` until `run.ready` |
| `free` | any current affordance |
| `resolving` | noneᚺ until `action.completed` or
`action.interrupted` |
| `in_conversation` | `say`ᚺ `clarify`ᚺ `end_conversation`ᚺ and the
inᚠconversation exchanges `present_evidence`ᚺ `give`ᚺ `blackmail` |
| `in_meeting` | meeting affordances only (`address_room`ᚺ
`address_person`ᚺ `pass_turn`ᚺ `move` to leaveᚺ `nominate`ᚺ `vote`ᚺ
`present_evidence`ᚺ `expose`ᚺ `confess`ᚺ plus `veto` / `adjourn` if
the player holds command) |
| `reacting` | `react` only. Entered when an attackᚺ restraint or
detention on the player passes validation (docs/04 §16). The tick is
paused and saved (docs/02 §6). `react` returns `statusᚹ accepted`ᚺ
and the mode is `resolving` while the paused tick finishes (a plea
needs a model call) |
| `ended` | none; debrief and notes only |
**Player status and mode.** `me.status` and the mode together tell
the client what the player can doᚹ
| `me.status` | Mode | What happens |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `free` | any of the above | Normal play |
| `detained` | `free` | A reduced affordance listᚹ the defs whose
`allowed_statuses` include `detained` (`say`ᚺ `converse` with
visitorsᚺ `send_message` from the isolation terminalᚺ `pick_lock`ᚺ
`escape` once the door is pickedᚺ `wait`) (docs/04 §7.3) |
| `restrained` | `free` | Only speech defs and `wait`. If no one is
in the roomᚺ the list is just `wait`; each `wait` is one tick |
| `incapacitated`ᚺ `critical` | `resolving` | No commands. The
server advances ticks on its own (serverᚠdriven timeᚺ docs/02 §6)
and streams only what the player can hear (docs/07). The mode
returns to `free` when the status changes |
| `departed` | `ended` | The player escaped by snowcat (`run.ended`
reason `player_departed`). Boarding happens at the deadline tick and
ends the run with `deadline` |
| `dead` | `ended` | `run.ended` reason `you_died` |
Between meeting turns the server also advances time on its ownᚺ with
the mode `in_meeting` and no command needed.
A second command in `resolving` returns `409 action_in_progress`
with the current `action_id`. No state changes.
## 3. HTTP catalogue
| Method | Path | Success | Purpose |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| GET | `/v1/health` | 200 | Process and model status |
| GET | `/v1/system/models` | 200 | Packaged local models and the
active provider (no secrets) |
| PUT | `/v1/system/provider` | 200 | Select a packaged modelᚺ or
save a remote endpoint. Refused while a run is active |
| POST | `/v1/system/shutdown` | 202 | Stop llamaᚠserverᚺ flush
snapshotᚺ exit |
| POST | `/v1/runs` | 202 | Start generation |
| GET | `/v1/runs` | 200 | Resumable runsᚺ metadata only |
| GET | `/v1/runs/ᚦrun_idᚱ` | 200 | One run's metadata |
| POST | `/v1/runs/ᚦrun_idᚱ/resume` | 200 | Load the latest snapshot
(or attach to the run if it is already loaded)ᚺ open the stream |
| GET | `/v1/runs/ᚦrun_idᚱ/view` | 200 | Full `PlayerView` |
| GET | `/v1/runs/ᚦrun_idᚱ/view?since=ᚦseqᚱ` | 200 | Every envelope
with `seq > since`ᚺ or a snapshot if the gap is too old |
| POST | `/v1/runs/ᚦrun_idᚱ/actions` | 202 | Submit a command |
| PUT | `/v1/runs/ᚦrun_idᚱ/notes` | 200 | Replace player annotations
|
| GET | `/v1/runs/ᚦrun_idᚱ/debrief` | 200 / 409 | Manifest once the
run has ended |
| GET | `/v1/runs/ᚦrun_idᚱ/debrief/sections/ᚦsection_idᚱ` | 200 /
404 | One section |
| WS | `/v1/runs/ᚦrun_idᚱ/stream` | 101 | Event stream |
Devᚠonlyᚺ mounted **only** with `ᚠᚠdev`. Otherwise the path is
`404`ᚺ same as an unknown routeᚹ
Devᚠonlyᚺ mounted **only** with `ᚠᚠdev`. Otherwise the path is
`404`ᚺ same as an unknown routeᚹ
| GET | `/v1/dev/runs/ᚦrun_idᚱ/truth` | Full truth snapshot |
| GET | `/v1/dev/runs/ᚦrun_idᚱ/actors/ᚦactor_idᚱ` | That actor's
knowledgeᚺ beliefsᚺ intention |
| GET | `/v1/dev/runs/ᚦrun_idᚱ/llm` | Prompt/response log |
| GET | `/v1/dev/trace` | Trace viewer HTML |
## 4. Shared shapes
```python
class ErrorBody(BaseModel)ᚹ
errorᚹ ErrorDetail
class ErrorDetail(BaseModel)ᚹ
codeᚹ str # stableᚺ see §11
messageᚹ str # playerᚠsafe where the route is
playerᚠfacing
action_idᚹ str | None = None
affordancesᚹ listᚲAffordanceᚷ | None = None #
stale_affordanceᚹ the current list
class CostSpec(BaseModel)ᚹ
ᛒᛒᛒFixed costᚺ or a preview formula. The server recomputes and
its value wins.ᛒᛒᛒ
minutesᚹ int | None = None
per_minutesᚹ int | None = None # e.g. 30
paramᚹ Literalᚲᛒwindowᛒᚺ ᛒminutesᛒᚷ | None = None # ᛒwindowᛒ
= t_to ᚠ t_from
eachᚹ int | None = None # e.g. 10 → cost = each *
ceil(param value / per_minutes)
class ParamSpec(BaseModel)ᚹ
ᛒᛒᛒOne input the player must supply for an affordance.ᛒᛒᛒ
nameᚹ Literalᚲᛒtargetᛒᚺ ᛒitemᛒᚺ ᛒrecordᛒᚺ ᛒlocationᛒᚺ
ᛒcontainerᛒᚺ ᛒdoorᛒᚺ ᛒcamerasᛒᚺ ᛒsecretᛒᚺ
ᛒleverageᛒᚺ ᛒdemandᛒᚺ ᛒchargeᛒᚺ ᛒsuccessorᛒᚺ
ᛒvote_yesᛒᚺ ᛒminutesᛒᚺ ᛒt_fromᛒᚺ ᛒt_toᛒᚺ ᛒtextᛒᚺ ᛒchoiceᛒᚷ
kindᚹ Literalᚲᛒidᛒᚺ ᛒid_listᛒᚺ ᛒintᛒᚺ ᛒboolᛒᚺ ᛒtextᛒᚺ ᛒchoiceᛒᚺ
ᛒdemandᛒᚷ
optionsᚹ listᚲParamOptionᚷ = ᚲᚷ # for idᚺ id_listᚺ choice
and intᚹ the legal values only (int as decimal strings)
demand_kindsᚹ listᚲDemandSpecᚷ = ᚲᚷ # kind demandᚹ each legal
demand kind with the legal values per field
max_spanᚹ int | None = None # t_from / t_to windowsᚹ
the largest allowed t_to − t_from
min_valueᚹ int | None = None
max_valueᚹ int | None = None
max_lengthᚹ int | None = None # text
max_itemsᚹ int | None = None # id_list
requiredᚹ bool = True
class ParamOption(BaseModel)ᚹ
valueᚹ str
labelᚹ str
class DemandSpec(BaseModel)ᚹ
kindᚹ str # a docs/04 §6 demand kind
labelᚹ str # ᛒGive me an itemᛒ
fieldsᚹ listᚲParamSpecᚷ # e.g. target and itemᚺ
each with its legal options
class DemandDto(BaseModel)ᚹ # what the client sends;
same fields as docs/04 Demand
kindᚹ str
targetᚹ str | None = None; itemᚹ str | None = None; locationᚹ
str | None = None
doorᚹ str | None = None; access_tagᚹ str | None = None; secretᚹ
str | None = None
vote_yesᚹ bool | None = None
chargeᚹ Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ | None = None
class Affordance(BaseModel)ᚹ
idᚹ str # ᛒaffᚹᛒ + first 16 hex
chars of sha256(def id + canonical bound params);
# opaqueᚺ and the same
while the same option stays legal
verbᚹ str # informationalᚺ matches
content action id
labelᚹ str # diegeticᚺ client prints
it
target_idᚹ str | None = None # hotspot / feed / actor
the UI binds to
costᚹ CostSpec
paramsᚹ listᚲParamSpecᚷ = ᚲᚷ # empty = no input needed
previewᚹ str | None = None # ᛒLocks CAMᚠ04. This is
logged.ᛒ
riskᚹ Literalᚲᛒnoneᛒᚺ ᛒloggedᛒᚺ ᛒrestrictedᛒᚺ ᛒirreversibleᛒᚷ =
ᛒnoneᛒ
class CommandParams(BaseModel)ᚹ
ᛒᛒᛒValues for an affordance's ParamSpecs. Field names match
ParamSpec.name.ᛒᛒᛒ
model_config = ConfigDict(extra=ᛒforbidᛒ)
targetᚹ str | None = None
itemᚹ str | None = None
recordᚹ str | None = None # a log line or recording
id the player holds as evidence
locationᚹ str | None = None
containerᚹ str | None = None
doorᚹ str | None = None
camerasᚹ listᚲstrᚷ = ᚲᚷ
secretᚹ str | None = None
leverageᚹ str | None = None
demandᚹ DemandDto | None = None # same fields as docs/04
Demand
chargeᚹ Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ | None = None
chargeᚹ Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ | None = None
successorᚹ str | None = None # no_confidence nominations
vote_yesᚹ bool | None = None
minutesᚹ int | None = None
t_fromᚹ int | None = None
t_toᚹ int | None = None
textᚹ str | None = None
choiceᚹ str | None = None # reactᚹ flee | resist |
call_for_help | plead; converseᚹ in_person | intercom | radio
class Command(BaseModel)ᚹ
client_cmd_idᚹ str # client UUIDᚺ unique per
attempt
affordance_idᚹ str
paramsᚹ CommandParams = CommandParams()
class CommandAccepted(BaseModel)ᚹ
action_idᚹ str # the simulation's proposal
idᚺ ᛒactionᚹᚦnᚱᛒ from the run counter
client_cmd_idᚹ str
statusᚹ Literalᚲᛒacceptedᛒᚺ ᛒcompletedᛒᚷ
cost_minᚹ int # serverᚠcomputed
result_seqᚹ int | None = None # set when status is
completed
```
`client_cmd_id` is stored in `command_log` with the raw request body
(the affordance id as sentᚺ plus params)ᚺ the resolved def and
paramsᚺ `t`ᚺ and the id of the last event before it (docs/09 §4). A
repeat of the same id with the same body returns the stored
`CommandAccepted`. The same id with a different body → `409
command_mismatch`.
## 5. Runs
### POST `/v1/runs`
```python
class CreateRun(BaseModel)ᚹ
seedᚹ int | None = None # omit for a random seed;
firstᚠrun tutorial uses the fixed seed from content
player_nameᚹ str # 1..24 chars (Dᚠ16)
abandon_activeᚹ bool = False # Dᚠ17 has one slotᚹ
required to start over while a run is active
```
`202`ᚹ
```python
class RunCreated(BaseModel)ᚹ
run_idᚹ str # ᛒrunᚹᚦulidᚱᛒᚺ lowercase
seedᚹ int
statusᚹ Literalᚲᛒgeneratingᛒᚷ
```
Generation (docs/05 §3) emits `run.progress` then `run.ready` on the
socket that connects to this id. The client opens the socket
immediately; the socket accepts connections in `generating`. On
validator exhaustionᚹ `run.failed`ᚺ HTTP stays 202ᚺ the body of the
WS event carries a playerᚠsafe reason (ᛒThe station log could not
be compiled. Start again.ᛒ).
`POST /v1/runs` while another run is `active` returns `409
run_active` unless `abandon_active` is true. Then the old run is
marked `abandoned` and is no longer resumable; its file is kept for
the dev trace.
`GET /v1/runs` returns `ᚦ runsᚹ ᚲRunMetaᚷ ᚱ` with the one `active`
runᚺ if any (Dᚠ17ᚹ continue onlyᚺ one slotᚺ no list of ended runs).
`RunMeta` is a model with `run_idᚹ str`ᚺ `seedᚹ int`ᚺ `statusᚹ
Literalᚲᛒgeneratingᛒᚺ ᛒactiveᛒᚺ ᛒendedᛒᚺ ᛒabandonedᛒᚺ ᛒfailedᛒᚷ`
(`failed`ᚹ generation exhausted the validator)ᚺ `tᚹ int`ᚺ
`player_nameᚹ str`ᚺ `updated_atᚹ datetime`ᚺ `provider_kindᚹ
Literalᚲᛒnoneᛒᚺ ᛒremoteᛒᚺ ᛒlocalᛒᚷ` and `model_labelᚹ str | None`
(§9). No objectivesᚺ no secretsᚺ no anomaly id. Each save writes
these fields into the run file's meta tableᚺ so after a restart the
server still finds and lists the one `active` run in `data_dir`.
Abandoning it rewrites its status to `abandoned`.
`POST /runs/ᚦidᚱ/resume` reloads the latest snapshot and returns the
full `PlayerView`. The mode comes from the snapshotᚹ `reacting` or
`in_meeting` if `World.paused_tick` is set (docs/02 §6)ᚺ
`in_conversation` if `World.conversation` is setᚺ `resolving` if the
player is `incapacitated` or `critical` (serverᚠdriven time
resumes)ᚺ otherwise `free`. A paused reaction is never reᚠrolled by
quitting.
The run's SQLite file is `ᚦdata_dirᚱ/ᚦulidᚱ.sqlite`ᚺ named from the
run id without its `runᚹ` prefixᚺ because `ᚹ` is not allowed in
Windows file names (docs/09 §4).
## 6. Actions
`POST /v1/runs/ᚦrun_idᚱ/actions` with a `Command`.
Validation is synchronous and cheapᚺ in this orderᚹ
| Check | Failure |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Idempotency key (checked firstᚺ so a retry after the view moved on
still returns the original result) | replay or `409
command_mismatch` |
| Mode allows it | `409 wrong_mode` |
| `affordance_id` is in the current set | `409 stale_affordance`
(`ErrorDetail.affordances` carries the current list) |
| `params` match the affordance's `ParamSpec`s (required presentᚺ
values in `options`ᚺ rangesᚺ lengthsᚺ `max_span`) | `422
invalid_params` |
| Moderation hardᚠblock (Dᚠ19) | `422 content_refused`ᚺ **no time
advance**ᚺ text is not delivered |
On success the row is committed as `accepted` **before** any tickᚺ
thenᚹ
ᚠ **Instantᚠband actions** (docs/04 §11; cost 0ᚺ no tick and no
model callᚹ switch feedᚺ read dossierᚺ `clarify`)ᚹ applyᚺ push the
WS deltaᚺ return `202` with `statusᚹ ᛒcompletedᛒ` and `result_seq`.
ᚠ **Anything else**ᚹ return `202` with `statusᚹ ᛒacceptedᛒ` and
`cost_min` immediately. Ticksᚺ LLM calls and the timeᚠlapse follow
on the socket.
The client treats `cost_min` from this body as authoritative if it
differs from the preview.
### Clock and interruption
Multiᚠminute actions (`search` = 20ᚺ `monitor_feeds` = 15/30/60ᚺ
travel = 5 per hopᚺ 10 outdoors) move the run to `resolving` and
advance 5ᚠminute ticks until the cost is paid.
ᚠ Each tick's **playerᚠperceived** events become `timelapse.line`
messages.
ᚠ An event whose perception includes the player and whose type is
in the action's `interruptible_by` list (`trigger_alarm`ᚺ
`incoming_call` and any stationᚠaudio event always qualify) emits
`action.interrupted`ᚺ refunds the unpaid minutesᚺ and returns the
mode to `free`. Partial results are kept (`search` reveals what it
found so far).
ᚠ Otherwise `action.completed` fires at the end.
Conversation time is different (docs/01 §4ᚺ Dᚠ34). Each `say`
exchange adds `rules.conversation_exchange_min` (**5**) to
`clock.pending_min`. That debt is spent as ticksᚺ but the ticks run
in the background while the conversation stays openᚹ the player does
not wait for them. Their events are held back from the playerᚺ
except that a perceived event in the conversation's
`interruptible_by` list (the `converse` def's listᚹ
`@station_audio`) ends the conversationᚹ the partner closes it and
the event arrives as the `action.interrupted` alertᚺ with
`refunded_minᚹ 0`. When the conversation endsᚺ the held events play
as a normal timeᚠlapse. A spoken line is never refunded. The refund
rule applies to activitiesᚺ not to dialogue.
On the wireᚺ a `say` sends `dialogue.line` firstᚺ then a
`view.delta` with `clock.pending_min` set and the mode still
`in_conversation`ᚺ then `action.completed` (or `action.interrupted`)
once the background tick is done. A command sent while that tick
runs waits for it rather than returning `409 action_in_progress`.
`monitor_feeds` is the explicit waitᚹ `cameras` (1–4 ids) and
`minutes` (kind `int`ᚺ options `ᛒ15ᛒ`ᚺ `ᛒ30ᛒ`ᚺ `ᛒ60ᛒ`ᚺ sent as an
integer). While it resolvesᚺ feed cues for those cameras are part of
the timeᚠlapse.
`monitor_feeds` is the explicit waitᚹ `cameras` (1–4 ids) and
`minutes` (kind `int`ᚺ options `ᛒ15ᛒ`ᚺ `ᛒ30ᛒ`ᚺ `ᛒ60ᛒ`ᚺ sent as an
integer). While it resolvesᚺ feed cues for those cameras are part of
the timeᚠlapse.
### Verb ids
Affordances use the action ids from docs/04. Playerᚠfacing ones in
the prototypeᚹ
`watch_feed`ᚺ `monitor_feeds`ᚺ `review_recording`ᚺ `read_logs`ᚺ
`audit_logs`ᚺ `read_dossier`ᚺ `converse`ᚺ `send_message`ᚺ
`public_statement`ᚺ `door_lock`ᚺ `door_unlock`ᚺ `camera_toggle`ᚺ
`radio_contact`ᚺ `bug_room`ᚺ `move`ᚺ `search`ᚺ `inspect`ᚺ `take`ᚺ
`give`ᚺ `plant_item`ᚺ `hide_item`ᚺ `destroy_item`ᚺ `pick_lock`ᚺ
`escape`ᚺ `steal_from`ᚺ `guard`ᚺ `restrain`ᚺ `release`ᚺ `detain`ᚺ
`incapacitate`ᚺ `stabilise`ᚺ `kill`ᚺ `escape_on_snowcat`ᚺ
`erase_footage`ᚺ `forge_log`ᚺ `sabotage_radio`ᚺ `repair_radio`ᚺ
`sabotage_power`ᚺ `trigger_alarm`ᚺ `confess`ᚺ `present_evidence`ᚺ
`call_in_favour`ᚺ `blackmail`ᚺ `expose`ᚺ `call_meeting`ᚺ
`nominate`ᚺ `vote`ᚺ `back_successor`ᚺ `assent_martial_law`ᚺ
`assume_command`ᚺ `say`ᚺ `clarify`ᚺ `end_conversation`ᚺ
`address_room`ᚺ `address_person`ᚺ `pass_turn`ᚺ `react`ᚺ `wait`; the
commander verbs when the player holds command (`lockdown`ᚺ
`lift_lockdown`ᚺ `order`ᚺ `veto`ᚺ `adjourn`ᚺ `assign_seat`ᚺ
`strike_seat`ᚺ `hand_over_command`ᚺ `declare_martial_law`ᚺ
`grant_access`ᚺ `revoke_access`); plus any card or reveal ability
the player holds (docs/04 §4)ᚺ which is its own def. `board` is not
a verbᚹ boarding is automatic at the deadline (docs/04 §5.3).
Every one of these is an action def in docs/04 §5 (§5.4 covers the
interface verbs). The server lists only what the player can legally
do nowᚺ using what the player knows (docs/04 §5.0). Kill and
incapacitate appear only when their gates pass. An intercom call is
`converse` with `choiceᚹ intercom`.
The server lists one `react` affordance per available choice
(`flee`ᚺ `resist`ᚺ `call_for_help`ᚺ `plead`)ᚺ with the choice fixed
inside it. The only params are `location` for `flee` and `text` (≤
200 characters) for `plead`.
`radio_contact` uses `choice` (`hq` | `aircraft`). The reply is
chosen from `content/scenarios/erebus/radio.yaml` by deterministic
conditions. HQ and the aircraft are not agents (Pᚠ16).
`review_recording` uses `cameras` (exactly 1)ᚺ `t_from` and `t_to`ᚺ
with `max_spanᚹ 120`. Cost previewᚹ 10 minutes per 30 minutes of
footage. `read_logs` takes a window of at most 120 minutes.
## 7. PlayerView
`GET /view` returns the whole view. Deltas replace named slices in
full. A slice the client does not recognise is ignored.
```python
PlayerMode = Literalᚲᛒgeneratingᛒᚺ ᛒfreeᛒᚺ ᛒresolvingᛒᚺ
ᛒin_conversationᛒᚺ ᛒin_meetingᛒᚺ ᛒreactingᛒᚺ ᛒendedᛒᚷ
class PlayerView(BaseModel)ᚹ
protocolᚹ int
seqᚹ int
run_idᚹ str
modeᚹ PlayerMode
clockᚹ ClockSlice
meᚹ SelfSlice # the player's own state
station_recordᚹ StationRecord # public boardᚹ everyone at
Erebus can see this
reactionᚹ ReactionSlice | None # set only in mode ᛒreactingᛒ
feedsᚹ listᚲFeedSliceᚷ
occupancyᚹ listᚲPresenceᚷ # what the PLAYER has
perceivedᚺ which may be stale
logs_readᚹ listᚲLogLineᚷ
messagesᚹ listᚲMessageᚷ
dossiersᚹ listᚲDossierᚷ
evidenceᚹ listᚲEvidenceCardᚷ # items and records the
player has actually inspected
testimonyᚹ listᚲTestimonyEntryᚷ # every claim an NPC made to
the playerᚺ or in the player's hearing
journalᚹ listᚲJournalEntryᚷ # what the player saw happen
(from timeᚠlapse lines and feeds)
overheardᚹ listᚲOverheardLineᚷ # NPC conversation lines
heard liveᚺ through a bugᚺ or on a recording
radio_logᚹ listᚲRadioLineᚷ # scripted outside repliesᚺ
kept for resume
signal_logᚹ listᚲSignalFragmentᚷ # signal module onlyᚹ
transcripts the player has received
reelsᚹ listᚲReelStatusᚷ # recordings and when they
are overwritten (Dᚠ35)
affordancesᚹ listᚲAffordanceᚷ
conversationᚹ ConversationSlice | None
meetingᚹ MeetingSlice | None
alertsᚹ listᚲAlertᚷ
notesᚹ PlayerNotes
class ClockSlice(BaseModel)ᚹ
tᚹ int
pending_minᚹ int # conversation minutes not
yet ticked (below one tick)
deadline_tᚹ int # mutableᚺ default 18ᚹ00 =
1080
deadline_labelᚹ str # ᛒ18ᚹ00 relief aircraftᛒ —
server textᚺ client prints it
class SelfSlice(BaseModel)ᚹ
idᚹ str # ᛒcharᚹplayerᛒ
nameᚹ str
locationᚹ str
statusᚹ str
accessᚹ listᚲstrᚷ
inventoryᚹ listᚲItemCardᚷ # own inventory only
secretsᚹ listᚲSecretCardᚷ # the player's OWN secrets
objectivesᚹ listᚲObjectiveCardᚷ # the player's OWN
objectives; status only as the player would know it
abilitiesᚹ listᚲAbilityCardᚷ
leverageᚹ listᚲLeverageCardᚷ # cards the player holds
over others
favours_owed_to_meᚹ listᚲstrᚷ # actor ids
commitmentsᚹ listᚲCommitmentCardᚷ # open promises the player
made or was madeᚺ as the player knows them
impairedᚹ bool # the player is always told
(docs/06 S7)
briefingᚹ str # the flavour pass's morning
briefing (docs/05 §3 step 11)ᚺ or the content fallback
class ItemCard(BaseModel)ᚹ
idᚹ str; nameᚹ str; kindᚹ str; descriptionᚹ str
class SecretCard(BaseModel)ᚹ
idᚹ str; textᚹ str; exposedᚹ bool
class ObjectiveCard(BaseModel)ᚹ
idᚹ str; textᚹ str
kindᚹ Literalᚲᛒcoreᛒᚺ ᛒsecondaryᛒᚺ ᛒsituationalᛒᚷ
statusᚹ Literalᚲᛒopenᛒᚺ ᛒsucceededᛒᚺ ᛒfailedᛒᚷ
currently_metᚹ bool | None # evaluated against the
player's own KnownWorld when the view is built;
# None when a term needs
something the player cannot know. `fail_if` is never shown
class AbilityCard(BaseModel)ᚹ
idᚹ str; nameᚹ str; textᚹ str; uses_leftᚹ int | None; unlockedᚹ
bool
class CommitmentCard(BaseModel)ᚹ
idᚹ str
debtor_idᚹ str; creditor_idᚹ str
textᚹ str # ᛒBrandt promised to give
you the medbay keyᛒ
due_tᚹ int | None
statusᚹ Literalᚲᛒopenᛒᚺ ᛒkeptᛒᚺ ᛒbrokenᛒᚷ # as the player
perceived it
class LeverageCard(BaseModel)ᚹ
idᚹ str; about_idᚹ str; summaryᚹ str # ᛒProof of Quinlan's
stimulant useᛒ
class SuspicionEntry(BaseModel)ᚹ
actor_idᚹ str
levelᚹ Literalᚲᛒclearᛒᚺ ᛒsuspectᛒᚺ ᛒguiltyᛒᚷ
class StationRecord(BaseModel)ᚹ
commander_idᚹ str
suspicionᚹ listᚲSuspicionEntryᚷ # every actorᚺ public
detainedᚹ listᚲstrᚷ
manifestᚹ listᚲstrᚷ # seatsᚺ max 6
lockdownᚹ bool
martial_lawᚹ bool
meeting_cooldown_untilᚹ int | None
veto_usedᚹ bool
class ReactionOption(BaseModel)ᚹ
choiceᚹ Literalᚲᛒfleeᛒᚺ ᛒresistᛒᚺ ᛒcall_for_helpᛒᚺ ᛒpleadᛒᚷ
oddsᚹ Literalᚲᛒlowᛒᚺ ᛒmediumᛒᚺ ᛒhighᛒᚷ # pleadᚹ the
attacker's disposition wordᚺ docs/04 §16
class ReactionSlice(BaseModel)ᚹ
attacker_idᚹ str | None # None if the player did not
see who
actionᚹ Literalᚲᛒkillᛒᚺ ᛒincapacitateᛒᚺ ᛒrestrainᛒᚺ ᛒdetainᛒᚷ
locationᚹ str
optionsᚹ listᚲReactionOptionᚷ
flee_destinationsᚹ listᚲstrᚷ
class Presence(BaseModel)ᚹ
actor_idᚹ str
locationᚹ str
spotᚹ str | None
t_seenᚹ int
channelᚹ Literalᚲᛒsightᛒᚺ ᛒaudioᛒᚺ ᛒfeedᛒᚷ # a log line shows
a keycardᚺ not a personᚺ so it gives no Presence
liveᚹ bool # true only while the player
is there or watching that feed
class FeedSlice(BaseModel)ᚹ
cameraᚹ str # ᛒcamᚹ04ᛒ
locationᚹ str
onlineᚹ bool # as last seen; frozen while
the player has no systems access
watchingᚹ bool
audioᚹ bool
labelᚹ str # ᛒCAMᚠ04 LAB Bᛒ
class LogLine(BaseModel)ᚹ
idᚹ str
tᚹ int
textᚹ str # already renderedᚺ
playerᚠsafe
sourceᚹ Literalᚲᛒdoorᛒᚺ ᛒcameraᛒᚺ ᛒterminalᛒᚺ ᛒradioᛒᚺ ᛒalarmᛒᚺ
ᛒenvironmentᛒᚺ ᛒtimelapseᛒᚷ
forged_knownᚹ bool # true only if the PLAYER has
reason to know it was forged
unreliableᚹ bool = False # read while impaired (docs/
06 S7); the line may be wrong
class Dossier(BaseModel)ᚹ
actor_idᚹ str
nameᚹ str
public_roleᚹ str
public_bioᚹ str # flavour text from
generation step 11
public_bioᚹ str # flavour text from
generation step 11
access_publicᚹ listᚲstrᚷ
class EvidenceCard(BaseModel)ᚹ
idᚹ str
kindᚹ str
titleᚹ str
detailᚹ str
t_foundᚹ int
unreliableᚹ bool = False # found or read while
impaired (docs/06 S7)
class Message(BaseModel)ᚹ
idᚹ str; tᚹ int
from_idᚹ str # the shown senderᚺ which may
be spoofed
textᚹ str
readᚹ bool
class TestimonyEntry(BaseModel)ᚹ
ᛒᛒᛒOne claim as the player heard it. The playerᚠside record of
who said what.ᛒᛒᛒ
idᚹ str; tᚹ int
speaker_idᚹ str
channelᚹ Literalᚲᛒin_personᛒᚺ ᛒintercomᛒᚺ ᛒradioᛒᚺ ᛒmeetingᛒᚺ
ᛒpaᛒᚺ ᛒmessageᛒᚺ ᛒoverheardᛒᚷ
lineᚹ str # the words as spoken
about_idsᚹ listᚲstrᚷ # entities the claim namesᚺ
for filtering by person or topic
claim_textᚹ str # the parsed claim in plain
wordsᚹ ᛒReyes was in the cold storeᚺ 02ᚹ00–02ᚹ30ᛒ
tellᚹ bool # a portrait tell was shown
on this line (not proof of a lie)
class JournalEntry(BaseModel)ᚹ
idᚹ str; tᚹ int
textᚹ str # ᛒHale left Lab B carrying a
case (CAMᚠ04)ᛒ
actor_idsᚹ listᚲstrᚷ
sourceᚹ Literalᚲᛒsightᛒᚺ ᛒfeedᛒᚺ ᛒaudioᛒᚺ ᛒlogᛒᚺ ᛒrecordingᛒᚷ
class OverheardLine(BaseModel)ᚹ
conversation_idᚹ str; tᚹ int
speaker_idᚹ str
textᚹ str
viaᚹ Literalᚲᛒlive_audioᛒᚺ ᛒbugᛒᚺ ᛒrecordingᛒᚷ
class RadioLine(BaseModel)ᚹ
tᚹ int; partyᚹ Literalᚲᛒhqᛒᚺ ᛒaircraftᛒᚷ; textᚹ str
class SignalFragment(BaseModel)ᚹ
tᚹ int; textᚹ str; frequency_labelᚹ str
class ReelStatus(BaseModel)ᚹ
cameraᚹ str
t_fromᚹ int; t_toᚹ int # the reel's span
(rules.reel_block_minᚺ docs/02 §2.2)
overwrites_tᚹ int # when the whole reel is
overwritten
class ConversationSlice(BaseModel)ᚹ
idᚹ str
channelᚹ Literalᚲᛒin_personᛒᚺ ᛒintercomᛒᚺ ᛒradioᛒᚷ
partner_idᚹ str
partner_nameᚹ str
show_portraitᚹ bool # false for intercom/radio
linesᚹ listᚲDialogueLineᚷ
input_max_charsᚹ int # 400
partner_patienceᚹ Literalᚲᛒpatientᛒᚺ ᛒshortᛒᚺ ᛒleavingᛒᚷ | None
# body language; None when show_portrait is false
class MeetingSlice(BaseModel)ᚹ
idᚹ str
locationᚹ str
kindᚹ Literalᚲᛒbriefingᛒᚺ ᛒcalledᛒᚺ ᛒboardingᛒᚷ
phaseᚹ Literalᚲᛒassemblingᛒᚺ ᛒopenᛒᚺ ᛒnominationᛒᚺ ᛒvotingᛒᚺ
ᛒresolvedᛒᚺ ᛒendedᛒᚷ
presentᚹ listᚲstrᚷ
floorᚹ str | None
awaiting_playerᚹ Literalᚲᛒnominateᛒᚺ ᛒvoteᛒᚺ ᛒaddressᛒᚷ | None
# set while the meeting is paused on the player's turn
nominated_by_meᚹ bool
nominationᚹ Nomination | None
passedᚹ listᚲNominationᚷ # this meeting; the highest
yes count wins
resolutionᚹ str | None
class Nomination(BaseModel)ᚹ
nominator_idᚹ str
nominee_idᚹ str
chargeᚹ Literalᚲᛒsuspectᛒᚺ ᛒguiltyᛒᚺ ᛒclearᛒᚺ ᛒno_confidenceᛒᚺ
ᛒstrike_seatᛒᚷ
successor_idᚹ str | None # no_confidence only
votes_yesᚹ listᚲstrᚷ # votes are publicᚺ in order
votes_noᚹ listᚲstrᚷ
thresholdᚹ int
class Alert(BaseModel)ᚹ
idᚹ str
tᚹ int
severityᚹ Literalᚲᛒinfoᛒᚺ ᛒwarnᛒᚺ ᛒalarmᛒᚺ ᛒthreatᛒᚷ #
threatᚹ a perceived warning (docs/04 §16)
textᚹ str
actor_idᚹ str | None = None # threatᚹ who it came from
class PlayerNotes(BaseModel)ᚹ
textᚹ str # NOTES app
boardᚹ listᚲBoardEdgeᚷ # evidenceᚠboard strings;
annotation only
boardᚹ listᚲBoardEdgeᚷ # evidenceᚠboard strings;
annotation only
class BoardEdge(BaseModel)ᚹ
aᚹ str
bᚹ str
```
`testimony` is built from assertions whose listeners include the
player. Each entry carries the parsed claimᚺ so the client can line
up two people's accounts of 02ᚹ00 side by sideᚺ and the evidence
board can pin testimony cards. It never says whether a claim is true
or sincere. `journal` keeps every `timelapse.line` and feed
observationᚺ so the player does not have to remember what flashed
past. Both are appendᚠonly and are sent as deltas with only the new
entries appended (`append` in `PlayerViewPatch`).
`reels` lists each camera's reels that are not yet overwritten.
Reels are blocks of `rules.reel_block_min` from 00ᚹ00ᚺ and
`overwrites_t = t_to + rules.recording_retention_min`. A reel whose
`overwrites_t` is within 60 minutes shows a countdown in the CAMNET
app (a client display setting)ᚺ and the PA announces each night
reel's overwrite `rules.reel_warning_lead_min` (30) minutes ahead
(docs/02 §6 step 2ᚺ Dᚠ35).
`alerts` holds a `threat` alert for each warning the player
perceived (docs/04 §16) while it is younger than
`storyteller.warning_valid_min`ᚺ and drops it when it lapses. Alert
text comes from the `alert_<def id>` and `alert_<warning kind>`
templates in `log_text.yaml`; an alarm names who raised it only if
the player saw them.
Occupancy is updated when perception gives the player `sight`ᚺ
`feed` or `audio`. Leaving a feed stops live updates for that room;
the last `Presence` remains with `liveᚹ false`. The server does not
push a location for someone the player is not perceiving.
`ObjectiveCard.status` for the player flips only when the player
would know (they boardedᚺ they were detainedᚺ their secret was
exposed in front of them). Hidden progress is not revealed until the
debrief.
`forged_known` defaults false. A forged log looks like a normal log
until the player has evidence it was forged.
### Deltas
```python
class PlayerViewPatch(BaseModel)ᚹ
ᛒᛒᛒEvery PlayerView slice as optional. A set field replaces that
slice in full.ᛒᛒᛒ
modeᚹ PlayerMode | None = None
clockᚹ ClockSlice | None = None
meᚹ SelfSlice | None = None
station_recordᚹ StationRecord | None = None
reactionᚹ ReactionSlice | None = None
feedsᚹ listᚲFeedSliceᚷ | None = None
occupancyᚹ listᚲPresenceᚷ | None = None
logs_readᚹ listᚲLogLineᚷ | None = None
messagesᚹ listᚲMessageᚷ | None = None
dossiersᚹ listᚲDossierᚷ | None = None
evidenceᚹ listᚲEvidenceCardᚷ | None = None
affordancesᚹ listᚲAffordanceᚷ | None = None
conversationᚹ ConversationSlice | None = None
meetingᚹ MeetingSlice | None = None
alertsᚹ listᚲAlertᚷ | None = None
reelsᚹ listᚲReelStatusᚷ | None = None
clearedᚹ listᚲLiteralᚲᛒreactionᛒᚺ ᛒconversationᛒᚺ ᛒmeetingᛒᚷᚷ =
ᚲᚷ # nullable slices set to None
appendᚹ AppendPatch | None = None # new entries for the
appendᚠonly slices
class AppendPatch(BaseModel)ᚹ
testimonyᚹ listᚲTestimonyEntryᚷ = ᚲᚷ
journalᚹ listᚲJournalEntryᚷ = ᚲᚷ
overheardᚹ listᚲOverheardLineᚷ = ᚲᚷ
radio_logᚹ listᚲRadioLineᚷ = ᚲᚷ
signal_logᚹ listᚲSignalFragmentᚷ = ᚲᚷ
class ViewDelta(BaseModel)ᚹ
seqᚹ int
tᚹ int
patchᚹ PlayerViewPatch
invalidateᚹ listᚲstrᚷ = ᚲᚷ # slice names to refetch
with GET /view
class ViewSince(BaseModel)ᚹ
ᛒᛒᛒResponse of GET /view?since=.ᛒᛒᛒ
gapᚹ bool # trueᚹ the envelopes are
goneᚺ use `view`
envelopesᚹ listᚲEnvelopeᚷ = ᚲᚷ # every envelope typeᚺ in
seq orderᚺ when gap is false
viewᚹ PlayerView | None = None # when gap is true
```
Every envelope takes the next `seq`ᚺ except `system.ping` and
`dialogue.token`ᚺ which carry `seqᚹ null`ᚹ they are transientᚺ never
replayedᚺ and a missed one needs no catchᚠup. The server keeps the
last `ProtocolSettings.replay_buffer` (1024) sequenced envelopes in
memory; `?since=` older than that returns `gapᚹ true`. The client
handles a sequenced envelope only if `seq == last_seq + 1`. Any
other seq triggers `GET /view?since=last_seq`ᚺ which returns a
`ViewSince`; the client replays its envelopes in orderᚺ as if they
had arrived on the socket. If `gap` is trueᚺ discard local state and
apply `view`. Slices are small. A delta over 64 KB instead sends an
empty patch with `invalidateᚹ ᚲᛒlogs_readᛒᚷ`ᚺ and the client
refetches.
`PUT /notes` replaces `notes`. The body is `PlayerNotes`. Notes
never enter NPC knowledge. The debrief may quote them under ᛒYour
theoryᛒ.
`PUT /notes` replaces `notes`. The body is `PlayerNotes`. Notes
never enter NPC knowledge. The debrief may quote them under ᛒYour
theoryᛒ.
## 8. WebSocket
`GET /v1/runs/ᚦrun_idᚱ/stream` with the bearer header (Unity
`ClientWebSocket` can set it). One client in the prototype; a second
connection receives the same stream.
Envelopeᚹ
```python
class Envelope(BaseModel)ᚹ
seqᚹ int | None # monotonic per runᚺ starts
at 1ᚺ shared with PlayerView.seq; None for ping and token
tᚹ int
typeᚹ EnvelopeType # Literal of every type in
the table below
payloadᚹ EnvelopePayload
```
`EnvelopePayload` is a union of one model per row belowᚺ each named
`<Type>Payload` (`RunProgressPayload`ᚺ `ActionCompletedPayload`ᚺ
…). A row whose payload is already a model (`ViewDelta`ᚺ `LogLine`ᚺ
`FeedCue`ᚺ `DialogueLine`ᚺ `Nomination`ᚺ `ReactionSlice`ᚺ `Alert`)
uses that model directly. The server builds the envelope with the
matching payload class. C# codegen gets one class per payloadᚺ and
the client switches on `type`.
Server sends `system.ping` every 15 s with the current seq in its
payload. The client reconnects if it hears nothing for 40 sᚺ then
catches up with `?since=`.
| type | payload | Who |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `run.progress` | `ᚦ phaseᚺ detail ᚱ` both playerᚠsafe (ᛒAssigning
quartersᛒ) | generation |
| `run.ready` | `ᚦ viewᚹ PlayerView ᚱ` the briefing viewᚺ includes
sealed orders inside `me` | generation |
| `run.failed` | `ᚦ message ᚱ` | generation |
| `view.delta` | `ViewDelta` | always |
| `action.accepted` | `ᚦ action_idᚺ cost_min ᚱ` | after 202ᚺ so the
UI can start the clock spin even if HTTP is slow |
| `timelapse.line` | `LogLine` | resolving |
| `feed.cue` | `FeedCue` | only cameras the player is watchingᚺ or
inside a recording review |
| `action.completed` | `ᚦ action_idᚺ tᚺ outcome ᚱ` | resolving |
| `action.interrupted` | `ᚦ action_idᚺ tᚺ refunded_minᚺ alert ᚱ` |
resolving |
| `dialogue.token` | `ᚦ conversation_idᚺ speaker_idᚺ indexᚺ token
ᚱ` | streaming preview |
| `dialogue.line` | `DialogueLine` | authoritative line; replaces
the streamed preview |
| `dialogue.emotion` | `ᚦ conversation_idᚺ speaker_idᚺ emotion ᚱ` |
portrait. Omitted on intercom/radio |
| `dialogue.emotion` | `ᚦ conversation_idᚺ speaker_idᚺ emotion ᚱ` |
portrait. Omitted on intercom/radio |
| `meeting.turn` | `ᚦ meeting_idᚺ floor ᚱ` | group scenes |
| `meeting.nomination` | `Nomination` | group scenes |
| `meeting.vote` | `ᚦ meeting_idᚺ voter_idᚺ yes ᚱ` | one per voterᚺ
in seat orderᚺ for the vote reveal |
| `meeting.resolution` | `ᚦ meeting_idᚺ text ᚱ` | public outcome |
| `reaction.prompt` | `ReactionSlice` | mode becomes `reacting`. The
client shows the threat and the four choices |
| `radio.reply` | `RadioLine` | scripted outside reply; also
appended to `radio_log` |
| `overheard.line` | `OverheardLine` | NPC conversation prose the
player can hear (live audioᚺ bugᚺ recording review); also appended
to `overheard` |
| `alert` | `Alert` | alarmsᚺ PA |
| `run.ended` | `ᚦ reasonᚺ t ᚱ` | see below |
| `debrief.section_ready` | `ᚦ section_id ᚱ` | ended |
| `system.ping` | `ᚦ seq ᚱ` | |
| `system.status` | `ᚦ llamaᚹ LlamaStatus ᚱ` | model loadᚺ resync |
| `system.resync` | `ᚦ message ᚱ` | diegetic ᛒSYSTEM RESYNCᛒ when
llamaᚠserver restarts |
```python
class FeedCue(BaseModel)ᚹ
tᚹ int
cameraᚹ str
actor_idᚹ str
spotᚹ str | None
animᚹ Literalᚲᛒidleᛒᚺ ᛒwalkᛒᚺ ᛒtalkᛒᚺ ᛒgestureᛒᚺ ᛒsitᛒᚺ ᛒworkᛒᚺ
ᛒsearchᛒᚺ ᛒcarryᛒᚺ ᛒstruggleᛒᚺ ᛒlie_downᛒᚺ ᛒdieᛒᚷ
carry_descᚹ str | None = None # what it looks like (ᛒa
metal caseᛒ)ᚺ from the item's `carried_look`;
# never an item idᚺ so a feed
cannot name a hidden item
class DialogueLine(BaseModel)ᚹ
conversation_idᚹ str
speaker_idᚹ str
textᚹ str
emotionᚹ Literalᚲᛒneutralᛒᚺ ᛒsmileᛒᚺ ᛒfrownᛒᚺ ᛒfearᛒᚺ ᛒangerᛒᚺ
ᛒshockᛒᚷ | None
voice_idᚹ str
channelᚹ str
taken_asᚹ listᚲstrᚷ = ᚲᚷ # the player's own lines
onlyᚹ ᛒBrandt heardᚹ you accused Haleᛒ (docs/03 §6.3)
```
A cue comes from an event the player perceived on the `feed`
channelᚺ or from a recorded event inside a `review_recording` the
player just ran. `anim` is the action def's `anim` (default `work`);
a walking actor who carries an item with a `carried_look` gets
`carry`. A def with `target_anim` (kill → `die`ᚺ incapacitate →
`lie_down`ᚺ restrain → `struggle`) also cues each target. `spot` is
the actor's spot when the batch streams. `radio.reply` is sent for
each outside reply receivedᚺ and `overheard.line` for each line of
an NPC exchange the player heard.
player just ran. `anim` is the action def's `anim` (default `work`);
a walking actor who carries an item with a `carried_look` gets
`carry`. A def with `target_anim` (kill → `die`ᚺ incapacitate →
`lie_down`ᚺ restrain → `struggle`) also cues each target. `spot` is
the actor's spot when the batch streams. `radio.reply` is sent for
each outside reply receivedᚺ and `overheard.line` for each line of
an NPC exchange the player heard.
`dialogue.token` is a preview. The client commits the line only from
`dialogue.line`. That way a postᚠprocess trim cannot leave the
player with different words than the simulation recorded.
`decisions`ᚺ `disclosure` modes and `sincere` are not fields on this
socket.
The player's line comes back as a `dialogue.line` with `taken_as`
filled. Until the next `say` or `end_conversation`ᚺ the player may
`clarify` with `choice` set to the index of one `taken_as` entry.
That drops it from the player's own records only; the NPC heard what
it heard (docs/03 §6.3).
`run.ended.reason` is one ofᚹ `deadline`ᚺ `stranded`ᚺ `you_died`ᚺ
`player_departed`ᚺ `decisive_objective`ᚺ `station_collapse` (docs/
01 §3). `you_died` is sent when a `kill` on the player resolves; the
perceiving client has already received the `die` cue or the
aftermath trace. `decisive_objective` says only that someone's plan
ended the day early; whoseᚺ and which objectiveᚺ is in the debrief.
Detention and incapacitation are not end reasons (Dᚠ32).
`director.*` events stay in the event log and the dev trace. They
are not a WS type. Their observable effects arrive as ordinary
alertsᚺ feed cues and log lines.
## 9. Models and lifecycle
```python
class Health(BaseModel)ᚹ
protocolᚹ int
statusᚹ Literalᚲᛒstartingᛒᚺ ᛒreadyᛒᚷ # every other route
returns 503 starting until ready
versionᚹ str # backend semver
llamaᚹ LlamaStatus
class LlamaStatus(BaseModel)ᚹ
statusᚹ Literalᚲᛒmissingᛒᚺ ᛒloadingᛒᚺ ᛒreadyᛒᚺ ᛒerrorᛒᚷ
model_idᚹ str | None
errorᚹ str | None # playerᚠsafeᚺ e.g. ᛒWeights
failed the checksumᛒ
class ModelInventory(BaseModel)ᚹ
modelsᚹ listᚲModelSpecᚷ # every packaged model in
models/manifest.json (Dᚠ26)
bytes_on_diskᚹ int
class ModelSpec(BaseModel)ᚹ
model_idᚹ str
labelᚹ str
filenameᚹ str
sha256ᚹ str
size_bytesᚹ int
matchesᚹ bool # packaged file exists and
the hash agrees
matchesᚹ bool # packaged file exists and
the hash agrees
min_vram_gbᚹ int
class ProviderPublic(BaseModel)ᚹ
kindᚹ Literalᚲᛒlocalᛒᚺ ᛒremoteᛒᚷ
local_model_idᚹ str | None
remote_base_urlᚹ str | None
remote_modelᚹ str | None
key_savedᚹ bool # never the key itself
class ProviderUpdate(BaseModel)ᚹ
kindᚹ Literalᚲᛒlocalᛒᚺ ᛒremoteᛒᚷ
local_model_idᚹ str | None = None
remote_base_urlᚹ str | None = None
remote_modelᚹ str | None = None
api_keyᚹ str | None = None # writeᚠonly; omitted leaves
a saved key untouched
```
`/v1/health` returns `statusᚹ ᛒreadyᛒ` as soon as routes are upᚺ
while `llama.status` is still `loading` during the GGUF hash check.
The client's 30 s boot timeout is about the APIᚺ not the weights
(docs/07 §7). A checksum miss on a packaged file is an install fault
for that file. The API has no download route.
`PUT /v1/system/provider` while a run is `generating` or `active`
returns `409 run_still_active`. A remote `base_url` must be `https`ᚺ
unless its host is loopback (a local server the player runs). A
local id must be in the manifest. A remote config is probed with one
tiny JSONᚠschema call; failure returns `422 provider_rejected` and
does not replace the saved provider. The choice and the key are
saved in `ᚦdata_dirᚱ/provider.json`ᚺ readable by the owner only
(mode 0600)ᚺ and loaded at boot ahead of the environment settings.
Without a data dir the choice lasts for the process only. A local
choice starts llamaᚠserver in the background; its progress shows in
`/v1/health`. The key is stored outside the run databaseᚺ is not
written to `llm_calls`ᚺ logsᚺ or the debriefᚺ and is sent only as
the bearer token to `remote_base_url`. The settings screen states
that a remote run sends promptsᚺ including what characters knowᚺ to
that host.
`POST /v1/system/shutdown` flushes the snapshotᚺ stops llamaᚠserver
if it is runningᚺ and exits with code 0. The client waits 5 sᚺ then
kills the process tree.
`RunMeta` also carries `provider_kind` and `model_label`ᚺ so the
continue screen can say which model the run was played with.
Resuming under a different provider is allowed and logged; resuming
a run whose content or schema version differs from this build
returns `409 run_incompatible`.
Until startup finishesᚺ every route but health returns `503
starting`. Any request whose `XᚠHAᚠProtocol` header is not `1` gets
`409 protocol_mismatch` (the header may be omitted).
Boot order inside the processᚹ bind port → serve health as
`starting` → routes upᚺ health `ready` with `llama.statusᚹ loading`
→ hash the packaged GGUFs → `llama.status` becomes `ready`ᚺ
`missing` or `error`. `POST /runs` waits for that last stepᚺ and
returns `503 model_unavailable` if the active provider is local and
`llama.status` ended `missing` or `error`. Load llamaᚠserver only
when the active provider is local and the selected file matches. A
remote provider leaves llamaᚠserver unloaded.
## 10. Debrief
`GET /debrief` before `run.ended` → `409 run_still_active` with an
empty body aside from the error. No partial truth.
After the endᚹ
```python
class DebriefManifest(BaseModel)ᚹ
run_idᚹ str
headlineᚹ str # Station Outcome sentence
sectionsᚹ listᚲDebriefSectionRefᚷ
class DebriefSectionRef(BaseModel)ᚹ
idᚹ str # outcome | night | anomaly |
personnel | threads | you | missed | share
titleᚹ str
readyᚹ bool
```
Section bodies match docs/06 Part B and share one shapeᚺ so the
client needs one rendererᚹ
```python
class TimelineEntry(BaseModel)ᚹ
tᚹ int
textᚹ str
actor_idsᚹ listᚲstrᚷ
event_idsᚹ listᚲstrᚷ # dev client links; the
player client ignores them
class DebriefBlock(BaseModel)ᚹ
titleᚹ str
proseᚹ str # ᚲevtᚹ…ᚷ markers already
stripped
portrait_idsᚹ listᚲstrᚷ
timelineᚹ listᚲTimelineEntryᚷ
outcome_marksᚹ listᚲOutcomeMarkᚷ # personnel sectionᚹ
objective text plus ✓ / ✗
class OutcomeMark(BaseModel)ᚹ
textᚹ str
statusᚹ Literalᚲᛒsucceededᛒᚺ ᛒfailedᛒᚷ
class DebriefSection(BaseModel)ᚹ
idᚹ Literalᚲᛒoutcomeᛒᚺ ᛒnightᛒᚺ ᛒanomalyᛒᚺ ᛒpersonnelᛒᚺ
ᛒthreadsᛒᚺ ᛒyouᛒᚺ ᛒmissedᛒᚺ ᛒshareᛒᚷ
titleᚹ str
blocksᚹ listᚲDebriefBlockᚷ # threadsᚹ one block per
thread; personnelᚹ one per character
shareᚹ ShareCard | None = None # only on the share section
```
`share` is dataᚺ not pixels (Pᚠ14)ᚹ
```python
class ShareCard(BaseModel)ᚹ
headlineᚹ str
twistsᚹ listᚲstrᚷ # exactly 3ᚺ each ≤ 80 chars
portrait_idsᚹ listᚲstrᚷ # 3 characters most central
to the top threads
```
The client composites the PNG. Sections still rendering have `readyᚹ
false`; the socket emits `debrief.section_ready` as the P3 queue
finishes them. The client shows the diegetic decrypting state per
section.
## 11. Error codes
| HTTP | code | Meaning |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| 401 | `unauthorized` | Token missing or wrong |
| 404 | `not_found` | Unknown runᚺ section or route (including dev
routes when `ᚠᚠdev` is off) |
| 409 | `wrong_mode` | Command illegal in the current mode |
| 409 | `action_in_progress` | Already resolving |
| 409 | `stale_affordance` | Id not in the current list; body also
carries `affordances` |
| 409 | `command_mismatch` | `client_cmd_id` reused with a different
body |
| 409 | `run_still_active` | Debrief requested earlyᚺ or provider
change during a run |
| 409 | `run_active` | `POST /runs` while a run is activeᚺ without
`abandon_active` |
| 409 | `protocol_mismatch` | Client sent `XᚠHAᚠProtocol` and it is
not 1 |
| 409 | `run_incompatible` | Resume of a run made by a different
content or schema version |
| 422 | `invalid_params` | Params failed the affordance schema |
| 422 | `content_refused` | Narrow moderation block. Message is
always ᛒThe channel rejects the transmission.ᛒ |
| 422 | `provider_rejected` | The remote endpoint did not return
schemaᚠvalid JSON on the probeᚺ or its URL is not https |
| 422 | `invalid_request` | The body failed DTO validation. A custom
handler replaces FastAPI's default 422 body with `ErrorBody` |
| 503 | `starting` | Any route but health before the process is
ready |
| 503 | `model_unavailable` | `POST /runs` with a local provider
whose model is missing or failed |
| 500 | `internal` | Logged serverᚠside; client shows SYSTEM RESYNC
if llama is the causeᚺ otherwise a fault screen |
The client sends `XᚠHAᚠProtocolᚹ 1` on every request. A mismatch is
a hard stopᚺ not a warning.
## 12. Truth firewall on the wire
ᚠ Player routes import `api.dto.player` only. That package's models
have no field for `Fact`ᚺ `Belief`ᚺ another actor's `Intention`ᚺ
`rationale`ᚺ `sincere`ᚺ `stress` of other actorsᚺ or relationship
dimensions.
ᚠ A test instantiates every player response model and asserts those
names do not appear in the JSON schema (docs/09 §7ᚺ invariant 3).
ᚠ WS payloads for player sockets are built by
`api.project.project_event(eventᚺ player_view) ᚠ> Envelope | None`.
`None` means ᛒnot perceived; send nothingᛒ. There is no redaction
stub.
ᚠ Dev routers live in `api.dev` and are included only when
`settings.dev` is true. The test boots the app without `ᚠᚠdev` and
asserts `GET /v1/dev/runs/x/truth` is 404.
ᚠ Error messages on player routes are format strings from `api/
errors.yaml`ᚺ not `str(exception)`.
## 13. Worked example
Just after the morning briefing. `t = 390` (06ᚹ30). The player is
still in the messᚺ knows their own sealed ordersᚺ and has not
learned who took ERBᚠ7. (`run.ready` itself arrives at `t = 360` in
the control roomᚺ with the briefing's `meeting` slice `assembling`.)
```json
ᚦ
ᛒprotocolᛒᚹ 1ᚺ
ᛒseqᛒᚹ 12ᚺ
ᛒrun_idᛒᚹ ᛒrunᚹ01j...ᛒᚺ
ᛒmodeᛒᚹ ᛒfreeᛒᚺ
ᛒclockᛒᚹ ᚦ ᛒtᛒᚹ 390ᚺ ᛒpending_minᛒᚹ 0ᚺ ᛒdeadline_tᛒᚹ 1080ᚺ
ᛒdeadline_labelᛒᚹ ᛒ18ᚹ00 relief aircraftᛒ ᚱᚺ
ᛒmeᛒᚹ ᚦ
ᛒidᛒᚹ ᛒcharᚹplayerᛒᚺ
ᛒnameᛒᚹ ᛒAlex Quinnᛒᚺ
ᛒlocationᛒᚹ ᛒlocᚹmessᛒᚺ
ᛒstatusᛒᚹ ᛒfreeᛒᚺ
ᛒaccessᛒᚹ ᚲᛒcrewᛒᚺ ᛒsystemsᛒᚷᚺ
ᛒinventoryᛒᚹ ᚲᚷᚺ
ᛒsecretsᛒᚹ ᚲᚦ ᛒidᛒᚹ ᛒsecretᚹerasedᛒᚺ ᛒtextᛒᚹ ᛒYou erased CAMᚠ03
footage from 01ᚹ40 to 02ᚹ20 last night.ᛒᚺ ᛒexposedᛒᚹ false ᚱᚷᚺ
ᛒobjectivesᛒᚹ ᚲᚦ ᛒidᛒᚹ ᛒobjᚹkeep_secretᛒᚺ ᛒtextᛒᚹ ᛒKeep that
erasure undiscovered until the aircraft leaves.ᛒᚺ ᛒkindᛒᚹ ᛒcoreᛒᚺ
ᛒstatusᛒᚹ ᛒopenᛒ ᚱᚷᚺ
ᛒabilitiesᛒᚹ ᚲᚦ ᛒidᛒᚹ ᛒbug_roomᛒᚺ ᛒnameᛒᚹ ᛒSpare micᛒᚺ ᛒtextᛒᚹ
ᛒAdd an audio pickup to a room.ᛒᚺ ᛒuses_leftᛒᚹ 1ᚺ ᛒunlockedᛒᚹ true
ᚱᚷᚺ
ᛒabilitiesᛒᚹ ᚲᚦ ᛒidᛒᚹ ᛒbug_roomᛒᚺ ᛒnameᛒᚹ ᛒSpare micᛒᚺ ᛒtextᛒᚹ
ᛒAdd an audio pickup to a room.ᛒᚺ ᛒuses_leftᛒᚹ 1ᚺ ᛒunlockedᛒᚹ true
ᚱᚷᚺ
ᛒleverageᛒᚹ ᚲᚷᚺ
ᛒfavours_owed_to_meᛒᚹ ᚲᚷᚺ
ᛒcommitmentsᛒᚹ ᚲᚷᚺ
ᛒimpairedᛒᚹ false
ᚱᚺ
ᛒstation_recordᛒᚹ ᚦ
ᛒcommander_idᛒᚹ ᛒcharᚹvahlᛒᚺ
ᛒsuspicionᛒᚹ ᚲᚦ ᛒactor_idᛒᚹ ᛒcharᚹplayerᛒᚺ ᛒlevelᛒᚹ ᛒclearᛒ ᚱᚺ ᚦ
ᛒactor_idᛒᚹ ᛒcharᚹreyesᛒᚺ ᛒlevelᛒᚹ ᛒclearᛒ ᚱᚷᚺ
ᛒdetainedᛒᚹ ᚲᚷᚺ ᛒmanifestᛒᚹ ᚲᛒcharᚹplayerᛒᚺ ᛒcharᚹvahlᛒᚺ
ᛒcharᚹokaforᛒᚺ ᛒcharᚹquinlanᛒᚺ ᛒcharᚹbrandtᛒᚺ ᛒcharᚹreyesᛒᚷᚺ
ᛒlockdownᛒᚹ falseᚺ ᛒmartial_lawᛒᚹ falseᚺ
ᛒmeeting_cooldown_untilᛒᚹ nullᚺ ᛒveto_usedᛒᚹ false
ᚱᚺ
ᛒfeedsᛒᚹ ᚲᚦ ᛒcameraᛒᚹ ᛒcamᚹ04ᛒᚺ ᛒlocationᛒᚹ ᛒlocᚹlab_bᛒᚺ ᛒonlineᛒᚹ
trueᚺ ᛒwatchingᛒᚹ falseᚺ ᛒaudioᛒᚹ trueᚺ ᛒlabelᛒᚹ ᛒCAMᚠ04 LAB Bᛒ ᚱᚷᚺ
ᛒoccupancyᛒᚹ ᚲ
ᚦ ᛒactor_idᛒᚹ ᛒcharᚹvahlᛒᚺ ᛒlocationᛒᚹ ᛒlocᚹmessᛒᚺ ᛒspotᛒᚹ
ᛒspotᚹmess.headᛒᚺ ᛒt_seenᛒᚹ 390ᚺ ᛒchannelᛒᚹ ᛒsightᛒᚺ ᛒliveᛒᚹ true ᚱ
ᚷᚺ
ᛒaffordancesᛒᚹ ᚲ
ᚦ
ᛒidᛒᚹ ᛒaffᚹ01jmoveᛒᚺ
ᛒverbᛒᚹ ᛒmoveᛒᚺ
ᛒlabelᛒᚹ ᛒReturn to Controlᛒᚺ
ᛒtarget_idᛒᚹ ᛒlocᚹcontrolᛒᚺ
ᛒcostᛒᚹ ᚦ ᛒminutesᛒᚹ 5 ᚱᚺ
ᛒparamsᛒᚹ ᚲᚷᚺ
ᛒpreviewᛒᚹ ᛒFive minutes. You will be on the corridor
camera.ᛒᚺ
ᛒriskᛒᚹ ᛒloggedᛒ
ᚱ
ᚷ
ᚱ
```
Empty slices (`logs_read`ᚺ `messages`ᚺ `dossiers`ᚺ `evidence`ᚺ
`testimony`ᚺ `journal`ᚺ `overheard`ᚺ `radio_log`ᚺ `signal_log`ᚺ
`reels`ᚺ `alerts`ᚺ `notes`) and null `conversation` / `meeting` /
`reaction` are omitted above for length. The suspicion list is
shortened. A real response includes every field in `PlayerView`.
A commandᚹ
```json
POST /v1/runs/runᚹ01j.../actions
ᚦ ᛒclient_cmd_idᛒᚹ ᛒc8b1...ᛒᚺ ᛒaffordance_idᛒᚹ ᛒaffᚹ01jmoveᛒᚺ
ᛒparamsᛒᚹ ᚦᚱ ᚱ
```
```json
202
ᚦ ᛒaction_idᛒᚹ ᛒactionᚹ000042ᛒᚺ ᛒclient_cmd_idᛒᚹ ᛒc8b1...ᛒᚺ
ᛒstatusᛒᚹ ᛒacceptedᛒᚺ ᛒcost_minᛒᚹ 5 ᚱ
```
Then on the socketᚺ in orderᚹ `action.accepted`ᚺ zero or more
`timelapse.line` / `feed.cue`ᚺ `view.delta` slices for `clock`ᚺ
`me`ᚺ `occupancy`ᚺ `affordances`ᚺ then `action.completed`.
## 14. Compatibility and codegen
ᚠ Source of truthᚹ Pydantic models under `hidden_agenda/api/dto/`.
ᚠ `python ᚠm hidden_agenda.tools.export_schemas` writes `schemas/
v1/*.json`.
ᚠ DTOs follow docs/11. No `dictᚲstrᚺ Anyᚷ`ᚺ no untyped `dict`
payloads. Keyed data is a list of entry models (`SuspicionEntry`)ᚺ
because that generates clean C#.
ᚠ `tools/codegen_csharp.sh` runs pinned `quicktype` into `client/
Assets/HiddenAgenda/Core/Generated/` with Newtonsoft attributes and
a `// <autoᚠgenerated>` header. Those files are not handᚠedited.
ᚠ CI fails if `schemas/v1/` is stale. Unity generation is checked
when the client exists (M4+); M0 checks the JSON schemas only.
ᚠ Additive optional fields do not bump `protocol`. Anything else
doesᚺ and the client refuses to talk to a different protocol.
