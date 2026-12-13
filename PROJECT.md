# Numismate: Project Health Plan

> Status as of 2026-12-13. Based on a full review of the codebase and a fresh-install test.
> **Update 2026-12-13:** all P0, P1 and P2 tasks are done (marked ✅), plus FS-1 (no app writes outside the app folder). P3 is open. 46 pytest tests; `ruff check .` and `mypy .` both report 0 issues.
> Left for you: add screenshots to the README, and run `git filter-repo` if `Numis.db` or your images were ever pushed.
> This file replaces the old `project.md` (a plan for converting Numismate to a web app). Delete or rename that file: on macOS and Windows, `project.md` and `PROJECT.md` count as the same file.

## Priority legend

| Priority | Meaning |
|---|---|
| **P0 (Critical)** | Broken for a new user, or data can be lost or corrupted. Fix before publishing to GitHub. |
| **P1 (High)** | A real bug or a misleading promise. Fix in the first release. |
| **P2 (Medium)** | Maintainability, performance or robustness. Fix soon. |
| **P3 (Low)** | Polish and nice-to-haves. |

Each task has an ID (for commits and issues), the files it touches, and a **Done when** line.

---

## Summary

| ID | Task | Priority | Effort |
|---|---|---|---|
| ✅ DB-1 | Single source of truth for the schema, plus versioned migrations | P0 | L |
| ✅ DB-2 | Read every row by column name, never by index | P0 | M |
| ✅ DB-3 | Fix the Grades seed on a fresh DB | P0 | S |
| ✅ DB-4 | Fix the Materials primary key mismatch | P0 | S |
| ✅ PY-1 | Fix the `QWidget` NameError (crashes on Python 3.10 to 3.13) | P0 | S |
| ✅ ST-1 | Don't create the DB before the first-run Settings check | P0 | S |
| ✅ BK-1 | Back up automatically before migrations | P0 | S |
| ✅ FS-1 | Never write app files outside the app folder | P0 | S |
| ✅ PDF-1 | Parameterize the SQL in `create_pdf.py` | P1 | S |
| ✅ PDF-2 | Fix the page-count math and the empty-result crash | P1 | S |
| ✅ EV-1 | Stop event subscriptions from piling up | P1 | S |
| ✅ MAP-1 | Compute map counts live from the DB | P1 | M |
| ✅ MAP-2 | Complete the country-to-ISO mapping | P1 | S |
| ✅ DOC-1 | Rewrite the README to match the repo | P1 | S |
| ✅ REPO-1 | Add `.gitignore`, remove personal and generated files | P1 | S |
| ✅ DEP-1 | Make `requirements.txt` and `pyproject.toml` agree | P1 | S |
| ✅ TST-1 | Add a pytest suite (fresh DB plus CRUD) | P1 | M |
| ✅ CI-1 | Add the GitHub Actions workflow the README promises | P1 | S |
| ✅ UI-1 | Debounce `resizeEvent` | P2 | S |
| ✅ DB-5 | Close SQLite connections properly | P2 | S |
| ✅ DB-6 | Use `lastrowid` instead of `SELECT max(id)` | P2 | S |
| ✅ CFG-1 | Remove import-time config snapshots | P2 | S |
| ✅ CFG-2 | Clean up `numis.ini` keys and the theme leftovers | P2 | S |
| ✅ LINT-1 | Clear the ruff and mypy findings | P2 | S |
| ✅ DB-7 | Fix the column types and defaults | P2 | M |
| ✅ DB-8 | Add indexes on `country` and `continent` | P2 | S |
| ✅ IMG-1 | Generate thumbnails in one place only | P2 | S |
| ✅ IMG-2 | Clean up orphaned images | P2 | M |
| ✅ SRCH-1 | Make the "Find" search robust | P2 | S |
| ✅ PDF-3 | PDF export for Coins and Postages (currently empty stubs) | P2 | M |
| SCAN-1 | Wire up or remove `scanner.py` | P3 | S |
| UI-2 | Help screen (currently an empty TODO) | P3 | S |
| UI-3 | Collection statistics dashboard | P3 | M |
| ✅ PKG-1 | Packaging (PyInstaller folder builds) | P3 | M |
| UI-4 | Small code-quality cleanups | P3 | S |

