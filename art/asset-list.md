# Hidden Agenda: art asset list and production workflows

Sources: `docs/07_unity_client.md` (§5 presentation, §6 art bible, §8 performance budget), `docs/01_game_design.md` §5 (spaces), `content/scenarios/erebus/{locations,items}.yaml`, `content/characters/`.

Prototype scope from `docs/01` §5: **only the Control Room and Lab B are fully art-polished**. Mess, Cold Store, Medbay and Garage get simple fixed-camera scenes. Every location also needs a low-detail feed representation. Everything below is tagged **MVP** (needed for the prototype), **Next** (needed for the full station) or **Later** (polish and marketing).

Which software makes which asset, and in what order, is in `art/PRODUCTION_PLAN.md`. The visual style is defined in `art/STYLE_GUIDE.md` (chunky low-poly, flat colour blocking, a blue institutional glyph system, 480p CRT render, lived-in rather than dark). Read it first: it changes several workflows below. Concept art is in `art/concepts/` (index at the end), and the prompts are in `art/PROMPTS.md`.

## 1. Look targets (from the art bible)

| Role | Hex | Use |
|---|---|---|
| Void | `#07080A` | Backgrounds, deep blacks |
| Fluorescent | `#C9D6CF` | Ambient light, alternate terminal text |
| Phosphor green | `#7FBF8E` | Terminal text, "normal" status |
| Amber | `#E0A040` | Warnings, interactive highlights |
| Alarm red | `#C2302A` | Danger, alarms, restricted |
| Concrete | `#5C5E5A` | Architecture |
| Institutional blue | `#3E5872` | HTAS branding, forms, the debrief |

- Colour carries meaning, so props and rooms stay inside this palette. Red appears only for danger, restricted or alarm states. Amber marks what you can interact with.
- Conversation faces: live 3D heads with blend shapes, rendered small (about 128×128) with one hard key light, point filtering and dithering, chest-up three-quarter view. This replaces the 2D portrait wording in the art bible.
- Glitches are driven only by real simulation events (a synthetic passing a camera during a power dip). Never add decorative random glitches to an asset.
- The feeds render at 320×240 through the CRT shader, so feed-only art can be low detail. Detail goes into the Control Room, Lab B and the six heads. The 3D world renders at an internal 480p.
- Budget (`docs/07` §8): client VRAM ≤ 1.5 GB on minimum spec, baked lighting in the Control Room and Lab B, at most 4 feed cameras rendering at once, no screen-space reflections or volumetrics.

## 2. Workflows

Each asset below names one of these.

### W1. Prop: concept → Blender → Unity (Meshy only as a reference)
For hand-held and set-dressing objects.
1. Concept image on a plain background, one object, three-quarter view (see `v3_prop_sheet.png`). Crop each object to its own image.
2. Model it by hand in Blender at a few hundred triangles: boxes, chamfers and simple wedges. In this style that is usually faster than cleaning up a generated mesh.
3. Optional: run the concept through Meshy image-to-3D and use the result only as a proportion reference. Its dense, photographic-texture output fights the flat low-poly style, so do not ship it directly. If you do use a generated mesh, decimate it hard and discard its texture.
4. Colour with vertex colours or the shared palette atlas, with the HTAS glyph and stripes baked into a small texture. Set scale (1 unit = 1 m) and put the origin at the grip or base. Add a collision proxy.
5. Export FBX or glTF named `prop_<id>`, for example `prop_sample_erb7`. In Unity assign the shared URP material with point filtering, add a hotspot collider, and record provenance.
Check your Meshy plan's commercial-use terms before shipping anything made with it.

### W2. Environment kit: concept → hand-built in Blender → Unity
For rooms, where modules must snap together on a grid.
1. Choose a grid (suggest 1 m, walls 3 m high, doors 1 m wide) and write it down once.
2. Model the kit pieces by hand in Blender from `v2_modular_kit.png` (not yet redone for v4) and the room concepts. Do not generate rooms with Meshy, since it gives one-off objects without a grid.
3. One small shared palette atlas for the whole kit (concrete, blue band, hazard stripe, glyph, grate, number plate). No photographic or scanned textures.
4. Assemble each room in Unity from prefabs. Bake lighting for the Control Room and Lab B.
5. The FeedStage for each room is a blockout using the same prefabs with simple materials.

