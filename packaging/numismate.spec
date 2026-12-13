# PyInstaller spec for Numismate (PKG-1).
#
# Build:  pyinstaller --noconfirm packaging/numismate.spec
# Output: dist/Numismate/  - a self-contained folder; run Numismate(.exe).
#
# contents_directory="." puts ui/, resources/, app_icons/ and the libraries
# beside the executable, so the app folder works exactly like a source
# checkout: Numis.db, numis.ini, Backup/, .tmp/ and .webengine/ are created
# next to the executable and nothing is written anywhere else.
# (An AppImage or Flatpak is read-only, which is why neither is used.)
# -*- mode: python ; coding: utf-8 -*-
import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))  # noqa: F821 (PyInstaller global)

# Personal collection images are never packaged (only the empty folders).
PERSONAL = {"Currencies", "Coins", "Postages"}


def data_tree(folder):
    """(source, dest_dir) pairs for every file under ROOT/folder."""
    pairs = []
    base = os.path.join(ROOT, folder)
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        rel = os.path.relpath(dirpath, ROOT)
        parts = rel.split(os.sep)
        personal = len(parts) >= 2 and parts[0] == "resources" and parts[1] in PERSONAL
        for name in filenames:
            if personal and name != ".gitkeep":
                continue
            pairs.append((os.path.join(dirpath, name), rel))
    return pairs


datas = data_tree("ui") + data_tree("resources") + data_tree("app_icons")
datas += [
    (os.path.join(ROOT, "modules", "banknote_ws.json"), "modules"),
    (os.path.join(ROOT, "numis.ini.example"), "."),
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "README.md"), "."),
]

if sys.platform == "win32":
    icon = os.path.join(ROOT, "app_icons", "numis.ico")
elif sys.platform == "darwin":
    icon = os.path.join(ROOT, "app_icons", "numis.png")
else:
    icon = None

a = Analysis(  # noqa: F821
    [os.path.join(ROOT, "numis.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=["googlesearch"],
    # Optional document scanner extra and dev tools are not shipped.
    excludes=[
        "cv2", "skimage", "modules.scanner", "pytest", "mypy", "ruff", "tkinter",
        # Qt modules the app never imports (QtWebEngine needs Qml/Quick, so
        # those stay).
        "PyQt6.QtMultimedia", "PyQt6.QtQuick3D", "PyQt6.QtTest", "PyQt6.QtSensors",
        "PyQt6.QtTextToSpeech", "PyQt6.QtRemoteObjects", "PyQt6.QtBluetooth",
        "PyQt6.QtNfc", "PyQt6.QtSerialPort", "PyQt6.QtSpatialAudio", "PyQt6.QtPdf",
        "PyQt6.QtSql", "PyQt6.QtSvgWidgets", "PyQt6.QtDesigner", "PyQt6.QtHelp",
    ],
    noarchive=False,
)

# Drop Qt pieces pulled in as dependencies that the app never uses. QML
# modules are only needed by QtQuick apps; translations except the WebEngine
# locales (which Chromium needs) and Qt's own strings only add size.
_DROP_LIBS = ("Quick3D", "QuickControls2", "QuickDialogs2", "QuickTimeline", "Multimedia",
              "SpatialAudio", "TextToSpeech", "Sensors", "RemoteObjects", "Pdf")


def _keep(dest):
    d = dest.replace(os.sep, "/")
    if "/Qt6/qml/" in d:
        return False
    if "/Qt6/translations/" in d:
        name = os.path.basename(d)
        if "qtwebengine_locales" in d:  # Chromium UI strings; falls back to en-US
            return name in ("en-US.pak", "en-GB.pak")
        return name.startswith("qtbase_")
    name = os.path.basename(d)
    return not (name.startswith("libQt6") and any(k in name for k in _DROP_LIBS))


a.binaries = [b for b in a.binaries if _keep(b[0])]
a.datas = [x for x in a.datas if _keep(x[0])]
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Numismate",
    console=False,
    icon=icon,
    contents_directory=".",
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Numismate",
)
