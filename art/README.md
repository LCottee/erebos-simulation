# art/source

Working files (not exported game assets).

| Folder | Holds | Made with |
|---|---|---|
| `palette/` | The shared palette atlas (`tex_palette.png`), its colour list (`palette.json`) and the script that builds both | Python + Pillow |
| `blender/` | The Blender template script, a face-colouring helper, the FBX export helper, and later every `.blend` | Blender |
| `vector/` | The HTAS glyph and its brief, later the icon sheets | Inkscape |
| `pixel/` | Pixel art sources (`.aseprite`): icons, small textures | Aseprite |

Exports go to `client/Assets/HiddenAgenda/Art/` (see `../TECHNICAL_SPEC.md`).

## One-off setup

1. Install Git LFS: `brew install git-lfs && git lfs install`. Then the binary files in `.gitattributes` are stored as LFS.
2. Build the palette: `python3 art/source/palette/make_palette.py` (needs `pip install pillow`).
3. Build the Blender template: `blender --background --python art/source/blender/make_template.py`.
4. Open the Unity project once so it imports the texture, then run **HA > Art > Create Palette Material**.