### W3. 2D image: image generation → cleanup → Unity sprite
For portraits, evidence-board photos, posters, stencils and document art.
1. **Conversation faces are not W3.** They are 3D heads made under W4. The concept portraits (`v3_portrait_*.png`) are the look to aim for and the reference for each expression pose.
2. Evidence photos, posters, stencils and document art: generate or draw, snap to a fixed palette of about eight colours, fix stray pixels and keep the dither pattern consistent.
3. Export PNG at the size needed, pack into an atlas, and show at an integer scale with point filtering.
4. The glitch look for faces is not an image. It is a Unity shader on the head, triggered by real simulation events.
5. All 2D art follows the same palette and point-filtering rules.

### W4. Character stand-in: Blender mannequin → animation → Unity
1. Model a faceted low-poly mannequin from `v3_cast_lineup.png` and `CHARACTER_BIBLE.md`: one body base, a distinct silhouette per person (Vahl's long coat, Quinlan's cap), one flat colour block per outfit and a simple geometric face.
2. Rig once in Blender with a standard humanoid skeleton. Meshy's auto-rig is an option for the base mesh, but a single shared rig makes animation reuse easy.
3. Retarget Mixamo clips where they fit (idle, walk, talk, gesture, sit). Hand-key the rest in Blender (work, search, carry, struggle, lie_down, die). Check Mixamo's current licence terms.
4. Export a humanoid-compatible rig, set up the Animator with one controller shared by all six.
5. A higher-detail variant is used for in-person scenes.
6. **Heads:** model each head from `v3_head_sheet.png` with shape keys for six emotions (neutral, smile, frown, fear, anger, shock) and about six mouth shapes for speech. Use the same shape key names on all six heads. The head is used in the scene and, through a close camera and a low-resolution render texture, in the conversation view.

### W5. Unity-native: shaders, UI, VFX, timeline
No external art tool. Built directly in Unity (URP shaders and Shader Graph, UI Toolkit with USS, Visual Effect Graph or particle systems, Timeline and Cinemachine). Icons and ornaments inside UI Toolkit are the exception and use W3 or Figma.

### W6. Fonts
Choose only OFL or commercially licensed fonts. Record each in `client/THIRD_PARTY.md`.

