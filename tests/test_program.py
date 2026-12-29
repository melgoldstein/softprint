"""The command line and the demo page."""
import base64
import io
import json
import re
import struct
import sys
import zlib

import numpy as np
import pytest

from softprint import PixelFace, SoftFace, set_page
from softprint.__main__ import main
from softprint.page import NEWLINE, TAB


def size_of(path):
    return struct.unpack(">II", path.read_bytes()[16:24])


def test_draw_writes_pages_and_says_what_they_cost(tmp_path, capsys):
    text = tmp_path / "long.txt"
    text.write_text("0123456789 abcdef\n" * 2000, "utf-8")
    assert main(["draw", str(text), "-o", str(tmp_path / "new" / "out")]) == 0
    shown = capsys.readouterr().out
    pictures = sorted((tmp_path / "new" / "out").glob("*.png"))
    assert [p.name for p in pictures] == ["long.txt-01.png", "long.txt-02.png"]
    assert all(w <= 1568 and h <= 728 for w, h in map(size_of, pictures))
    letters, tokens, rate = re.search(r"together ([\d,]+) letters for ([\d,]+) image tokens: ([\d.]+)", shown).groups()
    assert int(letters.replace(",", "")) == 2000 * 18 - 1  # every line end is a mark, but the last
    assert int(tokens.replace(",", "")) == sum(-(-w // 28) * -(-h // 28) for w, h in map(size_of, pictures))
    assert float(rate) > 18
    assert sum(int(n.replace(",", "")) for n in re.findall(r"pixels, ([\d,]+) letters", shown)) == 2000 * 18 - 1


def test_text_can_come_through_a_pipe(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO("abé".encode())))
    assert main(["draw", "-", "-o", str(tmp_path)]) == 0
    assert size_of(tmp_path / "stdin-01.png") == (3 * 5 + 12, 8 + 12)


def test_area_is_the_box_of_one_letter(tmp_path, capsys):
    (tmp_path / "a.txt").write_text("abc", "utf-8")
    assert main(["draw", str(tmp_path / "a.txt"), "-o", str(tmp_path), "--area", "160"]) == 0
    assert size_of(tmp_path / "a.txt-01.png") == (3 * 10 + 12, 16 + 12)


def test_more_pixels_for_a_letter_cost_more(tmp_path, capsys):
    text = tmp_path / "a.txt"
    text.write_text("letters " * 3000, "utf-8")
    rates = []
    for area in ("30", "40", "60"):
        main(["draw", str(text), "-o", str(tmp_path / area), "--area", area])
        rates.append(float(re.search(r": ([\d.]+) letters per token", capsys.readouterr().out)[1]))
    assert rates[0] > rates[1] > rates[2]


def test_pages_of_other_files_are_kept_and_old_pages_are_named(tmp_path, capsys):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "a (1.txt-100.png").write_bytes(b"")
    for name, size in (("a (1.md", 9), ("a (1.txt", 60_000), ("a (1.txt", 9)):
        (tmp_path / name).write_text("x" * size, "utf-8")
        assert main(["draw", str(tmp_path / name), "-o", str(tmp_path / "out")]) == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "a (1.md-01.png", "a (1.txt-01.png", "a (1.txt-02.png", "a (1.txt-03.png", "a (1.txt-100.png"]
    said = capsys.readouterr().err.splitlines()
    assert len(said) == 2 and all("earlier" in line for line in said) and "a.md" not in "".join(said)
    assert said[1].endswith("a (1.txt-02.png, a (1.txt-03.png, a (1.txt-100.png")


def test_lines_start_new_rows_only_when_asked(tmp_path, capsys):
    (tmp_path / "a.txt").write_text("ab\n" * 12, "utf-8")
    sizes = []
    for extra in ([], ["--lines"]):
        assert main(["draw", str(tmp_path / "a.txt"), "-o", str(tmp_path), *extra]) == 0
        sizes.append(size_of(tmp_path / "a.txt-01.png"))
    assert sizes == [(35 * 5 + 12, 8 + 12), (2 * 5 + 12, 12 * 8 + 12)]


def test_a_mark_at_the_start_of_a_file_is_no_letter(tmp_path, capsys):
    (tmp_path / "a.txt").write_text("ab", "utf-8-sig")
    main(["draw", str(tmp_path / "a.txt"), "-o", str(tmp_path)])
    assert "together 2 letters" in capsys.readouterr().out


