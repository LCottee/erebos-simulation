"""Point selected faces at a colour in the shared palette atlas.

Use inside Blender, in Edit Mode, with faces selected:

    import sys
    sys.path.append("/path/to/art/source/blender")
    import ha_palette
    ha_palette.paint_selected_faces("concrete_4")

Every colour name is in ``art/source/palette/palette.json``
(for example ``amber_4``, ``rust_3``, ``skin_pale_4``).

Not tested inside Blender yet. Report any error from the first real use.
"""

import json
from pathlib import Path

import bmesh
import bpy

PALETTE_JSON = Path(__file__).resolve().parents[1] / "palette" / "palette.json"


def load_palette() -> dict[str, tuple[float, float]]:
    """Read the colour list and return {name: (u, v)} for every colour."""
    entries = json.loads(PALETTE_JSON.read_text())
    return {entry["name"]: (entry["u"], entry["v"]) for entry in entries}


def paint_selected_faces(colour_name: str) -> int:
    """Set the UVs of every selected face to the centre of one palette cell.

    Args:
        colour_name: A name from palette.json, such as "concrete_4".

    Returns:
        The number of faces painted.
    """
    palette = load_palette()
    if colour_name not in palette:
        raise KeyError(f"Unknown palette colour {colour_name!r}")
    u, v = palette[colour_name]

    mesh = bpy.context.edit_object.data
    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    painted = 0
    for face in bm.faces:
        if not face.select:
            continue
        for loop in face.loops:
            loop[uv_layer].uv = (u, v)
        painted += 1
    bmesh.update_edit_mesh(mesh)
    return painted