Effort: S = under 2 hours, M = half a day, L = 1 to 2 days.

---

## P0: Critical

### ✅ DB-1 · Single source of truth for the schema, plus versioned migrations
**Files:** `Modules/db.py`

**Problem:** the `CREATE TABLE` statements in `db.py` don't match the real `Numis.db`. On a fresh install:
- `Coins` and `Currencies` get a `mintmark` column at index 6, and `is_commemorative`, `commer`, `sub_location`, `catalog_no` and so on are added at the end in a different order.
- `Postages` has no `material` column, and its column order differs (`front_image` lands at 15, but the code expects 17).
- `Currencies` gets both `is_commemorative` and `commer`.

Your DB works only because you evolved it by hand.

**Fix:**
- Define the schema exactly as your current `Numis.db` has it (the real column order).
- Use `PRAGMA user_version` with numbered migration steps (`migrations = [m001_initial, m002_..., ...]`) and run only the pending ones.
- Drop or migrate `mintmark` deliberately: either add it to the UI or leave it out of the schema.

**Done when:** a fresh DB and your existing DB produce identical `PRAGMA table_info` output for every table.

### ✅ DB-2 · Read every row by column name, never by index
**Files:** `Modules/common.py` (`get_item`, `execute_query`), `Modules/item_editor.py`, `item_coin.py`, `item_currency.py`, `item_postage.py`, `item.py`, `create_pdf.py`, `Modules/globals.py` (`TblNumis`, `TblCurrency`, `TblPostages`)

**Problem:** the grid uses dict rows from the repository, but the editors and PDF export use positional tuples through `TblNumis`. `TblNumis.catalog_no = 29`, but the `Coins` table has only 24 columns, so that index is out of range. Any schema drift silently puts data in the wrong fields.

**Fix:** route `get_item` through `repository.get_by_id()` (dict rows), use `row["country"]` everywhere, then delete the `Tbl*` index classes.

**Done when:** `grep -rn "Tbl[A-Z]" Modules` returns nothing.

### ✅ DB-3 · Fix the Grades seed on a fresh DB
**Files:** `Modules/db.py`

**Problem:** the table is created as `(grade, collection)`, then the seed insert uses `desc`. The insert fails with "table Grades has no column named desc", the error is caught and logged, and a new user gets **zero grades**. `desc` is also an SQL keyword and is unquoted in the inserts.

**Fix:** create `Grades` with `"desc"` included, quote `"desc"` in every query (`repository.py` too), and seed after the table matches the schema. Consider renaming the column to `description`.

**Done when:** a fresh DB has 9 currency grades.

### ✅ DB-4 · Fix the Materials primary key mismatch
**Files:** `Modules/db.py`, the migration

**Problem:** your DB has `PRIMARY KEY(material)`, while the code's fresh schema has `PRIMARY KEY(material, collection)`. "Paper" can't exist for both Currency and Postage, and `add_material()` silently returns False.

**Fix:** a migration that rebuilds `Materials` with the composite key (create a new table, copy the rows, drop the old one, rename). Show the user a message when an add fails instead of failing silently.

**Done when:** "Paper" can be added for Currency and Postage at the same time.

### ✅ PY-1 · Fix the `QWidget` NameError (crashes on Python 3.10 to 3.13)
**Files:** `Modules/common.py`

**Problem:** `def set_icon(widget: QWidget, ...)` uses `QWidget`, which is never imported. Python 3.14 evaluates annotations lazily, so it works on your machine. On 3.10 to 3.13, importing the module raises `NameError` and the app won't start. `pyproject.toml` promises `>=3.10`.

**Fix:** add `QWidget` to the import (or `from __future__ import annotations`). Test on Python 3.12.

