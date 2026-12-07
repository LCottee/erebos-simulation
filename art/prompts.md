# Concept art prompts

Four sets. **v4 (lived-in environments) and v3 (characters) are current**; v3 environments are too dark and superseded; v2 (stylised but too bright, inconsistent characters) and v1 (photoreal) are superseded. Every v2 image except the style tests used `style_test_b_lab_b_flat.png` or `v2_control_room.png` as a reference image.

All images were generated on 2026-12-07 with the Cursor image generation tool (model not stated by the tool). Settings were the prompt and an aspect ratio, with no seed. Output is not reproducible exactly, so keep the images, not just the prompts.

## v4: lived-in, lit environments (current)

Same recipe as v3 for the images, but with the v3 image of the same room as the reference and this tone: a working, lived-in station, all fluorescent tubes on with a pale cool wash, one tube flickering, warm amber task lamps, about half of the frame readable mid-tones, generic clutter (mugs, clipboards, coats on hooks, cassette tapes, notices, crates, cables), muted dusty palette, flat colour-blocked low poly at 480p. Mood references: Carpenter's The Thing (1982) interiors and Still Wakes the Deep. Unease only from small details: the glyph reads as a faceless head, over-symmetry, one door ajar onto black, one monitor on static. No people (except the feed), no monsters, no blood.

Files: `v4_lab_b_hero` (reference `v3_lab_b_hero`), `v4_control_room` (reference `v3_control_room`), `v4_mess` (reference `v3_lab_b_hero`, new room), `v4_feed_cam02_mess` (references `v3_feed_cam02_mess` and `v3_cast_lineup`, 4:3, a 320×240 CCTV frame with a burned-in CAM 02 MESS timestamp).

The exact prompt text for the first four was not saved, but the above is the full recipe.

**Revision r2** (`v4_lab_b_hero_r2`, `v4_mess_r2`): the first version of each was the reference image, with the instruction to keep composition, lighting, colours and props, and to tidy the frame edges: clean vertical wall or door-frame bands at left and right, no stray fragments or half-visible objects, nothing awkwardly cut off by the edges, floor glyph fully inside the frame. Both also add a small stencilled line "HTAS POLAR DIVISION" under the wall glyph; the Mess was also brightened slightly.

## v3: dark, consolidated characters (characters current, environments superseded)

The exact prompt text for v3 was not saved. What follows is the recipe used, so the set can be redone.

**Order matters.** Generate the two character reference images first, then use them as reference images for everything with people in it.

1. `v3_cast_lineup.png`: the six crew full-length, as faceted low-poly mannequins, using the cast table in `CHARACTER_BIBLE.md` (outfit, build, headwear, props) and the shared face language (mask-like face, small dark recessed eyes, angular nose wedge, thin mouth line, pale cool greenish skin).
2. `v3_head_sheet.png`: the same six heads front and side, with reference = the lineup.
3. `v3_portrait_<name>.png` (six): a 4×2 grid of 128×128-style pixel-art portraits of that head, reference = the lineup and head sheet. Ask for **exactly seven** expressions in the order neutral, smile, frown, fear, anger, shock, corrupted, and an **empty eighth panel**. Without that instruction the model fills all eight and repeats expressions (this happened with Brandt and had to be regenerated).
4. The environments and UI (`v3_lab_b_hero`, `v3_control_room`, `v3_exterior`, `v3_feed_cam02_mess`, `v3_prop_sheet`, `v3_htas_os_ui`) were redone from the v2 prompts with the v3 changes below. The feed frame used the lineup as a reference so the three figures match.

**Changes to the v2 style anchor for v3:** make everything dark and muted (palette values are peak values, surfaces at about half of them, about three quarters of the frame near black), use small tight light pools, keep the glyph large and slightly like a faceless head, add quiet unease through emptiness and stillness only, and no monsters, no gore, no figures that should not be there.

## v2: stylised low-poly (superseded, too bright)

### Shared v2 style anchor

Stylised low-poly game look: chunky simple geometry from boxes and chamfered blocks, flat colour-blocked surfaces with almost no texture, hard-edged cel-style light pools, a bold blue institutional stencil glyph, hazard stripes and number plates as the main surface detail, slight pixel dithering in shadows, no photorealism, no film grain, no fine detail. Palette strictly limited to `#07080A`, `#5C5E5A`, `#C9D6CF`, `#7FBF8E`, `#E0A040`, `#C2302A`, `#3E5872`.

