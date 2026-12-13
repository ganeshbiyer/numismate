# mypy: disallow-untyped-defs=False
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from modules import db, image_audit, repository
from modules.config import Config, config
from modules.globals import CollectionFor


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "BACKUP_DIR", property(lambda self: str(tmp_path / "Backup")))
    old = (config.DB_PATH, config.DB_NAME, config.RES_PATH)
    config.DB_PATH, config.DB_NAME, config.RES_PATH = str(tmp_path), "T.db", str(tmp_path / "Res")
    db.createDb()
    yield Path(config.CURRENCY_IMAGE_PATH)
    config.DB_PATH, config.DB_NAME, config.RES_PATH = old


def _img(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (20, 10)).save(path)


def test_orphans_and_missing(env):
    repo = repository.get_repository(CollectionFor.Currency)
    _img(env / "used.png")
    _img(env / "thumb_used.png")
    _img(env / "stray.png")
    _img(env / "thumb_stray.png")
    (env / ".gitkeep").write_text("")
    repo.insert({"country": "India", "front_image": "used.png", "back_image": "gone.png"})

    assert image_audit.orphan_files(CollectionFor.Currency) == ["stray.png", "thumb_stray.png"]
    missing = image_audit.missing_images(CollectionFor.Currency)
    assert [(m.column, m.file_name) for m in missing] == [("back_image", "gone.png")]


def test_delete_refuses_used_files(env):
    repo = repository.get_repository(CollectionFor.Currency)
    _img(env / "used.png")
    _img(env / "stray.png")
    repo.insert({"country": "India", "front_image": "used.png"})
    assert image_audit.delete_files(CollectionFor.Currency, ["used.png", "stray.png", "../x"]) == 1
    assert (env / "used.png").exists() and not (env / "stray.png").exists()


def test_relink_and_clear(env, tmp_path):
    repo = repository.get_repository(CollectionFor.Currency)
    item_id = repo.insert({"country": "India", "front_image": "a.png", "back_image": "b.png"})
    front, back = image_audit.missing_images(CollectionFor.Currency)
    src = tmp_path / "found.jpg"
    _img(src)
    assert image_audit.relink(front, str(src)) == "a.jpg"
    assert (env / "a.jpg").exists() and (env / "thumb_a.jpg").exists()
    image_audit.clear_reference(back)
    row = repo.get_by_id(item_id)
    assert (row["front_image"], row["back_image"]) == ("a.jpg", "")
    assert image_audit.missing_images(CollectionFor.Currency) == []
