#!/usr/bin/env bash
# run_mac.sh — Launch the Numismatic & Philately Collection Manager (macOS).
#
# Ensures the .venv virtual environment exists, installs dependencies from
# requirements.txt, verifies every dependency is importable, then launches the
# app using the venv's Python.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR=".venv"
REQ_FILE="requirements.txt"
VENV_PYTHON="$VENV_DIR/bin/python"

# Create the virtual environment if it does not exist.
if [ ! -x "$VENV_PYTHON" ]; then
    echo "Creating virtual environment at $VENV_DIR ..."
    python3 -m venv "$VENV_DIR"
fi

# Upgrade pip and install dependencies.
echo "Installing dependencies from $REQ_FILE ..."
# Keep pip's cache inside the app folder (default is ~/Library/Caches/pip).
export PIP_CACHE_DIR="$SCRIPT_DIR/.pip-cache"
"$VENV_PYTHON" -m pip install --upgrade pip >/dev/null 2>&1
"$VENV_PYTHON" -m pip install -r "$REQ_FILE"

# Verify every dependency listed in requirements.txt is importable before
# launching the app. This catches missing/broken installs early with a clear
# message rather than an opaque ModuleNotFoundError after startup.
echo "Verifying dependencies ..."
MISSING=0
while IFS= read -r line || [ -n "$line" ]; do
    # Strip leading/trailing whitespace.
    line="$(echo "$line" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
    # Skip blank lines and comments.
    [ -z "$line" ] && continue
    case "$line" in
        \#*) continue ;;
    esac
    # Extract the bare package name (drop version specifiers, extras, markers).
    pkg="$(echo "$line" | sed -e 's/[<>=!~].*//' -e 's/\[.*//' -e 's/;.*//' -e 's/[[:space:]]*$//')"
    [ -z "$pkg" ] && continue
    # fpdf2 provides the 'fpdf' import name; map known aliases here.
    import_name="$pkg"
    case "$pkg" in
        fpdf2) import_name="fpdf" ;;
        PyQt6) import_name="PyQt6" ;;
        Pillow) import_name="PIL" ;;
        googlesearch-python) import_name="googlesearch" ;;
        pyqt6-webengine) import_name="PyQt6.QtWebEngineWidgets" ;;
    esac
    if ! "$VENV_PYTHON" -c "import $import_name" >/dev/null 2>&1; then
        echo "ERROR: dependency '$pkg' (imports as '$import_name') is not installed."
        MISSING=1
    fi
done < "$REQ_FILE"

if [ "$MISSING" -ne 0 ]; then
    echo "One or more dependencies are missing. Re-run ./run_mac.sh to retry installation."
    exit 1
fi

# Launch the application.
echo "Starting Numis ..."
exec "$VENV_PYTHON" numis.py
