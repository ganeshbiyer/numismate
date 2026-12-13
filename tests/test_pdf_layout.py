# mypy: disallow-untyped-defs=False
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Modules.pdf_layout import needs_new_page, pages_needed, pdf_text


def test_page_count_rounds_up():
    assert pages_needed(0, 6) == 0
    assert pages_needed(6, 6) == 1
    assert pages_needed(7, 6) == 2  # the old code printed 1/1 here
    assert pages_needed(12, 6) == 2


def test_no_trailing_blank_page():
    # 12 items on 6-per-page: a new page after item 6, none after item 12.
    breaks = [i for i in range(1, 13) if needs_new_page(i, 12, 6)]
    assert breaks == [6]


def test_pdf_text():
    assert pdf_text(None) == ""
    assert pdf_text(5.0) == "5"
    assert pdf_text(2.5) == "2.5"
    assert pdf_text("  Côte d'Ivoire ") == "Côte d'Ivoire"
    assert pdf_text("₹ 10") == "? 10"  # outside latin-1: no crash


def test_detail_lines_per_collection():
    from Modules.pdf_layout import PDF_SPECS, detail_lines
    assert set(PDF_SPECS) == {"Currency", "Coin", "Postage"}
    coin = detail_lines("Coin", {"year": 2001, "denomination": 2.0, "currency": "Kronur",
                                 "grader": "NGC", "is_commemorative": "Y", "count": 3})
    assert "Denomination: 2" in coin and "Grader: NGC" in coin
    assert "Commemorative: Yes" in coin and "Count: 3" in coin
    stamp = detail_lines("Postage", {"year": 0, "is_card": "Y", "is_set": "Y",
                                     "theme": "Elephant;Tiger", "count": 1})
    assert "Year: " in stamp and "Type: Card, Set" in stamp
    assert "Theme: Elephant, Tiger" in stamp and not any(x.startswith("Count") for x in stamp)
    note = detail_lines("Currency", {"commer": "N", "catalog_no": "P-12"})
    assert "Catalog: P-12" in note
    assert not any(x.startswith(("Commemorative", "Grade", "Material")) for x in note)
    assert note[:3] == ["Year: ", "Denomination: ", "Currency: "]


def test_zero_denomination_and_year_print_blank():
    from Modules.pdf_layout import detail_lines
    lines = detail_lines("Coin", {"year": 0, "denomination": 0, "currency": "X"})
    assert "Year: " in lines and "Denomination: " in lines


def test_pdf_image_caps_resolution_and_writes_jpeg(tmp_path):
    from PIL import Image

    from Modules.thumbnails import pdf_image
    src = tmp_path / "big.png"
    Image.new("RGBA", (4000, 2400), (200, 10, 10, 255)).save(src)
    out = tmp_path / "out.jpg"
    assert pdf_image(str(src), str(out), 58, 33, resize_perc=100)
    img = Image.open(out)
    assert img.format == "JPEG"
    assert img.size[0] <= int(58 / 25.4 * 300) and img.size[1] <= int(33 / 25.4 * 300)
    assert not pdf_image(str(tmp_path / "missing.png"), str(out), 10, 10)
