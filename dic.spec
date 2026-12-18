# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Dic: portable onedir build, like the sibling Write app.
# Build:  pyinstaller dic.spec --noconfirm

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = [
    ("assets/fonts", "assets/fonts"),
    ("assets/sounds", "assets/sounds"),
    ("assets/icons", "assets/icons"),
    ("assets/silero_vad.onnx", "assets"),
    ("models/README.txt", "models"),
]
datas += collect_data_files("sounddevice")
binaries = collect_dynamic_libs("onnxruntime") + collect_dynamic_libs("sounddevice")

hiddenimports = [
    "onnxruntime",
    "sounddevice",
    "sounddevice.libs",
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
]

a = Analysis(
    ["dic.pyw"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Dic",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/icons/dic.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Dic-exe",
)
