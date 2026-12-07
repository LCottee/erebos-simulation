"""Build the shared palette atlas and its colour list.

Run from anywhere: ``python3 art/source/palette/make_palette.py``.

Writes four files:
    art/source/palette/tex_palette.png   the atlas image
    art/source/palette/palette.json      colour name -> cell, hex and UV centre
    art/source/palette/ha_palette.gpl    the same colours as a palette file (Aseprite, GIMP, Inkscape)
    client/Assets/HiddenAgenda/Art/Textures/tex_palette.png   copy used by Unity

The atlas is 8 columns by 16 rows of 8x8-pixel cells (64x128 pixels). Each row
is one colour family. Column 0 is the darkest shade and column 7 the lightest.
Every face of every model points its UVs at the centre of one cell, so a whole
station shares one material and one texture.

Requires Pillow (``pip install pillow``).
"""

import json
from pathlib import Path

from PIL import Image

CELL_PIXELS = 8
COLUMNS = 8
ROWS = 16

REPO_ROOT = Path(__file__).resolve().parents[3]
OUTPUT_DIR = Path(__file__).resolve().parent
UNITY_TEXTURE_DIR = REPO_ROOT / "client/Assets/HiddenAgenda/Art/Textures"

# Each row is (family name, dark, base, light). The base colour sits at
# column 4. Shades between the anchors are blended in a straight line.
# Rows 0-7 are for rooms, props and UI. Rows 8-15 are for characters.
ROW_ANCHORS = [
    ("concrete", "#07080A", "#5C5E5A", "#C9D6CF"),
    ("phosphor_green", "#0B1A10", "#7FBF8E", "#D3F0D9"),
    ("amber", "#2B1A06", "#E0A040", "#F6D9A0"),
    ("alarm_red", "#2A0A09", "#C2302A", "#EE9A93"),
    ("institutional_blue", "#0F1A26", "#3E5872", "#A9BDD0"),
    ("mustard_wood", "#20160A", "#8A6A3A", "#D9C08A"),
    ("teal_paint", "#08141A", "#2F5A5E", "#8FB5B2"),
    ("cream_equipment", "#1D1B16", "#9A9684", "#E3DFCF"),
    ("skin_pale", "#1F1C15", "#A89E80", "#D8D2BC"),
    ("skin_deep", "#0F0A07", "#5A4030", "#A58263"),
    ("charcoal_silver", "#08090A", "#2A2E31", "#B9BEC2"),
    ("hair_sandy", "#1A140C", "#8A7650", "#CDBB92"),
    ("rust", "#2B170A", "#9A5F2E", "#D9A878"),
    ("olive_sage", "#14130C", "#5F7A63", "#A9C3AE"),
    ("slate_blue", "#0B1015", "#4A5E72", "#AEBDCB"),
    ("bone_cloth", "#1A1915", "#8A8774", "#D8D5C6"),
]
BASE_COLUMN = 4


def hex_to_rgb(colour: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' to an (r, g, b) tuple."""
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def blend(start: tuple[int, int, int], end: tuple[int, int, int], fraction: float) -> tuple[int, int, int]:
    """Return the colour a given fraction of the way from start to end."""
    return tuple(round(a + (b - a) * fraction) for a, b in zip(start, end))  # type: ignore[return-value]


def shade_row(dark: str, base: str, light: str) -> list[tuple[int, int, int]]:
    """Build the eight shades of one family, darkest first."""
    dark_rgb, base_rgb, light_rgb = hex_to_rgb(dark), hex_to_rgb(base), hex_to_rgb(light)
    shades = []
    for column in range(COLUMNS):
        if column <= BASE_COLUMN:
            shades.append(blend(dark_rgb, base_rgb, column / BASE_COLUMN))
        else:
            shades.append(blend(base_rgb, light_rgb, (column - BASE_COLUMN) / (COLUMNS - 1 - BASE_COLUMN)))
    return shades


def main() -> None:
    """Write the atlas image, the colour list and the Unity copy."""
    atlas = Image.new("RGB", (COLUMNS * CELL_PIXELS, ROWS * CELL_PIXELS))
    colours = []
    for row, (family, dark, base, light) in enumerate(ROW_ANCHORS):
        for column, rgb in enumerate(shade_row(dark, base, light)):
            for dx in range(CELL_PIXELS):
                for dy in range(CELL_PIXELS):
                    atlas.putpixel((column * CELL_PIXELS + dx, row * CELL_PIXELS + dy), rgb)
            colours.append(
                {
                    "name": f"{family}_{column}",
                    "family": family,
                    "row": row,
                    "column": column,
                    "hex": "#%02X%02X%02X" % rgb,
                    # UV origin is the bottom left, so row 0 (top of the image) has the highest v.
                    "u": (column + 0.5) / COLUMNS,
                    "v": 1.0 - (row + 0.5) / ROWS,
                }
            )

    atlas.save(OUTPUT_DIR / "tex_palette.png")
    (OUTPUT_DIR / "palette.json").write_text(json.dumps(colours, indent=2) + "\n")
    gpl_lines = ["GIMP Palette", "Name: Hidden Agenda", f"Columns: {COLUMNS}", "#"]
    for colour in colours:
        red, green, blue = hex_to_rgb(colour["hex"])
        gpl_lines.append(f"{red:3d} {green:3d} {blue:3d} {colour['name']}")
    (OUTPUT_DIR / "ha_palette.gpl").write_text("\n".join(gpl_lines) + "\n")
    UNITY_TEXTURE_DIR.mkdir(parents=True, exist_ok=True)
    atlas.save(UNITY_TEXTURE_DIR / "tex_palette.png")
    print(f"Wrote {len(colours)} colours to {OUTPUT_DIR} and {UNITY_TEXTURE_DIR}")


if __name__ == "__main__":
    main()