### style_test_a_lab_b_ps1.png and style_test_b_lab_b_flat.png (16:9)
Two Lab B tests. A: an in-engine PS1-style screenshot at about 480p with ordered dithering and scanlines, in the spirit of Lethal Company. B: a clean graphic illustration with bold flat colour shapes, cel shadows and strong silhouettes that could be built with low-poly models and flat baked lighting. B was chosen as the base and rendered at A's low resolution.

### v2_lab_b_hero.png, v2_control_room.png, v2_exterior.png (16:9, reference: B or v2_control_room)
The same scenes as the v1 prompts below (Lab B from the doorway, the Control Room seated view with nine boxy CRTs, the station exterior with mast, snowcat and airstrip), each rewritten with the v2 style anchor. The control room prompt asks for nine boxy CRT monitors with flat green screens, chunky terminal, intercom with large toggle switches and a simple VU meter bar, a radio with big dials, a corkboard with flat pinned photos and red string, and a heavy blue door with a hazard stripe.

### v2_cast_lineup.png (16:9, reference: B)
Six chunky low-poly mannequin-like crew in a neutral pose on a dark background, simple geometric faces, bold silhouettes. Same people and outfits as the v1 lineup, with Hale in an oversized hooded blue parka and big gloves and Brandt in green scrubs under an open parka. The glyph on each chest was added by the image tool.

### v2_prop_sheet.png (4:3, reference: B)
The v1 prop list (sample case, keys, pistol in holster, work glove, keycard on lanyard, pipe wrench, microphone, syringe case), each a chunky model with flat colour blocking, chamfered edges and one bold graphic mark. Clean enough for a few hundred triangles each.

### v2_portrait_vahl.png (16:9, reference: B)
Seven pixel-art ID photos of Ingrid Vahl plus one empty panel, drawn like 128×128 images scaled up: chunky pixels, about eight colours, ordered dithering, one hard key light from the upper left. Expressions: neutral, smile, frown, fear, anger, shock, corrupted (glitch tear and green scanline tint).

### v2_htas_os_ui.png (4:3, reference: v2_control_room)
HTAS/OS CAMNET screen on a slightly curved CRT: flat panels, chunky pixel font, blue title bars with the glyph, amber selection brackets, nine labelled pixel icons, a 2 by 2 grid of low-poly green feed thumbnails with REC dots and timestamps, a segmented reel bar. Prompt asked for no invented company names.

### v2_modular_kit.png (4:3, reference: v2_control_room)
The v1 kit list (wall, corner, window wall, doorway wall, door with porthole, keypad, hazard stripe and glyph, ceiling tile with tube, floor tile with grate, pipe run, cable tray, number plaque, amber and red caged lamps, wall CCTV camera) as chunky low-poly pieces with flat colour blocking.

### v2_feed_cam02_mess.png (4:3, reference: v2_control_room)
A very low resolution CCTV frame of the mess from a high corner with two chunky low-poly crew in amber and blue, green monochrome tint, scanlines, tracking roll band, curved CRT corners and burned-in text `CAM-02 MESS 08:35`.

---

## v1: photoreal (superseded)

### Shared v1 style anchor

Added to most prompts: alternate retro-futurist 1980s Antarctic research station, brutalist poured concrete, institutional design, palette `#07080A` near-black, `#C9D6CF` fluorescent, `#7FBF8E` phosphor green, `#E0A040` amber, `#C2302A` alarm red, `#5C5E5A` concrete, `#3E5872` institutional blue; low-key lighting, film grain, clean readable shapes suitable for modelling, no readable text.

## Prompts

### concept_lab_b.png (16:9)
Lab B, a sample preparation laboratory. Fixed cinematic camera, wide shot from the doorway. Brutalist concrete walls and ceiling, a long steel lab bench with drawers, a heavy walk-in freezer door with frost crusted around the seal and a yellow-black warning stencil, fluorescent tubes with one dim and flickering, amber task lamps, analog instruments, glass sample cases, cable trays and exposed pipes, a CRT terminal, institutional stencilled labels. No people.

### concept_control_room.png (16:9)
The Control Room from the seated first-person position of the Communications and Systems Officer. A curved wall of eight small CRT monitors showing grainy green security feeds with one larger central screen, a desk with a terminal CRT showing green phosphor text, an intercom panel with toggle switches and a VU meter, a radio desk with a handset and dials, a corkboard evidence board with photos and red string, a heavy door at the back. No people.