**Done when:** `python3.12 -c "import Modules.common"` succeeds.

### ✅ ST-1 · Don't create the DB before the first-run Settings check
**Files:** `numis.py`

**Problem:** `MainWindow.__init__()` calls `createDb()` before `_paths_valid()` runs. With an empty `DB_PATH`, `os.path.join("", "Numis.db")` creates `Numis.db` in whatever folder the app was launched from.

**Fix:** run the paths check and the Settings dialog first, then `createDb()`, then build `MainWindow`. Default `DB_PATH` to the app folder or `QStandardPaths.AppDataLocation`.

**Done when:** a first launch with no `numis.ini` shows Settings before any file is created.

### ✅ BK-1 · Back up automatically before migrations
**Files:** `Modules/db.py`

**Problem:** `ALTER TABLE ... DROP COLUMN` runs on every startup against your only copy of your collection data.

**Fix:** before any pending migration, copy `Numis.db` to `Backup/Numis-YYYYMMDD-HHMMSS.db` (use `sqlite3`'s `backup()` API) and keep the last 5 copies.

**Done when:** each migration leaves a timestamped backup.

### ✅ FS-1 · Never write app files outside the app folder
**Requested 2026-12-13.** Done:
- Config is `numis.ini` in the app folder on every OS (no registry, `~/.config` or `~/Library`).
- The default DB location is now the app folder (it used to be an empty path, meaning the current working directory).
- Backups go to `Backup/`, temp files to `.tmp/` (emptied on start and exit), and QtWebEngine storage to `.webengine/` (memory HTTP cache, no persistent cookies). The Qt shader disk cache is disabled.
- The launchers keep pip's cache in `.pip-cache/`.
- `run.sh` no longer writes `~/.local/share/applications/Numis.desktop` automatically. It's opt-in with `--install-desktop` (`--remove-desktop` removes it).
- Folder settings are stored **relative to the app folder** when they point inside it (`DB_PATH=.`, `RES_PATH=Resources`), so moving or re-extracting the folder never leaves `numis.ini` pointing at an old location. Folders outside the app folder stay absolute.
- `numis.ini` is no longer shipped. With no settings, the Settings dialog opens prefilled with the app folder. On first run, Save continues straight into the app (no restart prompt).
- Removed stale module-level copies of config values from `globals.py` (they kept old values after Settings changed them).
- **Outside the app's control:** the desktop's own file-dialog history (KDE `recently-used.xbel`), and Chromium's `~/.pki/nssdb` on Linux, which QtWebEngine may create when the map opens.

### Also fixed while doing P2
- **Duplicate shared the original's image files.** Deleting either item then deleted the other's pictures. A duplicate now gets its own copies, and deleting never removes a file another item still uses (protects duplicates already in your DB).
- Replacing or clearing an image on Edit now removes the old file instead of leaving it orphaned.
- Selected images were copied to the system temp folder and never removed; they now go to the app's `.tmp/` and are deleted after saving.
- The currency caption under each picture went blank when the count was 0; the coin caption ran the count into the currency name ("5 Paise3 Nos"). One `item_caption()` now builds all three.
- PDF temp images now go explicitly to `.tmp/`.
- Tests: 46 (new: editor save flow with stubbed Qt, image check, grid layout, search links, PDF details, ini clean-up).

### Also fixed while doing P1
- The map tooltip said "currencyies" for counts other than 1. It now uses the active collection's noun (currencies, coins or stamps).
- Clicking the UK on the map always opened "England". It now opens whichever mapped country has the most items.
- An exact multiple of 6 notes added a blank trailing PDF page, and front-image temp files were never deleted.
- Characters outside latin-1 no longer crash the PDF.
- The repository closes every SQLite connection (sqlite3's `with` only commits) and rolls back on error. `insert()` returns `lastrowid`, not `max(id)`.
- The "Not on the map" panel lists 31 historical or unrecognised entries from your DB (Yugoslavia, Soviet Union, Transnistria and others). Clicking one opens it.
- Added mappings: India, Hong Kong, Saint Lucia, Cayman Island, Wales, and territories mapped to their country (Azores and Madeira to Portugal, Hawaii to the USA, and others). Disputed or unrecognised states are deliberately left unmapped.

### Also fixed while doing P0
- `import_countries_csv` checked a fixed path that doesn't exist (`Resources/Countries.csv`) instead of the selected file, so it always did nothing. It also inserted 2 values into the 4-column `Countries` table, using an f-string. It's now parameterized, with named columns.
- `exportToCsv` default path was missing a separator (`/home/ganeshCurrencies.csv`).
- After saving a **new** item, the editor's row stayed empty, so Edit and Delete in the same dialog failed. The row is now reloaded after every save.
- `"desc"` is quoted in every Grades query.
- `.gitignore` added, covering the new app-folder paths and personal data.

---

## P1: High

### ✅ PDF-1 · Parameterize the SQL in `create_pdf.py`
**Files:** `Modules/create_pdf.py` (`currencies_to_pdf`, `process_currencies`)

**Problem:** `f"country = '{self.country}'"` and `f'WHERE country="{country}"'` break on names like "Côte d'Ivoire" or a theme with an apostrophe. It's also the last raw-SQL path left in the app.

**Fix:** build a `where` list and a `params` list the way `filter.py` does, and go through the repository.

**Done when:** exporting a country or theme that contains `'` works.

### ✅ PDF-2 · Fix the page-count math and the empty-result crash
**Files:** `Modules/create_pdf.py`

**Problem:** `numRec // 6` followed by a `round()` check always rounds down, so 7 notes print "1/1" on both pages. `currencies[0][2]` raises IndexError when a filter returns no rows.

**Fix:** `pages = math.ceil(numRec / self.ItemsPerPage)`, and return early with a message when `numRec == 0`. Also update fpdf2 calls from `txt=` to `text=` (newer fpdf2 deprecates `txt`).

**Done when:** 7 items print "1/2" and "2/2", and an empty filter shows a message instead of crashing.

### ✅ EV-1 · Stop event subscriptions from piling up
**Files:** `Modules/event.py`, `numis.py` (`collection_triggered`)

**Problem:** every time a collection opens (including the auto-open from the map), the app calls `subscribe()` again, and nothing ever unsubscribes. After opening and closing three times, one save rebuilds the tree three times.

**Fix:** add `unsubscribe()`, skip duplicate handlers in `subscribe()`, and unsubscribe in `btnClose_clicked`. Better still, replace the module-level bus with a Qt signal on a `QObject` singleton.

**Done when:** one save means one tree refresh, however many times a collection was opened.

### ✅ MAP-1 · Compute map counts live from the DB
**Files:** `numis.py` (`_load_country_counts`), `Resources/Maps/country_counts.json`

**Problem:** the counts come from a static JSON file that has already drifted: United Kingdom 3 vs 9 in the DB, Myanmar 6 vs 17, Sri Lanka 16 vs 20, Yemen 2 vs 8, Eswatini 2 vs 3.

**Fix:** `SELECT country, COUNT(*) FROM Currencies GROUP BY country`, mapped to ISO through `country_codes.json`. Delete `country_counts.json`. Optionally support Coins and Postages too.

**Done when:** adding a note changes the map color with no file edits.

### ✅ MAP-2 · Complete the country-to-ISO mapping
**Files:** `Resources/Maps/country_codes.json`

**Problem:** 33 DB countries have no ISO mapping. Some are historical (Yugoslavia, Zaire, Biafra), but some are simple gaps, like "Hongkong" (HKG) and "Somaliland".

**Fix:** map the modern ones. For historical entities, either map them to the successor country or list them in an "Other / Historical" side panel next to the map.

**Done when:** every DB country is either mapped or listed in the side panel.

### ✅ DOC-1 · Rewrite the README to match the repo
> *Done:* the README was rewritten from the actual tree (first run, where files live, upgrades, layout, development), and DEPENDENCIES.md was updated. Screenshots still need adding (they can't be taken here).
**Files:** `README.md`, `DEPENDENCIES.md`

**Problem:** the README mentions `numis.cfg` (the app uses `numis.ini`), a theme setting (removed), a `New_Numis/` folder, `numis.png` and `logo.ico` at the root (icons live in `App_Icons/`), `.gitignore`, `.github/workflows/ci.yml`, `Unused/` and `tests/`. None of these exist. It also lists `googlesearch-python` but leaves out fpdf2 and PyQt6-WebEngine.

**Fix:** regenerate the project tree from the actual repo, document `numis.ini`, add screenshots, and add a "First run" section.

**Done when:** every path and file the README mentions exists.

### ✅ REPO-1 · Add `.gitignore`, remove personal and generated files
> *Done:* `.gitignore`, `numis.ini.example`, empty image folders kept with `.gitkeep`. The package now ships **without** `Numis.db`, `numis.ini`, logs, `Numis.desktop`, the old `project.md` and your item images, so the first run creates a clean, seeded database (country list in `Resources/Seed/countries.csv`). **Still yours:** purge personal files from git history if they were ever pushed.
**Files:** repo root

**Problem:** the archive contains `__pycache__/` (cpython-314), your personal `Numis.db` (your full collection), `numis.ini` and `Numis.desktop` with hardcoded `/run/media/ganesh/...` paths, and the stale `project.md`.

**Fix:**
- `.gitignore`: `__pycache__/`, `.venv/`, `Numis.db`, `numis.ini`, `numis.log*`, `Backup/`, `Resources/Currencies/`, `Resources/Coins/`, `Resources/Postages/` (your personal images), `Numis.desktop`.
- Ship `numis.ini.example` and a small sample DB (or let the first run seed one).
- Remove `Numis.desktop`, since `run.sh` already generates it.
- If any of these were ever committed, purge them from history (`git filter-repo`).

**Done when:** `git status` on a clean clone shows nothing personal.

### ✅ DEP-1 · Make `requirements.txt` and `pyproject.toml` agree
**Files:** `requirements.txt`, `pyproject.toml`

**Problem:** `pyproject` leaves out fpdf2, PyQt6-WebEngine and googlesearch-python. `scanner.py` imports `cv2`, `numpy` and `skimage`, which aren't declared anywhere. Ruff warns that the top-level `select` and `ignore` settings are deprecated.

**Fix:** make `pyproject.toml` the source of truth (core deps, plus a `[scanner]` extra for cv2 and scikit-image, plus `dev`), and generate a pinned `requirements.txt` from it. Move the ruff settings under `[tool.ruff.lint]`.

**Done when:** `pip install .` on a clean venv runs the app.

### ✅ TST-1 · Add a pytest suite (fresh DB plus CRUD)
> *Done:* `tests/test_db.py` (schema, seeding, migrations, rollback, backups, app-folder paths), `test_repository.py` (CRUD for all 3 collections, quotes in names, master-data rules, connections closed), `test_pdf_layout.py`, `test_map_data.py`, `test_event.py`. 30 tests, no display needed.
**Files:** new `tests/`

**Tests:**
- `test_schema.py`: a fresh DB matches the expected schema, and migrating a copy of an old-schema DB gives the same result.
- `test_seed.py`: Grades, Materials, Continents and Grader are seeded.
- `test_repository.py`: insert, get, update and delete for each of the 3 collections. Includes filters with `?` params, `count_by_country`, and quotes in country and theme names.
- `test_master_data.py`: master data in use can't be deleted or renamed.
- `test_pdf.py`: page math, and an empty result.
- Use `tmp_path`, plus a `config` override fixture. The GUI isn't needed for these.

**Done when:** `pytest` passes on Python 3.10 and 3.14.

### ✅ CI-1 · Add the GitHub Actions workflow the README promises
**Files:** new `.github/workflows/ci.yml`

**Fix:** run ruff, mypy and pytest on push and PR, on a matrix of Python 3.10, 3.12 and 3.14. Set `QT_QPA_PLATFORM=offscreen` and install `libegl1`.

**Done when:** CI is green, and PY-1 would have failed it.

---

## P2: Medium

### ✅ UI-1 · Debounce `resizeEvent`
**Done 2026-12-13:** resizing restarts a 150 ms timer and calls `super()`. When it settles, the existing widgets are re-flowed only if the column count changed (no DB query, no rebuild). A window narrower than one item used to give 0 columns and put everything in one row; it's now at least 1.

**Files:** `numis.py`

**Problem:** every resize tick re-queries the DB and rebuilds the whole grid, and `super().resizeEvent()` is never called.

**Fix:** a 150 ms single-shot `QTimer`. Rebuild only when `imagesPerRow` actually changes, and otherwise re-flow the existing widgets. Call `super()`.

### ✅ DB-5 · Close SQLite connections properly
**Done 2026-12-13:** every connection goes through `Modules/dbconn.py` (commit, rollback on error, always close, `foreign_keys=ON`, 10 s busy timeout). `common.py` no longer opens its own. WAL was left off on purpose: it adds `-wal`/`-shm` files beside `Numis.db`, and copying `Numis.db` alone while the app runs could then miss recent changes. A single-user app gains little from it.

**Files:** `Modules/repository.py`, `Modules/common.py`, `Modules/db.py`

**Problem:** `with sqlite3.connect(...)` commits but doesn't close the connection. `_check_and_create_tables` never closes its connection. `_exec()` returns a cursor whose connection is already out of scope.

**Fix:** use `contextlib.closing()` or one connection per thread. Turn on `PRAGMA foreign_keys=ON` and `journal_mode=WAL`.

### ✅ DB-6 · Use `lastrowid` instead of `SELECT max(id)`
**Done 2026-12-13:** `get_next_id()` (max(id)+1) is gone. All three editors save through `repository.insert/update/delete` with named columns (Postages used a positional `INSERT ... VALUES`). A new item is inserted first so the DB assigns the id, then its images are copied under that id. Coins no longer reset `is_commemorative` and `catalog_no` on every edit (they had no fields in the form).

**Files:** `Modules/repository.py` (`insert`), and the editor `_insert` methods that use their own SQL

**Fix:** `cur = con.execute(...); return cur.lastrowid`. Move the per-editor INSERT and UPDATE SQL (`item_coin.py` and the others) onto `repository.insert()` and `update()`.

### ✅ CFG-1 · Remove import-time config snapshots
**Done 2026-12-13:** removed `IMAGE_DIR_FOR`, the editors' `IMAGE_PATH` class attributes, `globals.IMAGE_RESIZE_PERCENT/BASE_DIR/ICON_PATH/COUNTRY_CSV`, and the `resize_image` default argument (read once at import). Image folders come from `image_dir_for()` at call time. Changing the database folder still needs a restart, because the DB is opened and migrated at startup.

**Files:** `Modules/globals.py` (`DATABASE`, `DB_PATH`, `RES_PATH` and other module-level copies), `Modules/workers.py` (`IMAGE_DIR_FOR`)

**Fix:** read `config.X` at call time and delete the copies. Then Settings changes might not even need a restart.

### ✅ CFG-2 · Clean up `numis.ini` keys and the theme leftovers
**Done 2026-12-13:** `THEME_MODE`, `DEFAULT_THEME` and `resolved_theme` are removed from `numis.ini` on load. `save()` was already single. `run.sh` sets `QT_QPA_PLATFORMTHEME=kde` only when `XDG_CURRENT_DESKTOP` contains KDE, and never overrides a value you set yourself. Removed the duplicate `IMAGE_RESIZE_PERCENT`.

**Files:** `Modules/config.py`, `numis.ini`, `run.sh`

**Problem:** `numis.ini` has `THEME_MODE`, `DEFAULT_THEME` and `resolved_theme`, which `AppConfig` no longer knows. `Config.save()` is defined twice. `run.sh` forces `QT_QPA_PLATFORMTHEME=kde`, which is wrong on GNOME, Windows and macOS. `globals.IMAGE_RESIZE_PERCENT = 40` duplicates the configurable value.

**Fix:** remove the dead keys (add a migration that cleans them up), remove the duplicate `save`, and set the KDE theme only when `XDG_CURRENT_DESKTOP` contains KDE.

### ✅ LINT-1 · Clear the ruff and mypy findings
**Current:** ruff reports 29 issues (12 unused imports, 4 redefinitions, 1 undefined name, 2 unused variables, among others). Mypy reports about 24 errors.

**Includes:** the duplicate `import os` and the mid-file `import json` in `numis.py`; `logger` imported and then shadowed in `__main__`; `img = QLabel()` twice in `item.py`; the `pyqtSignal` typing in `map_view.py`; `_open_master(dialog_cls: type[QDialog])`, which should be typed as a master-dialog base class.

**Done when:** `ruff check .` and `mypy .` both report 0 issues.

### ✅ DB-7 · Fix the column types and defaults
**Done 2026-12-13 (migration 2):** `denomination` and the prices are `NUMERIC` (0.25 stays 0.25, whole numbers stay integers; `REAL` would have turned 10 into 10.0). `purchase_date` is ISO text `YYYY-MM-DD` (`''` = no date); the editors still read the old `YYYYMMDD`. Every text value is trimmed once and the blank `" "` grader is gone, so all `trim()` calls in queries were removed. The repository strips text on insert and update. `signature` was already TEXT.

**Problem:** `denomination INTEGER`, but you have 0.25 Dollar and 50 Cents. `signature INTEGER DEFAULT ''`. Dates are stored as an INTEGER, and the defaults are a mix of `' '` and `''`. That's why there's so much `trim()` everywhere.

**Fix:** a migration to `denomination REAL`, `signature TEXT`, ISO dates (`TEXT YYYY-MM-DD`), and `''` defaults with existing values trimmed once. Then remove the `trim()` calls.

### ✅ DB-8 · Add indexes on `country` and `continent`
**Done 2026-12-13 (migration 2):** `idx_<table>_country (country, continent)` and `idx_<table>_continent` on all three tables.

**Fix:** `CREATE INDEX IF NOT EXISTS idx_<table>_country ON <table>(country, continent)` for all 3 tables. Cheap, and it speeds up the tree and the grid as the collection grows.

### ✅ IMG-1 · Generate thumbnails in one place only
**Done 2026-12-13:** thumbnails are made only by the background loader (and when an image is saved). The grid widgets just load the thumbnail if it exists. `resize_image` moved to the Qt-free `Modules/thumbnails.py`.

**Files:** `Modules/item.py` (`prepare_*_widget`), `Modules/workers.py`

**Problem:** the worker generates thumbnails, and the GUI-thread widget builders check and generate them again.

**Fix:** keep it in the worker. The widget only loads the file if it exists.

### ✅ IMG-2 · Clean up orphaned images
**Done 2026-12-13:** new **Tools > Check Images…** lists image files no item uses (delete selected) and items whose image file is missing (relink to a file, or remove the reference). If most images look missing it warns that the Resources folder in Settings is probably wrong. Deleting never removes a file another item still uses.

**Fix:** add a Tools menu entry that lists image files no DB row points to, and DB rows whose image files are missing (3 currencies have no front image), with options to delete or relink.

### ✅ PDF-3 · PDF export for Coins and Postages (currently empty stubs)
**Done 2026-12-13:** one layout for all three (`PDF_SPECS` and `detail_lines()` in `pdf_layout.py`): coins use 35x35 mm boxes with grade, grader, commemorative and catalogue; stamps use 45x35 mm with card/envelope/set, theme and material. Pictures keep their proportions instead of being stretched. The PDF button always opened the Currency export; it now opens the active collection's.

**Files:** `Modules/create_pdf.py`

**Problem:** `coins_to_pdf()` and `postages_to_pdf()` are just `pass`, but the PDF button is active in all three collections. Clicking it in Coins or Postages does nothing, with no message.

**Fix:** until they're built, disable the button outside Currencies. Then build both on a shared page layout taken from the currency export.

### ✅ SRCH-1 · Make the "Find" search robust
**Done 2026-12-13:** Find always shows Open on Numista (coins, banknotes), Open on Colnect (all three) and Open Google search. Google results load in a background thread with an 8 s timeout and a clear note when blocked, so the dialog no longer freezes. Find in Currencies did nothing before; it now works. The query used literal `+` signs, which were encoded as `%2B`.

**Files:** `Modules/search.py`

**Problem:** `googlesearch-python` scrapes Google and gets blocked often.

**Fix:** treat it as best-effort with a clear message when it fails, and add direct "Open on Numista" and "Open on Colnect" links built from country, year and denomination.

---

## P3: Low / Nice-to-have


### SCAN-1 · Wire up or remove `scanner.py`
It isn't wired into the app, uses tabs instead of spaces, and needs undeclared heavy dependencies (OpenCV, scikit-image). Either add a "Scan image" step in the image picker (behind the `[scanner]` extra) or move it to a branch.

### UI-2 · Help screen
`actionHelp_triggered` is `pass`. A simple dialog with shortcuts (Ctrl+M for the map), the first-run steps and the image-naming convention is enough.

### UI-3 · Collection statistics dashboard
There's a commented-out `Dashboard` in `numis.py`. Show counts per collection, countries covered, the value (sum of `current_price` against `purchase_price`), duplicates, and the most recent additions.

### ✅ PKG-1 · Packaging
A PyInstaller spec for Windows and macOS, and an AppImage or a Flatpak for Linux, so users don't need Python at all.

**Done (2026-12-13):** `packaging/numismate.spec` builds a self-contained folder on all three OSes (`contents_directory="."`, so data files and the database sit beside the executable). AppImage and Flatpak were dropped: both are read-only, which breaks the rule that the app writes only inside its own folder. `packaging/build.sh` builds locally. `.github/workflows/release.yml` builds and smoke-tests Linux, Windows and macOS on a `v*` tag and attaches the archives to the release. `NUMIS_SMOKE_TEST=<s>` starts without dialogs and quits. The app now switches to its own folder on start, so it also runs when launched from another directory. Mesa's shader cache goes to `.tmp/mesa`, not `~/.cache`.

### UI-4 · Small code-quality cleanups
- Replace about 93 `findChild` plus `assert ... is not None` pairs with a typed helper (`self.w(QPushButton, "btnOk")`), or compile the `.ui` files with `pyuic6`.
- Use `snake_case` for Python names (`collectionFor`, `btnPdf_clicked`).
- Remove commented-out code (`enter_event`, `leave_event`, `self.dash`, and the old `common.getAppTheme` lines).
- The `TODO` markers on About and Help.

---

## Suggested sequence

1. **Week 1 (stability):** BK-1, then DB-1, DB-3, DB-4, DB-2, then PY-1 and ST-1. Write TST-1 alongside, starting with the schema tests.
2. **Week 2 (correctness and publishing):** PDF-1, PDF-2, EV-1, MAP-1, MAP-2, REPO-1, DEP-1, DOC-1, CI-1.
3. **Then:** the P2 items in any order (UI-1 and LINT-1 are quick wins), then P3 as you like.

## Definition of "good condition"

- [ ] Fresh clone, then `./run.sh`, gets a working app on Python 3.10 to 3.14 with seeded master data.
- [ ] Your existing `Numis.db` migrates automatically, with a backup.
- [ ] No positional row access and no f-string SQL anywhere.
- [ ] ruff, mypy and pytest are green in CI.
- [ ] The README matches the repo, and nothing personal is committed.
