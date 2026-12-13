# mypy: disallow-untyped-defs=False
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.grid_layout import images_per_row


def test_images_per_row():
    assert images_per_row(1050, 330) == 3
    assert images_per_row(1040, 330) == 3
    assert images_per_row(1039, 330) == 2


def test_never_zero_columns():
    # A very narrow window used to give 0 columns, which put every item in one row.
    assert images_per_row(200, 330) == 1
    assert images_per_row(0, 330) == 1
    assert images_per_row(500, 0) == 1


def test_item_caption():
    from modules.grid_layout import item_caption
    assert item_caption(10, "Rupees", 1990, 2, "P-12") == "10 Rupees (1990) 2 Nos   [P-12]"
    assert item_caption(10, "Rupees", 1990, 0) == "10 Rupees (1990)"  # used to be blank
    assert item_caption(5, "Paise", 0, 3) == "5 Paise 3 Nos"  # used to read "5 Paise3 Nos"
    assert item_caption(0.25, "Dollar", "", 1) == "0.25 Dollar"


def test_existing_thumbnail(tmp_path):
    from modules.grid_layout import existing_thumbnail
    assert existing_thumbnail(str(tmp_path), "a.png") == ""
    (tmp_path / "thumb_a.png").write_bytes(b"x")
    assert existing_thumbnail(str(tmp_path), "a.png") == str(tmp_path / "thumb_a.png")
    assert existing_thumbnail(str(tmp_path), "") == ""
