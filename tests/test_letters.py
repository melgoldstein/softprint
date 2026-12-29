"""The letters: exact ink, right place, nothing lost."""
import unicodedata
from dataclasses import astuple

import numpy as np
import pytest

from softprint.coverage import coverage
from softprint.letters import ASCII, Cut, PixelFace, SoftFace
from softprint.outline import Font


def box(x0, y0, x1, y1):
    """A rectangle, corners in the order that means "inside"."""
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return np.array([(*a, *b) for a, b in zip(p, p[1:] + p[:1])], float)


def backwards(edges):
    return edges[::-1][:, [2, 3, 0, 1]]


def by_samples(edges, width, height, n=60):
    """The slow, obvious way: test n x n points in every pixel with the winding number."""
    at = (np.arange(n) + 0.5) / n
    xs = (np.arange(width)[:, None] + at).ravel()
    ys = (np.arange(height)[:, None] + at).ravel()
    turns = np.zeros((len(ys), len(xs)))
    for x0, y0, x1, y1 in edges:
        if y0 == y1:
            continue
        inside = (ys >= min(y0, y1)) & (ys < max(y0, y1))
        cross = x0 + (ys - y0) * (x1 - x0) / (y1 - y0)
        turns += np.sign(y1 - y0) * inside[:, None] * (xs[None, :] > cross[:, None])
    solid = (np.abs(turns) > 0.5).reshape(height, n, width, n)
    return solid.mean(axis=(1, 3))


def test_a_box_covers_exactly_its_area():
    ink = coverage(box(0.25, 0.5, 2.5, 1.5), 4, 3)
    assert ink == pytest.approx(np.array([[.375, .5, .25, 0], [.375, .5, .25, 0], [0, 0, 0, 0]]))


def test_ink_outside_the_picture_is_cut_and_never_wraps():
    ink = coverage(box(-3, -3, 1, 1), 3, 2)
    assert ink == pytest.approx(np.array([[1, 0, 0], [0, 0, 0]]))


def test_a_hole_stays_white():
    ring = np.vstack([box(0, 0, 3, 3), backwards(box(1, 1, 2, 2))])
    assert coverage(ring, 3, 3)[1, 1] == pytest.approx(0)
    assert coverage(ring, 3, 3).sum() == pytest.approx(8)


def test_the_direction_of_the_outline_does_not_matter_and_double_ink_counts_once():
    one = box(0.5, 0.5, 2, 2)
    assert coverage(backwards(one), 3, 3) == pytest.approx(coverage(one, 3, 3))
    assert coverage(np.vstack([one, one]), 3, 3).max() == 1


def test_a_side_that_leans_less_than_a_computer_can_divide_by_counts_as_upright():
    p = [(0, 0), (0.3, 0), (0.3 + 3e-13, 1), (0, 1)]
    ink = coverage(np.array([(*a, *b) for a, b in zip(p, p[1:] + p[:1])], float), 2, 1)
    assert ink == pytest.approx(np.array([[0.3, 0]]), abs=1e-9)


def test_a_side_that_leans_only_a_little_is_exact_too():
    """The right side goes from x = 0.97 to 1.03. A small triangle of it lies in the second pixel."""
    p = [(0, 0), (0.97, 0), (1.03, 1), (0, 1)]
    ink = coverage(np.array([(*a, *b) for a, b in zip(p, p[1:] + p[:1])], float), 2, 1)
    assert ink == pytest.approx(np.array([[1 - 0.0075, 0.0075]]))


@pytest.mark.parametrize("char", "Hgx8@%&Q")
def test_exact_ink_agrees_with_counting_points(char):
    edges = SoftFace().place(char) + 1
    exact, counted = coverage(edges, 8, 11), by_samples(edges, 8, 11)
    assert np.abs(exact - counted).max() < 0.02


def test_total_ink_does_not_depend_on_where_the_letter_starts():
    face = SoftFace()
    sums = [face.letter("g", x, y).sum() for x in range(8) for y in range(8)]
    assert max(sums) - min(sums) < 1e-9


def test_a_later_start_moves_the_letter_to_the_right_and_down():
    face, middle = SoftFace(), lambda ink: [(ink.sum(axis=k) * np.arange(ink.shape[1 - k])).sum() / ink.sum() for k in (0, 1)]
    assert np.subtract(middle(face.letter("g", 3, 6)), middle(face.letter("g"))) == pytest.approx([3 / 8, 6 / 8], abs=0.03)


