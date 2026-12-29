"""Every version of the letters that was ever shown to a model, by name.

A version turns rows of text into a page. All versions of one test get the same rows.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from softprint.letters import FONTS, Cut, PixelFace, SoftFace  # noqa: E402
from softprint.page import PAD, Page, flow, set_page  # noqa: E402

FIRST = Cut(5, 8, base=6.09, cap=5.94, small=4.41, tail=1.59, fill=1.0, ink=0.8)
LAST = Cut()  # what the package uses: the winner of the second round, "ink10"
WEIGHTS = HERE / "weights"  # other weights of the same font, made by make_font.py, not in the repo


def blurred(page: Page, sigma: float) -> Page:
    """The finished page, blurred with a small Gauss filter."""
    reach = 3
    line = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    line /= line.sum()
    ink = np.pad(page.ink, reach)
    ink = np.apply_along_axis(np.convolve, 0, ink, line, "same")
    ink = np.apply_along_axis(np.convolve, 1, ink, line, "same")
    return Page(ink[reach:-reach, reach:-reach], page.rows)


def hardened(page: Page) -> Page:
    """Black or white only, with the same amount of ink: the darkest pixels win."""
    flat = np.sort(page.ink.ravel())[::-1]
    cut = flat[max(int(round(page.ink.sum())) - 1, 0)]
    return Page((page.ink >= max(cut, 1e-6)).astype(float), page.rows)


def turned(page: Page) -> Page:
    """White letters on black."""
    return Page(1 - page.ink, page.rows)


class PillowFace:
    """What anybody gets from Pillow: the same font at 10 pixels, drawn with its normal settings."""

    margin = 2

    def __init__(self, size: int = 10, width: int = 5, height: int = 8, base: int = 6):
        from PIL import Image, ImageDraw, ImageFont
        self.cut = Cut(width=width, height=height)
        self.font = ImageFont.truetype(str(FONTS / "Inconsolata-Soft.ttf"), size)
        self.new = lambda: Image.new("L", (width + 5, height + 5), 0)
        self.draw, self.base = ImageDraw.Draw, base

    @lru_cache(maxsize=512)
    def letter(self, char: str, x: int = 0, y: int = 0) -> np.ndarray:
        assert x == y == 0
        image = self.new()
        self.draw(image).text((2, 2 + self.base), char, fill=255, font=self.font, anchor="ls")
        return np.asarray(image, float) / 255

    def has(self, char: str) -> bool:
        return SoftFace().has(char)


class ShrunkFace(PillowFace):
    """Five lines of Pillow: draw the letters eight times larger, then shrink the picture."""

    def __init__(self):
        super().__init__(size=80)

    @lru_cache(maxsize=512)
    def letter(self, char: str, x: int = 0, y: int = 0) -> np.ndarray:
        from PIL import Image
        assert x == y == 0
        image = Image.new("L", (80, 104), 0)
        self.draw(image).text((16, 16 + 49), char, fill=255, font=self.font, anchor="ls")
        return np.asarray(image.reduce(8), float) / 255


same = lambda page: page  # noqa: E731


def soft(weight: int = 600, area: float = 40, then=same, **change):
    """Soft letters. area: pixels per letter; the design stays the same, only the size changes."""
    def face():
        cut = replace(FIRST, **change).scaled(change.get("width", 5) * (area / 40) ** 0.5)
        file = FONTS / "Inconsolata-Soft.ttf" if weight == 600 else WEIGHTS / f"Inconsolata-{weight}.ttf"
        return SoftFace(cut, file)
    return lru_cache(maxsize=1)(face), then


def last(area: float = 40, then=same):
    return lru_cache(maxsize=1)(lambda: SoftFace(LAST.scaled(5 * (area / 40) ** 0.5))), then


def crisp(sheet: str = "crisp-5x8", gap: int = 0, blur: float = 0.0):
    face = lru_cache(maxsize=1)(lambda: PixelFace(_sheet(sheet), gap))
    return face, (lambda page: blurred(page, blur)) if blur else same


def _sheet(name: str) -> Path:
    return next(d / f"{name}.txt" for d in (FONTS, HERE / "crisp") if (d / f"{name}.txt").exists())


def cell(width: float, height: float) -> dict:
    """The first design, pulled into a cell of another shape."""
    k = height / FIRST.height
    return dict(width=width, height=height, base=FIRST.base * k, cap=FIRST.cap * k,
                small=FIRST.small * k, tail=FIRST.tail * k)


VERSIONS = {
    # what pxpipe ships; the same with its two empty rows of pixels; the same page blurred
    "crisp": crisp(),
    "crisp-gap2": crisp(gap=2),
    "crisp-blur4": crisp(blur=0.4),
    "crisp-blur6": crisp(blur=0.6),
    "crisp-blur8": crisp(blur=0.8),
    # the soft letters of the first check, in other sizes, and from Pillow
    "soft": soft(),
    "soft-50": soft(area=50),
    "soft-32": soft(area=32),
    "pillow": (lru_cache(maxsize=1)(PillowFace), same),
    # one change at a time
    "ink10": soft(ink=1.0),
    "ink6": soft(ink=0.6),
    "weight500": soft(weight=500),
    "weight700": soft(weight=700),
    "low-x": soft(small=3.95),
    "high-x": soft(small=4.85),
    "wide": soft(fill=1.1),
    "slim": soft(fill=0.9),
    "tall-cell": soft(**cell(4.5, 80 / 9)),
    "flat-cell": soft(**cell(5.5, 80 / 11)),
    "snapped": soft(base=6.0, cap=6.0, small=4.0, tail=1.6),
    "white-on-black": soft(then=turned),
    "hardened": soft(then=hardened),
    # second round: how light should the letters be?
    "w500-ink10": soft(weight=500, ink=1.0),
    "w400-ink10": soft(weight=400, ink=1.0),
    "ink13": soft(ink=1.3),
    # the last test
    "last": last(),
    "last-50": last(area=50),
    "last-bw": last(then=hardened),
    "shrunk": (lru_cache(maxsize=1)(ShrunkFace), same),
    # error against price
    "last-28": last(area=28),
    "last-34": last(area=34),
    "last-60": last(area=60),
    "crisp-4x6": crisp("crisp-4x6"),
    "crisp-5x7": crisp("crisp-5x7"),
    "crisp-6x10": crisp("crisp-6x10"),
}


def face_of(version: str):
    return VERSIONS[version][0]()


def draw(version: str, text: str | list[str], width: int = 1568) -> Page:
    """One page. A list is shown row by row; a text is cut into rows that fill the width."""
    face, then = face_of(version), VERSIONS[version][1]
    if isinstance(text, str):
        text = flow(text, int((width - 2 * PAD) / face.cut.width + 1e-9), face)
    return then(set_page(text, face))


def grey_share(page: Page) -> float:
    """Of all pixels that a letter touches: how many are grey, neither black nor white (10 to 90% ink)?"""
    return float(((page.ink > 0.1) & (page.ink < 0.9)).sum() / (page.ink > 0.02).sum())


if __name__ == "__main__":  # python experiments/versions.py
    from random import Random

    from stages import STAGES
    rows, _ = STAGES["last-chart"]["text"](Random("last-chart/0"), 0)
    for name in ("last", "shrunk", "pillow", "crisp", "last-bw", "crisp-blur4", "crisp-blur6", "crisp-blur8"):
        print(f"{name:12} {100 * grey_share(draw(name, rows)):3.0f}% of the touched pixels are grey")