### concept_cast_lineup.png (16:9)
Character lineup sheet, six crew in a neutral A-pose on a flat dark grey background, full body, front view, distinct silhouettes and dominant colours, simplified low-poly mannequin stand-ins with stylised faces. Left to right: Ingrid Vahl, station director, woman in her 50s, long dark institutional-blue wool coat, silver hair in a bun; Mara Quinlan, security officer, woman in her 40s, peaked cap, dark utility jacket, holstered sidearm; Tomas Okafor, lead scientist, man in his 40s, white lab coat over a sweater, glasses, clipboard; Sol Reyes, engineer and mechanic, 30s, amber-orange coveralls, rolled sleeves, tool belt, beanie; Felix Brandt, station medic, man in his 40s, green scrubs under an open parka, stethoscope; June Hale, junior research tech, woman in her 20s, oversized insulated gloves, too-big parka, hunched anxious posture, lanyard keycard. Clean flat shading, no text.


Note: the physical descriptions are proposals made for this concept art. Only the role, age band and the long coat (Vahl) and cap (Quinlan) come from the docs and character files.

### concept_prop_sheet.png (4:3)
Prop sheet on a flat dark grey background, three-quarter view, clean shapes for low-poly modelling: a frosted metal sample transport case with latches and hazard stripe; a heavy ring of snowcat keys; a holstered sidearm; a worn insulated work glove; a laminated keycard with photo and magnetic stripe on a lanyard; a long red pipe wrench; a spare handheld microphone with coiled cable; a sedative syringe in a small hard case. Scuffed enamel and brushed steel, muted palette. Soft even lighting.

### concept_portrait_vahl_expressions.png (1:1, reference: concept_cast_lineup.png)
Portrait expression sheet, 3x3 grid, seven chest-up portraits of Ingrid Vahl (woman in her 50s, silver hair in a tight bun, dark institutional-blue wool coat collar). Desaturated ID-badge or surveillance-still look, high contrast, single hard key light from the upper left, consistent chest-up three-quarter framing on a plain concrete grey background, film grain. Expressions in order: neutral, smile, frown, fear, anger, shock, and an eerie corrupted variant with a slightly wrong face, a horizontal glitch tear and green-tinted scanline distortion. Identical face, hair and clothing across all seven. No text.

### concept_htas_os_ui.png (4:3)
UI mockup of HTAS/OS, a fictional institutional terminal operating system from an alternate 1980s, on a curved CRT with scanlines and phosphor glow. Phosphor green text on near-black, institutional blue header bars, amber highlights. Top bar with clock 08:35, a left column of app icons labelled CAMNET, ACCESS, PERSONNEL, COMMS, SIGINT, NOTES, EVIDENCE, STATEMENTS, JOURNAL, and a main CAMNET window with four grainy feed thumbnails (CAM-01 CONTROL, CAM-02 MESS, CAM-04 LAB B, CAM-08 GARAGE), burned-in timestamps, a reel countdown bar and amber selection brackets. Monospace pixel font.

Note: the tool added a station name, user name and date to the screen. These are not game content.

### concept_exterior_garage_airstrip.png (16:9)
Exterior of Erebus Deep Field Station at dawn. Low brutalist concrete and corrugated steel buildings half buried in snow, a tall radio mast on a small hut in the middle distance with guy wires, a heavy tracked snowcat with an amber beacon outside a wide garage door, a flat airstrip marked with small amber and red flags, wind-blown snow, overcast pale sky. Wide cinematic composition, atmospheric haze. No people.

### concept_modular_kit.png (4:3)
Modular environment kit sheet on a flat dark grey background, pieces in three-quarter view, designed to snap together on a regular grid: straight concrete wall segment with a recessed panel seam, corner piece, wall with a window slot, wall with a doorway, heavy steel door with porthole, keypad and hazard stripe, ceiling segment with recessed fluorescent tube, floor segment with drain grate, conduit and pipe run segments, cable tray segment, a stencilled number plaque, an amber warning lamp, a red alarm light, a wall-mounted CCTV camera.

### concept_feed_cam02_mess.png (4:3)
A single frame of a low-resolution CCTV feed viewed on an old CRT, the station mess from a high corner camera: a long table with chairs, a serving hatch, two seated silhouettes, a vending machine. Heavy softness, green-tinted monochrome, scanlines, analog noise, a tracking roll band across the lower third, chromatic fringing, dark vignette. Burned-in text in the top left reads CAM-02 MESS 08:35.

