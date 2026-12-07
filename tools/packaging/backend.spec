# PyInstaller spec for the one-folder backend (docs/09 §8). Run through build_backend.py, which
# also copies content/, schemas/, models/ and llama-server beside the executable.
# ruff: noqa

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

HERE = Path(SPECPATH)
BACKEND = HERE.parents[1] / "backend"
NAME = "hidden-agenda-backend"

hidden = [m for m in collect_submodules("hidden_agenda") if not m.startswith("hidden_agenda.tools")]
hidden += collect_submodules("uvicorn")
hidden += collect_submodules("websockets")
hidden += collect_submodules("keyring")
datas = [(str(BACKEND / "hidden_agenda" / "api" / "static"), "hidden_agenda/api/static")]

analysis = Analysis(
    [str(HERE / "entry.py")],
    pathex=[str(BACKEND)],
    datas=datas,
    hiddenimports=hidden,
    excludes=["pytest", "mypy"],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    console=True,
    upx=False,
)
coll = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name=NAME)
