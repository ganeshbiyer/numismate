"""Thumbnail generation (PIL only, no Qt)."""

from __future__ import annotations

import os

from PIL import Image

from Modules.config import config


def resize_image(
    originalImage: str,
    thumbImage: str,
    save: bool = True,
    resize_perc: int | None = None,
) -> Image.Image | None:
    if resize_perc is None:
        resize_perc = config.IMAGE_RESIZE_PERCENT
    if not originalImage:
        return None
    if not os.path.exists(originalImage):
        # Source image missing from disk: do not crash, just skip thumbnailing.
        return None
    image: Image.Image = Image.open(originalImage)
    new_width = int(image.size[0] * resize_perc / 100)
    new_height = int(image.size[1] * resize_perc / 100)
    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    if save and thumbImage:
        image.save(thumbImage)
    return image


def pdf_image(source: str, target: str, box_w_mm: float, box_h_mm: float,
              resize_perc: int = 100, dpi: int = 300) -> bool:
    """Write a JPEG copy of ``source`` for the PDF: scaled by ``resize_perc``
    but never larger than ``dpi`` dots per inch for the given box, so the PDF
    stays small. Returns False when the source can't be read."""
    try:
        image: Image.Image = Image.open(source)
        image.load()
    except (OSError, ValueError):
        return False
    max_w = max(1, int(box_w_mm / 25.4 * dpi))
    max_h = max(1, int(box_h_mm / 25.4 * dpi))
    perc_w = max(1, int(image.size[0] * resize_perc / 100))
    perc_h = max(1, int(image.size[1] * resize_perc / 100))
    image.thumbnail((min(max_w, perc_w), min(max_h, perc_h)), Image.Resampling.LANCZOS)
    if image.mode != "RGB":
        background = Image.new("RGB", image.size, "white")
        rgba = image.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[3])
        image = background
    image.save(target, "JPEG", quality=85, optimize=True)
    return True
