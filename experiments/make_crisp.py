"""Writes the pixel fonts that softprint is compared with as readable text sheets.

usage: python experiments/make_crisp.py FONT.bdf OUT.txt WIDTH HEIGHT "name and licence"
       python experiments/make_crisp.py --pxpipe atlas.ts OUT.txt "name and licence"

A sheet has one block per letter: the letter, then its rows, "#" for ink and "." for paper.
"""
import base64
import re
import sys
from pathlib import Path

ASCII = "".join(map(chr, range(33, 127)))


def from_bdf(path: str, width: int, height: int) -> dict[str, list[str]]:
    shapes, lines = {}, iter(Path(path).read_text("latin-1").splitlines())
    code, box, ascent = -1, (0, 0, 0, 0), height
    for line in lines:
        word, _, rest = line.partition(" ")
        if word == "FONT_ASCENT":
            ascent = int(rest)
        elif word == "ENCODING":
            code = int(rest.split()[0])
        elif word == "BBX":
            box = tuple(map(int, rest.split()))
        elif word == "BITMAP" and 33 <= code < 127:
            wide, high, left, low = box
            cell = [["."] * width for _ in range(height)]
            for r in range(high):
                digits = next(lines).strip()
                bits = bin(int(digits, 16))[2:].zfill(4 * len(digits))
                for k in range(wide):
                    if bits[k] == "1":
                        y, x = ascent - low - high + r, left + k
                        if not (0 <= y < height and 0 <= x < width):
                            sys.exit(f"{chr(code)!r} does not fit into {width} x {height}")
                        cell[y][x] = "#"
            shapes[chr(code)] = ["".join(row) for row in cell]
    return shapes


def from_pxpipe(path: str) -> dict[str, list[str]]:
    """The letters that pxpipe really ships: Spleen with one letter (K) repaired."""
    source = Path(path).read_text("utf-8")
    blob = {name: base64.b64decode(re.search(rf'const {name}_B64\s*=\s*"([^"]*)"', source)[1])
            for name in ("CODEPOINTS", "OFFSETS", "PIXELS")}
    number = lambda data, i: int.from_bytes(data[4 * i:4 * i + 4], "little")  # noqa: E731
    shapes = {}
    for rank in range(len(blob["CODEPOINTS"]) // 4):
        code = number(blob["CODEPOINTS"], rank)
        if not 33 <= code < 127:
            continue
        start = number(blob["OFFSETS"], rank)
        bit = lambda i: blob["PIXELS"][i >> 3] >> (7 - (i & 7)) & 1  # noqa: E731
        shapes[chr(code)] = ["".join("#" if bit(start + 5 * r + k) else "." for k in range(5))
                             for r in range(8)]
    return shapes


def main(args: list[str]) -> None:
    if args[0] == "--pxpipe":
        shapes, out, note = from_pxpipe(args[1]), args[2], args[3]
    else:
        shapes, out, note = from_bdf(args[0], int(args[2]), int(args[3])), args[1], args[4]
    missing = [c for c in ASCII if c not in shapes]
    if missing:
        sys.exit(f"letters are missing: {''.join(missing)}")
    body = "\n\n".join(c + "\n" + "\n".join(shapes[c]) for c in ASCII)
    Path(out).write_text(f"{note}\n\n{body}\n", encoding="utf-8", newline="\n")
    print(out, len(shapes), "letters")


if __name__ == "__main__":
    main(sys.argv[1:])
