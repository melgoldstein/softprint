"""Checks a published test that says the opposite of ours.

OmniGlyph reports that black/white letters are read better than grey ones ("1-bit > AA",
docs/benchmarks/BENCHMARKS.md, 5 July 2026). This program compares its two sets of letters.

usage: git clone https://github.com/diegosouzapw/OmniGlyph
       python experiments/same_letters.py OmniGlyph/src/core/atlas.ts OmniGlyph/src/core/atlas-gray.ts
Result for the oldest public commit 9065ada (7 July 2026), for fd8fc39 (24 July) and for 6229a22 (7 October):
all 94 ASCII letters are the same, and there is no grey. What the test itself used, two days before the
oldest commit, cannot be seen any more.

pxpipe stores its letters in the same way, in src/core/atlas.ts and atlas-gray.ts. Result for its commit c47b415
(21 December 2026): the same, all 94 letters are equal, and there is no grey.
"""
import base64
import re
import sys
from pathlib import Path


def sheet(path: str, prefix: str):
    text = Path(path).read_text("utf-8")
    return [base64.b64decode(re.search(rf'const {prefix}{part}_B64\s*=\s*"([^"]*)"', text)[1])
            for part in ("CODEPOINTS", "OFFSETS", "PIXELS")]


def numbers(raw: bytes) -> list[int]:
    return [int.from_bytes(raw[i:i + 4], "little") for i in range(0, len(raw), 4)]


def main(black_white: str, gray: str) -> None:
    codes, starts, bits = sheet(black_white, "")
    gray_codes, gray_starts, levels = sheet(gray, "GRAY_")
    one, two = dict(zip(numbers(codes), numbers(starts))), dict(zip(numbers(gray_codes), numbers(gray_starts)))
    differ, between = [], 0
    for code in range(33, 127):
        a = [255 * (bits[(one[code] + k) >> 3] >> (7 - (one[code] + k & 7)) & 1) for k in range(40)]
        b = list(levels[two[code]:two[code] + 40])
        between += sum(0 < level < 255 for level in b)
        if a != b:
            differ.append(chr(code))
    print(f"letters that differ: {len(differ)} of 94, grey pixels in the grey sheet: {between}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
