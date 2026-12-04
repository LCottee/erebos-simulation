# 07 — Unity Client

The client is a **presentation layer and an input device**. It holds a mirror of the `PlayerView`, renders it beautifully and sends player intents to the backend. It contains no game rules.

## 1. Stack

| Concern | Choice |
|---|---|
| Engine | Unity 6 LTS (6000.x), **URP** |
| Cameras | Cinemachine 3 (fixed shots, look targets, blends) |
| UI | **UI Toolkit** for terminal "apps" rendered into RenderTextures on in-world CRTs; UI Toolkit screen-space for overlays (conversation, menus) |
| Input | Input System (mouse + keyboard; controller later) |
| Cinematics | Timeline for briefing intro, scene transitions |
| Content loading | Addressables (location scenes, portraits, feed stages) |
| Networking | `System.Net.Http.HttpClient` + `System.Net.WebSockets.ClientWebSocket` (desktop standalone) |
| JSON | Newtonsoft Json (com.unity.nuget.newtonsoft-json) with generated DTOs |
| Audio | Unity Audio + AudioMixer for prototype (FMOD optional later) |
| Platforms | Windows (primary), Linux, macOS (Metal llama.cpp) |

C# code follows docs/11 §12.

## 2. Assembly layout

```
Assets/HiddenAgenda/
  Core/          HA.Core        — Generated DTOs (from /schemas), PlayerViewStore, ids, time formatting
  Net/           HA.Net         — BackendProcess, BackendClient (HTTP), EventStream (WS), MainThreadDispatcher
  Presentation/  HA.Presentation— ControlRoom, FeedRig, LocationScenes, TimeLapse, CharacterStandIns
  UI/            HA.UI          — Terminal OS + apps, ConversationView, Dossier, EvidenceBoard, Debrief
  Audio/         HA.Audio       — Ambience, radio FX, IVoiceProvider seam
  Editor/        HA.Editor      — Content cross-check tool, DTO codegen menu, feed-stage spot validator
  Dev/           HA.Dev         — God view overlay (compiled only with HA_DEV)
```

## 3. Scene structure

```
Boot           → launch backend sidecar, health check, verify the packaged model → MainMenu (or a fatal install fault)
MainMenu       → New run (seed optional), Continue, Settings (effects intensity, text speed, model)
Station        (persistent while in a run)
  ├─ ControlRoom       (3D, polished, the hub)
  ├─ FeedStages        (additive, one per location; rendered only when a feed is visible)
  └─ LocationScene_*   (additive, loaded on visit: LabB [polished], Mess, ColdStore, Medbay, Garage)
Debrief        → classified report on CRT, share card export
```

## 4. Client state & data flow

```
Backend ──WS /v1/runs/{id}/stream (seq)──► EventStream ──► MainThreadDispatcher ──► PlayerViewStore.Apply(delta)
                                                                        │ (C# events per slice)
            ┌───────────────────────────────┬───────────────────────────┼───────────────────────┐
         FeedRig                       TerminalApps                 ConversationView       TimeLapse

Player input ──► Command { client_cmd_id, affordance_id, params }
             ──► POST /v1/runs/{id}/actions ──► 202 { action_id, cost_min } ──► events follow
```

Field names, error codes and the truth firewall are in docs/08. The client mirrors `PlayerView` and never interprets a rejection as permission to change the world.

