# 01 — Game Design
## 1. Pillars
1. **They have lives without you.** NPCs pursue agendas, talk,
scheme and act whether or not the player is watching. The player is
one participant, not the protagonist.
2. **Information is power and it is never complete.** The player
sees fragments: a muted feed, a door log, a lie told with
confidence. Deduction, persuasion and leverage are the core skills.
3. **Words have consequences.** Every conversation produces
structured outcomes (claims believed, promises made, deals struck,
trust shifted). Talking is an action, not flavour.
4. **The station is a machine you partly control.** As Systems
Officer you hold real levers (cameras, doors, comms, logs), but
every lever leaves traces and can be taken from you.
5. **The reveal is the reward.** The debrief turns hidden causality
into a story the player wants to share.
## 2. Player fantasy and identity
You are the station's **Communications & Systems Officer**
(player-named; D-16). You sit at the hub of the station's
information: the camera wall, the access-control terminal, the
radio to the outside world. You have your own reason for being here,
dealt at the start of every run as **Sealed Orders**:
You are the station's **Communications & Systems Officer**
(player-named; D-16). You sit at the hub of the station's
information: the camera wall, the access-control terminal, the
radio to the outside world. You have your own reason for being here,
dealt at the start of every run as **Sealed Orders**:
- one **secret** (e.g., *you have been quietly reporting on the
Director to the sponsor*; *you erased 40 minutes of camera footage
last night to hide a personal matter, and that gap now looks very
suspicious*),
- one **core objective** with a deterministic win condition (e.g.,
*be aboard the relief aircraft with the sample*; *ensure Dr. Okafor
is blamed*; *keep your secret unexposed until 18:00*),
- optional **bonus objectives** (e.g., *learn the truth about the
anomaly*),
- your **seat on the aircraft**: the Sealed Orders say you are on
the manifest, and that seats can be struck (docs/04 §8).
The player is never told who the culprit is or what the anomaly
truly is. Some player secrets intersect the incident (the erased
footage), deliberately creating situations where the player is a
plausible suspect.
## 3. Run structure
| Game time | Beat |
|---|---|
| 05:50 | Cold open: CRT boots, Sealed Orders shown, station status.
|
| 06:00 | **Incident discovered** (scenario-seeded): the cold store
alarm log shows ERB-7 missing. Director calls a briefing. |
| 06:15 | **Morning briefing** (a meeting of `kind: briefing`, docs/
04 §7.2; group scene in Mess, rendered as a cinematic scene with all
present). Talk only: Vahl states the facts, people make statements
and first accusations, and the player may address the room. There
are no nominations or votes yet, so the first meeting the player
runs is one they or an NPC call later. Establishes cast, initial
accusations, the 18:00 deadline, and that the night's footage starts
being overwritten at 08:00, when the 00:00–02:00 reel goes (D-35). |
| 06:30 – 17:30 | **Open play.** Investigation, conversations,
scheming. Director event deck fires 3–5 environmental beats (storm,
power fluctuation, radio contact). |
| ~12:00 | Soft midpoint: Director (station leader) may call a
second meeting (NPC choice, not scripted; the director system nudges
if nothing has happened). |
| 17:30 | "Aircraft inbound" radio contact (unless comms sabotaged).
Final positioning, last accusations. |
| 18:00 | **Deadline.** Objectives evaluated. Who boards the
aircraft, who is detained, who holds the sample. |
| — | **Debrief.** |
**Early collapse** ends the run immediately and goes to debrief.
Triggers:
- The player is dead (`you_died`). Death uses the same gate as any
other actor (D-18): it is rare, and if the player can see it (they
are in the room, or watching that feed) the scene or feed shows it.
A scenario may stage a particular death as something the player only
finds afterwards.
- The player is dead (`you_died`). Death uses the same gate as any
other actor (D-18): it is rare, and if the player can see it (they
are in the room, or watching that feed) the scene or feed shows it.
A scenario may stage a particular death as something the player only
finds afterwards.
- A character's core objective marked `decisive` succeeds early
(`decisive_objective`; e.g., a successful escape on the snowcat with
the sample that the remaining crew cannot reverse).
- Fewer than `rules.min_free_npcs` (2) NPCs remain free and
functional (`station_collapse`).
- The player drives off in the snowcat (`player_departed`). Like
every snowcat escape it is legal only in act 3 (from 15:00, docs/04
§5.1), so it is a late gamble, not a way to skip the story.
Being detained or incapacitated does **not** end the run (D-32). A
detained player plays on from isolation (docs/04 §7.3).
Incapacitation skips time with the screen dark, then play resumes.
The deadline is **mutable by simulation events only**: a storm can
push the landing to 19:30 (event deck), and sabotaging the radio
means the aircraft cannot be contacted for landing clearance, which
turns 18:00 into "stranded overnight". That is a terminal outcome in
the prototype and is evaluated as such.
## 4. The action-costed clock
Time advances only when the player **commits** an action. Each
action has a time cost (multiple of 5 minutes). On commit:
1. The action is validated and scheduled.
2. The backend advances the world tick by tick (5 min each) until
the action completes, resolving NPC activity in between.
3. The client plays the resulting **observable** events as a short
"time-lapse" (the clock spins, feeds flicker, a log line appears).
Duration is about 1–3 s, skippable. If an observable event is
significant (an alarm, someone entering the room you're in, a
scream on audio) the time-lapse **interrupts** and the player
regains control mid-action. The remaining cost is refunded.
Conversations are special: each exchange (the player's message and
the reply) costs **5 minutes** of game time
(`rules.conversation_exchange_min`, D-34), and the ticks that time
pays for run quietly in the background between exchanges. The
station keeps moving while you talk, but what you would have seen is
held back until the conversation ends, then shown as a time-lapse.
Only an interrupt-worthy event (an alarm, a PA announcement,
someone calling you) breaks into the conversation (docs/08 §6). This
keeps conversations fluid. A six-exchange interrogation is half an
hour of station time, so talking is a real choice against searching
or watching.
**Pacing target.** 720 game-minutes must fit 30–45 real minutes, so
the game should average 16–24 game-minutes per real minute. The
text client (M2) logs this rate per session, and costs are tuned
against it before anything else.
**Waiting** is an explicit action: *Monitor feeds* (15/30/60 min)
advances time while the player watches up to 4 selected feeds and
sees everything observable on them.
## 5. Spaces
| Location | Player presence | Camera | Audio pickup | Notes |
|---|---|---|---|---|
| Control Room (hub) | Home base | CAM-01 | yes | Player's station.
All system terminals here. |
| Lab B | Visitable cinematic scene (polished) | CAM-04 | yes |
Sample prep lab; core evidence location. |
| Mess / Common | Visitable (briefing/meeting scene) | CAM-02 | yes
| Meetings happen here. |
| Corridor A (ring) | Transit only | CAM-03 | no | Connects
everything; door logs. |
| Cold Store | Visitable (simple scene) | CAM-05 (*offline at
start* — part of incident) | no | Where ERB-7 was. |
| Medbay | Visitable (simple scene) | CAM-06 | no | Scanner
(anomaly: synthetic). |
| Isolation (`loc:isolation`) | Off the Medbay; locked from outside
| none | no | Where the detained are held (docs/04 §7.3). |
| Director's Office | Restricted (Director key) | none | no (can be
bugged) | Safe, authorisation terminal. |
| Crew Quarters (×7 cabins) | Restricted per cabin | none | no |
Private, the classic hiding place. |
| Generator / Plant | Restricted (Engineering) | CAM-07 | no | Life
support, power. Sabotage target. |
| Garage / Snowcat bay | Visitable | CAM-08 | no | The only escape
vehicle. |
| Radio Mast Hut | Visitable (outdoor; off the Garage,
`rules.outdoor_move_min` 10 min each way) | none | no | Long-range
antenna; comms sabotage target. |
| Airstrip (`loc:airstrip`) | Outdoor; off the Garage, 10 min | none
| no | Where the aircraft lands. Whoever is here, free, seated and
not `guilty` when the deadline tick runs is aboard. |
For the prototype, **only Control Room and Lab B are fully
art-polished**. Mess, Cold Store, Medbay and Garage get simple
fixed-camera scenes. Everything has a low-res camera-feed
representation (see docs/07).
**Travel** between adjacent locations costs 5 min, or 10 min when
either end is outdoors. Leaving the Control Room means the player
**cannot watch feeds** (they can still use a handheld radio for
intercom calls). That is the core tension: investigate in person, or
watch from the hub.
## 6. Player verbs
All verbs are **affordances** served by the backend for the player's
current context. The client renders them; it never computes
availability.
### 6.1 From the Control Room
| Verb | Cost | Effect / notes |
|---|---|---|
| View feed (switch camera) | 0 | Shows current state of that
location (who is there, what they do). Audio only where pickups
exist. |
| Monitor feeds | 15/30/60 | Advance time watching ≤4 feeds; all
observable events on them are perceived. |
| Review recording | 10 per 30 min of footage | Recordings are kept
6 h, and each reel shows when it will be overwritten (D-35). Can be
**erased** by anyone with systems access (including the player) and
erasures are logged unless the actor also has admin rights. |
| Read access logs | 5 | Door/keycard log for a time window. Logs
can be forged by someone with the admin password, which leaves an
audit trace that Security or the Director may find (docs/04 §5.2). |
| Read dossiers | 0 | Personnel records: public identity only, plus
the player's own notes. |
| Intercom call (NPC) | conversation | Remote conversation; NPC may
decline or not answer. |
| Terminal message | 5 to write | Async; NPC reads it when they next
use a terminal or radio; replies arrive as events. |
| PA broadcast | 5 | Public statement; everyone hears it (creates
assertions to all). |
| Door control | 5 | Lock/unlock doors that are not `restricted`
(isolation and the cold store need their own access tag). Lockdown
is a commander power. Logged. |
| Camera control | 5 | Disable/enable a camera. Logged. Visible on
others' terminals as "CAM-0X OFFLINE". |
| Radio (outside) | 10 | Contact relief aircraft / HQ. Gating the
outside world is the player's unique power, and NPCs will try to
obtain or neutralise it. |
| Bug a room | 15 (requires spare mic item) | Adds audio pickup to a
location. Can be found. |
### 6.2 In person (any location)
| Verb | Cost | Notes |
|---|---|---|
| Move to location | 5 per hop, 10 when either end is outdoors |
Visible on cameras/logs. |
| Search location | 20 | Reveals hidden/unnoticed items according to
search skill + item concealment. |
| Inspect object | 5 | Produces observations; may require skill
(e.g., medical) for some implications. |
| Take / Plant / Hide object | 5 | Planting = moving an item you
possess into a location/container. You can only plant what you have.
|
| Talk (in person) | conversation | Face-to-face; NPC body language
(expression states) is visible, unlike intercom. |
| Call a meeting | 10 | All free characters are asked to come to the
Mess. Free NPCs come unless they are busy with something dramatic
(docs/04 §7.2). Opens a group scene. |
### 6.3 Conversational acts (free text, interpreted)
The player types anything. The backend interprets each message into
**speech acts** (docs/03 §6): `assert(claim)`, `ask(question)`,
`request(task)`, `offer(deal)`, `promise(commitment)`,
`threaten(consequence)`, `accuse(target, claim)`, `reveal(secret)`,
`lie` (the system knows it's a lie because it compares the claim
with the player's knowledge view; NPCs don't), `small_talk`. Each
act has simulation effects. Delegation is a `request` that the NPC
may accept, refuse, negotiate or accept-and-betray.
### 6.4 Group scenes (briefing, meetings)
Meetings use the Blood on the Clocktower procedure in docs/04 §7.2.
Everyone present, the player included, may nominate once (charge:
`suspect`, `guilty`, `clear`, `no_confidence`, `strike_seat`). The
nominee defends, anyone may present evidence, and the room votes. A
nomination passes with yes votes from at least half of the **voting
crew** (everyone not dead, departed, detained or incapacitated,
present or not, rounded up) and more than any earlier passed
nomination. Only one result resolves per meeting. The commander can
veto once per run, at a cost in trust from everyone present. Between
nominations the player can address the room or one person in free
text.
An hour before the landing (17:00 unless a storm moved it) the
Storyteller always calls the boarding meeting, where the manifest is
read and seats can be struck.
## 7. Authority, access and consequences
- **Access levels**: `crew`, `science`, `engineering`, `medical`,
`security`, `systems` (player), `cold_store` (player and science
staff, D-49). Doors, terminals and actions check access.
- **Authority**: the commander (Vahl at start;
`CommandState.commander`, not an access tag) can order, lock down,
change access, and edit the six-seat manifest. It transfers through
`assume_command` when the commander is out of action, or when
security or a passed no-confidence vote has backed a successor
(docs/04 §9). That is how coups happen mechanically.
- **Audit trail**: system actions are logged. Security and Command
can audit logs. Abusing systems access is powerful and risky. The
audit log is a first-class source of evidence *against the player*.
- **Suspicion** has two layers. The **official track** (`clear` /
`suspect` / `guilty`) is public, on the security board, and has
hard effects: suspects can be searched and detained, the guilty
cannot board. **Private suspicion** is each NPC's beliefs, which the
client never shows; the player reads it only from behaviour and
words.
- **Abilities**: every character, the player included, has a small
card of powers, some limited to one or two uses (docs/04 §4).
Confessing your own secret can unlock a reveal power.
## 8. Win conditions & outcomes
Every character (player included) has one core objective and 0–2
secondary objectives, each with a deterministic condition (docs/04
§15). At the end:
- Each objective is **Succeeded** or **Failed**. Decisive
objectives resolve the moment they succeed; all others are judged at
run end (docs/04 §15).
- There is no single winner. The debrief ranks nobody; it shows who
got what they wanted.
- The player's result screen shows their objectives plus a
**"Station Outcome"** headline (e.g., *"ERB-7 left Erebus in Dr.
Brandt's luggage. Quinlan was detained for a theft she didn't
commit."*).
## 9. Onboarding
The first run uses a **fixed seed** with a gentler configuration (a
less devious cast assignment, the synthetic anomaly, a clear
evidence trail) and diegetic hints. From the second run onwards,
seeds are random.
Teaching happens in-fiction, one system at a time:
- The **training binder** on the desk explains the terminals, and
its last page explains the station's security board (suspicion
track, manifest, how meetings and votes work).
- The **Sealed Orders** state your secret, your objective, your
seat on the aircraft, and that leverage is proof of someone's
secret.
- The 06:15 briefing is talk only (§3). The first vote happens at a
meeting someone calls later, by which time the player has read the
binder.
- On the tutorial seed, one NPC opens a conversation with the
player before 09:00 with a simple deal, which shows favours and
requests in action.
## 10. Feel targets (for tuning, measured in evals)
- At least one **player-witnessable surprise** by 25 minutes of
real time (an event the player did not cause, and that changes their
plan).
- The player has something meaningful to do at every decision point:
never fewer than 3 non-trivial affordances.
- No stretch longer than **45 game-minutes** without an observable
NPC-originated event reaching the player (feeds, logs, messages,
visits).
- At least one NPC reaches out to the player with an agenda (deal,
warning, manipulation) unprompted per run.
- The player is never killed or detained without a warning they
could have perceived, and always gets a reaction window (docs/06
S6).
- The player always has a live objective to pursue (docs/06 S10).
