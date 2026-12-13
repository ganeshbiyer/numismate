# mypy: disallow-untyped-defs=False
"""The editor save flow (insert/update through the repository, image copies,
shared-image protection) with the Qt GUI modules stubbed out."""

import importlib
import os
import sys
import types
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from Modules import db, repository
from Modules.config import Config, config
from Modules.globals import Action, CollectionFor


def _stub_module(name: str) -> types.ModuleType:
    mod = types.ModuleType(name)

    def __getattr__(attr):
        cls = type(attr, (), {"__init__": lambda self, *a, **k: None})
        setattr(mod, attr, cls)
        return cls

    mod.__getattr__ = __getattr__  # type: ignore[method-assign]
    return mod


@pytest.fixture
def editor_cls(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "BACKUP_DIR", property(lambda self: str(tmp_path / "Backup")))
    monkeypatch.setattr(Config, "TMP_DIR", property(lambda self: str(tmp_path / ".tmp")))
    old = (config.DB_PATH, config.DB_NAME, config.RES_PATH)
    config.DB_PATH, config.DB_NAME, config.RES_PATH = str(tmp_path), "T.db", str(tmp_path / "Res")
    db.createDb()

    stubs = {n: _stub_module(n) for n in ("PyQt6.QtGui", "PyQt6.QtWidgets", "PyQt6.uic")}
    stubs["PyQt6.uic"].loadUi = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "PyQt6.QtGui", stubs["PyQt6.QtGui"])
    monkeypatch.setitem(sys.modules, "PyQt6.QtWidgets", stubs["PyQt6.QtWidgets"])
    monkeypatch.setitem(sys.modules, "PyQt6.uic", stubs["PyQt6.uic"])
    import PyQt6
    monkeypatch.setattr(PyQt6, "uic", stubs["PyQt6.uic"], raising=False)
    for mod in ("Modules.common", "Modules.event", "Modules.item_editor"):
        monkeypatch.delitem(sys.modules, mod, raising=False)
    item_editor = importlib.import_module("Modules.item_editor")

    class FakeEditor(item_editor.ItemEditor):
        COLLECTION_FOR = CollectionFor.Currency

        def __init__(self, fields):
            self._fields = fields
            self.row = {}
            self.front_image = self.back_image = ""
            self.prev_front_image = self.prev_back_image = ""
            self.Action = Action.New

        def save_form_fields(self):
            return dict(self._fields, front_image=self.front_image, back_image=self.back_image)

    yield FakeEditor
    config.DB_PATH, config.DB_NAME, config.RES_PATH = old


def _picture(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (100, 50), "red").save(path)
    return str(path)


FIELDS = {"country": "India", "continent": "Asia", "year": 1990,
          "currency": "Rupee", "denomination": 10}


def test_new_item_gets_db_id_and_own_images(editor_cls, tmp_path):
    ed = editor_cls(FIELDS)
    os.makedirs(config.TMP_DIR)
    ed.front_image = _picture(Path(config.TMP_DIR) / "pick.png")
    ed.save_form()

    item_id = ed.row["id"]
    assert ed.row["front_image"] == f"India-1990-10-Rupee-{item_id}-F.png"
    img_dir = Path(config.CURRENCY_IMAGE_PATH)
    assert (img_dir / ed.row["front_image"]).exists()
    assert (img_dir / ("thumb_" + ed.row["front_image"])).exists()
    assert os.listdir(config.TMP_DIR) == []  # temp copy removed


def test_duplicate_copies_images_and_delete_keeps_the_other(editor_cls):
    ed = editor_cls(FIELDS)
    os.makedirs(config.TMP_DIR)
    ed.front_image = _picture(Path(config.TMP_DIR) / "pick.png")
    ed.save_form()
    original = dict(ed.row)

    ed.Action = Action.Duplicate
    ed.save_form()
    dup = dict(ed.row)
    assert dup["id"] != original["id"]
    assert dup["front_image"] != original["front_image"]

    img_dir = Path(config.CURRENCY_IMAGE_PATH)
    ed._delete_image_files(dup["id"])
    ed._delete_from_db(dup["id"])
    assert (img_dir / original["front_image"]).exists()
    assert not (img_dir / dup["front_image"]).exists()


def test_shared_legacy_image_is_not_deleted(editor_cls):
    repo = repository.get_repository(CollectionFor.Currency)
    img_dir = Path(config.CURRENCY_IMAGE_PATH)
    _picture(img_dir / "shared.png")
    a = repo.insert(dict(FIELDS, front_image="shared.png"))
    repo.insert(dict(FIELDS, front_image="shared.png"))
    ed = editor_cls(FIELDS)
    ed._delete_image_files(a)
    assert (img_dir / "shared.png").exists()


def test_edit_replacing_image_removes_old_file(editor_cls):
    ed = editor_cls(FIELDS)
    os.makedirs(config.TMP_DIR)
    ed.front_image = _picture(Path(config.TMP_DIR) / "a.png")
    ed.save_form()
    old_name = ed.row["front_image"]

    ed.Action = Action.Edit
    ed.front_image = _picture(Path(config.TMP_DIR) / "b.jpg")
    ed.save_form()
    img_dir = Path(config.CURRENCY_IMAGE_PATH)
    assert ed.row["front_image"].endswith("-F.jpg")
    assert not (img_dir / old_name).exists()
    assert (img_dir / ed.row["front_image"]).exists()


def test_edit_without_image_change_keeps_columns_it_does_not_edit(editor_cls):
    repo = repository.get_repository(CollectionFor.Currency)
    item_id = repo.insert(dict(FIELDS, grader="PCGS", front_image="x.png"))
    ed = editor_cls(dict(FIELDS, year=1991))
    ed.Action = Action.Edit
    ed.row = repo.get_by_id(item_id)
    ed.front_image = ed.prev_front_image = "x.png"
    ed.save_form()
    row = repo.get_by_id(item_id)
    assert row["year"] == 1991
    assert row["grader"] == "PCGS"
    assert row["front_image"] == "x.png"