- `PlayerViewStore` is a single reducer-style store. Slices match `PlayerView` (docs/08 §7): `mode`, `clock`, `me`, `stationRecord`, `reaction`, `feeds`, `occupancy`, `logsRead`, `messages`, `dossiers`, `evidence`, `testimony`, `journal`, `overheard`, `radioLog`, `signalLog`, `reels`, `affordances`, `conversation`, `meeting`, `alerts`, `notes`. `Apply(ViewDelta)` copies each non-null patch field over its slice, appends the entries in `append`, nulls the slices in `cleared`, and raises one C# event per changed slice.
- Affordance params render from `ParamSpec`: `id` and `choice` as a picker over `options`, `id_list` as multi-select, `int` as a stepper, `bool` as a toggle, `text` as an input with `max_length`, and `demand` as a two-step picker (what kind of demand, then its target or item).
- Every WS message has a monotonically increasing `seq`, whatever its type. On reconnect or gap: `GET /v1/runs/{id}/view?since=seq` and replay the returned envelopes, or apply the full snapshot.
- **Affordances drive UI.** Buttons, hotspots and verbs come from `affordances` slices. If it's not in the list, it isn't clickable. A hotspot in a scene binds by `target_id` to an affordance.

## 5. Major presentation systems

### 5.1 Control room (hub)

- A seated first-person view. The mouse moves the head slightly (parallax), and clicking a **look target** blends to a Cinemachine shot: *Monitor Wall* (8 feeds + 1 large), *Terminal*, *Radio Desk*, *Evidence Board*, *Door* (leave).
- The terminal runs **HTAS/OS**, a fake OS built with UI Toolkit, rendered to a RenderTexture on the CRT mesh. Pointer input is mapped through a raycast to the mesh UV, then to panel coordinates (`PanelSettings` with a target texture plus a custom screen-to-panel function).
- Apps: `CAMNET` (feeds, recordings with each reel's overwrite countdown from `reels`, camera control), `ACCESS` (door control, logs, lockdown), `PERSONNEL` (dossiers, plus each person's `testimony`), `COMMS` (intercom, messages, PA, radio log), `SIGINT` (signal module only, from `signal_log`), `NOTES` (player notes, free text, local only), `EVIDENCE` (catalogue of collected items/records), `STATEMENTS` (the `testimony` slice: filter by speaker or by who/what a claim is about, and show two accounts of the same time window side by side), `JOURNAL` (the `journal` slice: what you saw, by time).
- **Evidence Board**: a physical corkboard. Collected evidence (photos printed from feeds, log printouts, items) and pinned testimony cards appear as cards. The player can draw string between cards and portraits. These are **player annotations only**, stored client-side and in the backend notes for the debrief ("Your theory vs the truth").

### 5.2 Feed rig (camera feeds)

- Each location has a **FeedStage**: a low-detail blockout of the room with named **spot** transforms (`spot:lab_b.bench`, `spot:lab_b.freezer`, …) whose ids match `content/scenarios/erebus/locations.yaml`. The editor tool validates the match.
- Characters appear as **stand-ins**: low-poly mannequins with a distinct silhouette and colour per character (Vahl's long coat, Quinlan's cap, …), and an animation set: idle, walk, talk, gesture, sit, work, search, carry, struggle, lie_down, die. `die` plays only for a `kill` the player is perceiving (D-18). An aftermath death is a body on `lie_down` found by search, with no played anim.
- Each visible feed has a camera rendering at **320×240** to a RenderTexture, then through the **CRT/VHS material** (scanlines, noise, tracking roll, chromatic fringe, vignette, burned-in timestamp `CAM-04 LAB B 08:35`). Invisible feeds don't render.
- Movement between spots during time-lapse is interpolated from the event stream (`occupancy` deltas with spot ids).
- Audio rooms show a **VU meter** and a subtitle strip. If the player listens live, the conversation's lazily rendered prose streams in as `overheard.line` events.
- An offline camera shows "NO SIGNAL" plus a static loop. Feed gaps are themselves information.

### 5.3 Location scenes (in-person)

- Fixed cinematic shots (2–4 per location) with Cinemachine blends. Hotspots (items, containers, people, exits) are highlighted on hover with a subtle scan-line outline.
- Characters in scene: the same stand-in rigs at higher detail (prototype), **or** portrait cut-ins when talking. In-person conversation uses the portrait conversation view (5.4) with the scene blurred behind.
- Lab B is the polished showcase: brutalist concrete, fluorescent tubes (one flickering), amber task lamps, frost on the freezer, warning stencils.

