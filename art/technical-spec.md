# Technical spec: the rules every asset follows

Phase 0 of `PRODUCTION_PLAN.md`. These are the numbers and conventions that all models, textures and exports must follow, so the pieces fit together.

Items marked **proposed** are my choices. Nothing here comes from the docs except the palette hex values (`docs/07` §6), the client budget (`docs/07` §8) and the 480p / native-UI decisions (D-50, D-51). Change any of them now, before the first model is built, and not after.

## 1. Scale and grid

- 1 Blender unit = 1 Unity unit = 1 metre. Blender scene units: metric, scale 1.0.
- Modular grid: **1 m**. Wall height **3 m**, door width **1 m**, door height 2.2 m (**proposed**).
- Origin: kit pieces at the floor corner they snap from; props at the base centre (or the grip for hand-held items); characters at the feet.
- Forward: -Z in Blender export, Y up (the export helper sets this). A 1 m cube from Blender must be exactly 1 m in Unity. Test this first (Phase 0 exit check).

## 2. Character heights (**proposed**)

All six use one body rig, scaled and proportioned per person.

| Character | Height | Build |
|---|---|---|
| Vahl | 1.80 m | Narrow, upright |
| Okafor | 1.78 m | Lean |
| Brandt | 1.76 m | Broad, soft |
| Quinlan | 1.72 m | Square, solid |
| Reyes | 1.72 m | Stocky, broad |
| Hale | 1.60 m | Small, hunched |

## 3. Triangle budgets (**proposed**)

| Asset | Budget |
|---|---|
| Kit piece | 50–300 |
| Small prop | 100–500 |
| Hero prop (snowcat, scanner, analyser, radio rack) | 2,000–4,000 |
| Character body (with clothes) | 1,500–2,500 |
| Head (with hair, hat or hood, and mouth and brow detail) | 800–1,500 |

Heads must have enough faces around the brows, eye sockets and mouth line to carry the shape keys. Keep that topology clean.

## 4. The palette atlas

One texture serves almost every surface.

- File: `art/source/palette/tex_palette.png`, built by `make_palette.py`. **64 × 128 pixels**: 8 columns by 16 rows of 8×8-pixel cells. (The production plan said 64×64; characters needed more rows.)
- Each row is a colour family. Column 0 is the darkest shade, column 4 the base colour, column 7 the lightest.
- Rows 0–7: concrete, phosphor green, amber, alarm red, institutional blue, mustard and wood, teal paint, cream equipment. The column 4 and column 7 values of the first rows are the art bible palette colours.
- Rows 8–15: pale skin, deep skin, charcoal and silver, sandy hair, rust, olive and sage, slate blue, bone cloth.
- `palette.json` lists every colour with its name (`rust_4`), hex and UV. `ha_palette.gpl` is the same list for Aseprite, GIMP and Inkscape.
- **How a model uses it:** every face's UVs point at the centre of one cell. No unwrapping. In Blender, select faces in Edit Mode and run `ha_palette.paint_selected_faces("rust_4")`.
- Outfit colours in `CHARACTER_BIBLE.md` are targets. Choose the nearest cell, and add a new row if none fits.
- **Not in the atlas:** the glyph, stripes, grate, frost edge and numerals are small separate decal textures with alpha. Whether they share one decal atlas or sit on a second material is settled in Phase 1.

## 5. Folders

```
art/
  source/            working files: .blend, .svg, .aseprite, palette script
  reference/         turnarounds and other reference images
  concepts/          concept art (v1..v4, style tests)
client/Assets/HiddenAgenda/Art/
  Models/{Kit,Props,Vehicles,Characters,Heads}/   exported .fbx
  Textures/                                        exported .png
  Materials/                                       mat_palette and a decal material
```

The import rules (§7) depend on those folder names.

## 6. Naming

Lower snake case, `<type>_<subject>_<variant>`:

| Type | Example |
|---|---|
| `kit_` | `kit_wall_doorway` |
| `prop_` | `prop_sample_case` |
| `veh_` | `veh_snowcat` |
| `char_` | `char_body`, `char_vahl_head` |
| `tex_` | `tex_palette`, `tex_glyph_htas_64` |
| `mat_` | `mat_palette` |
| `sfx_`, `amb_`, `mus_` | `sfx_door_heavy_open`, `amb_lab_b`, `mus_menu` |

