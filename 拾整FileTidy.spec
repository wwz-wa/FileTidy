# -*- mode: python ; coding: utf-8 -*-

import os

# 正常安装依赖时保持为空；特殊隔离构建可用 FILETIDY_EXTRA_PATH 指定 Qt 路径。
EXTRA_PATH = os.environ.get("FILETIDY_EXTRA_PATH", "").strip()
PATHEX = ["."] + ([EXTRA_PATH] if EXTRA_PATH else [])

# 仅打包实际使用的 Qt Widgets 组件；core/ui 会自动进入 PYZ，不再作为数据重复打包。
EXCLUDED_MODULES = [
    "PySide6.QtNetwork",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPrintSupport",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtSvg",
    "PySide6.QtSvgWidgets",
    "tkinter",
]

a = Analysis(
    ["app.py"],
    pathex=PATHEX,
    binaries=[],
    datas=[
        ("assets/app_icon.ico", "assets"),
        ("assets/app_icon.png", "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
    optimize=2,
)
pyz = PYZ(a.pure)

# 普通 Widgets 界面不使用网络、SVG 与 OpenGL 软件渲染；offscreen 保留用于验证。
EXCLUDED_BINARIES = {
    "qt6network.dll",
    "qt6svg.dll",
    "opengl32sw.dll",
    "qicns.dll",
    "qtga.dll",
    "qwbmp.dll",
    "qsvg.dll",
    "qsvgicon.dll",
    "qminimal.dll",
}
a.binaries = [
    entry
    for entry in a.binaries
    if entry[0].replace("\\", "/").split("/")[-1].lower() not in EXCLUDED_BINARIES
]

# 绿色目录版只需解压一次，避免 onefile 每次启动都解压全部 Qt 运行库。
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="拾整FileTidy",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=["assets/app_icon.ico"],
    version="version_info.txt",
    manifest="app.manifest",
)
collection = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="拾整FileTidy",
)