### 5.4 Conversation view

- Left: **portrait** (2D, 6 expressions: neutral, smile, frown, fear, anger, shock) in a CRT-framed monitor or "personnel photo" frame, with a subtle shader distortion on expression change. Remote (intercom) conversations show a waveform instead of a face.
- Right: transcript plus input line in monospace. Player text is typed freely (max 400 chars). NPC text **streams** from `dialogue.token` events with a typewriter cadence.
- Shows the game clock and the per-exchange cost (+5 min, D-34).
- A portrait tell (docs/06 S5) is a brief, subtle cue on the line it belongs to, and the `STATEMENTS` app marks that line. It is a hint, not proof.
- The portrait reacts when `emotion` changes. The player never sees internal fields.
- **"Taken as."** Under each of the player's lines, a small grey line shows how the NPC understood it (`DialogueLine.taken_as`, "Brandt heard: you accused Hale"). Clicking an entry sends `clarify` for it, at no time cost, until the next line is sent. This is how a player fixes a misread before it costs them.
- **Patience.** In person, `partner_patience` drives body language: glancing at the door at `short`, half-turned away at `leaving`. When the NPC ends the conversation it says its exit line and the view closes, with a one-line note in the transcript ("Brandt has had enough of your questions for now").
- **Commitments.** A promise made in the exchange shows as a stamped line in the transcript and is listed in the `COMMS` app's commitments tab (`me.commitments`), with its due time and status.

### 5.5 Time-lapse

On action commit: the CRT clock fast-forwards, and the observable events for the elapsed window are summarised as log lines ("08:40 CAM-02 MESS — Brandt and Hale enter") with feed thumbnails flashing. Duration 1–3 s, skippable. `interrupt` events stop it and pull focus (e.g., an alarm klaxon plus a red light sweep).

**Waiting on the model.** Whenever the client is waiting for the backend (a committed action, a conversation reply, a scene transition), something in the fiction is moving: the clock spins, the portrait reacts to `dialogue.emotion`, a stall line plays, or the time-lapse runs. A bare spinner is never shown.

**Incapacitation.** If the player is incapacitated or critical, the mode is `resolving` with no commands, and the server advances time on its own. The screen fades to a dark, muffled time-lapse of what the player could still hear, then fades back in when the status wears off. Play continues (D-32).

**Restrained or detained.** The control room is replaced by the room the player is held in, with only the affordances the server lists: speech, and in isolation `pick_lock`. A restrained player alone in a room sees a "WAITING" state while the server advances time until someone arrives.

**Threats.** An `alert` with severity `threat` shows a red marker on the threatening person's portrait and in `JOURNAL` ("Reyes threatened you, 11:20"). The server keeps the alert in the `alerts` slice while the warning is valid and removes it when it lapses, so the marker tells the player who may now act against them.

Long waits (`monitor_feeds`) are different. The client plays the watched feeds as fast-forward VHS footage, paced by `view.delta` clock ticks as they arrive (0.4–2.5 s per tick, docs/03 §8.5). Skipping only jumps to ticks that have already resolved. The client never invents a pace that runs ahead of the backend. The same rule covers scene transitions: they end when the target scene's data is present, never on a fixed timer.

## 6. Visual identity (art bible summary)

**Palette** (restrained; colour means something):

| Role | Hex | Use |
|---|---|---|
| Void | `#07080A` | Backgrounds, deep blacks |
| Fluorescent | `#C9D6CF` | Ambient light, terminal text alt |
| Phosphor green | `#7FBF8E` | Terminal text, "normal" status |
| Amber | `#E0A040` | Warnings, interactive highlights |
| Alarm red | `#C2302A` | Danger, alarms, restricted |
| Concrete | `#5C5E5A` | Architecture |
| Institutional blue | `#3E5872` | HTAS branding, forms, the debrief |

