# 07 — Unity Client
The client is a **presentation layer and an input device**. It holds
a mirror of the `PlayerView`ᚺ renders it beautifully and sends
player intents to the backend. It contains no game rules.
## 1. Stack
| Concern | Choice |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Engine | Unity 6 LTS (6000.x)ᚺ **URP** |
| Cameras | Cinemachine 3 (fixed shotsᚺ look targetsᚺ blends) |
| UI | **UI Toolkit** for terminal ᛒappsᛒ rendered into
RenderTextures on inᚠworld CRTs; UI Toolkit screenᚠspace for
overlays (conversationᚺ menus) |
| Input | Input System (mouse + keyboard; controller later) |
| Cinematics | Timeline for briefing introᚺ scene transitions |
| Content loading | Addressables (location scenesᚺ portraitsᚺ feed
stages) |
| Networking | `System.Net.Http.HttpClient` +
`System.Net.WebSockets.ClientWebSocket` (desktop standalone) |
| JSON | Newtonsoft Json (com.unity.nuget.newtonsoftᚠjson) with
generated DTOs |
| Audio | Unity Audio + AudioMixer for prototype (FMOD optional
later) |
| Platforms | Windows (primary)ᚺ Linuxᚺ macOS (Metal llama.cpp) |
C# code follows docs/11 §12.
## 2. Assembly layout
```
Assets/HiddenAgenda/
Core/ HA.Core — Generated DTOs (from /schemas)ᚺ
PlayerViewStoreᚺ idsᚺ time formatting
Net/ HA.Net — BackendProcessᚺ BackendClient
(HTTP)ᚺ EventStream (WS)ᚺ MainThreadDispatcher
Presentation/ HA.Presentation— ControlRoomᚺ FeedRigᚺ
LocationScenesᚺ TimeLapseᚺ CharacterStandIns
UI/ HA.UI — Terminal OS + appsᚺ
ConversationViewᚺ Dossierᚺ EvidenceBoardᚺ Debrief
Audio/ HA.Audio — Ambienceᚺ radio FXᚺ
IVoiceProvider seam
Audio/ HA.Audio — Ambienceᚺ radio FXᚺ
IVoiceProvider seam
Editor/ HA.Editor — Content crossᚠcheck toolᚺ DTO
codegen menuᚺ feedᚠstage spot validator
Dev/ HA.Dev — God view overlay (compiled only
with HA_DEV)
```
## 3. Scene structure
```
Boot → launch backend sidecarᚺ health checkᚺ verify the
packaged model → MainMenu (or a fatal install fault)
MainMenu → New run (seed optional)ᚺ Continueᚺ Settings
(effects intensityᚺ text speedᚺ model)
Station (persistent while in a run)
├─ ControlRoom (3Dᚺ polishedᚺ the hub)
├─ FeedStages (additiveᚺ one per location; rendered only
when a feed is visible)
└─ LocationScene_* (additiveᚺ loaded on visitᚹ LabB ᚲpolishedᚷᚺ
Messᚺ ColdStoreᚺ Medbayᚺ Garage)
Debrief → classified report on CRTᚺ share card export
```
## 4. Client state & data flow
```
Backend ──WS /v1/runs/ᚦidᚱ/stream (seq)──► EventStream ──►
MainThreadDispatcher ──► PlayerViewStore.Apply(delta)
│ (C# events per slice)
┌───────────────────────────────┬───────────────────────────┼───────
────────────────┐
FeedRig TerminalApps
ConversationView TimeLapse
Player input ──► Command ᚦ client_cmd_idᚺ affordance_idᚺ params ᚱ
──► POST /v1/runs/ᚦidᚱ/actions ──► 202 ᚦ action_idᚺ
cost_min ᚱ ──► events follow
```
Field namesᚺ error codes and the truth firewall are in docs/08. The
client mirrors `PlayerView` and never interprets a rejection as
permission to change the world.
ᚠ `PlayerViewStore` is a single reducerᚠstyle store. Slices match
`PlayerView` (docs/08 §7)ᚹ `mode`ᚺ `clock`ᚺ `me`ᚺ `stationRecord`ᚺ
`reaction`ᚺ `feeds`ᚺ `occupancy`ᚺ `logsRead`ᚺ `messages`ᚺ
`dossiers`ᚺ `evidence`ᚺ `testimony`ᚺ `journal`ᚺ `overheard`ᚺ
`radioLog`ᚺ `signalLog`ᚺ `reels`ᚺ `affordances`ᚺ `conversation`ᚺ
`meeting`ᚺ `alerts`ᚺ `notes`. `Apply(ViewDelta)` copies each
nonᚠnull patch field over its sliceᚺ appends the entries in
`append`ᚺ nulls the slices in `cleared`ᚺ and raises one C# event
per changed slice.
ᚠ Affordance params render from `ParamSpec`ᚹ `id` and `choice` as a
picker over `options`ᚺ `id_list` as multiᚠselectᚺ `int` as a
stepperᚺ `bool` as a toggleᚺ `text` as an input with `max_length`ᚺ
and `demand` as a twoᚠstep picker (what kind of demandᚺ then its
target or item).
ᚠ Every WS message has a monotonically increasing `seq`ᚺ whatever
its type. On reconnect or gapᚹ `GET /v1/runs/ᚦidᚱ/view?since=seq`
and replay the returned envelopesᚺ or apply the full snapshot.
ᚠ **Affordances drive UI.** Buttonsᚺ hotspots and verbs come from
`affordances` slices. If it's not in the listᚺ it isn't clickable. A
hotspot in a scene binds by `target_id` to an affordance.
## 5. Major presentation systems
### 5.1 Control room (hub)
ᚠ A seated firstᚠperson view. The mouse moves the head slightly
(parallax)ᚺ and clicking a **look target** blends to a Cinemachine
shotᚹ *Monitor Wall* (8 feeds + 1 large)ᚺ *Terminal*ᚺ *Radio Desk*ᚺ
*Evidence Board*ᚺ *Door* (leave).
ᚠ The terminal runs **HTAS/OS**ᚺ a fake OS built with UI Toolkitᚺ
rendered to a RenderTexture on the CRT mesh. Pointer input is mapped
through a raycast to the mesh UVᚺ then to panel coordinates
(`PanelSettings` with a target texture plus a custom
screenᚠtoᚠpanel function).
ᚠ Appsᚹ `CAMNET` (feedsᚺ recordings with each reel's overwrite
countdown from `reels`ᚺ camera control)ᚺ `ACCESS` (door controlᚺ
logsᚺ lockdown)ᚺ `PERSONNEL` (dossiersᚺ plus each person's
`testimony`)ᚺ `COMMS` (intercomᚺ messagesᚺ PAᚺ radio log)ᚺ `SIGINT`
(signal module onlyᚺ from `signal_log`)ᚺ `NOTES` (player notesᚺ
free textᚺ local only)ᚺ `EVIDENCE` (catalogue of collected items/
records)ᚺ `STATEMENTS` (the `testimony` sliceᚹ filter by speaker or
by who/what a claim is aboutᚺ and show two accounts of the same time
window side by side)ᚺ `JOURNAL` (the `journal` sliceᚹ what you sawᚺ
by time).
ᚠ **Evidence Board**ᚹ a physical corkboard. Collected evidence
(photos printed from feedsᚺ log printoutsᚺ items) and pinned
testimony cards appear as cards. The player can draw string between
cards and portraits. These are **player annotations only**ᚺ stored
clientᚠside and in the backend notes for the debrief (ᛒYour theory
vs the truthᛒ).
### 5.2 Feed rig (camera feeds)
ᚠ Each location has a **FeedStage**ᚹ a lowᚠdetail blockout of the
room with named **spot** transforms (`spotᚹlab_b.bench`ᚺ
`spotᚹlab_b.freezer`ᚺ …) whose ids match `content/scenarios/erebus/
locations.yaml`. The editor tool validates the match.
ᚠ Characters appear as **standᚠins**ᚹ lowᚠpoly mannequins with a
distinct silhouette and colour per character (Vahl's long coatᚺ
Quinlan's capᚺ …)ᚺ and an animation setᚹ idleᚺ walkᚺ talkᚺ gestureᚺ
sitᚺ workᚺ searchᚺ carryᚺ struggleᚺ lie_downᚺ die. `die` plays only
for a `kill` the player is perceiving (Dᚠ18). An aftermath death is
a body on `lie_down` found by searchᚺ with no played anim.
ᚠ Each visible feed has a camera rendering at **320×240** to a
RenderTextureᚺ then through the **CRT/VHS material** (scanlinesᚺ
noiseᚺ tracking rollᚺ chromatic fringeᚺ vignetteᚺ burnedᚠin
timestamp `CAMᚠ04 LAB B 08ᚹ35`). Invisible feeds don't render.
ᚠ Movement between spots during timeᚠlapse is interpolated from the
event stream (`occupancy` deltas with spot ids).
ᚠ Audio rooms show a **VU meter** and a subtitle strip. If the
player listens liveᚺ the conversation's lazily rendered prose
streams in as `overheard.line` events.
ᚠ An offline camera shows ᛒNO SIGNALᛒ plus a static loop. Feed gaps
are themselves information.
### 5.3 Location scenes (inᚠperson)
ᚠ Fixed cinematic shots (2–4 per location) with Cinemachine blends.
Hotspots (itemsᚺ containersᚺ peopleᚺ exits) are highlighted on
hover with a subtle scanᚠline outline.
ᚠ Characters in sceneᚹ the same standᚠin rigs at higher detail
(prototype)ᚺ **or** portrait cutᚠins when talking. Inᚠperson
conversation uses the portrait conversation view (5.4) with the
scene blurred behind.
ᚠ Lab B is the polished showcaseᚹ brutalist concreteᚺ fluorescent
tubes (one flickering)ᚺ amber task lampsᚺ frost on the freezerᚺ
warning stencils.
### 5.4 Conversation view
ᚠ Leftᚹ **portrait** (2Dᚺ 6 expressionsᚹ neutralᚺ smileᚺ frownᚺ
fearᚺ angerᚺ shock) in a CRTᚠframed monitor or ᛒpersonnel photoᛒ
frameᚺ with a subtle shader distortion on expression change. Remote
(intercom) conversations show a waveform instead of a face.
ᚠ Rightᚹ transcript plus input line in monospace. Player text is
typed freely (max 400 chars). NPC text **streams** from
`dialogue.token` events with a typewriter cadence.
ᚠ Shows the game clock and the perᚠexchange cost (+5 minᚺ Dᚠ34).
ᚠ A portrait tell (docs/06 S5) is a briefᚺ subtle cue on the line
it belongs toᚺ and the `STATEMENTS` app marks that line. It is a
hintᚺ not proof.
ᚠ The portrait reacts when `emotion` changes. The player never sees
internal fields.
ᚠ **ᛒTaken as.ᛒ** Under each of the player's linesᚺ a small grey
line shows how the NPC understood it (`DialogueLine.taken_as`ᚺ
ᛒBrandt heardᚹ you accused Haleᛒ). Clicking an entry sends `clarify`
for itᚺ at no time costᚺ until the next line is sent. This is how a
player fixes a misread before it costs them.
ᚠ **Patience.** In personᚺ `partner_patience` drives body languageᚹ
glancing at the door at `short`ᚺ halfᚠturned away at `leaving`.
When the NPC ends the conversation it says its exit line and the
view closesᚺ with a oneᚠline note in the transcript (ᛒBrandt has
had enough of your questions for nowᛒ).
ᚠ **Commitments.** A promise made in the exchange shows as a
stamped line in the transcript and is listed in the `COMMS` app's
commitments tab (`me.commitments`)ᚺ with its due time and status.
### 5.5 Timeᚠlapse
On action commitᚹ the CRT clock fastᚠforwardsᚺ and the observable
events for the elapsed window are summarised as log lines (ᛒ08ᚹ40
CAMᚠ02 MESS — Brandt and Hale enterᛒ) with feed thumbnails
flashing. Duration 1–3 sᚺ skippable. `interrupt` events stop it and
pull focus (e.g.ᚺ an alarm klaxon plus a red light sweep).
**Waiting on the model.** Whenever the client is waiting for the
backend (a committed actionᚺ a conversation replyᚺ a scene
transition)ᚺ something in the fiction is movingᚹ the clock spinsᚺ
the portrait reacts to `dialogue.emotion`ᚺ a stall line playsᚺ or
the timeᚠlapse runs. A bare spinner is never shown.
**Incapacitation.** If the player is incapacitated or criticalᚺ the
mode is `resolving` with no commandsᚺ and the server advances time
on its own. The screen fades to a darkᚺ muffled timeᚠlapse of what
the player could still hearᚺ then fades back in when the status
wears off. Play continues (Dᚠ32).
**Restrained or detained.** The control room is replaced by the room
the player is held inᚺ with only the affordances the server listsᚹ
speechᚺ and in isolation `pick_lock`. A restrained player alone in a
room sees a ᛒWAITINGᛒ state while the server advances time until
someone arrives.
**Threats.** An `alert` with severity `threat` shows a red marker on
the threatening person's portrait and in `JOURNAL` (ᛒReyes
threatened youᚺ 11ᚹ20ᛒ). The server keeps the alert in the `alerts`
slice while the warning is valid and removes it when it lapsesᚺ so
the marker tells the player who may now act against them.
Long waits (`monitor_feeds`) are different. The client plays the
watched feeds as fastᚠforward VHS footageᚺ paced by `view.delta`
clock ticks as they arrive (0.4–2.5 s per tickᚺ docs/03 §8.5).
Skipping only jumps to ticks that have already resolved. The client
never invents a pace that runs ahead of the backend. The same rule
covers scene transitionsᚹ they end when the target scene's data is
presentᚺ never on a fixed timer.
## 6. Visual identity (art bible summary)
**Palette** (restrained; colour means something)ᚹ
| Role | Hex | Use |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Void | `#07080A` | Backgroundsᚺ deep blacks |
| Fluorescent | `#C9D6CF` | Ambient lightᚺ terminal text alt |
| Phosphor green | `#7FBF8E` | Terminal textᚺ ᛒnormalᛒ status |
| Amber | `#E0A040` | Warningsᚺ interactive highlights |
| Alarm red | `#C2302A` | Dangerᚺ alarmsᚺ restricted |
| Concrete | `#5C5E5A` | Architecture |
| Institutional blue | `#3E5872` | HTAS brandingᚺ formsᚺ the
debrief |
**Typography**ᚹ monospace terminal font (e.g.ᚺ IBM Plex Mono or a
pixel CRT font such as VT323) and an institutional grotesk/extended
face for labels and stencils. **Use OFL/commercialᚠlicensed fonts
only; record licences in `client/THIRD_PARTY.md`.**
**Portraits**ᚹ highᚠcontrastᚺ single hard key lightᚺ desaturatedᚺ
consistent framing (chestᚠupᚺ 3/4 view). Treated as IDᚠbadge photos
or surveillance stills. Six expressions per character plus one
ᛒcorruptedᛒ variant used during uncanny moments. *If any art is
AIᚠassistedᚺ track provenance; storefronts such as Steam require
disclosure of AIᚠgenerated content.*
**Uncanny moments**ᚹ brief frameᚠdropsᚺ a feed showing a figure for
2 framesᚺ a portrait expression held a beat too long. These are
**driven only by real simulation events** (e.g.ᚺ a synthetic passing
a camera during a power dip). Never purely decorative randomnessᚺ so
the player can learn that glitches mean something.
**Effects intensity slider** (accessibility)ᚹ scales noiseᚺ flicker
and chromatic aberration; ᛒReducedᛒ disables flashes.
## 7. Backend sidecar management (`HA.Net.BackendProcess`)
1. On Bootᚺ locate `StreamingAssets/backend/
hiddenᚠagendaᚠbackend(.exe)` (PyInstaller oneᚠfolder build).
2. Pick a free localhost port. Generate a random session token.
Start the process with `ᚠᚠport P ᚠᚠparentᚠpid <client pid>
ᚠᚠdataᚠdir <persistentDataPath>/runs ᚠᚠmodelsᚠdir <install>/
backend/models`ᚺ and pass the token in the `HA_TOKEN` environment
variable of the child processᚺ never on the command line (other
local users can read process arguments). The weights directory is
the one shipped in the buildᚺ not the player's save folder.
3. Poll `GET /v1/health` with the token header until `status` is
`ready`ᚺ or 30 s elapses. `ready` means the API is serving. It does
not mean a model is loaded. Read `llama.status`ᚹ `missing`ᚺ
`loading`ᚺ `ready` or `error`. Stream stdout/stderr to `logs/
backend.log`.
4. The default packaged model must match its checksum or boot shows
a fatal install fault (diegetic ᛒPAYLOAD MISSINGᛒ / ᛒPAYLOAD FAILED
INTEGRITYᛒ). There is no download and no arbitrary file path
(Dᚠ26). If `llama.status` is `loading`ᚺ show ᛒBRINGING SYSTEMS
ONLINEᛒ until `ready` or a 120 s modelᚠload timeout. A remote
provider skips llamaᚠserver; a failed probe shows ᛒUPLINK REFUSEDᛒ
and leaves the previous local default in place until the player
saves a working config.
5. On quitᚹ send `POST /v1/system/shutdown`. If no exit within 5 sᚺ
kill the process tree. The backend in turn stops `llamaᚠserver`. If
the client crashesᚺ the backend notices that `ᚠᚠparentᚠpid` is gone
(checked every 2 s)ᚺ flushes its snapshot and exitsᚺ so no orphan
keeps the GPU. The backend holds a lock file in `ᚠᚠdataᚠdir`ᚺ so a
second backend on the same save folder refuses to start.
6. Dev modeᚹ in development builds only (`HA_DEV`)ᚺ if
`HA_BACKEND_URL` is setᚺ skip launching and connect to an externally
run backend (for Python hotᚠreload). It must be a loopback URL.
Release builds ignore the variable.
6. Dev modeᚹ in development builds only (`HA_DEV`)ᚺ if
`HA_BACKEND_URL` is setᚺ skip launching and connect to an externally
run backend (for Python hotᚠreload). It must be a loopback URL.
Release builds ignore the variable.
## 8. Performance budget (sharing the GPU with the LLM)
ᚠ VRAM target for the clientᚹ **≤ 1.5 GB** on min spec. Lowᚠres
feedsᚺ baked lighting in ControlRoom/LabBᚺ texture streaming.
ᚠ Frame cap 60 fps in interactionᚺ **30 fps** during timeᚠlapse and
while waiting on LLM streams (frees GPU time for inference).
ᚠ At most 4 feed cameras rendering simultaneously (plus the large
selected feed).
ᚠ Avoid GPUᚠheavy post (no SSR or volumetrics). The CRT look is a
cheap fragment shader on small RTs.
## 9. Voice seam (future TTS)
```csharp
public interface IVoiceProvider ᚦ
bool IsAvailable ᚦ get; ᚱ
Task<AudioClip> SynthesizeAsync(string voiceIdᚺ string textᚺ
string emotionᚺ CancellationToken ct);
ᚱ
// Prototypeᚹ NullVoiceProvider (plays a short radio ᛒchirpᛒ per
line instead).
// Laterᚹ BackendTtsProvider → POST /tts (backend runs a local TTS
model on CPU to avoid GPU contention).
```
Every `dialogue.line` event already carries `voice_id` and
`emotion`ᚺ so enabling TTS needs no protocol change.
