@echo off
:: run.bat — Launch the Numismatic & Philately Collection Manager (Windows).
::
:: Ensures the .venv virtual environment exists, installs dependencies from
:: requirements.txt, verifies every dependency is importable, then launches the
:: app using the venv's Python.
setlocal EnableDelayedExpansion

:: Change to the directory containing this script.
cd /d "%~dp0"

set VENV_DIR=.venv
set REQ_FILE=requirements.txt
set VENV_PYTHON=%VENV_DIR%\Scripts\python.exe

:: Create the virtual environment if it does not exist.
if not exist "%VENV_PYTHON%" (
    echo Creating virtual environment at %VENV_DIR% ...
    python -m venv "%VENV_DIR%"
)

:: Upgrade pip and install dependencies.
echo Installing dependencies from %REQ_FILE% ...
REM Keep pip's cache inside the app folder (default is %LOCALAPPDATA%\pip\Cache).
set "PIP_CACHE_DIR=%~dp0.pip-cache"
"%VENV_PYTHON%" -m pip install --upgrade pip >nul 2>&1
"%VENV_PYTHON%" -m pip install -r "%REQ_FILE%"
if errorlevel 1 (
    echo ERROR: failed to install dependencies from %REQ_FILE%.
    exit /b 1
)

:: Verify every dependency listed in requirements.txt is importable before
:: launching the app. This catches missing/broken installs early with a clear
:: message rather than an opaque ModuleNotFoundError after startup.
echo Verifying dependencies ...
set MISSING=0
for /f "tokens=* delims= " %%i in (%REQ_FILE%) do (
    set line=%%i
    :: Strip leading/trailing whitespace crudely.
    set "line=!line: =!"
    :: Skip blank lines and comments.
    if "!line:~0,1!"=="#" goto :next
    if "!line!"=="" goto :next
    :: Extract the bare package name (drop version specifiers, extras, markers).
    for /f "tokens=1 delims=<>=!~[; " %%p in ("!line!") do set pkg=%%p
    if "!pkg!"=="" goto :next
    :: Map known package names to their import names.
    set import_name=!pkg!
    if "!pkg!"=="fpdf2" set import_name=fpdf
    if "!pkg!"=="Pillow" set import_name=PIL
    if "!pkg!"=="googlesearch-python" set import_name=googlesearch
    if "!pkg!"=="pyqt6-webengine" set import_name=PyQt6.QtWebEngineWidgets
    "%VENV_PYTHON%" -c "import !import_name!" >nul 2>&1
    if errorlevel 1 (
        echo ERROR: dependency '!pkg!' (imports as '!import_name!') is not installed.
        set MISSING=1
    )
    :next
)

if !MISSING! neq 0 (
    echo One or more dependencies are missing. Re-run run.bat to retry installation.
    exit /b 1
)

:: Launch the application.
echo Starting Numis ...
"%VENV_PYTHON%" numis.py