**Typography**: monospace terminal font (e.g., IBM Plex Mono or a pixel CRT font such as VT323) and an institutional grotesk/extended face for labels and stencils. **Use OFL/commercial-licensed fonts only; record licences in `client/THIRD_PARTY.md`.**

**Portraits**: high-contrast, single hard key light, desaturated, consistent framing (chest-up, 3/4 view). Treated as ID-badge photos or surveillance stills. Six expressions per character plus one "corrupted" variant used during uncanny moments. *If any art is AI-assisted, track provenance; storefronts such as Steam require disclosure of AI-generated content.*

**Uncanny moments**: brief frame-drops, a feed showing a figure for 2 frames, a portrait expression held a beat too long. These are **driven only by real simulation events** (e.g., a synthetic passing a camera during a power dip). Never purely decorative randomness, so the player can learn that glitches mean something.

**Effects intensity slider** (accessibility): scales noise, flicker and chromatic aberration; "Reduced" disables flashes.

## 7. Backend sidecar management (`HA.Net.BackendProcess`)

1. On Boot, locate `StreamingAssets/backend/hidden-agenda-backend(.exe)` (PyInstaller one-folder build).
2. Pick a free localhost port. Generate a random session token. Start the process with `--port P --parent-pid <client pid> --data-dir <persistentDataPath>/runs --models-dir <install>/backend/models`, and pass the token in the `HA_TOKEN` environment variable of the child process, never on the command line (other local users can read process arguments). The weights directory is the one shipped in the build, not the player's save folder.
3. Poll `GET /v1/health` with the token header until `status` is `ready`, or 30 s elapses. `ready` means the API is serving. It does not mean a model is loaded. Read `llama.status`: `missing`, `loading`, `ready` or `error`. Stream stdout/stderr to `logs/backend.log`.
4. The default packaged model must match its checksum or boot shows a fatal install fault (diegetic "PAYLOAD MISSING" / "PAYLOAD FAILED INTEGRITY"). There is no download and no arbitrary file path (D-26). If `llama.status` is `loading`, show "BRINGING SYSTEMS ONLINE" until `ready` or a 120 s model-load timeout. A remote provider skips llama-server; a failed probe shows "UPLINK REFUSED" and leaves the previous local default in place until the player saves a working config.
5. On quit: send `POST /v1/system/shutdown`. If no exit within 5 s, kill the process tree. The backend in turn stops `llama-server`. If the client crashes, the backend notices that `--parent-pid` is gone (checked every 2 s), flushes its snapshot and exits, so no orphan keeps the GPU. The backend holds a lock file in `--data-dir`, so a second backend on the same save folder refuses to start.
6. Dev mode: in development builds only (`HA_DEV`), if `HA_BACKEND_URL` is set, skip launching and connect to an externally run backend (for Python hot-reload). It must be a loopback URL. Release builds ignore the variable.

## 8. Performance budget (sharing the GPU with the LLM)

- VRAM target for the client: **≤ 1.5 GB** on min spec. Low-res feeds, baked lighting in ControlRoom/LabB, texture streaming.
- Frame cap 60 fps in interaction, **30 fps** during time-lapse and while waiting on LLM streams (frees GPU time for inference).
- At most 4 feed cameras rendering simultaneously (plus the large selected feed).
- Avoid GPU-heavy post (no SSR or volumetrics). The CRT look is a cheap fragment shader on small RTs.

## 9. Voice seam (future TTS)

```csharp
public interface IVoiceProvider {
    bool IsAvailable { get; }
    Task<AudioClip> SynthesizeAsync(string voiceId, string text, string emotion, CancellationToken ct);
}
// Prototype: NullVoiceProvider (plays a short radio "chirp" per line instead).
// Later: BackendTtsProvider → POST /tts (backend runs a local TTS model on CPU to avoid GPU contention).
```

Every `dialogue.line` event already carries `voice_id` and `emotion`, so enabling TTS needs no protocol change.