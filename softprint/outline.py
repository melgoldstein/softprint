"""Reads the outline of a letter from a TrueType font file. Needs no font library.

A TrueType letter is a set of closed curves. The file stores points only: a flag says
whether a point lies on the curve or pulls it. Two pulling points in a row have a hidden
curve point in the middle. This module follows those rules and returns straight edges in
font units, so short that no pixel can tell the difference.

Not supported on purpose: CFF outlines (.otf), hinting programs, variable fonts.
"""
from __future__ import annotations

import struct
from functools import lru_cache
from pathlib import Path

import numpy as np

STEPS = 12  # straight pieces per curve: the error is under 0.002 pixel in a cell of 5 x 8


class FontError(ValueError):
    """The file is not a TrueType font that this module can read."""


class Font:
    def __init__(self, path: str | Path):
        self.data = Path(path).read_bytes()
        if self.data[:4] not in (b"\x00\x01\x00\x00", b"true"):
            raise FontError(f"{Path(path).name}: not a TrueType font with 'glyf' outlines")
        count = self._read(">H", 4)[0]
        self.tables = {}
        for i in range(count):
            tag, _, start, size = self._read(">4sIII", 12 + 16 * i)
            self.tables[tag.decode("latin-1")] = (start, size)
        missing = {"head", "maxp", "loca", "glyf", "cmap", "hhea", "hmtx"} - set(self.tables)
        if missing:
            raise FontError(f"{Path(path).name}: tables are missing: {', '.join(sorted(missing))}")
        self.units = self._read(">H", self._at("head", 18))[0]
        self.long_loca = self._read(">h", self._at("head", 50))[0] == 1
        self.glyphs = self._read(">H", self._at("maxp", 4))[0]
        self.wide_metrics = self._read(">H", self._at("hhea", 34))[0]
        self.cmap = self._read_cmap()

    def _read(self, layout: str, at: int):
        try:
            return struct.unpack_from(layout, self.data, at)
        except struct.error as error:
            raise FontError(f"the font file ends too early (byte {at})") from error

    def _at(self, table: str, offset: int) -> int:
        return self.tables[table][0] + offset

    # -- which picture belongs to which character ---------------------------------------

    def _read_cmap(self) -> dict[int, int]:
        start = self._at("cmap", 0)
        found = {}
        for i in range(self._read(">H", start + 2)[0]):
            platform, _, offset = self._read(">HHI", start + 4 + 8 * i)
            kind = self._read(">H", start + offset)[0]
            if platform in (0, 3) and kind in (4, 12):
                found[kind] = start + offset
        if 12 in found:
            return self._cmap_groups(found[12])
        if 4 in found:
            return self._cmap_segments(found[4])
        raise FontError("no Unicode character table (format 4 or 12)")

    def _cmap_groups(self, at: int) -> dict[int, int]:
        table = {}
        for i in range(self._read(">I", at + 12)[0]):
            first, last, glyph = self._read(">III", at + 16 + 12 * i)
            table.update({code: glyph + code - first for code in range(first, last + 1)})
        return table

    def _cmap_segments(self, at: int) -> dict[int, int]:
        count = self._read(">H", at + 6)[0] // 2
        read = lambda skip, kind: self._read(f">{count}{kind}", at + 14 + skip)  # noqa: E731
        last, first = read(0, "H"), read(2 * count + 2, "H")
        delta, jump = read(4 * count + 2, "h"), read(6 * count + 2, "H")
        table = {}
        for i in range(count):
            for code in range(first[i], min(last[i], 0xFFFE) + 1):
                if jump[i]:
                    here = at + 16 + 6 * count + 2 * i + jump[i] + 2 * (code - first[i])
                    glyph = self._read(">H", here)[0]
                    glyph = (glyph + delta[i]) & 0xFFFF if glyph else 0
                else:
                    glyph = (code + delta[i]) & 0xFFFF
                if glyph:
                    table[code] = glyph
        return table

    # -- the outline --------------------------------------------------------------------

    def has(self, char: str) -> bool:
        return ord(char) in self.cmap

    def advance(self, char: str) -> int:
        """Width of the letter with the white space at its sides, in font units."""
        glyph = min(self.cmap.get(ord(char), 0), self.wide_metrics - 1)
        return self._read(">H", self._at("hmtx", 4 * glyph))[0]

    @lru_cache(maxsize=4096)
    def edges(self, char: str) -> np.ndarray:
        """All edges of the letter as rows (x0, y0, x1, y1), y grows upwards."""
        loops = [_flatten(points) for points in self._contours(self.cmap.get(ord(char), 0)) if points]
        loops = [np.hstack([loop, np.roll(loop, -1, axis=0)]) for loop in loops if len(loop) > 2]
        return np.vstack(loops) if loops else np.zeros((0, 4))

    def _contours(self, glyph: int, depth: int = 0) -> list[list[tuple[float, float, bool]]]:
        if glyph >= self.glyphs or depth > 5:
            raise FontError(f"broken letter {glyph}")
        size, scale = (4, 1) if self.long_loca else (2, 2)
        layout = ">II" if self.long_loca else ">HH"
        start, end = (scale * v for v in self._read(layout, self._at("loca", size * glyph)))
        if start == end:
            return []  # an empty letter, for example the space
        at = self._at("glyf", start)
        count = self._read(">h", at)[0]
        return self._simple(at + 10, count) if count >= 0 else self._composite(at + 10, depth)

    def _simple(self, at: int, count: int) -> list[list[tuple[float, float, bool]]]:
        ends = self._read(f">{count}H", at)
        at += 2 * count
        at += 2 + self._read(">H", at)[0]  # jump over the hinting program
        total = ends[-1] + 1 if ends else 0
        flags: list[int] = []
        while len(flags) < total:
            flag = self._read("B", at)[0]
            at += 1
            repeat = 0
            if flag & 8:
                repeat = self._read("B", at)[0]
                at += 1
            flags += [flag] * (repeat + 1)
        axes = []
        for short, same in ((2, 16), (4, 32)):  # first all x, then all y, stored as steps
            value, values = 0, []
            for flag in flags[:total]:
                if flag & short:
                    step = self._read("B", at)[0]
                    value += step if flag & same else -step
                    at += 1
                elif not flag & same:
                    value += self._read(">h", at)[0]
                    at += 2
                values.append(value)
            axes.append(values)
        points = [(x, y, bool(flag & 1)) for x, y, flag in zip(*axes, flags)]
        starts = [0] + [end + 1 for end in ends[:-1]]
        return [points[a:b + 1] for a, b in zip(starts, ends)]

    def _composite(self, at: int, depth: int) -> list[list[tuple[float, float, bool]]]:
        """A letter that is put together from others, for example 'e' and an accent."""
        out, more = [], True
        while more:
            flags, glyph = self._read(">HH", at)
            at += 4
            dx, dy = self._read(">hh" if flags & 1 else ">bb", at)
            at += 4 if flags & 1 else 2
            if not flags & 2:
                raise FontError("letters that are joined at numbered points are not supported")
            a, b, c, d = 1.0, 0.0, 0.0, 1.0
            if flags & 8:
                a = d = self._read(">h", at)[0] / 16384
                at += 2
            elif flags & 64:
                a, d = (v / 16384 for v in self._read(">hh", at))
                at += 4
            elif flags & 128:
                a, b, c, d = (v / 16384 for v in self._read(">hhhh", at))
                at += 8
            for loop in self._contours(glyph, depth + 1):
                out.append([(a * x + c * y + dx, b * x + d * y + dy, on) for x, y, on in loop])
            more = bool(flags & 32)
        return out


def _flatten(points: list[tuple[float, float, bool]]) -> np.ndarray:
    """One closed curve as a row of corner points."""
    full = []
    for (x, y, on), (nx, ny, next_on) in zip(points, points[1:] + points[:1]):
        full.append((x, y, on))
        if not on and not next_on:
            full.append(((x + nx) / 2, (y + ny) / 2, True))
    first = next(i for i, point in enumerate(full) if point[2])
    full = full[first:] + full[:first + 1]
    t = np.arange(1, STEPS + 1)[:, None] / STEPS
    out, i = [np.array([full[0][:2]], float)], 0
    while i < len(full) - 1:
        here = np.array(full[i][:2], float)
        if full[i + 1][2]:
            out.append(np.array([full[i + 1][:2]], float))
            i += 1
        else:
            pull, there = np.array(full[i + 1][:2], float), np.array(full[i + 2][:2], float)
            out.append((1 - t) ** 2 * here + 2 * t * (1 - t) * pull + t ** 2 * there)
            i += 2
    return np.vstack(out)[:-1]