### W7. Audio
Licensed or CC0 libraries first, AI sound generation for gaps (check each tool's commercial terms), then clean up, normalise and loop in a DAW. Export mono for positional sounds, stereo for music and ambience. Name files `sfx_<group>_<name>`.

### W8. Material and texture
One palette atlas plus vertex colours for most surfaces, and a handful of tiny hand-made textures (stripes, grate, glyph, frost edge). Point filtering everywhere. One material per surface type, reused across all rooms, which keeps the client inside its VRAM budget. No photographic or scanned textures.

## 3. Asset list

### A. Environments

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| A01 | Modular kit: wall, corner, window wall, doorway wall, ceiling with tube, floor with drain grate | Grid-snapped, shared palette atlas | W2 | MVP |
| A02 | Kit: heavy steel door with porthole, keypad and hazard stripe | One mesh, per-door number plaques; open and locked states for the access display | W2 | MVP |
| A03 | Kit: conduit, pipe runs, cable tray, stencilled number plaques | | W2 | MVP |
| A04 | Kit: amber warning lamp, red alarm light, wall CCTV camera | The CCTV mesh also appears in the repair, jury-rig and toggle actions | W2 | MVP |
| A05 | **Lab B** hero set | Concrete, bench with drawers, glass sample cases, walk-in freezer door with frost, fume hood, task lamps, instrument panel, CRT terminal, shelving, floor drain, one flickering tube | W2 + W1 for dressing | MVP |
| A06 | **Control Room** hero set | Curved wall for 8 feeds plus 1 large, terminal desk, intercom panel with VU meter, radio desk, evidence board, door, chair, lamp, clipboard | W2 + W1 | MVP |
| A07 | Mess | Long table, chairs, serving hatch, notice board, vending machine. Simple fixed-camera scene, also the meeting and briefing room | W2 | MVP |
| A08 | Cold Store | Freezer shelving, the freezer container, camera CAM-05 offline at start | W2 | MVP |
| A09 | Medbay | Bed, drug cabinet, scanner (the synthetic anomaly's tell), door to Isolation | W2 + W1 | MVP |
| A10 | Garage and snowcat bay | Wide door, tool chest, tool wall, snowcat parked, doors to the mast hut and airstrip | W2 + W1 | MVP |
| A11 | Corridor A | Hub corridor, nine doors, transit only, CAM-03 | W2 | MVP |
| A12 | Isolation | Cot, locked door seen from inside, no camera | W2 | Next |
| A13 | Director's Office | Desk, safe, authorisation terminal | W2 | Next |
| A14 | Crew Quarters | Seven cabins, bunks, personal lockers | W2 | Next |
| A15 | Generator Plant | Generator, vent duct, life-support panels | W2 + W1 | Next |
| A16 | Radio Mast Hut (outdoor) | Antenna rack, comms sabotage target | W2 + W1 | Next |
| A17 | Exterior and terrain | Station exterior, mast, airstrip with flags, snow terrain, sky | W2 + W5 | Next |
| A18 | Relief aircraft | Needed for the ending and the 17:30 inbound moment | W1 | Later |
| A19 | FeedStage blockouts | One low-detail version of every location, with the named spot transforms matching `locations.yaml` | W2 | MVP |

### B. Vehicles and large objects

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| B01 | Snowcat | Hero asset: garage scene, feed and the escape ending | W1 then Blender cleanup | MVP |
| B02 | Medical scanner | Medbay, the synthetic's tell | W1 | MVP |
| B03 | Sample analyser and instrument panel | Lab B | W1 | MVP |
| B04 | Radio rack and handset | Control Room and mast hut | W1 | MVP |
| B05 | CRT monitor mesh with clean 0–1 UV on the screen | Terminal and the 9 wall screens. Needs hand-modelling so the render texture maps cleanly | W2 | MVP |

### C. Props (items and containers)

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| C01 | ERB-7 sample case | The central item. Carried look: "a metal case" | W1 | MVP |
| C02 | Snowcat keys | | W1 | MVP |
| C03 | Sidearm | | W1 | MVP |
| C04 | Work glove, plus charred remnant | The remnant shows when it is destroyed | W1 | MVP |
| C05 | Keycard | One mesh with a swappable photo and colour for seven owners (six crew plus the player) | W1, W3 for photos | MVP |
| C06 | Spare microphone | | W1 | MVP |
| C07 | Sedative syringe in case | One mesh used twice | W1 | MVP |
| C08 | Pipe wrench | Carried look: "a long tool" | W1 | MVP |
| C09 | Personal locker | One mesh, six name plates | W1 | MVP |
| C10 | Freezer, lab bench drawers, vent duct grille, tool chest, drug cabinet | Containers named in `locations.yaml` | W1 | MVP |
| C11 | Bug device | For the bug-room action | W1 | Next |
| C12 | Evidence-board print props: photo print, log printout | | W3 | MVP |
| C13 | Dressing: mugs, clipboards, tools, glassware, books, boxes | Many small objects reused across rooms | W1 | Next |

### D. Characters

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| D01 | Ingrid Vahl, director | Long coat | W4 | MVP |
| D02 | Mara Quinlan, security | Peaked cap, holster | W4 | MVP |
| D03 | Tomas Okafor, lead scientist | Lab coat, glasses | W4 | MVP |
| D04 | Sol Reyes, engineer | Coveralls, tool belt, beanie | W4 | MVP |
| D05 | Felix Brandt, medic | Scrubs, parka | W4 | MVP |
| D06 | June Hale, junior tech | Oversized parka and gloves | W4 | MVP |
| D07 | Player body | Appears when held in isolation or restrained. A generic mannequin is enough | W4 | Next |
| D08 | Animation set: idle, walk, talk, gesture, sit, work, search, carry, struggle, lie_down, die | 11 clips. `die` plays only when the player perceives a kill | W4 | MVP |
| D09 | Patience body language: glance at the door, half-turn away | Drives in-person conversation | W4 | Next |
| D10 | Carried-item poses | Hold a case, hold a long tool | W4 | Next |
| D11 | Higher-detail variants for in-person scenes | | W4 | Later |

### E. Conversation faces and 2D art

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| E01 | Six talking 3D heads | Same mesh as D01–D06 heads, with shape keys: 6 emotions and about 6 mouth shapes. Rendered to a small render texture for the conversation view | W4 | MVP |
| E02 | Corrupted face effect | One Unity glitch shader applied to any head (jitter, green tint, tear, scanlines); the glitch is event-driven | W5 | MVP |
| E03 | Personnel badge frame and CRT monitor frame | The container for the head render texture | W3 + W5 | MVP |
| E04 | Remote-conversation waveform | Shown instead of a face on the intercom | W5 | MVP |
| E05 | Evidence board cards and string | Photo, log print, testimony card | W3 + W5 | MVP |
| E06 | Debrief report layout and stamps | Institutional blue forms, "CLASSIFIED" | W3 + W5 | Next |
| E07 | Share card template | | W3 + W5 | Later |
| E09 | Head render rig | A close camera, key light and dithered low-resolution render texture shared by all heads. Plus lip sync (audio-driven, or typewriter-driven without TTS) | W5 | MVP |
| E08 | Posters, stencils and decals | Hazard stripes, warning signs, room numbers, institutional notices | W3 | Next |

### F. UI

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| F01 | HTAS/OS theme: panels, bars, selection brackets | See `v3_htas_os_ui.png` | W5 | MVP |
| F02 | App icons: CAMNET, ACCESS, PERSONNEL, COMMS, SIGINT, NOTES, EVIDENCE, STATEMENTS, JOURNAL | 9 icons in a consistent pixel style | W3 or Figma, then W5 | MVP |
| F03 | Action icons for the player's verbs | Talk, search, move, wait, hide, plant, and so on | Figma, then W5 | Next |
| F04 | Alert and status markers | Red threat marker on a portrait, status chips | W5 | MVP |
| F05 | Fonts: a monospace and an institutional grotesk | For example IBM Plex Mono or VT323 for the terminal | W6 | MVP |
| F06 | Effects intensity slider and the Reduced mode | Accessibility | W5 | MVP |

### G. Materials, shaders and effects

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| G01 | Surface materials: concrete, painted steel, floor, glass, corrugated metal, faceted snow | Flat palette materials, point filtering | W8 | MVP |
| G02 | Frost edge trim and stripe decals | White frost border mesh or sprite around the freezer door, cold store | W8 | MVP |
| G03 | CRT/VHS feed shader | A first version exists (`CrtFeed.shader`). Needs scanlines, noise, tracking roll, chromatic fringe, vignette and burned-in timestamp tuned against `v3_feed_cam02_mess.png` | W5 | MVP |
| G04 | Terminal display material | | W5 | MVP |
| G05 | Hotspot scan-line outline | Highlights items, containers, people and exits | W5 | MVP |
| G06 | "NO SIGNAL" static | Offline cameras, which are themselves information | W5 | MVP |
| G07 | Portrait distortion and corrupted glitch | | W5 | MVP |
| G08 | Flickering tube, red alarm sweep, screen glow, dust in light, snow | | W5 | MVP |
| G09 | Time-lapse and fast-forward VHS effect | | W5 | Next |

### H. Audio

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| H01 | Room ambience: control room hum, fluorescent buzz, lab, plant drone, wind outside | One loop per space | W7 | MVP |
| H02 | Alarm klaxon | Interrupts the time-lapse | W7 | MVP |
| H03 | Doors, locks, keypad, door-override | | W7 | MVP |
| H04 | Radio static and handset clicks | Radio contact and signal module | W7 | MVP |
| H05 | CRT power-on, click, VHS rewind and fast-forward whirr | | W7 | MVP |
| H06 | Typewriter ticks for NPC text | | W7 | MVP |
| H07 | Footsteps: concrete, metal, snow | | W7 | Next |
| H08 | Uncanny stingers | Tied to simulation events only | W7 | Next |
| H09 | UI sounds | | W7 | Next |
| H10 | Character voices (text-to-speech), six voices | The later TTS feature in `docs/07` §9. See `art/CHARACTER_BIBLE.md` | W7 | Later |
| H11 | Music: menu, tension, debrief | | W7 | Later |

### I. Marketing and presentation

| ID | Asset | Notes | Workflow | Priority |
|---|---|---|---|---|
| I01 | Title treatment and logo | The title is still a working title | Hand-made | Later |
| I03 | **HTAS glyph**: clean vector emblem, with stencil, floor-marking and sprite versions | The main graphic motif of the style. The concept version was invented by the image tool and is only a placeholder | Hand-drawn vector | MVP |
| I02 | Key art, Steam capsule, screenshots, trailer | Disclose AI-assisted content on Steam | W3 and hand finish | Later |

## 4. Suggested production order

The detailed phased plan, with exit checks and tool assignments, is in `PRODUCTION_PLAN.md`. The summary:

1. **Style lock.** Pick the realism level for props and the cast, and write the grid and budgets down.
2. **Look vertical slice.** A01–A06 and G01–G08 for the Control Room and Lab B, one talking head (E01–E03 and E09 for Vahl), and the CRT shader (G03). This proves the look.
3. **The rest of the MVP.** Remaining heads, props C01–C10, the cast D01–D08, and A07–A11 with A19.
4. **Next tier,** then **Later.**

## 5. Rules for AI-assisted assets

- Keep every prompt and the tool used. Record each asset in `client/THIRD_PARTY.md` with AI-assisted marked "y". The art bible requires provenance, and Steam requires disclosure.
- Name files `<type>_<subject>_<variant>` in lower snake case, and keep originals in `art/` and exports in `client/Assets/`.
- Never use AI output of a real person or a named living artist's style.
- Check each tool's licence for your plan before any asset ships.

## 6. Concept art index

Turnarounds for modelling are in `art/reference/turnarounds/`: `turn_<name>_body.png` (front, side, back, A-pose) and `turn_<name>_head.png` (front, three-quarter, side, back) for all six crew. Technical rules for models, the palette atlas and exports are in `art/TECHNICAL_SPEC.md`.

Generated with the Cursor image generation tool. Prompts are in `art/PROMPTS.md`. These are direction for modelling, not final art.

### Current: `concepts/v4_lived_in/` (environments) and `concepts/v3_dark/` (characters). See `STYLE_GUIDE.md` and `CHARACTER_BIBLE.md`

v4 is lit and lived-in, with unease from small details. The characters did not change from v3.

| File | Shows | Feeds into | Notes |
|---|---|---|---|
| `v4_lab_b_hero_r2.png` | Lab B from the doorway | A05, G02, G08 | Style reference. Edges tidied, "HTAS POLAR DIVISION" stencil added. `v4_lab_b_hero.png` is the first version |
| `v4_control_room.png` | Control Room seated view | A06, B05 | Nine CRTs, one on static. Placeholder text on screens and notices is invented |
| `v4_mess_r2.png` | Mess, fixed camera | A07, A19 | Edges tidied and slightly brighter. A chair at the bottom right is still cropped. `v4_mess.png` is the first version |
| `v4_feed_cam02_mess.png` | CCTV feed frame | G03, A07 | Three crew figures matching the lineup (Vahl, Reyes, Hale) |
| `v3_cast_lineup.png` | Six crew, faceted mannequins | D01–D06 | Canonical full-body designs. Faces are placeholders |
| `v3_head_sheet.png` | The six heads, front and side | D01–D06, E01 | Canonical head shapes for modelling |
| `v3_portrait_vahl.png`, `_quinlan`, `_okafor`, `_reyes`, `_brandt`, `_hale` | Seven pixel-art expressions each, one panel empty | E01, E02 | The look the live 3D head render should match, and the reference for expression poses |
| `v3_prop_sheet.png` | Eight props | C01–C08 | |
| `v3_exterior.png` | Station, mast, snowcat, airstrip | A10, A16, A17, B01 | |
| `v3_htas_os_ui.png` | HTAS/OS CAMNET screen | F01, F02, G03 | |

### Superseded: `concepts/v3_dark/` environments

`v3_lab_b_hero.png` and `v3_control_room.png` are too dark. Use the v4 versions.

### Previous: `concepts/v2_stylised/`

Right style, but too bright and colourful, and the characters in the lineup, feed and portraits did not match. Still useful for `v2_modular_kit.png`.

| File | Shows | Feeds into | Notes |
|---|---|---|---|
| `v2_modular_kit.png` | Kit pieces | A01–A04 | The checklist of pieces to model first |
| the other `v2_*` files | See the v3 equivalents above | | Superseded |

`concepts/style_tests/` holds the two Lab B tests used to choose the direction: A (dithered PS1 look) and B (flat colour blocking). The final style takes B's graphic language at A's low resolution.

### Superseded: `concepts/v1_photoreal/`

The first pass, kept for reference. It is too textured and photographic for the engine, and it assumed Meshy and CC0 photo textures for the models.

