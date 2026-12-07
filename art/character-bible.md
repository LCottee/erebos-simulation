# Character bible (visual)

One source of truth for how the six crew look in all three places they appear, so a player who learns a face in conversation recognises the same person as a figure on a feed.

**Decision (yours): the conversation face is a live 3D head, not a 2D portrait,** so it can speak with lip sync if we add text-to-speech. The pixel-art portrait images are kept as the target look of that head, not as final assets.

| Where | What it is | Reference image |
|---|---|---|
| **3D stand-in** | Faceted low-poly mannequin in the scene | `concepts/v3_dark/v3_cast_lineup.png`, `v3_head_sheet.png` |
| **Feed figure** | The same 3D stand-in, rendered small at 320×240 through the CRT material | `concepts/v3_dark/v3_feed_cam02_mess.png` |
| **Conversation face** | The same faceted head model, rendered live by a close camera to a low-resolution render texture | Look target: `concepts/v3_dark/v3_portrait_<name>.png` (six files) |

The player has no face (`portrait_set: none` in `char_player.yaml`). The `portrait_set` field in the character files can keep naming each head's set of expressions.

## What comes from the project and what I proposed

From `content/characters/` and `docs/07`: name, public role, age band, Vahl's long coat, Quinlan's cap.
Everything else below is a **proposal**: apparent gender (taken from the first names; Sol Reyes's is not specified and was drawn as a man, change freely), build, hair, skin tone, outfit details, colours. Change any of it before modelling starts.

## Shared face language (all six, no exceptions)

- Head built from faceted wedge planes. The face is a flat mask-like surface.
- Two small, dark, recessed eye sockets set slightly wide. No pupils, no highlights.
- A small angular nose wedge and a thin mouth line.
- Pale, cool, slightly greenish skin. Variation in tone between people is allowed, but all sit in a muted range.
- Hair and headwear are chunky faceted slabs.
- Expressions change only the brow angle, the eye sockets and the mouth line. The face planes never change.
- One hard key light from the upper left in portraits, with deep shadow on the right.

**No per-character uncanny trait.** The unease comes from this shared mask-like face, which is identical for everyone. Do not give any one character an extra odd feature, a different eye treatment or a different animation timing in the art. One of the six may be a synthetic in a given run, and the art must never hint at which.

## The three renderings

### 3D stand-in
Faceted mannequin with flat colour blocking, one dominant outfit colour per person. A shared humanoid rig. See `STYLE_GUIDE.md` and workflow W4 in `ASSET_LIST.md`.

### Feed figure
Not a separate asset. It is the 3D stand-in seen small. At 320×240 in green monochrome the player identifies a person by **silhouette first, then the value (light or dark) of the largest outfit area**. Faces do not matter. Design every outfit to pass this test: if two people look alike when the feed is converted to greyscale and shrunk, change one of them.

### Conversation face (3D head)
The same head mesh as the in-scene character, so there is only one head to build per person.
- A close camera renders it to a render texture of about 128×128 to 160×160, shown at an integer scale with point filtering and ordered dithering, in a CRT or badge frame. This gives the same chunky look as the pixel-art concepts, with one hard key light from the upper left and a near-black background. Chest-up, three-quarter view.
- **Emotions** are blend shapes: neutral, smile, frown, fear, anger, shock. The backend's `dialogue.emotion` picks one. Blend between shapes over a short time, with no extra animation that could differ between characters.
- **Corrupted** is a Unity shader on the head (vertex jitter, green tint, scanlines, a tear), switched on by real simulation events. It is never part of the model.
- **Portrait tells** (`docs/06` S5) are a brief micro-expression on one line, using the same blend shapes. They are a hint, not proof.
- **Speech:** a jaw and mouth set of about six shapes (closed, open, wide, round, lip-tuck, rest), enough for a mask-like face. The mouth is a thin line, which keeps this cheap.
- **Heads are built for both speech and emotion** (D-51). Mouth shapes and emotion shapes must work together, so a character can speak while showing fear or anger: build the emotion shapes on the upper face (brows, eye sockets) and cheeks, and the mouth shapes on the jaw and mouth line, and test every emotion with every mouth shape.
- Remote conversations (intercom, radio) still show a waveform instead of a face.

### Speaking (text-to-speech comes later)
`docs/07` §9 already plans this: an `IVoiceProvider` seam, a `voice_id` and `emotion` on every `dialogue.line`, and a later backend TTS that runs on the CPU so the GPU stays free for the LLM. No protocol change is needed. What the heads add:
- **Lip sync from audio:** analyse the clip the provider returns and drive the mouth shapes (for example with an open-source Unity lip-sync package; check its licence and Unity 6 support). The TTS does not need to output phonemes.
- **Without TTS (the prototype's `NullVoiceProvider`):** the mouth opens and closes at the cadence of the typewriter text. The heads are built for speech either way.
- **Latency:** NPC text streams token by token, but a whole line is needed to synthesise speech, so speech starts after the line completes. Check this against the 4 s player-facing latency cap (`AGENTS.md` invariant 7) when TTS is added.
- **Voices:** six distinct voices, each with its own licence. Spoken text is exactly the displayed text, so no truth leaks through audio.

## The cast

Outfit colours are **design targets** described by name. Sample the exact values from the approved images in an image editor before building the atlas, and keep them dimmer than the art bible's peak palette (see the tonal rules in `STYLE_GUIDE.md`).

| Character | Role, age band | Build and silhouette | Head | Outfit and main colour | Carries | Feed read |
|---|---|---|---|---|---|---|
| **Ingrid Vahl** | Station Director, 50s | Tallest, narrow, very upright. Long coat to mid-calf, high collar | Long face, sharp jaw, silver hair in a tight bun | Deep dark slate-blue coat | Nothing; hands at her sides | Tall dark column with a bun on top |
| **Mara Quinlan** | Security Officer, 40s | Square shoulders, solid stance | Strong jaw, flat steady stare, dark peaked cap with small emblem, hair tucked under | Near-black charcoal jacket and trousers, boots | Holstered sidearm, belt pouches | Darkest figure, flat-topped cap |
| **Tomas Okafor** | Lead Scientist, 40s | Tall, lean | Narrow face, dark skin, short dark hair, round dark-rimmed glasses | Dingy bone-white lab coat over a dark sweater | Clipboard | The only light-coloured figure |
| **Sol Reyes** | Engineer / Mechanic, 30s | Stocky, broad | Broader face, stubble, dark slate beanie | Muted rust-orange coveralls | Tool belt with pouches | Warm mid-tone block with a dark round top |
| **Felix Brandt** | Station Medic, 40s | Broad, soft, relaxed | Soft face, swept sandy hair, short beard | Sage-green scrubs under an open dark olive parka with a fur-trim hood | Stethoscope | Wide dark bulky shape with a fur-edged hood |
| **June Hale** | Junior Research Tech, 20s | Smallest, hunched, oversized clothes | Round face, dark messy bob inside a hood | Oversized pale slate-blue hooded parka, oversized dark gloves | Keycard lanyard | Small hooded lump, lighter than Vahl |

**Possible confusion to test:** Vahl and Hale are both blue. They differ strongly in height, silhouette (long coat against hunched hood) and value (deep dark against paler). If a greyscale 320×240 test still confuses them, change Hale's parka to a dusty teal-grey rather than changing Vahl.

## Turnarounds (for modelling)

In `art/reference/turnarounds/`: for each crew member, `turn_<name>_body.png` (front, side, back in an A-pose) and `turn_<name>_head.png` (front, three-quarter, side, back, neutral expression). Made from the lineup and head sheet, so they match them. Heights, triangle budgets, the palette atlas and naming are in `TECHNICAL_SPEC.md`.

Choices the turnarounds fixed (change before modelling if you disagree):
- **Hale's hood is down** in the body turnaround, resting on her shoulders, with the bob visible. Hood up is a variant for the feeds.
- **Reyes has short sleeves** on his coveralls and bare forearms in the body turnaround, which looks odd for Antarctica. Consider long sleeves.
- **Quinlan's hair** is shoulder length and tucked under the cap.
- **Okafor's glasses** are drawn as glassy lenses in the head turnaround. Model them as dark discs, in line with the face language.

## Open issues in the current concept images

- `v3_head_sheet.png` gives Reyes a blue beanie and the lineup gives him a dark slate one. Canon: **dark slate** (as in the lineup and the portraits).
- Hale's parka is a little paler in the lineup than in her portraits. Canon: the paler lineup value, with the portraits graded to match.
- The emblem on Quinlan's cap and on chests is the HTAS glyph, drawn by the image tool as a placeholder.
- The Reyes and Brandt head turnarounds show more realistic eyes (visible irises) than the shared face language allows. Model all six with the same small, dark, recessed eye sockets.
- All faces are first-pass AI sketches. Treat them as direction for modelling the heads. The 3D heads become the truth, and the concept portraits are only the look to aim for.

## Next steps

1. Front, side and back turnarounds for each character on a plain background (needed to model them), plus a close head turnaround for each.
2. Model one mannequin base and the six heads in Blender, with the emotion and mouth blend shapes (about 12 shape keys per head, shared naming across all six).
3. Build the head render texture in Unity and compare it with the `v3_portrait_*` concepts.
4. Run the greyscale 320×240 feed test on all six together.
5. Pick the TTS voices and lip-sync package when TTS is scheduled.
