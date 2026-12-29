"""Turns text into pages of tiny letters, counts their price, and writes PNG files."""
from __future__ import annotations

import math
import struct
import unicodedata
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .letters import PHASES, SoftFace

PATCH = 28       # Claude cuts pictures into squares of 28 x 28 pixels and bills one token each
PAD = 6          # white border around the text, in pixels. Very large letters get more.
NEWLINE = "\u00b6"  # stands for the end of a line when lines are joined
TAB = "\u2192"      # stands for a tab


@dataclass(frozen=True)
class Page:
    ink: np.ndarray        # height x width, 0 = paper, 1 = full ink
    rows: tuple[str, ...]  # the text of every row, as shown

    @property
    def size(self) -> tuple[int, int]:
        return self.ink.shape[1], self.ink.shape[0]

    @property
    def tokens(self) -> int:
        return image_tokens(*self.size)

    @property
    def letters(self) -> int:
        return sum(len(row) for row in self.rows)

    def pixels(self) -> np.ndarray:
        """8 bit grey, black on white. The tiny step down makes .5 round the same everywhere."""
        return np.floor(255 * (1 - self.ink) + 0.5 - 1e-9).astype(np.uint8)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.write_bytes(png(self.pixels()))
        return path


def image_tokens(width: int, height: int) -> int:
    return math.ceil(width / PATCH) * math.ceil(height / PATCH)


def border(face) -> int:
    """No accent may be cut off at the edge of the page."""
    return max(PAD, face.margin)


def set_page(rows: list[str], face=None, pad: int | None = None) -> Page:
    """Puts rows of text on one page that is just large enough."""
    face = face or SoftFace()
    pad = border(face) if pad is None else pad
    cut, m = face.cut, face.margin
    wide = math.ceil(max(map(len, rows), default=0) * cut.width - 1e-9) + 2 * pad
    high = math.ceil(len(rows) * cut.height - 1e-9) + 2 * pad
    # Every letter that is used, once for each fraction of a pixel where it starts.
    kinds: dict[tuple[str, int, int], int] = {}
    spots = []
    for r, row in enumerate(rows):
        y, y_part = divmod(round(r * cut.height * PHASES), PHASES)
        for c, char in enumerate(row):
            if char != " ":
                x, x_part = divmod(round(c * cut.width * PHASES), PHASES)
                spots.append((kinds.setdefault((char, x_part, y_part), len(kinds)), y, x))
    if not spots:
        return Page(np.zeros((high, wide)), tuple(rows))
    shapes = np.stack([face.letter(*kind) for kind in kinds])
    _, tall, broad = shapes.shape
    # Add all letters at once: where margins of neighbours overlap, their ink adds up.
    kind, y, x = np.array(spots).T
    lines, line = high + tall + 2 * pad, wide + broad + 2 * pad
    first = (y + pad) * line + x + pad
    inside = (np.arange(tall)[:, None] * line + np.arange(broad)).ravel()
    ink = np.bincount((first[:, None] + inside).ravel(), shapes[kind].reshape(-1), lines * line)
    ink = ink.reshape(lines, line)[m:m + high, m:m + wide]
    return Page(np.minimum(ink, 1.0), tuple(rows))


def flow(text: str, columns: int, face, join: bool = True) -> list[str]:
    """Cuts text into rows of the same length.

    join=True puts all lines behind each other, with a mark where a line ended, so that short
    lines leave no empty paper. join=False starts every line on a new row.
    What the font lacks and what nobody can see is written as its number, so it does not vanish.
    A letter and an accent that come as two characters become one, if there is one for both.
    Empty lines at the end are dropped. A real \u00b6 or \u2192 looks like the end of a line or a tab.
    """
    if columns < 1:
        raise ValueError("a row needs room for at least one letter")
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", TAB).rstrip("\n")
    safe = "".join(c if c == "\n" else _shown(c, face) for c in text)
    if join:
        safe = safe.replace("\n", NEWLINE)
        return [safe[i:i + columns] for i in range(0, len(safe), columns)]
    rows: list[str] = []
    for line in safe.split("\n"):
        rows += [line[i:i + columns] for i in range(0, max(len(line), 1), columns)]
    return rows


def _shown(char: str, face) -> str:
    """The letter itself, a plain space for any kind of space, or a number such as <U+1F600>."""
    kind = unicodedata.category(char)
    if kind == "Zs":
        return " "
    hidden = kind in ("Cc", "Cf", "Mn", "Me")  # control characters, marks without a picture, loose accents
    return char if face.has(char) and not hidden else f"<U+{ord(char):04X}>"


def pages(text: str, face=None, width: int = 1568, height: int = 728, join: bool = True,
          pad: int | None = None) -> Iterator[Page]:
    """The whole text as pages of at most width x height pixels, drawn one after the other."""
    face = face or SoftFace()
    pad = border(face) if pad is None else pad
    columns = int((width - 2 * pad) / face.cut.width + 1e-9)
    deep = int((height - 2 * pad) / face.cut.height + 1e-9)
    if deep < 1:
        raise ValueError("the page is too low for one row")
    rows = flow(text, columns, face, join)
    return (set_page(rows[i:i + deep], face, pad) for i in range(0, len(rows), deep))


def png(gray: np.ndarray) -> bytes:
    """A grey picture as PNG bytes, with the standard library only."""
    high, wide = gray.shape
    raw = b"".join(b"\0" + gray[y].tobytes() for y in range(high))

    def part(name: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + name + body + struct.pack(
            ">I", zlib.crc32(name + body))

    head = struct.pack(">IIBBBBB", wide, high, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", head)
            + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))
