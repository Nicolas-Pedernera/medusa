# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado del cliente de escritorio Medusa con PyInstaller.

Uso:
    pyinstaller packaging/Medusa.spec --noconfirm

Genera:
    dist/Medusa/           (Linux y Windows)
    dist/Medusa.app        (macOS)
"""
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ICONS = ROOT / "packaging" / "icons"

datas = [
    (str(ROOT / "medusa" / "client" / "assets"), "medusa/client/assets"),
    (str(ROOT / "medusa" / "server" / "web"), "medusa/server/web"),
]

# URL del servidor público incluida en los instaladores. El workflow de release
# la copia antes de empaquetar; en desarrollo no existe y se usa localhost.
default_server = ROOT / "medusa" / "client" / "default_server.txt"
if default_server.exists():
    datas.append((str(default_server), "medusa/client"))

# Uvicorn arma el servidor embebido con imports dinámicos: hay que declararlos.
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan.on",
    "websockets.legacy",
]

a = Analysis(
    [str(ROOT / "run_client.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

icon = ICONS / ("medusa.ico" if sys.platform == "win32" else "medusa.png")
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Medusa",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(icon),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Medusa",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Medusa.app",
        icon=str(ICONS / "medusa.icns"),
        bundle_identifier="com.medusa.messenger",
        info_plist={
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "CFBundleDisplayName": "Medusa",
        },
    )
