# 04 — Actions, Rules and Objectives
Characters get agency the way board-game players do: a hand of
concrete moves, a few scarce powers only they hold, public tracks
everyone can see, and a table where accusations are voted on.
Language sits on top. They talk, lie, bargain and threaten in free
text, and the rules turn the parts that matter into state.
Inspirations, taken deliberately:
| From | What we take |
|---|---|
| Stationfall | Every character has printed abilities, an item
limit, and a public Innocent / Suspect / Guilty status. Compromising
secrets are physical cards you hold and spend. Revealing who you
really are unlocks a power |
| Blood on the Clocktower | Limited-use abilities ("once per
game"). One accusation per person per meeting, a vote threshold,
one resolution per meeting. A fixed resolution order so protection
beats attack. Impaired characters receive false readings and are not
told. A Storyteller whose job is fun (docs/06) |
An action is a tool only when the simulation can say, in code,
which fields change. A coup, a frame, a rumour and a betrayal are
not tools. They are what it looks like afterwards.
## 1. What the model may output
| Output | Executed? | Example |
|---|---|---|
| An index into the legal action list | Yes, by `sim.rules` | "B"
where B is `plant_item(glove, cold_store)` |
| Text fields that action declared | Stored on the event or the
created item | The words of a note, a PA line, a spoofed message |
| Dialogue and speech acts | The conversation rules write
assertions, commitments and belief updates | "Reyes was in the cold
store" |
| A meeting vote | Yes, as a `vote` record | yes / no on a
nomination |
| A private **intention** | No. Shown back to that character next
turn | "Get Quinlan to back me, then take command" |
The model cannot invent a verb. If `assume_command` is not in the
list this turn, the character cannot take command this turn,
whatever the intention says. Free text never creates facts. "I am
the commander now" changes nothing until `assume_command` succeeds.
## 2. The board
Everything below is state in `World`, and most of it is **public**:
printed on the station's security board, which the player sees in
the `PERSONNEL` and `ACCESS` apps (docs/08 `station_record` slice).
Public state is fair game for every prompt.
| Component | Public? | What it is |
|---|---|---|
| Rooms, doors, cameras, consoles | Layout yes; door locks and
camera status only to those who can perceive them | docs/01 §5 |
| Items | No | Holder, concealment, properties. Each character has
an **item limit** (default 3, Quinlan 4) |
| Character status | Yes | `free`, `restrained`, `incapacitated`,
`critical`, `detained`, `dead`, `departed`. Separately, `busy` (has
an activity) and `impaired` (flag) |
| **Suspicion track** | Yes | Per character: `clear` → `suspect` →
`guilty` (§7) |
| **Command** | Yes | Who is commander (`CommandState.commander`),
who is `backed_successor`, whether security assents to martial law |
| **Manifest** | Yes | Six seats on the 18:00 aircraft for seven
people. Held by the commander (§8) |
| **Leverage cards** | No | Proof-backed knowledge of someone's
secret, held by one character (§6) |
| **Favours** | Creditor and debtor know | One owed action (§6) |
| Ability uses left | Own only | Limited powers (§4) |
## 3. Turns and economy
There are no rounds. Each action costs game-minutes, and an actor
is `busy` until it completes. That is the action economy: Brandt
spending 20 minutes searching the cold store cannot also be in the
mess defending himself.
Scarcity comes from three places, all concrete:
- **Uses.** Strong abilities are counted: `lockdown` 1 per run and
`veto` 1 per run (station-wide, on `CommandState`, whoever is
commander), sedatives are items that get used up.
- **Cooldowns.** `call_meeting` has a 90-minute station-wide
cooldown. A character's own strategic decisions are capped (docs/03
§2).
- **Item limit.** You cannot carry everything. Hiding the sample
means choosing what else to drop.
## 4. Abilities
Every character has 2–4 abilities from their card, plus any granted
by the role or secret dealt this run. Abilities are ordinary
primitives whose preconditions name that character, role or item.
Each ability is defined once in `content/abilities.yaml`. Character,
role and secret files list the ability ids they grant.
### 4.1 Character cards (prototype cast)
| Character | Abilities | Uses |
|---|---|---|
| **Vahl** (Director) | Starts as commander, so she holds the
commander powers (§9) until someone takes them. `audit_logs` | — |
| **Okafor** (Lead Scientist) | `analyse_sample` (Lab B, 20 min,
true readout of a sample's properties including anomaly flags),
`science_override` (open the cold store with no door log) | override
1 |
| **Quinlan** (Security) | `search_person` (needs consent unless the
target is `suspect` or worse; reveals what they carry and lets her
`take` it), `restrain` alone, `guard`, `flag_suspect` (§7),
`audit_logs`, starts holding `item:sidearm` | flag 2, sidearm 3 |
| **Brandt** (Medic) | `medical_scan`, `sedate` (uses a sedative
item; medbay stocks 2), `stabilise` (turns `critical` into
`incapacitated`) | sedatives 2 |
| **Reyes** (Engineer) | `pick_lock` at +2, `sabotage_power`,
`repair`, `jury_rig_camera` (physically kill a camera, no system
log), holds `item:snowcat_keys` | jury-rig 2 |
| **Hale** (Junior Tech) | `eavesdrop` (receive the public record of
one conversation in an adjacent room: who spoke and what was said,
never who lied, docs/03 §7), passive `overlooked` (notice rolls
against her stealthy actions get −0.1, §16), `read_research_logs` |
eavesdrop 3 |
| **Player** (Comms & Systems) | The terminal suite: camera control,
`review_recording`, `erase_footage`, `read_logs`, door control,
`send_message`, `public_statement`, `radio_contact`. Passive
`signal_ear` (only you hear the signal module). `bug_room` with one
spare mic | mic 1 |
### 4.2 Granted by role or secret
| Source | Grants |
|---|---|
| Admin password (`secret:knows_password`, which may be dealt to the
player or to an NPC; nobody has it by default) | Admin login at any
terminal, without the `systems` tag: `forge_log`, `spoofed_from` on
`send_message`, log-free `erase_footage` |
| Culprit role | Knows the hiding place (unless the incident step is
`remembered: false`, docs/05 §3); one extra concealment point when
hiding ERB-7 |
| Synthetic, aware | `cold_immunity` (outdoors without frostbite),
`door_override` 1 per run |
| Exposed to the sample | `sense_sample`: once per
`anomaly.sense_sample_cooldown_min` (60), learns which room ERB-7
is in |
### 4.3 Reveal powers
Stationfall's best idea: hidden identity is power held in reserve.
`confess(secret)` is a public statement of your own secret. It sets
`secret_exposed`, can never be undone, and some secrets carry an
`on_reveal` ability:
| Secret | On reveal |
|---|---|
| `S-informant` | `invoke_hq`: a scripted HQ radio order naming you
as acting commander, which sets `backed_successor = you` |
| `S-whistleblower` | `broadcast_leak`: one radio transmission to
the outside. Sets `flags.project_leaked`, which several objectives
read |
| `S-synthetic` (aware) | `door_override` is no longer limited |
| `S-copied-data` | `prove_falsification`: presenting the tape in a
meeting counts as evidence against Okafor's results |
## 5. Primitive catalogue
Costs are game-minutes. "Writes" is the state the executor is
allowed to touch. Executors do not edit beliefs, relationships or
objective status. Those move later in the tick through perception,
the belief formula and the evaluator.
### 5.0 Action definition format
Every primitive is one file in `content/actions/<id>.yaml`,
validated by `ActionDef`. The tables in §5.1–5.3 summarise those
files. When a table and a file disagree, fix one in the same change.
```yaml
id: plant_item
band: covert # resolution band (§11): instant|
protection|movement|covert|aggression|information|social
cost_min: 5
who: any # any | npc | player | ability |
commander | storyteller | system
# (ability = only actors whose card
lists it; storyteller and system defs are never offered,
# they exist so staged deck events and
anomaly tells get normal perception)
allowed_statuses: [free] # docs/02 §1.1 "Who can act"
params:
- { name: item, kind: item, source: own_inventory }
- { name: container, kind: container, source: containers_here }
preconditions:
- { check: can_act } # status in allowed_statuses and not
busy
- { check: holds, item: $item }
- { check: container_access, container: $container }
effects:
- { effect: move_item, item: $item, to: $container, concealment:
2 }
- { effect: trace_roll, chance: trace.plant_item }
perception_scope: local # local | station_audio | target | log
| none (P-15; target = only the targets perceive, on `told`)
stealthy: true # sight needs a notice roll (§16)
dramatic: true # Storyteller S1 may hold it
text_param: null # or { max_length: 200 }
interruptible_by: [trigger_alarm, incoming_call, "@station_audio"]
# event types; "@station_audio" = any station-audio event (alarms,
PA lines, reel warnings)
interruptible_by: [trigger_alarm, incoming_call, "@station_audio"]
# event types; "@station_audio" = any station-audio event (alarms,
PA lines, reel warnings)
uses: null # or { ability_id: eavesdrop } — spends
one use of a card ability
utility: { advances: [holds, at], risk: 0.5, tags: [covert],
targets_player_if: [container_owner_is_player] }
label: "Plant {item} in {container}" # option text for
prompts and affordances
partial: none # none | proportional: what an
interrupted activity keeps (below)
anim: work # feed cue for the actor (docs/08 §8);
target_anim: die | lie_down | struggle cues each target
```
Optional fields that only some defs use:
| Field | Meaning |
|---|---|
| `cost_min` | An int, `travel`, `window_rate` (review cost per
span of tape), `param:<field>`, or any `<section>.<key>` tuning path
such as `rules.conversation_exchange_min` or `meeting.address_min` |
| `reaction: true` | Passing validation against the player opens the
reaction window (§16) |
| `warns: threat \| accusation` | Perceiving this aimed at the
player records a warning (§16). Every `aggression`-band def warns
as an attack |
| `target_trigger` | The urgent salience trigger a perceiving target
gets (docs/03 §3.1), such as `threatened` or `accused_self` |
| `interpreted: true` | Public speech whose claims come from the
interpreter call (docs/03), not from the speaker's `claims` |
| `fulfils: {kind, bind}` | Which accepted demand kind this def
carries out, and how its params bind from the demand (docs/03 §6) |
| `params[].optional` | The param may be left unbound (for example
`react`'s flee `location`) |
| `{ check: any_of, checks: [...] }` | Passes if any listed check
passes; hidden if any of them is |
**Activities.** A def with `cost_min` above one tick is an activity.
`validate` runs and the cost is committed when it starts. Its
effects apply when `ends_t` arrives, after a second `validate`
against the state at that moment (the item may have gone). An
interrupted activity applies nothing, unless the def says `partial:
proportional`: then it applies its effects to the share of its
targets matching the elapsed time, in sorted id order (a search
interrupted halfway rolls for half the hidden items).
`utility.tags` feed the trait term in docs/03 §4.1. The closed list:
`aggression`, `covert`, `helping`, `confront`, `command`,
`betrays_ally` (set at binding time when the option breaks the
actor's own open commitment or harms an ally), `harms_wrongdoer`
(set when the target broke a commitment to the actor).
Field rules:
| Field | Values |
|---|---|
| `params[].kind` | `actor`, `item`, `location`, `container`,
`door`, `camera`, `secret`, `leverage`, `demand`, `charge`,
`record` (a log record id or a recording event id), `bool`,
`minutes`, `window` (binds `t_from` and `t_to`), `text`, `choice`,
`ability` |
| `params[].source` | `own_inventory`, `items_here`, `actors_here`,
`actors_reachable`, `adjacent_locations`, `containers_here`,
`doors_here`, `cameras_all`, `own_secrets`, `own_leverage`,
`own_evidence` (items held plus log records and recordings the actor
has knowledge of), `demand_menu`, `meeting_present`,
`meeting_present_any`, `locations_all`, `items_held_here` (items
carried by the target in the room), `doors_all`, `fixed_list` (with
`options`) |
| `check` | Closed list in `sim/rules/checks.py`, registered with
`@register_check(name, hidden=False)`: `can_act`, `holds`,
`has_ability`, `target_holds`, `at_location`, `same_room`,
`adjacent`, `has_access`, `has_admin`, `skill_at_least`,
`has_tag_item`, `container_access`, `door_state`, `target_status`,
`target_not_helpless_player` (§5.1), `commander_unable` (hidden),
`is_commander`, `is_security`, `is_backed_successor`,
`command_field` (a `CommandState` field has a value),
`on_manifest`, `seats_free`, `suspicion_is`, `in_meeting`,
`meeting_cooldown_clear`, `time_at_least`, `flag_is`, `uses_left`,
`not_guarded`, `no_cooldown` (attack cooldowns, §16),
`no_pick_retry` (§5.1), `no_own_bug`, `lethal_gates` (§16),
`player_warned` (§16), `under_item_limit` |
| `effect` | Closed list in `sim/rules/effects.py`, registered with
`@register_effect(name)`: `move_actor`, `move_item`,
`destroy_item`, `create_item`, `add_item_property`, `set_status`,
`set_flag`, `set_door`, `pick_door`, `set_camera`, `break_camera`,
`set_access`, `set_suspicion`, `set_command`, `set_manifest`,
`expose_secret`, `append_order`, `append_message`, `append_log`,
`erase_log`, `erase_footage`, `open_meeting`, `trace_roll`,
`use_ability`, `start_activity`, `grant_knowledge` |
| custom | `executor: assume_command` names a function registered
with `@register_executor`. Used for actions whose writes are not a
flat list: `assume_command`, `nominate`, `vote`, `adjourn`, `veto`,
`blackmail`, `expose`, `call_in_favour`, `converse`, `say`,
`steal_from`, `incapacitate`, `kill`, `search`, `review_recording`,
`read_logs`, `audit_logs`, `react`, `detain`, `escape`, `clarify`,
`board` (the system executor at the deadline tick, docs/02 §6 step
7) |
`$name` refers to a bound parameter. `chance: trace.plant_item`
names a key under `tuning.rolls`. A registry name that does not
exist fails content load. Every action in §5.1–5.4 has either
effects that cover its "Writes" column or a custom executor. A
content test checks that every def's writes map to at least one
effect or executor.
`legal_actions(ctx: RuleContext, actor_id: ActorId, known:
KnownWorld) -> list[ActionOption]` walks the actor's allowed defs.
It fills each param from its source, takes the cartesian product in
sorted id order, keeps the bindings whose checks all pass, and then
keeps the first `options.max_bindings_per_def` (12). Filtering
before the cap means a legal binding is never crowded out by illegal
ones.
`legal_actions(ctx: RuleContext, actor_id: ActorId, known:
KnownWorld) -> list[ActionOption]` walks the actor's allowed defs.
It fills each param from its source, takes the cartesian product in
sorted id order, keeps the bindings whose checks all pass, and then
keeps the first `options.max_bindings_per_def` (12). Filtering
before the cap means a legal binding is never crowded out by illegal
ones.
**Sources and checks use what the actor knows, not truth.**
Otherwise the option list would leak the hidden sample ("take
ERB-7" appearing in the room where it is hidden). `KnownWorld` is a
`core/models.py` model that `runtime.views` builds from the actor's
knowledge entries (items, holders, door and camera states and
statuses as last perceived). Checks registered with `hidden=True`
receive it as an extra argument during enumeration:
- `items_here` means items at the actor's location that the actor
has a knowledge entry for (it saw the item, searched it out, or was
told and then saw), plus items with concealment 0. It includes items
held by a `dead`, `incapacitated`, `restrained` or `detained` actor
in the room.
- `actors_here` means occupants the actor perceives.
`containers_here`, `doors_here` and `adjacent_locations` come from
the map, which everyone knows.
- A check registered with `hidden=True` tests state the actor may
not be able to perceive: `door_state`, `target_holds`,
`container_access` (when it depends on a lock) and `not_guarded`
(when the guard is out of sight). During enumeration such a check
uses the actor's last perceived value, and passes if there is none.
At resolution, `validate` runs it against truth. "Move through the
door" can therefore be chosen by someone who does not know it is
locked, and fail with a perceived `failure` that teaches them.
- `success` estimates use known values only.
The player's affordances (docs/08 §6) come from the same function
with the player's `KnownWorld`.
```python
class ActionParams(BaseModel): # every field optional; the
def says which are used
model_config = ConfigDict(extra="forbid")
target: ActorId | None = None
item: ItemId | None = None
location: LocationId | None = None
container: ContainerId | None = None
door: DoorId | None = None
cameras: list[CameraId] = []
secret: SecretId | None = None
leverage: str | None = None
demand: Demand | None = None # §6
charge: Charge | None = None # §7.2
vote_yes: bool | None = None
record: str | None = None # present_evidence: a log
record or recording event the actor knows
successor: ActorId | None = None # no_confidence nominations
ability_id: str | None = None
choice: str | None = None # fixed_list params: alarm
kind, react choice, radio target
choice: str | None = None # fixed_list params: alarm
kind, react choice, radio target
minutes: int | None = None
t_from: int | None = None
t_to: int | None = None
text: str | None = None
class ActionOption(BaseModel): # core/models.py
option_id: str # stable within one decision:
"{def_id}:{n}"
def_id: str
params: ActionParams
label: str # rendered from the def's
label template
success: float # the actor's estimated chance
(docs/03 §4.1)
risk: float # def.utility.risk
advances: list[str] # predicates from
def.utility.advances
entities: list[str] # every id bound in params
targets_player: bool
class Proposal(BaseModel): # core/models.py
id: str | None = None # "action:{n}", assigned by
runtime.ids only when committed
actor: ActorId
def_id: str
params: ActionParams
intent_id: str | None
rationale: str | None
causes: list[EventId] # the trigger events that led
to this decision
source: Literal["player", "strategic", "reactive", "routine",
"script", "storyteller"]
```
### 5.1 Bodies and objects
| Id | Preconditions | Writes |
|---|---|---|
| `move` | Free, destination adjacent, access if the door is
locked. Costs `rules.move_min` (5), or `rules.outdoor_move_min` (10)
when either end is `outdoor` | `location`, `spot`. Door log if a
door opened; an outdoor log line when either end is outdoor |
| `work` | Free. 5 min, NPC routine only | No state change. Shows
the actor busy on feeds |
| `search` | At the location. 20 min, `partial: proportional`.
`allowed_statuses: [free, detained]` | Knowledge of items whose
concealment the roll beats. Each (searcher, item) is rolled once and
remembered in `World.searched` until the item's holder or
concealment changes (§16). A search while impaired writes no memo,
so a false miss is not permanent. When every hidden item in the room
already has a memo for this searcher, the result is one line: "You
have been through this room thoroughly." |
| `inspect` | At the item | Knowledge from the item's `properties` |
| `take` / `give` | Same place; item known and reachable (loose, in
an open container, or held by a `dead`, `incapacitated`,
`restrained` or `detained` actor); under item limit | `item.holder`
|
| `plant_item` / `hide_item` | Holds it; at an openable container |
Holder and concealment. Trace roll |
| `destroy_item` | Holds it; not indestructible | `item.destroyed`.
Remnant trace if the yaml says so |
| `pick_lock` | Lockpick item or `technical ≥ 2`. `allowed_statuses:
[free, detained]`. Fails while the actor is guarded and the guard
is present. `no_pick_retry`: after a failed pick, the same actor
cannot try the same door again for `rules.pick_retry_min` (30) |
`door_picked` with `picked_until_t = t + rules.tick_min ×
(rules.pick_open_ticks (1) + 1)`, so the door is open through the
next tick's movement band; anyone may pass while it is open. The
base `locked` value is untouched, so a terminal unlock in the
meantime is not undone. Trace 0.5 |
| `steal_from` | Same room, target holds it | Contest vs target
perceptiveness. Failure is perceived by the target |
| `guard` | Same room as target, free | A `guard` activity on the
target. Nothing else is written: the target counts as guarded while
the guard is `free`, in the same room and still on that activity
(`guard_of`, docs/02 §1.2), so the guard ends by itself when either
moves or the guard is taken out. Aggression against a guarded target
fails and is perceived |
| `restrain` | Security, or two free actors, or target
incapacitated. Band 5. `target_not_helpless_player` | `target.status
= restrained` until `t + rules.restrain_min` (120), or until
`release` |
| `release` | Same room as a `restrained` or `detained` target;
security, the commander, or the actor who restrained or detained
them. A passed `clear` nomination releases a detained actor without
this action | `target.status = free` |
| `incapacitate` | A means item (sedative, blunt, sidearm).
`target_not_helpless_player` | `target.status = incapacitated` for
`rules.incapacitate_min[means]` (sedative 60, blunt 30, sidearm
30). A sedative also leaves the target impaired for
`rules.sedative_impaired_min` (30) after waking. Blunt or sidearm:
`rolls.critical_chance` (0.3) of `critical` instead, but only if the
attacker would pass every lethal gate (§16) against this target and
the death cap has room. Otherwise the result is `incapacitated`. A
wounding blow is never a back door to a death the kill rules would
forbid |
| `stabilise` | Brandt, or `medical ≥ 2`, target `critical` |
`critical → incapacitated` until `t + rules.stabilised_min` (60) |
| `kill` | The lethal gates (§16). `target_not_helpless_player` |
`target.status = dead`. The dead actor stays where it fell and is
the body (docs/02 §1.2). Player target ends the run (`you_died`) |
| `escape_on_snowcat` | Garage, holds `item:snowcat_keys`,
`flags.outdoor_visibility` is `good`, and act 3 (`time_at_least:
storyteller.act3_t`). Nobody can drive off in the first hour and end
the story early | `departed` with held items. If the player escapes,
the run ends (`player_departed`) |
A `critical` character becomes `dead` after
`rules.critical_to_dead_min` (30) unless stabilised. A body found
before then is a race to the medbay.
**A helpless player is never attacked.**
`target_not_helpless_player` fails `kill`, `incapacitate`,
`restrain` and `detain` against a player who is `incapacitated` or
`critical`. The player cannot respond to a reaction window while
unconscious, so nothing may happen to them that needs one. A
`restrained` player can still be attacked, but their reaction window
offers only `call_for_help` and `plead` (§16).
**Against the player** there is one extra validator rule for `kill`,
`incapacitate`, `restrain` and `detain` (docs/06 S6): the
`player_warned` check in §16. When the action is legal, it does not
execute directly. It opens the player's reaction window (§16), and
the outcome depends on the player's choice: flee, resist, call for
help, or plead. NPC targets get no such window.
### 5.2 Terminals
All require a terminal and the listed access.
| Id | Access | Writes |
|---|---|---|
| `door_lock` / `door_unlock` | Door tag, or `systems` for a door
that is not `restricted` (docs/02 §1.2) | `door.locked`. Log line |
| `lockdown` | `who: commander`, `CommandState.lockdown_used` false
| `flags.lockdown`, `lockdown_until_t`, `lockdown_used`. Every door
seals for everyone but the commander (docs/02 §1.2). Station audio |
| `lift_lockdown` | `who: commander`, `flags.lockdown` true |
`flags.lockdown` false, `lockdown_until_t` cleared. Station audio |
| `camera_toggle` | `systems` | `camera.online`. Log line. Visible
as OFFLINE |
| `erase_footage` | `systems`, or admin | Recording window erased.
Logged unless admin |
| `forge_log` | Admin (`has_admin`) | Appends a `LogRecord` with
`forged: true` in truth. Readers get a belief, not knowledge. Trace
roll `trace.forge_log` (0.4): on a hit, an `audit` log line records
that the log table was edited at this time from this terminal (not
by whom) |
| `audit_logs` | `systems` access (the player), or `who: ability`
(on Quinlan's and Vahl's cards), 15 min | Checks one log window. For
each forged record in it: `rolls.audit_detect_base (0.5) +
audit_detect_per_technical (0.15) × technical` to learn
`forged(record)`. Audit lines from `forge_log` traces are always
found. Quinlan and Vahl have this on their card |
| `revoke_access` / `grant_access` | The commander (revoke also
`systems` + admin) | One access tag. Command itself is not a tag and
cannot be granted or revoked (docs/02 §1.2) |
| `sabotage_radio` / `repair_radio` | At the mast hut; repair needs
engineering | `flags.radio_up` |
| `sabotage_power` | At the plant, engineering or a tool |
`flags.power = brownout` and `power_restore_t = t +
rules.brownout_min` (15). Cameras in `brownout_cameras` read as
offline and fail-safe doors read as unlocked through the
derived-state rule (docs/02 §1.2). Restoring power changes only the
flag, so broken cameras stay broken and deliberate locks stay locked
|
| `sabotage_power` | At the plant, engineering or a tool |
`flags.power = brownout` and `power_restore_t = t +
rules.brownout_min` (15). Cameras in `brownout_cameras` read as
offline and fail-safe doors read as unlocked through the
derived-state rule (docs/02 §1.2). Restoring power changes only the
flag, so broken cameras stay broken and deliberate locks stay locked
|
| `trigger_alarm` | Any terminal; `flag_is: alarm_cooldown_until`
has passed | Alarm event (`fire`, `intrusion`, `medical`). Station
audio. No damage. Sets `flags.alarm_cooldown_until = t +
rules.alarm_cooldown_min` (30), station-wide, so alarms cannot be
chained to interrupt every activity |
| `radio_contact` | `systems`, radio up | Scripted outside reply
(P-16) |
| `read_logs` / `review_recording` | As docs/01 | `record_seen` for
each record (docs/02 §2.1); a recording also gives feed knowledge of
what it shows |
| `send_message` | Terminal or radio | Inbox entry. `text_param`.
Spoof needs admin; truth keeps the real sender |
### 5.3 Social and institutional
| Id | Preconditions | Writes |
|---|---|---|
| `converse` | Reachable target (same room, intercom, radio) | A
conversation record (docs/03 §6–7) |
| `public_statement` | Free | Station audio. `text_param` |
| `confess` | Own secret | `secret_exposed`; may unlock an
`on_reveal` power |
| `present_evidence` | `item` or `record` from `own_evidence`, in a
meeting or in a conversation with the listener | Listeners gain
knowledge of the evidence itself, not of the conclusion |
| `order` | `who: commander` | An `Order` record the target learns.
The verb is not executed |
| `call_in_favour` / `blackmail` / `expose` | §6 | §6 |
| `call_meeting` | Free; `meeting_cooldown_clear` | A meeting at the
mess in `meeting.assembly_min` (15) (§7) |
| `nominate` / `vote` / `veto` / `adjourn` | In a meeting | §7 |
| `flag_suspect` | Quinlan or commander; has just presented evidence
about the target | `suspicion = suspect` |
| `detain` / `release` | §7.3. `detain` is band 5 | `status =
detained` or `free` |
| `back_successor` | Security access | `backed_successor`, expires
60 min |
| `assent_martial_law` | Security access | `security_assents = true`
|
| `assume_command` | §9 | `CommandState.commander` |
| `hand_over_command` | `who: commander` | Same write, the other way
|
| `declare_martial_law` | `who: commander`, security assents |
`flags.martial_law` |
| `veto` | `who: commander`, `CommandState.veto_used` false, in a
meeting | §7.2 |
| `assign_seat` / `strike_seat` | `who: commander` | Manifest |
| `board` | Not a chosen action. At the deadline tick the system
executor boards every `free` actor at `loc:airstrip` who is on the
manifest and not `guilty` (docs/02 §6 step 7) | `departed` with held
items |
| `board` | Not a chosen action. At the deadline tick the system
executor boards every `free` actor at `loc:airstrip` who is on the
manifest and not `guilty` (docs/02 §6 step 7) | `departed` with held
items |
Commander powers (`lockdown`, `order`, `veto`, `assign_seat`,
`strike_seat`, `hand_over_command`, `declare_martial_law`) use `who:
commander`: whoever holds command has them, and nobody else. They
are not card abilities.
Boarding is not left to cognition. A reactive rule in `content/
reactive_rules.yaml` makes every free actor on the manifest `move`
toward `loc:airstrip` from `deadline_t − rules.boarding_walk_min`
(30), or as soon as the boarding meeting ends if that is later, and
wait there. The boarding meeting's floor closes by `deadline_t −
rules.boarding_walk_min` at the latest. An NPC's strategist can
still choose otherwise before then, for example to strike someone or
escape by snowcat. The player gets a PA warning
`rules.boarding_pa_lead_min` (15) before the landing and a "Go to
the airstrip" affordance; once there, `wait` runs the clock to the
landing. Whoever is at the airstrip and eligible when the deadline
tick runs is aboard. Nobody boards early, so there is no way to
leave before the landing other than the snowcat.
### 5.4 Player and interface verbs
These are ordinary action defs that go through the same pipeline
(AGENTS invariant 8). Band 0 (`instant`) defs run when submitted and
never start a tick.
| Id | Band | Cost | Writes |
|---|---|---|---|
| `watch_feed`, `read_dossier` | instant | 0 | Nothing. The view
changes |
| `end_conversation` | instant | 0 | Closes the conversation and
spends its pending minutes |
| `react` | instant | 0 | Resolves the first `pending_reactions`
entry (§16), then the paused tick resumes |
| `wait` | information | `rules.tick_min` (5) | Nothing. Lets one
tick pass. `allowed_statuses: [free, detained, restrained]` |
| `clarify` | instant | 0 | Inside the clarify window after a `say`,
drops one "taken as" reading from the player's own records of that
line (docs/03 §6.3). What the NPC heard stands |
| `monitor_feeds` | information | `minutes` (15, 30 or 60) | An
activity. Feed perception for the chosen 1–4 cameras |
| `converse` | social | opens a conversation | `incoming_call` for
an NPC target. `choice` sets the channel: `in_person` (same room),
`intercom` or `radio` |
| `say` | social | `rules.conversation_exchange_min` (5) per
exchange | Assertions, requests and commitments from the
conversation rules (docs/03 §6). `allowed_statuses: [free, detained,
restrained]` |
| `address_room` / `address_person` | social | `meeting.address_min`
(5) | The same, through the `interpreter` profile (docs/03 §6).
Inside a meeting or the briefing only. A nominee's defence is an
`address_room` |
| `pass_turn` | social | 0 | The player declines to nominate or
speak this meeting turn |
| `bug_room` | covert | 15 | Needs `item:spare_mic` and to be in the
room. `no_own_bug`: fails if the actor already has a bug there.
`item_moved` puts the mic in the room at concealment 2, and
`item_property_added` gives it `bug_of: <actor>`. That item is the
bug (`bugs_in`, docs/02 §1.2). Several actors may bug the same
room, and each hears it independently. Nobody learns of another's
bug unless they find the mic with `search`; taking or destroying it
ends that bug |
Leaving a meeting is a `move`. Card abilities are their own defs
(`sedate`, `analyse_sample`, `eavesdrop` …), each with `who:
ability`, so there is no generic "use ability" verb.
## 6. Social currency
Talk is free text. Leverage is a card.
**Leverage.** Created automatically when an actor knows a fact
proving someone's secret, or holds an item or recording that does.
`Leverage(holder, about, secret_id, proof_ids)`. Hearing a rumour
gives a belief, not leverage.
- `blackmail(target, demand, leverage)`: private. The target learns
the threat and the demand.
- `expose(leverage)`: in a meeting or by PA. Sets `secret_exposed`.
With proof, every listener gets knowledge of the proof. A
crime-tagged secret moves the target to `suspect`. The card is
spent.
- Leverage can be `give`n, copied by showing the proof, or
destroyed with the proof item.
**Favours.** When A completes something B asked for in conversation,
B owes A one `Favour`. `call_in_favour(target, demand)` spends it.
**Demands** come from one closed menu, used by blackmail, favours
and accepted requests:
| Demand | Becomes |
|---|---|
| Give me an item | `give` |
| Back X for command | `back_successor(X)` |
| Vote yes / no on X | A commitment checked against the next
meeting's votes. If no meeting is held before its deadline it is
void, not broken |
| Say nothing about me | `stay_silent`: a commitment on one
`secret`, checked against the told ledger (`not told(debtor, any,
secret)`) |
| Grant access / open a door | `grant_access`, `door_unlock` |
| Be at a place by a time | `move` chain, checked by `at(...)` |
| Give X a seat / strike X | `assign_seat`, `strike_seat` |
| Nominate X | `nominate` at the next meeting; void if no meeting is
held |
```python
class Demand(BaseModel):
kind: Literal["give_item", "back_successor", "vote",
"stay_silent", "grant_access",
"open_door", "be_at", "assign_seat",
"strike_seat", "nominate"]
target: ActorId | None = None
item: ItemId | None = None
location: LocationId | None = None
door: DoorId | None = None
access_tag: str | None = None
secret: SecretId | None = None # stay_silent: the secret
the debtor must not tell
vote_yes: bool | None = None
charge: Charge | None = None # vote / nominate: which
nomination
by_t: int | None = None
```
Every term a demand creates has `after_t` = the time it was agreed
(docs/02 §4), so a vote cast before the deal does not count as
keeping it. Vote and nominate commitments have `deadline_t` = the
end of the next meeting and `void_if_no_meeting`.
How compliance works: the demanded primitive is pinned into the
target's next legal list (docs/03 §4.1), labelled "You owe Brandt"
or "Brandt can expose you", with the compliance bonus from docs/03
§4.1. The model may still choose something else.
**Accepted requests that can be done now.** When an NPC accepts a
request in conversation and the demanded primitive is legal for it
at once (`give_item` to someone in the room, `open_door` or
`grant_access` from a terminal it is at, `be_at` an adjacent room),
a reactive rule proposes it on the next tick, unless a strategic
decision since then chose otherwise. "Here, take it" is followed by
the keycard actually changing hands. The talker is told which
requests it could fulfil immediately (docs/03 §6). Every demand
becomes a `Commitment` (docs/02 §4): `stay_silent` is `maintain`
mode, all others are `achieve`. `by_t` defaults to `t +
social.commitment_default_min` (120). Breaking it applies
`commitment_broken` from `content/relationship_rules.yaml` once the
creditor perceives the breach, a blackmailer gains `expose` as a top
option, and the creditor may tell others. A demand also counts as an
urgent trigger for the target (docs/03 §3).
## 7. Suspicion, meetings and detention
### 7.1 The suspicion track
Public, per character. It is not a belief; it is the station's
official record.
| Step | How you get there | Effect |
|---|---|---|
| `clear` | Start | — |
| `suspect` | A passed `suspect` nomination, `flag_suspect` after
presented evidence, or `expose` of a crime-tagged secret |
`search_person` without consent. Security may `detain` without a
vote. Others' terminals show the flag |
| `guilty` | A passed `guilty` nomination, with at least one
`present_evidence` against the target in that meeting | Struck from
the manifest and cannot `board`. Security gets a reactive rule that
proposes `detain` on them as soon as security is free; that proposal
goes through `validate` like any other, so for the player it still
opens a reaction window (the verdict itself is the warning, §16).
Every listener's `is_culprit_of` belief is set to at least
`meeting.guilty_verdict_belief` (0.8) by inference rule |
Clearing goes back one step only by a passed `clear` nomination.
`clear` may only be nominated against someone who is `suspect`,
`guilty` or `detained`.
### 7.2 Meetings
Modelled on Blood on the Clocktower's day phase.
1. `call_meeting`. Everyone is told. `meeting.assembly_min` (15) to
assemble. Attendance is a reactive rule: while a meeting is
assembling, every free NPC that is not busy with a dramatic activity
moves toward it, one hop per tick, until it arrives. If a door lock
blocks an attendee's route when assembly ends, that attendee joins
by intercom: they count as present for quorum and vote from where
they are. Locking voters out therefore gains nothing, and the PA
announces the lock with the door's log line, which is evidence in
its own right.
2. **Quorum.** No nomination can pass unless at least
`meeting.quorum` (4) characters are present.
3. **Floor.** Present characters, in initiative order, may each
`nominate` once per meeting: target plus charge (`suspect`,
`guilty`, `clear`, `no_confidence` against the commander naming a
successor, `strike_seat`). Each character may be nominated once per
meeting, and at most `meeting.max_nominations` (3) nominations are
heard per meeting.
4. **Defence.** The nominee gets one `address_room` turn. Anyone may
`present_evidence`. An NPC nominator automatically presents its
strongest known evidence against the nominee (the item or record
with the highest inference confidence toward `is_culprit_of`).
5. **Vote.** Every present character votes yes or no. A nomination
passes if yes votes are at least half of the **voting crew**
(everyone not dead, departed, detained or incapacitated, whether
present or not) **and** more than any earlier passed nomination in
this meeting. Absent crew therefore count against it, and a
two-person meeting can never convict. A tie with an earlier one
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
Nobody may nominate themselves, except for `clear`. A nominee always
votes no on `suspect`, `guilty`, `no_confidence` and `strike_seat`
against themselves, and yes on their own `clear`.
**NPC lines.** NPC nominations, defences, evidence and votes cost
no model call, but they are not silent. Each picks a short line from
the voice sheet's `meeting_lines` by its main reason (the largest
term in the formula: belief, a debt, dislike, an objective), and
each `vote` event stores the formula's term breakdown in
`Event.utility_breakdown` so the debrief can explain who voted how
and why. Only the NPC chosen to answer a player's `address_room`
uses the talker.
**The morning briefing** is a meeting of `kind: briefing`: talk
only, no nominations or votes. Each NPC gives one templated
statement built from its own knowledge (where it says it was
overnight, which for someone concealing a secret is its cover
story, docs/03 §7), in `seat_order`. The player may `address_room`.
Resolution writes:
| Charge | Writes |
|---|---|
| `suspect` / `guilty` / `clear` | Suspicion track. `guilty` also
strikes the seat (§8). `clear` on a detained actor also releases
them |
| `no_confidence` | `backed_successor = named successor`. They may
then `assume_command` |
| `strike_seat` | Manifest |
**Timing.**
- Assembly is `meeting.assembly_min` (15).
- Each nomination cycle (nominate, defence, evidence, vote) is one
tick. A player `address_room` adds `meeting.address_min` (5).
- The floor closes after a full round in which nobody nominates,
after `meeting.max_nominations`, or after `meeting.max_floor_min`
(30).
- The player's turn pauses the tick in mode `in_meeting` until the
player acts (a `PausedTick` with reason `meeting_turn`, docs/02 §6).
Between player turns the server advances meeting ticks by itself
(docs/08 §6), so the meeting never waits on a command that is not
the player's to give.
**NPC nominations** are deterministic. An NPC nominates the present
character, other than itself, with its highest `is_culprit_of`
belief if that belief is at least `meeting.nominate_threshold (0.6)
× (1.5 − assertiveness)`, subject to Storyteller S4 (docs/06). The
charge is `guilty` if the belief is at least
`meeting.nominate_guilty_threshold` (0.8) and it has evidence to
present, else `suspect`. While the Storyteller's culprit cap is in
force (docs/06 S4), a belief sitting at the cap counts as reaching
the guilty threshold at a meeting the player attends, and never at
one the player misses. Otherwise it nominates `no_confidence` if its
objective is `take_command` and it is backed, or `strike_seat` if a
manifest objective needs it. Otherwise it passes. An NPC never holds
**NPC nominations** are deterministic. An NPC nominates the present
character, other than itself, with its highest `is_culprit_of`
belief if that belief is at least `meeting.nominate_threshold (0.6)
× (1.5 − assertiveness)`, subject to Storyteller S4 (docs/06). The
charge is `guilty` if the belief is at least
`meeting.nominate_guilty_threshold` (0.8) and it has evidence to
present, else `suspect`. While the Storyteller's culprit cap is in
force (docs/06 S4), a belief sitting at the cap counts as reaching
the guilty threshold at a meeting the player attends, and never at
one the player misses. Otherwise it nominates `no_confidence` if its
objective is `take_command` and it is backed, or `strike_seat` if a
manifest objective needs it. Otherwise it passes. An NPC never holds
an `is_culprit_of` belief about itself; its own guilt is knowledge,
not a belief, and the culprit uses it to deflect.
**NPC votes** are a formula:
```
belief_term = belief(nominee is_culprit_of incident) /
meeting.nominate_threshold, capped at 1 for suspect / guilty
= 1 - belief(nominee is_culprit_of incident) /
meeting.nominate_threshold, floor 0 for clear, only if the voter
holds that belief at all;
0 if it has never formed one (no opinion is not a
reason to clear)
= 1 - rel(voter→commander).trust
for no_confidence
= 0.5 - 0.5 * rel(voter→nominee).affinity
for strike_seat
score = vote.w_belief (0.5) * belief_term
+ vote.w_affinity (0.3) * (rel(voter→nominator).affinity -
rel(voter→nominee).affinity)
+ vote.w_commitment (0.4) * (+1 owes yes, -1 owes no, 0 none)
+ vote.w_objective (0.2) * (+1 result helps an open
objective, -1 hurts it, 0 neither)
vote yes if score >= vote.threshold (0.35)
```
Belief is scaled by the nomination threshold, so an NPC that would
nominate (belief 0.6) also votes yes on the same charge. With
neutral relationships and no debts:
- `guilty`: yes from belief 0.42.
- `clear` (the nominee is already `suspect` or worse): yes only from
a voter that has weighed the case and holds a belief below 0.18. A
voter with no opinion scores 0 on belief and votes yes only through
affinity, a debt or an objective.
The nominator always votes yes on its own nomination.
The model is called only for an NPC whose current intention names
the nominee or the nominator. That call is one P1 `strategist` call
whose options are "vote yes" and "vote no", shown in the seeded
option order (docs/02 §7), with the formula's choice marked as the
recommendation. Votes are revealed one at a time in `seat_order`.
The player votes like anyone else.
```python
Charge = Literal["suspect", "guilty", "clear", "no_confidence",
"strike_seat"]
class Nomination(BaseModel):
nominator: ActorId; nominee: ActorId; charge: Charge
successor: ActorId | None # no_confidence only
evidence_event_ids: list[EventId]
votes_yes: list[ActorId]; votes_no: list[ActorId]
passed: bool
class Meeting(BaseModel):
id: str; kind: Literal["briefing", "called", "boarding"]
caller: ActorId | None
location: LocationId
opens_t: int
closes_by_t: int | None # boarding: deadline_t −
rules.boarding_walk_min
phase: Literal["assembling", "open", "nomination", "voting",
"resolved", "ended"]
# who is present is derived: free actors at `location`, plus
attendees joined by intercom (docs/02 §1.2)
intercom: IdSet # attendees whose route was
locked when assembly ended
nominated_by: IdSet; nominated: IdSet
current: Nomination | None
passed: list[Nomination]
passes_without_nomination: int
```
### 7.3 Detention
`detain` needs the actor present and one of: target `restrained` or
`incapacitated` (but never an `incapacitated` player, §5.1); target
`suspect` or `guilty` and actor is security or commander; or martial
law with actor security or commander.
The `detain` executor writes `detained` and escorts the target:
detainer and target move together toward `loc:isolation`, one hop
per tick, as an activity for both. On arrival the isolation door
(`restricted`, so `systems` door control cannot open it) is
base-locked. If the route is blocked, the target stays `detained`
where they are, and the escort resumes when a route opens. A
detained character can still talk to visitors and can still be the
subject of nominations.
**A detained player keeps playing** (D-32). Detention is a hard
setback, not the end of the run:
- The player is in isolation. Their verbs are `converse` with
anyone in the room or by intercom (the isolation room has one),
`say`, `send_message` from the room's terminal (crew access only,
no `systems` actions), `pick_lock` on the isolation door, and
waiting.
- Visitors can be asked to `release` them, to call a meeting, or to
nominate them `clear`. A passed `clear` nomination releases a
detained character automatically.
- NPCs treat the detained player as a reachable conversation
target, so the player can still bargain, threaten and be
threatened.
- NPCs treat the detained player as a reachable conversation
target, so the player can still bargain, threaten and be
threatened.
- Escape: `pick_lock` on the isolation door takes
`rolls.isolation_pick_penalty` (0.3) off its chance, and a failed
pick waits `rules.pick_retry_min` (30) before the next try. While
the door is picked, `escape` is legal: its executor moves the
escapee to the adjacent room, writes `actor_status: free`, makes the
escapee `suspect` (or keeps them `guilty`), and is perceived by
anyone present.
- Recapture: whoever re-detains an escapee also `guard`s them for
`rules.redetain_guard_min` (60), and `pick_lock` fails while the
guard is present. Escape is possible once, not a revolving door.
- The Storyteller keeps a detained player busy: S2 sends visitors
and S10 deals a `clear_name` objective (docs/06).
A detained player cannot `board` unless released or escaped before
the deadline. Their objectives are scored at the debrief as usual.
## 8. The manifest
Seven people, six seats. The scenario generator decides which NPC
starts without a seat (docs/05 §3). The player always starts seated,
and the Sealed Orders say so and that seats can be struck. The
commander holds the list and can change it with `assign_seat` and
`strike_seat` until the deadline. `guilty` characters are struck
automatically. An hour before the landing the Storyteller fires the
boarding meeting (docs/06 S8): the manifest is read aloud and the
room may nominate `strike_seat`. Who gets left behind is a concrete
prize everyone can fight over.
## 9. Command, as it actually runs
`world.command` (`CommandState`, docs/02 §1.2) starts with
`commander` set from the scenario (Vahl), no backed successor, and
`security_assents: false`.
`assume_command` is legal when the actor is free and either
`commander_unable` passes (the commander is `dead`, `detained`,
`incapacitated`, `critical` or `departed`; a `hidden=True` check,
so during enumeration it uses the status the actor last perceived,
and a death nobody has found does not offer the chair) or
`backed_successor` is this actor and has not expired. It sets
`CommandState.commander`, clears the backing, and is station audio.
The announcement is `text_param`, not a fact.
A coup is a chain of choices, for example:
1. Brandt's intention: "Quinlan has to back me before I can take the
chair."
2. `blackmail(quinlan, back_successor(brandt),
leverage:quinlan_addiction)`.
3. Quinlan, next turn, sees "Brandt can expose you" at the top of
her list and chooses `back_successor(brandt)`.
4. `assume_command` appears in Brandt's list. He takes it, then
`strike_seat(vahl)`.
4. `assume_command` appears in Brandt's list. He takes it, then
`strike_seat(vahl)`.
The other paths are a passed `no_confidence` vote, or a physical
one: `incapacitate` or `detain` Vahl. All end in the same executor.
## 10. Framing, as it actually runs
1. `steal_from` Hale, or `pick_lock` her quarters and `take` her
glove.
2. `plant_item` the glove in the cold-store freezer.
3. `forge_log` a door line for Hale's card, if he was dealt the
admin password.
4. `call_meeting`, `nominate(hale, guilty)`,
`present_evidence(glove)`.
5. The room votes. If it passes, Hale is `guilty`, struck from the
manifest, and detained.
The debrief reconstructs the chain from `Event.causes` and
intentions. Nothing in it is a single "frame" event.
## 11. Resolution order inside a tick
Blood on the Clocktower wakes the Monk before the Demon so
protection can work. Within one 5-minute tick, proposed actions
resolve in this order. Within a band the player goes first, then
higher `assertiveness`, then lower `seat_order`.
0. `instant`: zero-cost player actions (switch feed, read dossier).
They run when submitted, not in a tick
1. Status expiries, scheduled deck cards, `critical` deaths
2. Protection and position: `guard`, locks, `lockdown`
3. Movement
4. Covert: `take`, `steal_from`, `plant_item`, `hide_item`,
`destroy_item`, `forge_log`, `erase_footage`, sabotage
5. Aggression: `restrain`, `detain`, `incapacitate`, `kill` (a
guard or a locked door stops it here). All four have `no_cooldown`,
and against the player all four open the reaction window
6. Information: `search`, `inspect`, scans, logs
7. Social: conversations, statements, meetings
## 12. Impairment
`impaired` comes from a sedative wearing off, a blow to the head,
or anomaly exposure at level `anomaly.impaired_at_level` (2) or
more. While impaired, each information action (`search`,
`medical_scan`, `analyse_sample`, `eavesdrop`, `read_logs`) returns
a false reading with probability `rolls.impaired_false_reading`
(0.5):
- `search` misses one item it would have found;
- a scan reports the opposite value for one flag;
- `read_logs` swaps the actor on one line for another actor present
that day;
- `eavesdrop` drops one assertion.
The Storyteller picks which item, flag or line using the `director`
stream, preferring ones that touch the player's open threads.
- **NPCs are not told.** They believe what they read, as a drunk
player does in Blood on the Clocktower.
- **The player is always told.** The UI shows the status and marks
readings "UNRELIABLE" (docs/06 S7).
A false reading is a claim, not a fact. It never writes truth.
## 13. What is deliberately not a tool
`take_control`, `frame_character`, `recruit_character`,
`spread_rumour`, `cover_up`, `stage_discovery`,
`manufacture_crisis`, `stage_disappearance`, `create_faction`,
`protect_character`, `investigate`, `revenge`,
`sacrifice_objective`, `orchestrate_betrayal`.
Those are outcomes. The tools that produce them are in the tables,
plus speech.
## 14. Intentions
```python
class Intention(BaseModel):
id: str # "intent:{n}", from
the run counter (docs/09 §5)
actor: ActorId
text: str = Field(max_length=200) # private,
in-character
targets: list[str] = Field(max_length=3) # entity ids the NPC
means to act on; drives follow-through (docs/03 §3.1)
t: int
expires_t: int # t +
cognition.intention_ttl_min
```
One current intention per actor. The strategist may replace, restate
or drop it, and it lapses at `expires_t`. Targets the NPC does not
know are dropped in post-processing. It is rendered into that
actor's next prompt (strategist and talker) and into the debrief. It
has no steps and grants no actions. `Event.intent_id` points at the
intention current when the actor's strategist, follow-through or
talker chose the action (docs/02 §1.4). Co-conspirators do not
share one; what they know is what they were told, plus the
commitments they accepted.
## 15. Objectives
Objectives stay data. The evaluator reads world truth, public state
and belief stores. The model never sets `succeeded`.
Conditions are **structured YAML nodes**, not strings, so there is
no parser to write. The same `ConditionNode` type is used by
objectives, commitment terms, radio scripts, deck triggers and
opportunity cards.
Conditions are **structured YAML nodes**, not strings, so there is
no parser to write. The same `ConditionNode` type is used by
objectives, commitment terms, radio scripts, deck triggers and
opportunity cards.
```yaml
id: obj:take_command
kind: core # core | secondary | situational
decisive: false # true = success ends the run early
(docs/01 §3)
params: [] # template params, e.g. [{ name: x,
kind: actor }]
text: "Hold station command when the aircraft lands."
condition:
all:
- { pred: commander_is, actor: self }
fail_if:
any:
- { pred: status, actor: self, in: [dead] }
```
```yaml
id: obj:escape_with_sample
kind: core
decisive: true
text: "Leave Erebus with ERB-7."
condition:
all:
- { pred: status, actor: self, in: [departed] }
- { pred: holds, actor: self, item: item:sample_erb7 }
fail_if:
any:
- { pred: status, actor: self, in: [dead] }
- { pred: departed_with, actor: self, item: item:sample_erb7,
negated: true } # left without it
```
```python
class PredicateNode(BaseModel):
model_config = ConfigDict(extra="forbid")
pred: Literal["at", "holds", "status", "alive", "departed_with",
"commander_is", "backed_successor_is",
"on_manifest", "suspicion", "has_access", "flag",
"door_locked", "destroyed",
"believes", "knows", "told", "asserted_publicly",
"rel", "voted", "nominated",
"commitment_status", "secret_exposed", "time",
"event_count", "npc_approached_player"]
type: str | None = None # event_count: event type
at_least: int | None = None # event_count
actor: str | None = None # actor id, "self", or
"$param"
target: str | None = None
item: str | None = None
location: str | None = None
secret: str | None = None
flag: StationFlagName | None = None
prop: PropositionPattern | None = None # believes / knows
who: Literal["actor", "majority", "all"] | None = None #
believes
dim: Literal["trust", "affinity", "fear"] | None = None
door: str | None = None # door_locked
charge: Charge | None = None # voted / nominated: which
nomination; voted also uses vote_yes
vote_yes: bool | None = None
commitment: str | None = None
op: Literal["==", "!=", ">=", "<=", ">", "<"] | None = None
value: float | int | str | bool | None = None # the token
"deadline" means World.deadline_t
in_: list[str] | None = Field(default=None, alias="in")
negated: bool = False # departed_with:
actor departed without the item
StationFlagName = Literal["lockdown", "martial_law", "radio_up",
"power", "outdoor_visibility", "project_leaked"]
class PropositionPattern(BaseModel): # a Proposition whose fields
may be omitted (match anything) or tokens
subject: str | None = None; predicate: str; object: str | None =
None
t_from: int | None = None; t_to: int | None = None; negated:
bool = False
min_confidence: float | None = None # believes: threshold,
default 0.5
```
Predicates added for demands and objectives:
`backed_successor_is(actor)`; `voted(actor, target, charge,
vote_yes)` and `nominated(actor, target, charge)` over the current
day's meetings; `told(actor, listener, prop)` over the told ledger
(`stay_silent` is `not told(debtor, any, prop about creditor's
secret)`); `door_locked(door)` (derived state); `destroyed(item)`;
`asserted_publicly(actor, prop)` for a station-audio assertion or
one made in a meeting.
```python
class AllNode(BaseModel): all: list["ConditionNode"]
class AnyNode(BaseModel): any: list["ConditionNode"]
class NotNode(BaseModel): not_: "ConditionNode" = Field(alias="not")
class CountNode(BaseModel): count: list["ConditionNode"]; at_least:
int
ConditionNode = PredicateNode | AllNode | AnyNode | NotNode |
CountNode
class ObjectiveState(BaseModel):
objective_id: ObjectiveId; bindings: dict[str, str]; priority:
float
status: Literal["open", "succeeded", "failed"];
resolved_by_event: EventId | None
self_aware: bool = True # False for a hidden directive
(unaware synthetic): not in the holder's view
```
Reserved tokens in id fields: `self` (the owning actor), `player`,
`player_location`, `commander`, and `$name` for a bound parameter.
In `value`, `deadline` means `World.deadline_t`. Literal clock times
for the landing are not allowed in content (a content test rejects
`value: 1080`), because a storm can move the deadline. All tokens
are resolved before evaluation.
`epistemics/conditions.py` has one function per predicate,
registered with `@register_predicate`, and `evaluate(node, ctx:
EvalContext) -> bool`. `EvalContext` holds the owning actor, the
bindings, and a `ConditionSource` (core protocol): **either**
`sim.truth_source.TruthSource` over the world and minds (truth:
objective resolution, commitments, deck triggers) **or** the
actor's `KnownWorld` (what the actor believes holds). One evaluator
serves both, so `agents` can evaluate reactive rules without
importing `sim` (docs/09 §2). An NPC's `KnowledgeView` carries its
objectives as `ObjectiveView(objective_id, text, priority,
believed_met)`, where `believed_met` is evaluated against its
`KnownWorld`, never against truth. An NPC learns that the sample was
destroyed only by perceiving it. Content load checks that every
predicate's required fields are present.
**When objectives resolve:**
- `fail_if` is checked every tick, and a hit fails the objective
for good. Put only irreversible things in `fail_if`: death, leaving
without something, a secret exposed. Detention and suspicion can be
reversed, so they belong in `condition`, not `fail_if`.
- A `decisive` objective succeeds the first tick its `condition`
holds, and that ends the run (docs/01 §3).
- Every other objective is resolved once, at run end: succeeded if
`condition` holds then, failed otherwise. Nothing is stored before
then; the player's objective card computes whether a condition
currently holds against the player's own `KnownWorld` when the view
is built (docs/08). "Be on the manifest" therefore cannot be won at
06:05 and kept after being struck at the boarding meeting.
Situational objectives the model may propose come from `content/
objectives/situational.yaml` (`protect(x)`, `expose(x)`,
`revenge_on(x)`, `escape`, `obtain(item)`, `clear_name`,
`win_over(x)`, `get_seat`, and the sample module's
`obsessed_with(item)`, which only the event deck deals). They may
bind only entities the character already knows.
## 16. Rolls and formulas
Every probability below is a `tuning.rolls` key (docs/09 §10). Rolls
use `Rolls.chance` with the stream named (docs/02 §7). `npc` means
the actor is not the player. Those terms are the Storyteller's
handicaps (docs/06 S4, S5).
| Roll | Probability | Stream |
|---|---|---|
| **Search** finds one item | `search_base (0.6) +
search_per_perceptiveness (0.3) × perceptiveness −
search_per_concealment (0.2) × concealment − (npc ?
npc_search_penalty (0.15) : 0)`, rolled once per (searcher, hidden
item). The result is kept in `World.searched` and reused until the
item's holder or concealment changes, so searching the same room
again cannot re-roll | contest |
| **Notice** a stealthy action (per observer) | `notice_base (0.5) +
notice_per_perceptiveness (0.4) × observer.perceptiveness −
notice_per_stealth (0.15) × actor.stealth − actor's `overlooked`
card bonus (0.1, else 0) + (npc actor ? npc_notice_bonus (0.1) : 0)`
| perception |
| **Trace** left by an action | the action's `trace.<id>` value `+
(npc ? npc_trace_bonus (0.15) : 0)` | contest |
| **Contest** A vs B | `0.5 + contest_per_point (0.1) × (score_a −
score_b)` | contest |
| `steal_from` | contest with `score_a = stealth`, `score_b =
round(3 × target.perceptiveness)` | contest |
| `incapacitate` | fails outright if the target is guarded.
Otherwise a contest of `combat + means_bonus` (sedative 2, blunt 1,
sidearm 3) against `combat`. Blunt or sidearm success becomes
`critical` with `critical_chance (0.3)` | contest |
| `pick_lock` | `pick_base (0.5) + pick_per_technical (0.15) ×
(technical + card bonus) − (isolation door ? isolation_pick_penalty
(0.3) : 0)`. Reyes's card gives +2 | contest |
| Lie tell shown to player (S5) | Insincere assertion: `npc_lie_tell
(0.35) × repeat_tell_factor (0.6) ^ n`, where n is how often this
NPC already told the player this lie. Sincere assertion:
`false_tell_base (0.05) + false_tell_per_stress (0.2) × stress`. In
person only. The tell attaches to the line it was rolled for |
perception |
| Remote lie detection | an NPC's contradiction check against the
player uses `perceptiveness × remote_detect_factor (0.7)` on
intercom or radio | perception |
**Lethal gates (D-18).** `kill` is legal only if all four pass:
1. **Means:** the actor holds an item tagged `lethal`.
2. **Motive:** the actor has an open objective that names the target
or needs the target out of the way, **or**
`rel(actor→target).affinity ≤ lethal.max_affinity (−0.6)`, **or**
`rel(actor→target).fear ≥ lethal.min_fear (0.7)` (the actor is
afraid of the target).
3. **Opportunity:** no free, conscious third party is in the room,
or the target is `restrained` or `incapacitated`.
4. **Trait:** `volatility ≥ lethal.min_volatility (0.6)`, or `stress
≥ lethal.min_stress (0.8)`, or `ambition ≥
lethal.ruthless_min_ambition (0.8)` and `empathy ≤
lethal.ruthless_max_empathy (0.3)`.
The number of `dead` plus `critical` actors must also be below
`lethal.max_deaths_per_run` (2). The player's own attacks check
means and opportunity only: motive and temperament are the player's
decision. A `kill` always succeeds once legal, unless the target is
guarded, a locked door intervenes in band 2, or the player's
reaction window changes it.
The number of `dead` plus `critical` actors must also be below
`lethal.max_deaths_per_run` (2). The player's own attacks check
means and opportunity only: motive and temperament are the player's
decision. A `kill` always succeeds once legal, unless the target is
guarded, a locked door intervenes in band 2, or the player's
reaction window changes it.
**Player warning (S6).** The `player_warned` check passes when the
player perceived **one** of these within the last
`storyteller.warning_valid_min` (120):
- a `speech.threaten` or `speech.accuse` from the attacker aimed at
the player (speech-act events, docs/03 §6);
- an `attacked` event by that attacker, against anyone;
- the attacker showing the means item after one of the two above.
The attack the window is being opened for never counts as its own
warning, and neither does a revalidation of it after
`call_for_help`.
or the player is currently `suspect` or `guilty` and the action is
`restrain` or `detain` (the verdict is the warning, and it lasts as
long as the status). Seeing someone carry their everyday sidearm, or
hearing them mention you, is not a warning. A perceived warning
raises a "THREAT" alert in the player's view (docs/08 §7).
It fails before `storyteller.no_attack_before_t` (600).
**Reaction window.** When an attack on the player passes `validate`
in band 5, the tick pauses (docs/02 §6) and appends this to
`World.pending_reactions`:
```python
class PendingReaction(BaseModel): # core/models.py
attack_proposal: Proposal
attacker: ActorId
action: Literal["kill", "incapacitate", "restrain", "detain"]
location: LocationId
flee_destinations: list[LocationId] # adjacent, and the
player believes the door is passable
responders: list[ActorId] = [] # filled by
call_for_help
```
A `restrained` player's window offers only `call_for_help` and
`plead`.
Because the window opens only after band 5 validation, a guard
placed in band 2 or the player's own move in band 3 has already
stopped the attack, and no window opens. If two attackers pass in
the same tick, both are queued. The player answers them in order,
and the second is revalidated after the first is resolved.
| Choice | Resolution |
|---|---|
| `flee` | Succeeds with `flee_base (0.75)`, minus
`flee_guarded_penalty` (0.25) if the attacker is guarding the exit.
On success the player moves and the attack fails |
| `resist` | Contest of player `combat + resist_bonus (2)` against
attacker `combat + means_bonus`. Success: the attack fails, and the
attacker is perceived with `attacked(attacker, player)` |
| `call_for_help` | `station_audio`. The attack is held one tick.
Every free NPC, other than the attacker and anyone with an attack
pending or on cooldown against the player, within
`rules.help_radius_hops` (1) whose affinity toward the player is at
least `rules.help_min_affinity` (−0.2), and whose `empathy +
affinity` is at least `rules.help_min_will` (0.4), is added to
`responders` and gets a reactive `move` to the player's location
next tick (band 3). When the attack is revalidated in band 5, a
responder in the room blocks it, as a guard would. For `kill`, a
responder in the room also fails the opportunity gate |
| `plead` | The player types one plea. A formula sets the attacker's
disposition, the disposition shapes the attacker's `talker` prompt,
and the model reads the plea and decides (below). If it relents, the
attack is aborted and `plead_success` from `relationship_rules.yaml`
applies (affinity toward the player up). Otherwise the attack
resolves normally |
**Plea disposition.**
```
p = plead.base (0.3)
+ plead.per_empathy (0.4) × attacker.empathy
+ plead.per_affinity (0.3) × rel(attacker→player).affinity
− plead.per_stress (0.2) × attacker.stress
+ plead.action_mod[action] # kill 0.1, incapacitate 0,
restrain −0.2, detain −0.3
p = clamp(p × plead.repeat_factor (0.5) ** n, 0, 1) # n =
earlier pleas to this attacker today
```
`p` becomes a word in the talker's `[TASK]`: `inclined to stop` (p
≥ `odds.medium_below`), `torn` (otherwise, down to
`odds.low_below`), or `set on it` (below). The prompt asks the model
to let the plea's words decide within that disposition, and the plea
profile's output adds `relent: bool` to `say` and `emotion` (docs/03
§6). The talker samples at its usual temperature, so the same plea
can land differently. A clever or personal plea can move a `torn`
attacker, and a `set on it` attacker rarely relents. The
`ReactionOption.odds` shown to the player for `plead` is the same
word. The decision is recorded like every LLM response, so replay is
exact.
**After any failed or aborted attack**, the attacker gets an
`AttackCooldown` on the player until `t +
lethal.attack_cooldown_min` (60). Every aggression def has the
`no_cooldown` check, so the same attacker cannot try again until it
expires. The attacker also gets an urgent strategic job whose
trigger describes what happened ("They begged you to stop, and you
stopped"). Without this, a pleaded attack would simply be
re-proposed next tick.
If the choice fails, the attack resolves as normal. A player `kill`
result ends the run with `you_died`. `incapacitate` makes the player
lose the time until it wears off: a time-lapse skip with the screen
dark, and the run continues. `detain` puts the player in isolation
(§7.3), and the run continues.
