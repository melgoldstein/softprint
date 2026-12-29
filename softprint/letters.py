"""Fits letters into tiny cells: soft ones from outlines, crisp ones from pixel fonts.

A cell is the small box that one letter gets, for example 5 x 8 pixels. The price of a picture
depends on its area only, so the cell decides how many letters one image token holds.

The fit is not a plain shrink. Four heights of a letter matter for reading: where the tail of
"p" ends, the line that letters stand on, the top of "x", and the top of "H". `Cut` says where
each of them lands inside the cell, in pixels and with fractions. Between them the outline is
stretched evenly. Nothing is rounded to whole pixels: grey takes care of the fractions.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from .coverage import coverage
from .outline import Font

FONTS = Path(__file__).resolve().parent / "fonts"
ASCII = "".join(map(chr, range(33, 127)))
PHASES = 8  # a letter may start at any eighth of a pixel
BLOCKS = "\u2500", "\u259f"  # from the first line of a table to the last block
WRONG = "\u018f\u207b\u207f\u20a4"  # the font draws these as a plain O, minus, n and pound sign


@dataclass(frozen=True)
class Cut:
    """Where a letter sits in its cell. All values are pixels, except the last two."""

    width: float = 5.0    # from one letter to the next
    height: float = 8.0   # from one row to the next
    base: float = 6.09    # from the top of the cell down to the line that letters stand on
    cap: float = 5.94     # height of "H" and of the digits
    small: float = 4.41   # height of "x"
    tail: float = 1.59    # how far "p" goes below the line
    fill: float = 1.0     # sideways stretch: 1 keeps the white space between the letters
    ink: float = 1.0      # below 1 makes grey pixels darker, above 1 lighter

    def scaled(self, width: float) -> "Cut":
        """The same design for another cell width."""
        k = width / self.width
        return replace(self, width=width, height=self.height * k, base=self.base * k,
                       cap=self.cap * k, small=self.small * k, tail=self.tail * k)


class SoftFace:
    """Letters cut from the outlines of a TrueType font.

    margin: pixels around the cell. Accents, brackets and wide letters reach into the neighbour cells, but
    not further than a quarter of the height: there the row above has its free space.
    """

    def __init__(self, cut: Cut = Cut(), font: str | Path = FONTS / "Inconsolata-Soft.ttf"):
        self.cut, self.font_path, self.margin = cut, Path(font), math.ceil(cut.height / 4)
        self.font = _open(str(font))
        self.pitch = self.font.advance("n")
        # y of the four heights in the font, taken from its own flat letters
        self.zones = [self._extreme("p", 1, min), 0.0, self._extreme("x", 3, max),
                      self._extreme("H", 3, max)]

    def _extreme(self, char, column, pick):
        return float(pick(self.font.edges(char)[:, column]))

    def place(self, char: str) -> np.ndarray:
        """The outline in pixels, measured from the top left corner of the cell."""
        edges = self.font.edges(char)
        if not BLOCKS[0] <= char <= BLOCKS[1]:
            return self._fit(edges)
        # Lines of tables and blocks: the full block fills the cell, so that neighbours meet without a gap.
        full = self.font.edges("\u2588")
        low, high = full[:, :2].min(axis=0), full[:, :2].max(axis=0)
        share = (edges - np.tile(low, 2)) / np.tile(high - low, 2)
        share[:, [1, 3]] = 1 - share[:, [1, 3]]
        return share.clip(0, 1) * np.tile([self.cut.width, self.cut.height], 2)

    def _fit(self, edges: np.ndarray) -> np.ndarray:
        cut, (tail, line, small, cap) = self.cut, self.zones
        squeeze = cut.width / self.pitch
        rows = [cut.base + cut.tail, cut.base, cut.base - cut.small, cut.base - cut.cap]
        out = edges.copy()
        middle = self.pitch / 2
        out[:, [0, 2]] = ((edges[:, [0, 2]] - middle) * cut.fill + middle) * squeeze
        y = edges[:, [1, 3]]
        fitted = np.interp(y, [tail, line, small, cap], rows)
        slope = (rows[3] - rows[2]) / (cap - small)  # above "H" and below "p": go straight on
        highest = y.max(initial=cap)
        if rows[3] + (highest - cap) * slope < -cut.height / 4:  # two accents: press them together
            slope = (-cut.height / 4 - rows[3]) / (highest - cap)
        fitted = np.where(y > cap, rows[3] + (y - cap) * slope, fitted)
        slope = (rows[1] - rows[0]) / (line - tail)
        out[:, [1, 3]] = np.where(y < tail, rows[0] + (y - tail) * slope, fitted)
        return out

    @lru_cache(maxsize=65536)
    def letter(self, char: str, x: int = 0, y: int = 0) -> np.ndarray:
        """Ink 0..1 with `margin` pixels around the cell. x, y: start in eighths of a pixel."""
        m = self.margin
        edges = self.place(char) + np.tile([m + x / PHASES, m + y / PHASES], 2)
        wide, high = (int(np.ceil(v)) + 2 * m + 1 for v in (self.cut.width, self.cut.height))
        ink = coverage(edges, wide, high) ** self.cut.ink
        ink.setflags(write=False)
        return ink

    def has(self, char: str) -> bool:
        """Is there a letter that one can see, and is it the right one?"""
        return self.font.has(char) and char not in WRONG and bool(self.letter(char).any())


class PixelFace:
    """Letters of a pixel font, read from a text sheet. Whole pixels only, no grey.

    The sheet is for people too: a letter on its own line, then its rows, "#" for ink.
    """

    margin = 0

    def __init__(self, sheet: str | Path = FONTS / "crisp-5x8.txt", gap: int = 0):
        """gap: empty pixel rows under every row of letters."""
        blocks = Path(sheet).read_text(encoding="utf-8").strip().split("\n\n")[1:]
        self.shapes = {}
        for block in blocks:
            char, *rows = block.split("\n")
            self.shapes[char] = np.array([[p == "#" for p in row] for row in rows], float)
        high, wide = next(iter(self.shapes.values())).shape
        self.cut = Cut(width=wide, height=high + gap)

    def letter(self, char: str, x: int = 0, y: int = 0) -> np.ndarray:
        if x or y:
            raise ValueError("pixel letters can only start at whole pixels")
        return self.shapes[char]

    def has(self, char: str) -> bool:
        return char in self.shapes and bool(self.shapes[char].any())


@lru_cache(maxsize=16)
def _open(path: str) -> Font:
    return Font(path)
