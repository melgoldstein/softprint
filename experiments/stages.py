"""What every test shows, to whom, and how often. Written before the test runs."""
from __future__ import annotations

import json
import re
import string
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from softprint.page import NEWLINE  # noqa: E402
from softprint.score import align, read_answer  # noqa: E402

ALNUM = string.ascii_uppercase + string.ascii_lowercase + string.digits
ASKED = 10  # commit hashes per page


def eye_chart(rows: int, groups: int):
    """Random letters in groups of five. Every one of the 62 characters comes equally often."""
    def text(rng, page):
        need = rows * groups * 5
        pool = list(ALNUM) * (need // len(ALNUM) + 1)
        rng.shuffle(pool)
        lines = [pool[i * groups * 5:(i + 1) * groups * 5] for i in range(rows)]
        return [" ".join("".join(line[g:g + 5]) for g in range(0, groups * 5, 5))
                for line in lines], None
    return text


def stored(name: str):
    """The first check was made before this repository. Its texts are kept, not made again."""
    def text(rng, page):
        return json.loads((HERE.parent / "runs" / f"{name}.texts.json").read_text("utf-8"))[page], None
    return text


@lru_cache(maxsize=1)
def _logs() -> dict[tuple[str, int], list[str]]:
    found, here = {}, None
    for line in (HERE / "data" / "logs.txt").read_text("utf-8").splitlines():
        head = re.fullmatch(r"== (\w+) (\d+) \w+", line)
        if head:
            here = found.setdefault((head[1], int(head[2])), [])
        else:
            here.append(line)
    return found


TASK = """Open the picture page.png in this folder with the Read tool. It shows the commit log of a
software project. Every entry has a commit hash (40 characters, only 0-9 and a-f), then a date,
then a subject. The entries follow each other without a new line; the sign {mark} stands between two
entries. A hash can start at the end of one row and go on at the start of the next row.

Find the ten entries with these subjects and copy their complete commit hashes:

{subjects}

Write one hash per line, in this order, in one code block with ten lines, and nothing else. If you
are not sure about a character, write your best guess. Read by eye only: do not run programs and do
not make new pictures.
"""


def git_log(part: str):
    """A page of a real commit log. The reader must copy ten hashes, spread over the page."""
    def text(rng, page):
        entries = _logs()[part, page]
        step = len(entries) / ASKED
        chosen = [entries[int(i * step + rng.random() * step)] for i in range(ASKED)]
        rng.shuffle(chosen)
        task = TASK.format(mark=NEWLINE, subjects="\n".join(
            f"{i}. {entry[52:]}" for i, entry in enumerate(chosen, 1)))
        return NEWLINE.join(entries), {"task": task, "hashes": [entry[:40] for entry in chosen]}
    return text


def hashes_wrong(question: dict, answer: str) -> list[int]:
    """Wrong characters in each of the ten hashes. A missing hash has 40."""
    wrote = [re.sub(r"[^0-9a-zA-Z]", "", re.sub(r"^\s*\d+[.)]\s+", "", row))
             for row in read_answer(answer)]
    wrote += [""] * (ASKED - len(wrote))
    out = []
    for shown, written in zip(question["hashes"], wrote):
        pairs = align(shown, written)
        out.append(sum(i is not None and (j is None or shown[i] != written[j]) for i, j in pairs)
                   or int(len(written) != len(shown)))
    return out


CHART_TASK = (
    "Your folder is {folder} . Open the picture page.png in it with the Read tool. It is an eye "
    "chart with 36 rows. Each row has 9 groups of 5 random characters (capital letters, small "
    "letters, digits). Write down what you see, row by row, with one space between the groups, in "
    "one code block of 36 lines, and nothing else. If you are not sure about a character, write "
    "your best guess. Read by eye only: do not run programs and do not make new pictures. Work only "
    "in your folder. Do not use the internet, a browser or a connected service.")
LOG_TASK = (
    "Your folder is {folder} . Read the file {folder}/task.txt with the Read tool and do what it says. "
    "The picture is {folder}/page.png . Work only in your folder. Do not use the internet, a browser or a connected service.")

STAGES = {
    # Is the idea alive? The pages were drawn by an earlier program, so only their texts are here.
    "first": {
        "seed": "", "text": stored("first"), "models": ["opus", "sonnet", "haiku"], "pages": 6,
        "base": "first-x11", "versions": ["first-spleen", "first-x11", "first-soft", "first-bw"],
    },
    # Which change makes soft letters better or worse? Is blur alone enough for crisp ones?
    "tune1": {
        "seed": "tune1", "text": eye_chart(36, 9), "models": ["opus"], "pages": 6, "base": "soft",
        "versions": ["crisp", "crisp-blur4", "crisp-blur6", "crisp-blur8", "soft", "ink10", "ink6",
                     "weight500", "weight700", "low-x", "high-x", "wide", "slim", "tall-cell",
                     "flat-cell", "snapped", "white-on-black"],
    },
    # The lighter letters won the first round. How light is best?
    "tune2": {
        "seed": "tune2", "text": eye_chart(36, 9), "models": ["opus"], "pages": 6, "base": "ink10",
        "versions": ["ink10", "ink13", "weight500", "w500-ink10", "w400-ink10", "pillow"],
    },
    # Is the task with the commit hashes neither too easy nor too hard?
    "try-log": {
        "seed": "try-log", "text": git_log("try"), "models": ["opus"], "pages": 4, "base": "crisp",
        "versions": ["crisp", "crisp-gap2", "soft", "soft-50", "soft-32", "pillow"],
    },
    # ---- the last test: its pages were made after the letters were fixed ----
    "last-chart": {
        "seed": "last-chart", "text": eye_chart(36, 9), "models": ["opus"], "pages": 30,
        "base": "crisp", "versions": ["crisp", "last", "last-bw", "pillow", "shrunk"],
    },
    "last-log": {
        "seed": "last-log", "text": git_log("last"), "models": ["opus", "sonnet"], "pages": 30,
        "base": "crisp", "versions": ["crisp", "last", "crisp-gap2", "last-50"],
    },
    "last-sonnet": {  # the same pages as last-chart, another model
        "seed": "last-chart", "text": eye_chart(36, 9), "models": ["sonnet"], "pages": 30,
        "base": "crisp", "versions": ["crisp", "last"],
    },
    "last-room": {  # the same pages again, 50 pixels for a letter: pxpipe's setting for Opus 5.6
        "seed": "last-chart", "text": eye_chart(36, 9), "models": ["opus"], "pages": 30,
        "base": "crisp-gap2", "versions": ["crisp-gap2", "last-50"],
    },
    # Both kinds at pxpipe's setting again, but the readers think longer: high effort instead of low.
    "last-effort": {
        "seed": "last-chart", "text": eye_chart(36, 9), "models": ["opus"], "pages": 30,
        "base": "crisp-gap2", "versions": ["crisp-gap2", "last-50"],
    },
    "last-effort-log": {
        "seed": "last-log", "text": git_log("last"), "models": ["opus"], "pages": 30,
        "base": "crisp-gap2", "versions": ["crisp-gap2", "last-50"],
    },
    # Mistakes against price: the first six pages of last-chart in other sizes.
    "curve": {
        "seed": "last-chart", "text": eye_chart(36, 9), "models": ["opus"], "pages": 6, "base": "last-34",
        "versions": ["crisp-4x6", "crisp-5x7", "crisp-6x10", "last-28", "last-34", "last-60"],
    },
}
