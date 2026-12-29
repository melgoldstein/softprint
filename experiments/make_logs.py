"""Cuts real commit histories into page-sized texts. Run once; the result is in data/logs.txt.

usage: python experiments/make_logs.py LOG_DIR
LOG_DIR holds one file per project, made with:
  git log --no-merges --since=2025-01-01 --format='%H %as %s'

Only plain lines are used: ASCII, 60 to 130 letters, no "@" (it could name a person), and a
subject that comes only once in the project. Lines are taken from the newest on, none is chosen by hand.
"""
import re
import sys
from collections import Counter
from pathlib import Path

LETTERS = 22_000  # on every page
PLAN = {  # project -> pages. The first two are for trying things out, the others for the last test.
    "try": {"axios": 2, "black": 2},
    "last": {"uv": 10, "prettier": 8, "vite": 7, "pip": 3, "vue": 2},
}


def main(folder: str) -> None:
    out = []
    for part, projects in PLAN.items():
        number = 0
        for project, pages in projects.items():
            lines = (Path(folder) / f"{project}.log").read_text("utf-8").splitlines()
            often = Counter(line[52:] for line in lines)
            good = [line for line in lines if re.fullmatch(r"[\x20-\x7e]{60,130}", line)
                    and "@" not in line and often[line[52:]] == 1]
            for _ in range(pages):
                page, size = [], 0
                while size + len(good[0]) + 1 <= LETTERS:
                    size += len(good[0]) + 1
                    page.append(good.pop(0))
                out.append(f"== {part} {number} {project}\n" + "\n".join(page))
                number += 1
    target = Path(__file__).parent / "data" / "logs.txt"
    target.write_text("\n".join(out) + "\n", "utf-8", newline="\n")
    print(len(out), "pages,", target.stat().st_size, "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
