"""Builds the demo: one web page with both versions of a page and every reading that was counted.

demo.json holds what the models wrote (made by experiments/demo_data.py from the recordings).
The pictures are not stored. They are drawn here, now, by the same code that drew them for the test.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np

from .letters import ASCII, PixelFace, SoftFace
from .page import NEWLINE, TAB, png, set_page

HERE = Path(__file__).resolve().parent
SAMPLE = """commit 6e79c9a2ff10b7a5d8c34d10f4c1d1b0a7e25a93  fix: keep the last row of the page
commit 0b5Kk8S6QO0oIl1i2Zz  <- the letters that are easy to mix up
Type here. Lines are joined, and a small mark stands where a line ended."""


def _url(picture: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(picture).decode("ascii")


def _alphabet(face) -> dict:
    """All letters side by side in one strip, so that the page can show and set them."""
    letters, margin = ASCII + NEWLINE + TAB, 2
    boxes = [set_page([char], face, margin).pixels() for char in letters]
    high, wide = boxes[0].shape
    return {"letters": letters, "box": [wide, high, margin], "png": _url(png(np.hstack(boxes)))}


def build(target: str | Path) -> Path:
    data = json.loads((HERE / "demo.json").read_text("utf-8"))
    faces = {"crisp": PixelFace(), "soft": SoftFace()}
    for page in data["pages"]:
        for name, reading in page["versions"].items():
            picture = set_page(page["rows"], faces[name])
            page["size"] = picture.size
            reading["png"] = _url(png(picture.pixels()))
    data["fonts"] = {name: _alphabet(face) for name, face in faces.items()}
    data["sample"] = SAMPLE
    text = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    page = (HERE / "demo.html").read_text("utf-8")
    target.write_text(page.replace("/*DATA*/null", text, 1), "utf-8", newline="\n")
    return target
