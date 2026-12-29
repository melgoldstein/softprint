"""Cuts one fixed weight out of the variable Inconsolata, so that the package needs no font tools.

usage: python experiments/make_font.py Inconsolata[wdth,wght].ttf OUT.ttf WEIGHT [WIDTH]
Needs fonttools and skia-pathops. Source: github.com/google/fonts, folder ofl/inconsolata.
"""
import sys
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

DROP = ("GDEF", "GPOS", "GSUB", "STAT", "gasp", "cvt ", "fpgm", "prep", "DSIG")


def main(source: str, out: str, weight: str, width: str = "100") -> None:
    font = instancer.instantiateVariableFont(
        TTFont(source), {"wght": float(weight), "wdth": float(width)},
        overlap=instancer.OverlapMode.REMOVE)  # strokes that cross would count twice
    for table in DROP:
        if table in font:
            del font[table]
    options = Options()
    options.hinting, options.glyph_names, options.name_IDs = False, False, ["*"]
    subset = Subsetter(options)
    subset.populate(unicodes=[code for code in font.getBestCmap() if code < 0x2600])
    subset.subset(font)
    font.save(out)
    print(Path(out).stat().st_size, "bytes,", len(font.getBestCmap()), "characters")


if __name__ == "__main__":
    main(*sys.argv[1:])
