# Numismate

A PyQt6 desktop app for managing a collection of **banknotes, coins and postage
stamps**, backed by a local SQLite database.

## Features

* Three collections: Currencies (banknotes), Coins and Postages (stamps)
* Continent → country tree with item counts, and a responsive thumbnail grid
* Item editor with front/back images: New, Edit, Duplicate, Delete
* Filters by continent, country, theme, material, grade, year and more
* Interactive world map coloured by how many items you hold per country,
  computed live from the database; countries without a shape on the map
  (historical states etc.) are listed beside it
* PDF catalogue export for all three collections, CSV export, country import from CSV
* Find: open an item on Numista or Colnect, a banknote's country page on banknote.ws, plus best-effort Google results
* Tools > Check Images: image files no item uses, and items whose image is missing
* Master data editors for continents, grades and materials
* Automatic database backups before schema upgrades
* Everything the app writes stays inside its own folder

## Screenshots

| |
|---|
| ![Main window: country tree and banknote grid](docs/screenshots/main-window.png) |
| **Main window**: continent → country tree and the thumbnail grid |
| ![Item editor](docs/screenshots/editor-window.png) |
| **Item editor**: details, front and back images, Find |
| ![Item editor: front image](docs/screenshots/editor-front-image.png) | 
| **Front image** | 
| ![Item editor: back image](docs/screenshots/editor-back-image.png) |
| **Back image** |
| ![Collections > Postages](docs/screenshots/postages.png) |
| **Postages Example**: manage Postages and Stamps (System Theme Aware) |
| ![World map coloured by items per country](docs/screenshots/world-map.png) |
| **World map**: countries coloured by how many items you hold |
| ![Filter dialog](docs/screenshots/filters.png) |
| **Filters**: continent, country, theme, grade, year and more |
| ![PDF catalogue page](docs/screenshots/pdf-catalogue.png) |
| **PDF catalogue**: one page of the exported catalogue |

## Download (no Python needed)

Ready-made builds for Linux (x86_64), Windows and macOS (Apple silicon) are on
the [Releases](https://github.com/ganeshbiyer/Numismate/releases) page.

1. Download the archive for your system and extract it to a folder you can
   write to (your home folder or a data drive, not `/opt` or
   `C:\Program Files`).
2. Run `Numismate` (`Numismate.exe` on Windows).

The folder works like a source checkout: `Numis.db`, `numis.ini` and backups
are created inside it, and nothing is written anywhere else. To upgrade,
extract the new version and copy `Numis.db`, `numis.ini` and your images in
`resources/Currencies|Coins|Postages` across.

On macOS the build is not signed. The first time, right-click `Numismate`
and choose Open, or run `xattr -dr com.apple.quarantine Numismate`.

## Requirements (running from source)

* Python 3.10 or newer
* The packages in `requirements.txt` (PyQt6, PyQt6-WebEngine, pandas, Pillow,
  pydantic, fpdf2, googlesearch-python)

## Getting started

### Linux

```bash
git clone https://github.com/ganeshbiyer/Numismate.git
cd Numismate
./run.sh
```

`run.sh` creates a `.venv` in the app folder, installs `requirements.txt` and
starts the app. To add a menu entry (the only file written outside the app
folder, and only when you ask): `./run.sh --install-desktop`; remove it with
`./run.sh --remove-desktop`.

### Windows / macOS

Run `run.bat` (Windows) or `./run_mac.sh` (macOS). They do the same as `run.sh`.

### Manual

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 numis.py
```

## First run

With no `numis.ini` yet, the **Settings** dialog opens, prefilled with:

* Database folder: the app folder (`.`)
* Resources folder: `resources`

Click **Save** and the app creates a clean `Numis.db`, pre-filled with
reference data (304 countries with their continents, grades, graders and
materials) and no collection items. You can point either folder elsewhere,
for example to keep your database and images on another drive.

## Where files live

Numismate never writes its own files outside the folder it runs from.

| What | Where |
|---|---|
| Settings | `numis.ini` (see `numis.ini.example`) |
| Database | `Numis.db` (or the folder chosen in Settings) |
| Item images | `resources/Currencies`, `resources/Coins`, `resources/Postages` |
| Log | `numis.log` |
| Database backups (before each schema upgrade, last 5 kept) | `Backup/` |
| Temporary files (emptied on start and exit) | `.tmp/` |
| World-map web engine storage | `.webengine/` |
| pip download cache (launcher scripts) | `.pip-cache/` |

Folder settings that point inside the app folder are stored as relative paths,
so you can move or copy the whole folder.

## Database upgrades

The schema is defined once in `modules/db.py` and versioned with
`PRAGMA user_version`. On start-up any pending migration runs in a single
transaction, after a backup copy is written to `Backup/`. If a migration
fails, the database is left untouched and the app shows an error.

To change the schema: update `SCHEMA` in `modules/db.py`, then append a new
`_m00N_...` migration to `_MIGRATIONS` (never edit an existing one).

## Project layout

```
numis.py              Main window and start-up
modules/
  db.py               Schema, migrations, backups
  repository.py       All SQL: CRUD and lookups (rows are dicts by column name)
  config.py           Settings (numis.ini) with pydantic validation
  common.py           Shared helpers used by the UI
  item*.py            Item editors (base class + currency / coin / postage)
  create_pdf.py       PDF export dialog; layout helpers in pdf_layout.py
  map_view.py         World map widget; data helpers in map_data.py
  master_data.py      Continent / grade / material editors
  filter.py, search.py, settings.py, about.py, view_image.py, browser.py
  workers.py          Background item loading
  event.py            Small publish/subscribe bus for refreshes
  scanner.py          Experimental document scanner (optional extra)
widgets/tree.py       Country tree widget
ui/                   Qt Designer .ui files
resources/            Flags, icons, world map, seed data, item images
app_icons/            Application icons
tests/                pytest suite (no display needed)
```

## Development

```bash
pip install -r requirements-dev.txt     # or: pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest -q
ruff check .
mypy .
```

GitHub Actions (`.github/workflows/ci.yml`) runs byte-compilation, an import
check of every module, ruff, mypy and pytest on Python 3.10, 3.12 and 3.14.

The document scanner needs extra packages: `pip install -e ".[scanner]"`.

### Building the packages

```bash
./packaging/build.sh        # Linux / macOS: dist/Numismate-<os>-<arch>.tar.gz
```

This builds with PyInstaller (`packaging/numismate.spec`) in its own
`.build-venv`, then smoke-tests the result. Pushing a tag such as `v1.1.0`
makes `.github/workflows/release.yml` build Linux, Windows and macOS and
attach the archives to the release. A build is about 550 MB unpacked, mostly
QtWebEngine (used for the map).

## License

GPL-3.0. See `LICENSE`.
