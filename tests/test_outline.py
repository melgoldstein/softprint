"""The font reader, on tiny fonts that are put together here, byte by byte."""
import struct

import numpy as np
import pytest

from softprint.outline import Font, FontError

SQUARE = [[(0, 0, 1), (0, 10, 1), (10, 10, 1), (10, 0, 1)]]
OFFSET, ONE_SCALE, MORE, TWO_SCALES, MATRIX = 2, 8, 32, 64, 128  # flags of a joined letter


def simple(contours) -> bytes:
    """A letter from closed curves of points (x, y, on the curve?)."""
    points = [point for contour in contours for point in contour]
    ends = np.cumsum([len(contour) for contour in contours]) - 1
    steps = [np.diff([0] + [point[axis] for point in points]) for axis in (0, 1)]
    return (struct.pack(">5h", len(contours), 0, 0, 0, 0) + struct.pack(f">{len(ends)}H", *ends) + b"\0\0"
            + bytes(on for _, _, on in points) + b"".join(struct.pack(f">{len(s)}h", *s) for s in steps))


def joined(*parts) -> bytes:
    """A letter from others: (glyph, flags, dx, dy, numbers of the scale...)."""
    out = struct.pack(">5h", -1, 0, 0, 0, 0)
    for i, (glyph, flags, dx, dy, *scale) in enumerate(parts):
        flags |= 1 | (MORE if i + 1 < len(parts) else 0)
        out += struct.pack(">HHhh", flags, glyph, dx, dy)
        out += struct.pack(f">{len(scale)}h", *(round(v * 16384) for v in scale))
    return out


def build(folder, glyphs, first=ord("A"), widths=(600,), long_loca=False, without="") -> Font:
    """A font whose letters start at character `first`. Glyph 0 is the empty one for unknown characters."""
    bodies = [b""] + [body + b"\0" * (-len(body) % 4) for body in glyphs]
    starts = np.cumsum([0] + [len(body) for body in bodies])
    groups = struct.pack(">III", first, first + len(glyphs) - 1, 1)
    tables = {
        "head": struct.pack(">18xH30xhh", 100, int(long_loca), 0),
        "maxp": struct.pack(">IH", 0x10000, len(bodies)),
        "hhea": struct.pack(">34xH", len(widths)),
        "hmtx": b"".join(struct.pack(">Hh", w, 0) for w in widths) + b"\0\0" * (len(bodies) - len(widths)),
        "loca": struct.pack(f">{len(starts)}{'I' if long_loca else 'H'}", *(starts if long_loca else starts // 2)),
        "glyf": b"".join(bodies),
        "cmap": struct.pack(">HHHHI", 0, 1, 3, 10, 12) + struct.pack(">HHIII", 12, 0, 28, 0, 1) + groups,
    }
    tables.pop(without, None)
    head, body, at = struct.pack(">IHHHH", 0x10000, len(tables), 0, 0, 0), b"", 12 + 16 * len(tables)
    for name, data in tables.items():
        head += struct.pack(">4sIII", name.encode(), 0, at + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    (folder / "small.ttf").write_bytes(head + body)
    return Font(folder / "small.ttf")


def box(edges):
    return [*edges[:, :2].min(axis=0), *edges[:, :2].max(axis=0)]


def area(edges):
    x0, y0, x1, y1 = edges.T
    return abs((x0 * y1 - x1 * y0).sum()) / 2


@pytest.mark.parametrize("long_loca", [False, True])
def test_a_letter_comes_back_as_it_was_drawn(tmp_path, long_loca):
    font = build(tmp_path, [simple(SQUARE), simple([[(5, -2, 1), (5, 3, 1), (9, 3, 1)]])], long_loca=long_loca)
    assert box(font.edges("A")) == [0, 0, 10, 10] and area(font.edges("A")) == 100
    assert box(font.edges("B")) == [5, -2, 9, 3] and area(font.edges("B")) == 10
    assert len(font.edges("?")) == 0 and not font.has("?")


def test_curves_with_pulling_points_only(tmp_path):
    """Between two pulling points lies a hidden point. Each round corner cuts off a third of its triangle."""
    font = build(tmp_path, [simple([[(x, y, 0) for x, y, _ in SQUARE[0]]])])
    assert area(font.edges("A")) == pytest.approx(100 - 4 * 12.5 / 3, abs=0.3)


@pytest.mark.parametrize("part, expected", [
    ((1, OFFSET, 7, -3), [7, -3, 17, 7]),
    ((1, OFFSET | ONE_SCALE, 1, 2, 0.5), [1, 2, 6, 7]),
    ((1, OFFSET | TWO_SCALES, 0, 0, 0.5, 1.5), [0, 0, 5, 15]),
    ((1, OFFSET | MATRIX, 0, 0, 0, 1, -0.5, 0), [-5, 0, 0, 10]),  # a quarter turn, and flatter
])
def test_letters_that_are_joined_from_others(tmp_path, part, expected):
    font = build(tmp_path, [simple(SQUARE), joined(part), joined(part, (1, OFFSET, 50, 50))])
    assert box(font.edges("B")) == pytest.approx(expected)
    assert box(font.edges("C")) == pytest.approx([*expected[:2], 60, 60]) and len(font.edges("C")) == 8


@pytest.mark.parametrize("part, words", [
    ((1, 0, 0, 0), "numbered points"),
    ((9, OFFSET, 0, 0), "broken letter 9"),      # there is no letter 9
    ((2, OFFSET, 0, 0), "broken letter 2"),      # a letter that contains itself
])
def test_broken_letters_give_a_clear_error(tmp_path, part, words):
    font = build(tmp_path, [simple(SQUARE), joined(part)])
    with pytest.raises(FontError, match=words):
        font.edges("B")


def test_curves_without_an_area_are_left_out(tmp_path):
    """Some fonts keep single points as marks. They must not become ink, and not stop the reader."""
    font = build(tmp_path, [simple([[(40, 40, 1)], [], [(50, 50, 1), (60, 60, 1)], *SQUARE])])
    assert box(font.edges("A")) == [0, 0, 10, 10]


def test_characters_of_the_long_table(tmp_path):
    font = build(tmp_path, [simple(SQUARE), joined((1, OFFSET, 5, 5))], first=0x1F600)
    assert box(font.edges("\U0001f600")) == [0, 0, 10, 10] and box(font.edges("\U0001f601")) == [5, 5, 15, 15]


def test_letters_behind_the_last_width_have_that_width(tmp_path):
    """Fonts with one width for all letters store it only once."""
    glyphs = [simple(SQUARE)] * 3
    assert [build(tmp_path, glyphs).advance(c) for c in "ABC"] == [600] * 3
    assert [build(tmp_path, glyphs, widths=(500, 600, 700)).advance(c) for c in "ABC"] == [600, 700, 700]


@pytest.mark.parametrize("table", ["head", "maxp", "loca", "glyf", "cmap", "hhea", "hmtx"])
def test_a_missing_table_is_named(tmp_path, table):
    with pytest.raises(FontError, match=f"missing: {table}"):
        build(tmp_path, [simple(SQUARE)], without=table)


@pytest.mark.parametrize("bad", [b"", b"OTTO" + b"\0" * 60, b"\x00\x01\x00\x00\x00\x09" + b"\0" * 20])
def test_a_broken_font_file_gives_a_clear_error(tmp_path, bad):
    (tmp_path / "bad.ttf").write_bytes(bad)
    with pytest.raises(FontError):
        Font(tmp_path / "bad.ttf")