def test_a_file_name_that_the_window_cannot_show_does_not_stop_the_work(tmp_path, monkeypatch):
    (tmp_path / "żółw.txt").write_text("x" * 60_000, "utf-8")
    window = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", window)
    assert main(["draw", str(tmp_path / "żółw.txt"), "-o", str(tmp_path / "out")]) == 0
    assert len(list((tmp_path / "out").iterdir())) == 3
    window = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stderr", window)
    assert main(["draw", str(tmp_path / "żółć.txt")]) == 2


@pytest.mark.parametrize("area", ["11.9", "2001", "nan", "inf"])
def test_impossible_sizes_are_refused(tmp_path, capsys, area):
    (tmp_path / "a.txt").write_text("ab", "utf-8")
    with pytest.raises(SystemExit) as end:
        main(["draw", str(tmp_path / "a.txt"), "-o", str(tmp_path / "out"), "--area", area])
    assert end.value.code == 2 and "between 12 and 2000" in capsys.readouterr().err


@pytest.mark.parametrize("words", [["draw", "a.txt", "-o", "a.txt"], ["demo", "--no-open", "-o", "."]])
def test_a_place_that_cannot_be_written_gives_one_clear_line(tmp_path, monkeypatch, capsys, words):
    (tmp_path / "a.txt").write_text("ab", "utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(words) == 2
    said = capsys.readouterr().err
    assert "cannot write" in said and said.count("\n") == 1


@pytest.mark.parametrize("make, words", [
    (lambda p: None, "cannot read"),
    (lambda p: p.write_bytes(b"\xff\xfe\x00abc\x80"), "as UTF-8 text"),
    (lambda p: p.write_text(" \n\n", "utf-8"), "no text"),
])
def test_a_bad_file_gives_one_clear_line(tmp_path, capsys, make, words):
    path = tmp_path / "bad.txt"
    make(path)
    assert main(["draw", str(path), "-o", str(tmp_path / "out")]) == 2
    said = capsys.readouterr().err
    assert words in said and said.count("\n") == 1 and not (tmp_path / "out").exists()


def test_the_demo_opens_the_browser_unless_told_not_to(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    assert main(["demo", "-o", str(tmp_path / "a.html")]) == main(["demo", "--no-open", "-o", str(tmp_path / "b.html")]) == 0
    assert opened == [(tmp_path / "a.html").resolve().as_uri()]


def picture(url):
    """The grey values in a PNG from softprint, out of a data address."""
    raw = base64.b64decode(url.removeprefix("data:image/png;base64,"))
    (wide, high), start = struct.unpack(">II", raw[16:24]), raw.index(b"IDAT")
    rows = zlib.decompress(raw[start + 4:start + 4 + int.from_bytes(raw[start - 4:start], "big")])
    return np.frombuffer(rows, np.uint8).reshape(high, wide + 1)[:, 1:]


def test_the_demo_page_is_one_file_with_real_data(tmp_path, monkeypatch):
    page = tmp_path / "new folder" / "demo.html"
    monkeypatch.setattr("softprint.demo.SAMPLE", "</script><b>")  # must not end the program in the page
    assert main(["demo", "--no-open", "-o", str(page)]) == 0
    html = page.read_text("utf-8")
    assert "/*DATA*/" not in html and "</script><b>" not in html
    assert not re.search(r"(src|href)\s*=\s*[\"']https?:", html)  # works without the internet
    data = json.loads(re.search(r"const D = (.*), CELL = ", html)[1].replace("<\\/", "</"))
    assert data["sample"] == "</script><b>"
    for name, face in (("crisp", PixelFace()), ("soft", SoftFace())):  # every answer stands beside its own picture
        for shown in data["pages"]:
            assert (picture(shown["versions"][name]["png"]) == set_page(shown["rows"], face).pixels()).all()
            assert shown["size"] == list(set_page(shown["rows"], face).size)
        font = data["fonts"][name]  # the letters for the box with your own text
        (wide, high, margin), n = font["box"], font["letters"].index("g")
        assert (picture(font["png"])[:, n * wide:(n + 1) * wide] == set_page(["g"], face, pad=margin).pixels()).all()
        assert NEWLINE in font["letters"] and TAB in font["letters"]
    for shown in data["pages"]:
        letters = sum(len(row.replace(" ", "")) for row in shown["rows"])
        for reading in shown["versions"].values():
            assert len(reading["wrote"]) == letters
            real = "".join(shown["rows"]).replace(" ", "")
            assert reading["wrong"] == sum(a != b for a, b in zip(real, reading["wrote"]))
