# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Chat & Image desktop application."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None
ROOT = Path(SPECPATH)
BACKEND = ROOT
STATIC = BACKEND / "static"
SEED = BACKEND / "seed_data"

datas = []
if STATIC.exists():
    datas.append((str(STATIC), "static"))
if SEED.exists():
    datas.append((str(SEED), "seed_data"))

# LiteLLM ships JSON data files required at import time in frozen builds.
datas += collect_data_files("litellm")
# Bundled cl100k_base tokenizer cache used by LiteLLM offline.
datas += collect_data_files("litellm", subdir="litellm_core_utils/tokenizers")

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "litellm",
    "litellm.litellm_core_utils",
    "litellm.litellm_core_utils.get_model_cost_map",
    "litellm.llms",
    "multipart",
    "yaml",
    "pydantic_settings",
    "webview",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "clr_loader",
    "pythonnet",
    "tiktoken",
    "tiktoken_ext",
    "tiktoken_ext.openai_public",
]
hiddenimports += collect_submodules("litellm")
hiddenimports += collect_submodules("tiktoken_ext")

a = Analysis(
    [str(BACKEND / "run_desktop.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(BACKEND / "pyi_rth_tiktoken.py")],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ChatAndImage",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