Shape keys on heads (same names on all six): emotions `emo_neutral`, `emo_smile`, `emo_frown`, `emo_fear`, `emo_anger`, `emo_shock`; mouth shapes `vis_closed`, `vis_open`, `vis_wide`, `vis_round`, `vis_tuck`, `vis_rest`.

## 7. Blender and Unity settings

**Blender** (`art/source/blender/`)
- Start every file from `ha_template.blend` (made by `make_template.py`): metric units, scale 1, collections `Kit`, `Props`, `Vehicles`, `Characters`, `Heads`, the `mat_palette` material and a `Reference` collection with a 1 m cube, a 3 m wall and a 1.75 m block. Never export `Reference`.
- Export with `export_fbx.export_collection(...)`: selection only, FBX scale all, apply unit scale, forward -Z, up Y, face smoothing, no leaf bones. Static meshes bake the axis transform; rigs do not.

**Unity** (`client/Assets/HiddenAgenda/Editor/ArtImportPostprocessor.cs`, applied automatically)
- Textures in `Art/Textures`: point filtering, no mipmaps, no compression, no power-of-two scaling. The palette is clamped.
- Models in `Art/Models`: scale from file, global scale 1, no materials imported (assign `mat_palette`), no cameras or lights, mesh compression off, not readable. Kit pieces get a second UV set for baked lighting. `char_body*` is imported as Humanoid.
- Create the shared material once with **HA > Art > Create Palette Material**.
- These scripts have not been run yet (no Unity or Blender here). Treat the first import as the test.

## 8. Render

- 3D world: internal 480p (854×480 at 16:9), point-filtered upscale, then dithering, scanlines, vignette and a light chromatic fringe. Feeds: 320×240. Heads: 128–160 px render texture.
- UI (terminal, conversation text, HUD, menus): native resolution, pixel font.
- Test the 480p upscale at 1080p and 1440p in Phase 1: 480p is a 2.25× step at 1080p, which gives uneven pixels unless the upscale is handled.

## 9. Tools and settings

| Tool | Choice | Notes |
|---|---|---|
| Pixel editor | **Aseprite** | Load `ha_palette.gpl` as the palette (Palette menu > Load Palette). Work at 1× with no anti-aliasing. Save `.aseprite` sources in `art/source/pixel/`. Export PNG. |
| Vector editor | **Inkscape** (free, open source) | The glyph is SVG. Figma has a free tier but needs an account. Affinity is, I believe, now free too; check before relying on it. |
| 3D | **Blender** | Version 4.x. Not tested with the scripts yet. |
| Engine | **Unity 6, URP** | As in the existing client. |

### Fonts (chosen)

You chose these. Licence checks are still to do when each font is downloaded; record them in `client/THIRD_PARTY.md`.

Superseded table below kept for the alternatives considered.

### Fonts: alternatives considered

OFL or commercial only; record the one chosen in `client/THIRD_PARTY.md`. Verify each licence on the font's page when you download it. I have not checked them from here.

| Use | Candidates | My lean |
|---|---|---|
| Terminal and conversation text | VT323, IBM Plex Mono (both named in `docs/07` §6), Share Tech Mono | VT323 for the pixel look at native resolution; check it stays readable at small sizes |
| Stencil lettering (walls, doors, "HTAS POLAR DIVISION") | Saira Stencil One, Stardos Stencil, Allerta Stencil | Saira Stencil One looks the most industrial; confirm against the concepts |
| UI labels (institutional grotesk) | Archivo, Barlow, IBM Plex Sans Condensed | Barlow or Archivo |

## 10. Git

- `.gitattributes` stores `.blend`, `.fbx`, `.aseprite`, `.psd`, the art and Art-folder PNGs, and audio under LFS. Install Git LFS before committing any of them: `brew install git-lfs && git lfs install`. Git LFS is not installed on this machine, so the rules are untested.
- Blender backups (`*.blend1`) are ignored.

## 11. Phase 0 exit check

1. Run `make_palette.py`: done (this change).
2. Open `ha_template.blend` (run `make_template.py` first), add a 1 m cube, export it with `export_fbx`, and drop it in `Art/Models/Props`.
3. In Unity it must be 1 m wide, show the palette colour you painted, and be sharp, not blurred.
4. If any step fails, fix the script and update this page.

