"""Export one collection from Blender as an FBX that Unity imports at the right size.

Use inside Blender, with the ha_template.blend settings (metres, scale 1):

    import sys
    sys.path.append("/path/to/art/source/blender")
    import export_fbx
    export_fbx.export_collection("Kit", "kit_wall_doorway", "Kit")

The file goes to ``client/Assets/HiddenAgenda/Art/Models/<subfolder>/<file_name>.fbx``.
Subfolders: Kit, Props, Vehicles, Characters, Heads. The Unity import rules in
``client/Assets/HiddenAgenda/Editor/ArtImportPostprocessor.cs`` key off those folder names.

For a rigged character pass ``rigged=True``. Static meshes bake the axis change into
the mesh; rigs must not.

Not tested inside Blender yet. Check the first export against a 1 m cube in Unity.
"""

from pathlib import Path

import bpy

MODELS_DIR = Path(__file__).resolve().parents[3] / "client" / "Assets" / "HiddenAgenda" / "Art" / "Models"


def export_collection(collection_name: str, file_name: str, subfolder: str, rigged: bool = False) -> Path:
    """Export every object in a collection to an FBX file.

    Args:
        collection_name: The Blender collection to export.
        file_name: The file name without extension, such as "prop_sample_case".
        subfolder: One of Kit, Props, Vehicles, Characters, Heads.
        rigged: True for a mesh with an armature.

    Returns:
        The path of the written file.
    """
    collection = bpy.data.collections[collection_name]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.all_objects:
        obj.select_set(True)

    output_dir = MODELS_DIR / subfolder
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{file_name}.fbx"

    object_types = {"MESH", "ARMATURE"} if rigged else {"MESH"}
    bpy.ops.export_scene.fbx(
        filepath=str(output_path),
        use_selection=True,
        object_types=object_types,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=not rigged,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=rigged,
    )
    return output_path

