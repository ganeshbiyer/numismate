# Dependencies — Numismatic & Philately Collection Manager

This document lists the Python dependencies for Numis, how to install them on
Linux, Windows, and macOS, and how to run the app either from the provided
launcher scripts or from a global (system-wide) Python environment.

## Runtime dependencies

All runtime dependencies are pinned in `requirements.txt`:

| Package | Purpose |
|---------|---------|
| PyQt6 | GUI framework |
| pandas | Data handling |
| Pillow | Image processing / thumbnails |
| pydantic | Settings validation |
| googlesearch-python | Search integration (Find button) |
| fpdf2 | PDF export |
| pyqt6-webengine | World map and browser dialog (embedded web view) |

Optional, for the experimental document scanner only (`pip install -e ".[scanner]"`):

| Package | Purpose |
|---------|---------|
| opencv-python | Image processing |
| numpy | Arrays |
| scikit-image | Thresholding |

## Option 1 — Use the launcher script (recommended)

Each platform has a launcher that creates a `.venv` virtual environment in the
project folder, installs dependencies from `requirements.txt`, and starts the
app:

| Platform | Script |
|----------|--------|
| Linux | `./run.sh` |
| Windows | `run.bat` (double-click) |
| macOS | `./run_mac.sh` |

The launcher handles dependency installation automatically, so you don't need
to install anything manually beforehand beyond Python itself.

## Option 2 — Manual virtual environment

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python numis.py

# Windows (Command Prompt)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python numis.py
```

## Option 3 — Global (system-wide) install

If you prefer to install dependencies into your global Python environment
instead of a virtual environment:

```bash
# Linux / macOS
pip install -r requirements.txt
python numis.py

# Windows
pip install -r requirements.txt
python numis.py
```

> **Note:** Global installs can conflict with other Python projects on your
> system. A virtual environment (Option 1 or 2) is recommended.

---

## Platform-specific setup

### Linux

**Python**

Most distributions ship Python 3. If `python3` is missing:

```bash
# Debian / Ubuntu / Mint
sudo apt update
sudo apt install python3 python3-venv python3-pip

# Fedora
sudo dnf install python3 python3-pip

# Arch
sudo pacman -S python python-pip
```

**Qt system libraries** (required by PyQt6 on some minimal installs):

```bash
# Debian / Ubuntu / Mint
sudo apt install libxcb-xinerama0 libxcb-icccm4 libxcb-image0 \
    libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
    libxcb-shape0 libxcb-shm0 libxcb-xfixes0 libxcb-xkb1 \
    libxkbcommon-x11-0
```

**Run**

```bash
cd Numismate
chmod +x run.sh
./run.sh
```

---

### Windows

**Python**

Download and install Python 3.10+ from https://www.python.org/. During
installation, check **"Add Python to PATH"** so `python` and `pip` are
available from the command prompt.

**Run**

Double-click `run.bat`, or open Command Prompt / PowerShell in the
`Numismate` folder and run:

```cmd
run.bat
```

If you prefer to install globally:

```cmd
pip install -r requirements.txt
python numis.py
```

---

### macOS

**Python**

macOS ships with a system Python, but it is outdated and should not be used
for development. Install Python 3.10+ via Homebrew:

```bash
# Install Homebrew if you don't have it
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Python
brew install python@3.11
```

**Run**

```bash
cd Numismate
chmod +x run_mac.sh
./run_mac.sh
```

If you prefer to install globally:

```bash
pip3 install -r requirements.txt
python3 numis.py
```

---

## Verifying dependencies

Each launcher script checks that every package listed in `requirements.txt`
is importable before starting the app. If a dependency is missing, the script
prints a clear error and exits with code 1.

To verify manually:

```bash
python -c "import PyQt6; import pandas; import PIL; import pydantic; import googlesearch; import fpdf; print('All dependencies OK')"
```

---

## Development dependencies

Optional, only needed for linting, type-checking, and tests:

| Package | Purpose |
|---------|---------|
| ruff | Linting |
| mypy | Static type checking |
| pytest | Test runner |

```bash
pip install ruff mypy pytest
ruff check .
mypy .
pytest
```