def test_the_four_heights_land_where_the_cut_says():
    cut = Cut(width=5, height=8, base=6.0, cap=6.0, small=4.0, tail=2.0)
    face = SoftFace(cut)
    m = face.margin
    # round letters are drawn a little taller than flat ones, on purpose: less than 0.2 pixel
    rows = lambda c: np.flatnonzero(face.letter(c).sum(axis=1) > 0.2) - m  # noqa: E731
    assert (rows("H")[0], rows("H")[-1]) == (0, 5)
    assert (rows("x")[0], rows("x")[-1]) == (2, 5)
    assert (rows("p")[0], rows("p")[-1]) == (2, 7)


def test_another_size_is_the_same_design():
    assert astuple(Cut(fill=1.1, ink=0.8).scaled(10)) == pytest.approx((10, 16, 12.18, 11.88, 8.82, 3.18, 1.1, 0.8))


def test_fill_makes_letters_wider_and_ink_makes_them_lighter():
    plain = SoftFace().letter("H")
    assert SoftFace(Cut(fill=1.1)).letter("H").sum() == pytest.approx(1.1 * plain.sum())
    assert SoftFace(Cut(ink=2)).letter("H") == pytest.approx(plain ** 2)


def test_a_letter_that_is_used_again_cannot_be_changed_by_accident():
    with pytest.raises(ValueError):
        SoftFace().letter("H")[0, 0] = 1


@pytest.mark.parametrize("area", [12, 40, 50, 2000])
def test_no_letter_loses_ink_at_the_border_of_its_box(area):
    """All letters of the font, also those with two accents. The box around the letter must hold all of it."""
    face = SoftFace(Cut().scaled((area * 5 / 8) ** 0.5))
    for char in map(chr, face.font.cmap):
        edges = face.place(char)
        if len(edges):
            (left, top), (right, bottom) = edges[:, :2].min(axis=0), edges[:, :2].max(axis=0)
            m = face.margin
            assert -m <= min(left, top) and right <= face.cut.width + m and bottom <= face.cut.height + m, char


def test_every_letter_that_counts_as_visible_has_ink():
    face = SoftFace()
    hidden = {char for char in map(chr, face.font.cmap) if not face.has(char)}
    drawn_wrong = set("\u018f\u207b\u207f\u20a4")  # as a plain O, a minus, an n and a pound sign
    assert hidden == set("\0\r \u00a0\u2007\u2008\u2009\u200a\u200b") | drawn_wrong
    assert all(face.letter(char).any() for char in map(chr, face.font.cmap) if char not in hidden)


def test_only_signs_that_people_cannot_tell_apart_either_are_drawn_alike():
    """Else the page would say something else than the text, and nobody would notice."""
    face, same = SoftFace(), {}
    for char in filter(face.has, map(chr, face.font.cmap)):
        if unicodedata.category(char) not in ("Mn", "Cf"):  # loose accents and hidden marks: a page shows their number
            same.setdefault(face.letter(char).tobytes(), set()).add(char)
    assert sorted("".join(sorted(chars)) for chars in same.values() if len(chars) > 1) == [
        "-\u2010", "\u00d0\u0110", "\u02b9\u2032", "\u2012\u2013", "\u2014\u2015"]


def test_blocks_and_lines_of_tables_fill_their_cell_and_end_there():
    face = SoftFace()
    cell = lambda char: face.letter(char)[face.margin:face.margin + 8, face.margin:face.margin + 5]  # noqa: E731
    for code in range(0x2500, 0x25a0):
        assert cell(chr(code)).sum() == pytest.approx(face.letter(chr(code)).sum()) and cell(chr(code)).any()
    assert cell("\u2588").min() == 1 and cell("\u2584")[4:].min() == 1 and not cell("\u2584")[:4].any()
    for eighths in range(1, 9):  # the bars of a small chart
        assert cell(chr(0x2580 + eighths)).sum() == pytest.approx(5 * eighths)
    assert cell("\u2502").sum(axis=1).min() > 0.5 and cell("\u2500").sum(axis=0).min() > 0.5  # no gap


def test_every_ascii_letter_has_ink_and_its_own_shape():
    for face in (SoftFace(), PixelFace()):
        shapes = {face.letter(c).tobytes() for c in ASCII}
        assert len(shapes) == len(ASCII) and all(face.letter(c).any() for c in ASCII)


def test_crisp_letters_have_no_grey_and_refuse_half_pixels():
    face = PixelFace()
    assert set(np.unique([face.letter(c) for c in ASCII])) == {0.0, 1.0}
    for start in ((4, 0), (0, 4)):
        with pytest.raises(ValueError):
            face.letter("A", *start)


def test_accents_are_put_together():
    font = Font(SoftFace().font_path)
    assert len(font.edges("é")) > len(font.edges("e"))
