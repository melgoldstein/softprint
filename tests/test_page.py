"""The pages: right price, right text, a PNG that others can read."""
import io
import struct
import zlib

import numpy as np
import pytest

from softprint import PixelFace, SoftFace, image_tokens, pages, set_page
from softprint.letters import Cut
from softprint.page import NEWLINE, TAB, Page, flow, png


def test_price_counts_begun_squares():
    # examples from Anthropic's guide on vision
    assert image_tokens(200, 200) == 64
    assert image_tokens(1000, 1000) == 1296
    assert image_tokens(1092, 1092) == 1521
    assert image_tokens(1920, 1080) == 2691


def test_soft_and_crisp_pages_have_the_same_size_and_price():
    text = "def f(x):\n    return x + 1\n" * 200
    a, b = list(pages(text, SoftFace(Cut()))), list(pages(text, PixelFace()))
    assert len(a) == len(b) == 1
    assert [p.size for p in a] == [p.size for p in b]
    assert [p.tokens for p in a] == [p.tokens for p in b]
    assert [p.rows for p in a] == [p.rows for p in b]


def test_no_letter_gets_lost_between_pages():
    text = "".join(chr(33 + i % 94) for i in range(70_000))
    made = list(pages(text))
    assert len(made) == 3
    assert "".join(row for p in made for row in p.rows) == text
    assert all(p.size[0] <= 1568 and p.size[1] <= 728 for p in made)


def test_line_ends_and_tabs_stay_visible_when_lines_are_joined():
    assert flow("a\tb\nc\n", 80, SoftFace()) == [f"a{TAB}b{NEWLINE}c"]
    assert flow("a\r\n\r\nb\n", 80, SoftFace(), join=False) == ["a", "", "b"]  # no empty row at the end
    assert flow("a\rb", 80, SoftFace()) == [f"a{NEWLINE}b"]


def test_a_line_that_is_too_long_goes_on_in_the_next_row():
    assert flow("abcdefg\nh", 3, SoftFace(), join=False) == ["abc", "def", "g", "h"]


def test_a_page_is_as_wide_as_its_longest_row_and_holds_all_ink():
    rows, face = ["ab", "", "a much longer line", " "], SoftFace()
    page = set_page(rows, face)
    assert page.size == (18 * 5 + 12, 4 * 8 + 12) and page.letters == 21
    assert page.ink.sum() == pytest.approx(sum(face.letter(c).sum() for row in rows for c in row if c != " "), rel=0.01)
    assert set_page(["", " "]).size == (5 + 12, 2 * 8 + 12) and not set_page(["", " "]).ink.any()


@pytest.mark.parametrize("area", [40, 200, 2000])
def test_accents_in_the_first_row_are_not_cut_off(area):
    face = SoftFace(Cut().scaled((area * 5 / 8) ** 0.5))
    letters = "\u00c4 \u00d1 \u00c5 \u1eaa ( \u0137"
    ink = set_page([letters], face).ink.sum()
    assert ink == pytest.approx(sum(face.letter(c).sum() for c in letters if c != " "), rel=1e-6)


def test_the_white_border_can_be_left_out():
    assert set_page(["Hg", "x"], pad=0).ink == pytest.approx(set_page(["Hg", "x"]).ink[6:-6, 6:-6])
    assert [p.size for p in pages("x" * 100, width=50, height=80, pad=0)] == [(50, 80)]


def test_sizes_do_not_grow_or_shrink_by_rounding_errors():
    """25 x 4.4 is 110.00000000000001 for a computer, and 110 / 4.4 is 24.999999999999996."""
    assert set_page(["x" * 25] * 25, SoftFace(Cut(width=4.4, height=8.8))).size == (110 + 12, 220 + 12)
    made = list(pages("x" * 1250, SoftFace(Cut(width=4.4, height=8.8)), width=110 + 12, height=220 + 12))
    assert [p.size for p in made] == [(110 + 12, 220 + 12)] * 2


def test_grey_is_rounded_the_same_way_on_every_computer():
    page = Page(np.array([[0, 0.5 - 1e-13, 0.5 + 1e-13, 1]]), ("",))
    assert page.pixels().tolist() == [[255, 127, 127, 0]]


def test_ink_of_neighbours_adds_up_but_never_above_black():
    face = SoftFace(Cut(fill=1.6))
    page = set_page(["@@@@"], face)
    assert page.ink.max() == 1 and page.ink.sum() < 4 * face.letter("@").sum() - 1


def test_a_letter_that_the_font_lacks_is_written_as_its_number():
    assert flow("ok 😀", 80, SoftFace()) == ["ok <U+1F600>"]
    assert flow("naïve", 80, PixelFace()) == ["na<U+00EF>ve"]


def test_an_accent_that_comes_as_its_own_character_goes_onto_its_letter():
    """File names from a Mac look like this. A loose accent would stand in the next cell and look like a quote."""
    assert flow("cafe\u0301", 80, SoftFace()) == ["caf\u00e9"]
    assert flow("x\u0301", 80, SoftFace()) == ["x<U+0301>"]  # there is no letter for both


def test_what_nobody_can_see_is_written_as_its_number():
    """Else "pass<zero width space>word" would look like "pass word"."""
    assert flow("pass\u200bword\0", 80, SoftFace()) == ["pass<U+200B>word<U+0000>"]
    assert flow("pass\u00adword", 80, SoftFace()) == ["pass<U+00AD>word"]  # the font has a picture for this one
    assert flow("a\u00a0b\u2009c", 80, SoftFace()) == ["a b c"]  # these are spaces, only wider or thinner


def test_letters_at_fractions_of_a_pixel_keep_their_ink():
    face = SoftFace(Cut().scaled(4.3))
    page = set_page(["HHHHHHHH"], face)
    assert page.ink.sum() == pytest.approx(8 * face.letter("H").sum(), rel=1e-6)


def test_png_can_be_read_back_without_this_code():
    gray = np.arange(35, dtype=np.uint8).reshape(5, 7) * 7
    data = io.BytesIO(png(gray))
    assert data.read(8) == b"\x89PNG\r\n\x1a\n"
    parts = {}
    while head := data.read(8):
        size, name = struct.unpack(">I4s", head)
        body = data.read(size)
        assert struct.unpack(">I", data.read(4))[0] == zlib.crc32(name + body)
        parts[name] = body
    assert struct.unpack(">IIBBBBB", parts[b"IHDR"]) == (7, 5, 8, 0, 0, 0, 0)
    rows = np.frombuffer(zlib.decompress(parts[b"IDAT"]), np.uint8).reshape(5, 8)
    assert (rows[:, 0] == 0).all() and (rows[:, 1:] == gray).all()


def test_pages_refuse_a_size_that_holds_nothing():
    with pytest.raises(ValueError):
        pages("abc", width=10)
    with pytest.raises(ValueError):
        pages("abc", height=10)
