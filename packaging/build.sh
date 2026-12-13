#!/usr/bin/env bash
# Build a self-contained Numismate folder with PyInstaller (Linux / macOS).
#   ./packaging/build.sh          -> dist/Numismate-<os>-<arch>.tar.gz
# Uses its own build venv inside the repo (.build-venv), so nothing is
# installed system-wide.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VENV=.build-venv
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
export PIP_CACHE_DIR="$ROOT/.pip-cache"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r requirements.txt "pyinstaller>=6.16"

rm -rf build dist
"$VENV/bin/pyinstaller" --noconfirm --distpath dist --workpath build packaging/numismate.spec

# Smoke test the build: start, create a fresh database, open the main
# window, quit. Runs in a throw-away copy so dist/ stays clean.
TMP="$(mktemp -d)"
cp -r dist/Numismate "$TMP/"
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" NUMIS_SMOKE_TEST=5 \
    "$TMP/Numismate/Numismate" >/dev/null 2>&1 || true
cat "$TMP/Numismate/smoke-result.txt"
grep -q "SMOKE OK" "$TMP/Numismate/smoke-result.txt"
rm -rf "$TMP"

OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH="$(uname -m)"
tar -C dist -czf "dist/Numismate-$OS-$ARCH.tar.gz" Numismate
echo "Built dist/Numismate-$OS-$ARCH.tar.gz"
