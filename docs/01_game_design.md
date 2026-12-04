# 01 — Game Design
## 1. Pillars
1. **They have lives without you.** NPCs pursue agendasᚺ talkᚺ
scheme and act whether or not the player is watching. The player is
one participantᚺ not the protagonist.
2. **Information is power and it is never complete.** The player
sees fragmentsᚹ a muted feedᚺ a door logᚺ a lie told with
confidence. Deductionᚺ persuasion and leverage are the core skills.
3. **Words have consequences.** Every conversation produces
structured outcomes (claims believedᚺ promises madeᚺ deals struckᚺ
trust shifted). Talking is an actionᚺ not flavour.
4. **The station is a machine you partly control.** As Systems
Officer you hold real levers (camerasᚺ doorsᚺ commsᚺ logs)ᚺ but
every lever leaves traces and can be taken from you.
5. **The reveal is the reward.** The debrief turns hidden causality
into a story the player wants to share.
## 2. Player fantasy and identity
You are the station's **Communications & Systems Officer**
(playerᚠnamed; Dᚠ16). You sit at the hub of the station's
informationᚹ the camera wallᚺ the accessᚠcontrol terminalᚺ the
radio to the outside world. You have your own reason for being hereᚺ
dealt at the start of every run as **Sealed Orders**ᚹ
You are the station's **Communications & Systems Officer**
(playerᚠnamed; Dᚠ16). You sit at the hub of the station's
informationᚹ the camera wallᚺ the accessᚠcontrol terminalᚺ the
radio to the outside world. You have your own reason for being hereᚺ
dealt at the start of every run as **Sealed Orders**ᚹ
ᚠ one **secret** (e.g.ᚺ *you have been quietly reporting on the
Director to the sponsor*; *you erased 40 minutes of camera footage
last night to hide a personal matterᚺ and that gap now looks very
suspicious*)ᚺ
ᚠ one **core objective** with a deterministic win condition (e.g.ᚺ
*be aboard the relief aircraft with the sample*; *ensure Dr. Okafor
is blamed*; *keep your secret unexposed until 18ᚹ00*)ᚺ
ᚠ optional **bonus objectives** (e.g.ᚺ *learn the truth about the
anomaly*)ᚺ
ᚠ your **seat on the aircraft**ᚹ the Sealed Orders say you are on
the manifestᚺ and that seats can be struck (docs/04 §8).
The player is never told who the culprit is or what the anomaly
truly is. Some player secrets intersect the incident (the erased
footage)ᚺ deliberately creating situations where the player is a
plausible suspect.
## 3. Run structure
| Game time | Beat |
|ᚠᚠᚠ|ᚠᚠᚠ|
| 05ᚹ50 | Cold openᚹ CRT bootsᚺ Sealed Orders shownᚺ station status.
|
| 06ᚹ00 | **Incident discovered** (scenarioᚠseeded)ᚹ the cold store
alarm log shows ERBᚠ7 missing. Director calls a briefing. |
| 06ᚹ15 | **Morning briefing** (a meeting of `kindᚹ briefing`ᚺ docs/
04 §7.2; group scene in Messᚺ rendered as a cinematic scene with all
present). Talk onlyᚹ Vahl states the factsᚺ people make statements
and first accusationsᚺ and the player may address the room. There
are no nominations or votes yetᚺ so the first meeting the player
runs is one they or an NPC call later. Establishes castᚺ initial
accusationsᚺ the 18ᚹ00 deadlineᚺ and that the night's footage starts
being overwritten at 08ᚹ00ᚺ when the 00ᚹ00–02ᚹ00 reel goes (Dᚠ35). |
| 06ᚹ30 – 17ᚹ30 | **Open play.** Investigationᚺ conversationsᚺ
scheming. Director event deck fires 3–5 environmental beats (stormᚺ
power fluctuationᚺ radio contact). |
| ~12ᚹ00 | Soft midpointᚹ Director (station leader) may call a
second meeting (NPC choiceᚺ not scripted; the director system nudges
if nothing has happened). |
| 17ᚹ30 | ᛒAircraft inboundᛒ radio contact (unless comms sabotaged).
Final positioningᚺ last accusations. |
| 18ᚹ00 | **Deadline.** Objectives evaluated. Who boards the
aircraftᚺ who is detainedᚺ who holds the sample. |
| — | **Debrief.** |
**Early collapse** ends the run immediately and goes to debrief.
Triggersᚹ
ᚠ The player is dead (`you_died`). Death uses the same gate as any
other actor (Dᚠ18)ᚹ it is rareᚺ and if the player can see it (they
are in the roomᚺ or watching that feed) the scene or feed shows it.
A scenario may stage a particular death as something the player only
finds afterwards.
ᚠ The player is dead (`you_died`). Death uses the same gate as any
other actor (Dᚠ18)ᚹ it is rareᚺ and if the player can see it (they
are in the roomᚺ or watching that feed) the scene or feed shows it.
A scenario may stage a particular death as something the player only
finds afterwards.
ᚠ A character's core objective marked `decisive` succeeds early
(`decisive_objective`; e.g.ᚺ a successful escape on the snowcat with
the sample that the remaining crew cannot reverse).
ᚠ Fewer than `rules.min_free_npcs` (2) NPCs remain free and
functional (`station_collapse`).
ᚠ The player drives off in the snowcat (`player_departed`). Like
every snowcat escape it is legal only in act 3 (from 15ᚹ00ᚺ docs/04
§5.1)ᚺ so it is a late gambleᚺ not a way to skip the story.
Being detained or incapacitated does **not** end the run (Dᚠ32). A
detained player plays on from isolation (docs/04 §7.3).
Incapacitation skips time with the screen darkᚺ then play resumes.
The deadline is **mutable by simulation events only**ᚹ a storm can
push the landing to 19ᚹ30 (event deck)ᚺ and sabotaging the radio
means the aircraft cannot be contacted for landing clearanceᚺ which
turns 18ᚹ00 into ᛒstranded overnightᛒ. That is a terminal outcome in
the prototype and is evaluated as such.
## 4. The actionᚠcosted clock
Time advances only when the player **commits** an action. Each
action has a time cost (multiple of 5 minutes). On commitᚹ
1. The action is validated and scheduled.
2. The backend advances the world tick by tick (5 min each) until
the action completesᚺ resolving NPC activity in between.
3. The client plays the resulting **observable** events as a short
ᛒtimeᚠlapseᛒ (the clock spinsᚺ feeds flickerᚺ a log line appears).
Duration is about 1–3 sᚺ skippable. If an observable event is
significant (an alarmᚺ someone entering the room you're inᚺ a
scream on audio) the timeᚠlapse **interrupts** and the player
regains control midᚠaction. The remaining cost is refunded.
Conversations are specialᚹ each exchange (the player's message and
the reply) costs **5 minutes** of game time
(`rules.conversation_exchange_min`ᚺ Dᚠ34)ᚺ and the ticks that time
pays for run quietly in the background between exchanges. The
station keeps moving while you talkᚺ but what you would have seen is
held back until the conversation endsᚺ then shown as a timeᚠlapse.
Only an interruptᚠworthy event (an alarmᚺ a PA announcementᚺ
someone calling you) breaks into the conversation (docs/08 §6). This
keeps conversations fluid. A sixᚠexchange interrogation is half an
hour of station timeᚺ so talking is a real choice against searching
or watching.
**Pacing target.** 720 gameᚠminutes must fit 30–45 real minutesᚺ so
the game should average 16–24 gameᚠminutes per real minute. The
text client (M2) logs this rate per sessionᚺ and costs are tuned
against it before anything else.
**Waiting** is an explicit actionᚹ *Monitor feeds* (15/30/60 min)
advances time while the player watches up to 4 selected feeds and
sees everything observable on them.
## 5. Spaces
| Location | Player presence | Camera | Audio pickup | Notes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Control Room (hub) | Home base | CAMᚠ01 | yes | Player's station.
All system terminals here. |
| Lab B | Visitable cinematic scene (polished) | CAMᚠ04 | yes |
Sample prep lab; core evidence location. |
| Mess / Common | Visitable (briefing/meeting scene) | CAMᚠ02 | yes
| Meetings happen here. |
| Corridor A (ring) | Transit only | CAMᚠ03 | no | Connects
everything; door logs. |
| Cold Store | Visitable (simple scene) | CAMᚠ05 (*offline at
start* — part of incident) | no | Where ERBᚠ7 was. |
| Medbay | Visitable (simple scene) | CAMᚠ06 | no | Scanner
(anomalyᚹ synthetic). |
| Isolation (`locᚹisolation`) | Off the Medbay; locked from outside
| none | no | Where the detained are held (docs/04 §7.3). |
| Director's Office | Restricted (Director key) | none | no (can be
bugged) | Safeᚺ authorisation terminal. |
| Crew Quarters (×7 cabins) | Restricted per cabin | none | no |
Privateᚺ the classic hiding place. |
| Generator / Plant | Restricted (Engineering) | CAMᚠ07 | no | Life
supportᚺ power. Sabotage target. |
| Garage / Snowcat bay | Visitable | CAMᚠ08 | no | The only escape
vehicle. |
| Radio Mast Hut | Visitable (outdoor; off the Garageᚺ
`rules.outdoor_move_min` 10 min each way) | none | no | Longᚠrange
antenna; comms sabotage target. |
| Airstrip (`locᚹairstrip`) | Outdoor; off the Garageᚺ 10 min | none
| no | Where the aircraft lands. Whoever is hereᚺ freeᚺ seated and
not `guilty` when the deadline tick runs is aboard. |
For the prototypeᚺ **only Control Room and Lab B are fully
artᚠpolished**. Messᚺ Cold Storeᚺ Medbay and Garage get simple
fixedᚠcamera scenes. Everything has a lowᚠres cameraᚠfeed
representation (see docs/07).
**Travel** between adjacent locations costs 5 minᚺ or 10 min when
either end is outdoors. Leaving the Control Room means the player
**cannot watch feeds** (they can still use a handheld radio for
intercom calls). That is the core tensionᚹ investigate in personᚺ or
watch from the hub.
## 6. Player verbs
All verbs are **affordances** served by the backend for the player's
current context. The client renders them; it never computes
availability.
### 6.1 From the Control Room
| Verb | Cost | Effect / notes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| View feed (switch camera) | 0 | Shows current state of that
location (who is thereᚺ what they do). Audio only where pickups
exist. |
| Monitor feeds | 15/30/60 | Advance time watching ≤4 feeds; all
observable events on them are perceived. |
| Review recording | 10 per 30 min of footage | Recordings are kept
6 hᚺ and each reel shows when it will be overwritten (Dᚠ35). Can be
**erased** by anyone with systems access (including the player) and
erasures are logged unless the actor also has admin rights. |
| Read access logs | 5 | Door/keycard log for a time window. Logs
can be forged by someone with the admin passwordᚺ which leaves an
audit trace that Security or the Director may find (docs/04 §5.2). |
| Read dossiers | 0 | Personnel recordsᚹ public identity onlyᚺ plus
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
others' terminals as ᛒCAMᚠ0X OFFLINEᛒ. |
| Radio (outside) | 10 | Contact relief aircraft / HQ. Gating the
outside world is the player's unique powerᚺ and NPCs will try to
obtain or neutralise it. |
| Bug a room | 15 (requires spare mic item) | Adds audio pickup to a
location. Can be found. |
### 6.2 In person (any location)
| Verb | Cost | Notes |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Move to location | 5 per hopᚺ 10 when either end is outdoors |
Visible on cameras/logs. |
| Search location | 20 | Reveals hidden/unnoticed items according to
search skill + item concealment. |
| Inspect object | 5 | Produces observations; may require skill
(e.g.ᚺ medical) for some implications. |
| Take / Plant / Hide object | 5 | Planting = moving an item you
possess into a location/container. You can only plant what you have.
|
| Talk (in person) | conversation | Faceᚠtoᚠface; NPC body language
(expression states) is visibleᚺ unlike intercom. |
| Call a meeting | 10 | All free characters are asked to come to the
Mess. Free NPCs come unless they are busy with something dramatic
(docs/04 §7.2). Opens a group scene. |
### 6.3 Conversational acts (free textᚺ interpreted)
The player types anything. The backend interprets each message into
**speech acts** (docs/03 §6)ᚹ `assert(claim)`ᚺ `ask(question)`ᚺ
`request(task)`ᚺ `offer(deal)`ᚺ `promise(commitment)`ᚺ
`threaten(consequence)`ᚺ `accuse(targetᚺ claim)`ᚺ `reveal(secret)`ᚺ
`lie` (the system knows it's a lie because it compares the claim
with the player's knowledge view; NPCs don't)ᚺ `small_talk`. Each
act has simulation effects. Delegation is a `request` that the NPC
may acceptᚺ refuseᚺ negotiate or acceptᚠandᚠbetray.
### 6.4 Group scenes (briefingᚺ meetings)
Meetings use the Blood on the Clocktower procedure in docs/04 §7.2.
Everyone presentᚺ the player includedᚺ may nominate once (chargeᚹ
`suspect`ᚺ `guilty`ᚺ `clear`ᚺ `no_confidence`ᚺ `strike_seat`). The
nominee defendsᚺ anyone may present evidenceᚺ and the room votes. A
nomination passes with yes votes from at least half of the **voting
crew** (everyone not deadᚺ departedᚺ detained or incapacitatedᚺ
present or notᚺ rounded up) and more than any earlier passed
nomination. Only one result resolves per meeting. The commander can
veto once per runᚺ at a cost in trust from everyone present. Between
nominations the player can address the room or one person in free
text.
An hour before the landing (17ᚹ00 unless a storm moved it) the
Storyteller always calls the boarding meetingᚺ where the manifest is
read and seats can be struck.
## 7. Authorityᚺ access and consequences
ᚠ **Access levels**ᚹ `crew`ᚺ `science`ᚺ `engineering`ᚺ `medical`ᚺ
`security`ᚺ `systems` (player)ᚺ `cold_store` (player and science
staffᚺ Dᚠ49). Doorsᚺ terminals and actions check access.
ᚠ **Authority**ᚹ the commander (Vahl at start;
`CommandState.commander`ᚺ not an access tag) can orderᚺ lock downᚺ
change accessᚺ and edit the sixᚠseat manifest. It transfers through
`assume_command` when the commander is out of actionᚺ or when
security or a passed noᚠconfidence vote has backed a successor
(docs/04 §9). That is how coups happen mechanically.
ᚠ **Audit trail**ᚹ system actions are logged. Security and Command
can audit logs. Abusing systems access is powerful and risky. The
audit log is a firstᚠclass source of evidence *against the player*.
ᚠ **Suspicion** has two layers. The **official track** (`clear` /
`suspect` / `guilty`) is publicᚺ on the security boardᚺ and has
hard effectsᚹ suspects can be searched and detainedᚺ the guilty
cannot board. **Private suspicion** is each NPC's beliefsᚺ which the
client never shows; the player reads it only from behaviour and
words.
ᚠ **Abilities**ᚹ every characterᚺ the player includedᚺ has a small
card of powersᚺ some limited to one or two uses (docs/04 §4).
Confessing your own secret can unlock a reveal power.
## 8. Win conditions & outcomes
Every character (player included) has one core objective and 0–2
secondary objectivesᚺ each with a deterministic condition (docs/04
§15). At the endᚹ
ᚠ Each objective is **Succeeded** or **Failed**. Decisive
objectives resolve the moment they succeed; all others are judged at
run end (docs/04 §15).
ᚠ There is no single winner. The debrief ranks nobody; it shows who
got what they wanted.
ᚠ The player's result screen shows their objectives plus a
**ᛒStation Outcomeᛒ** headline (e.g.ᚺ *ᛒERBᚠ7 left Erebus in Dr.
Brandt's luggage. Quinlan was detained for a theft she didn't
commit.ᛒ*).
## 9. Onboarding
The first run uses a **fixed seed** with a gentler configuration (a
less devious cast assignmentᚺ the synthetic anomalyᚺ a clear
evidence trail) and diegetic hints. From the second run onwardsᚺ
seeds are random.
Teaching happens inᚠfictionᚺ one system at a timeᚹ
ᚠ The **training binder** on the desk explains the terminalsᚺ and
its last page explains the station's security board (suspicion
trackᚺ manifestᚺ how meetings and votes work).
ᚠ The **Sealed Orders** state your secretᚺ your objectiveᚺ your
seat on the aircraftᚺ and that leverage is proof of someone's
secret.
ᚠ The 06ᚹ15 briefing is talk only (§3). The first vote happens at a
meeting someone calls laterᚺ by which time the player has read the
binder.
ᚠ On the tutorial seedᚺ one NPC opens a conversation with the
player before 09ᚹ00 with a simple dealᚺ which shows favours and
requests in action.
## 10. Feel targets (for tuningᚺ measured in evals)
ᚠ At least one **playerᚠwitnessable surprise** by 25 minutes of
real time (an event the player did not causeᚺ and that changes their
plan).
ᚠ The player has something meaningful to do at every decision pointᚹ
never fewer than 3 nonᚠtrivial affordances.
ᚠ No stretch longer than **45 gameᚠminutes** without an observable
NPCᚠoriginated event reaching the player (feedsᚺ logsᚺ messagesᚺ
visits).
ᚠ At least one NPC reaches out to the player with an agenda (dealᚺ
warningᚺ manipulation) unprompted per run.
ᚠ The player is never killed or detained without a warning they
could have perceivedᚺ and always gets a reaction window (docs/06
S6).
ᚠ The player always has a live objective to pursue (docs/06 S10).
