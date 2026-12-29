"""Takes what the demo shows out of the recordings.

usage: python experiments/demo_data.py       writes softprint/demo.json
A test compares the file with the recordings, so the demo cannot show old or prettier numbers.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from softprint.score import compare  # noqa: E402
from softprint.stats import change_with_range, mean_with_range  # noqa: E402
from stage import answer_of, load, shares, text_of  # noqa: E402
from stages import STAGES  # noqa: E402
from versions import face_of  # noqa: E402

LABELS = {
    "crisp": ("crisp", "crisp pixel letters (pxpipe)"),
    "crisp-gap2": ("crisp", "crisp, two empty rows (pxpipe for Opus 5.6)"),
    "last": ("soft", "soft letters (softprint)"),
    "last-50": ("soft", "soft letters, the same room"),
    "last-bw": ("other", "soft letters, only black and white"),
    "pillow": ("other", "same font, normal drawing (Pillow)"),
    "shrunk": ("other", "same font, drawn large, then shrunk"),
}
MODELS = {"opus": "Opus 5.6", "sonnet": "Sonnet 5.6"}
SHOWN_PAGES = 3  # always the first three pages, not the nicest ones


def pages(name: str) -> list[dict]:
    stage, out = STAGES[name], []
    runs = {(r["version"], r["page"]): r["run"] for r in load(name)[1] if r["model"] == "opus"}
    for page in range(SHOWN_PAGES):
        rows, _ = text_of(stage, page)
        versions = {}
        for ours, demo_name in (("crisp", "crisp"), ("last", "soft")):
            seen = compare(rows, answer_of(runs[ours, page]))
            versions[demo_name] = {"wrote": "".join(s.written or " " for s in seen),
                                   "wrong": sum(s.shown != s.written for s in seen)}
        out.append({"rows": rows, "versions": versions})
    return out


def chart(name: str, model: str, title: str, note: str) -> dict:
    found, rows = shares(name)[0], []
    for version in STAGES[name]["versions"]:
        values = found.get((model, version))
        if values:
            mean, low, high = mean_with_range(list(values.values()))
            family, label = LABELS[version]
            rows.append({"family": family, "label": label, "version": version,
                         "values": [round(values[p], 4) for p in sorted(values)],
                         "mean": mean, "low": low, "high": high})
    return {"title": title.format(MODELS[model]), "note": note, "stage": name, "model": model, "rows": rows}


def curve() -> list[dict]:
    """Share of misread letters for every size, on the six pages that were read in all sizes."""
    lines = {"soft": [("curve", "last-28"), ("curve", "last-34"), ("last-chart", "last"),
                      ("last-room", "last-50"), ("curve", "last-60")],
             "crisp": [("curve", "crisp-4x6"), ("curve", "crisp-5x7"), ("last-chart", "crisp"),
                       ("last-room", "crisp-gap2"), ("curve", "crisp-6x10")]}
    six, out = range(STAGES["curve"]["pages"]), []
    for family, versions in lines.items():
        points = []
        for name, version in versions:
            values = shares(name)[0]["opus", version]
            cut = face_of(version).cut
            mean, low, high = mean_with_range([values[page] for page in six if page in values])
            points.append({"version": version, "pixels": round(cut.width * cut.height),
                           "mean": mean, "low": low, "high": high})
        out.append({"family": family, "label": f"{family} letters", "points": points})
    return out


def fewer(name: str, model: str, new: str, old: str) -> tuple[float, float, float]:
    found = shares(name)[0]
    a, b = found[model, new], found[model, old]
    both = sorted(set(a) & set(b))
    return change_with_range([a[p] for p in both], [b[p] for p in both])


def mixups(name: str, version: str, top: int = 8) -> list:
    """The most frequent mistakes: [shown, written, how often]."""
    stage, count = STAGES[name], Counter()
    for run in load(name)[1]:
        if run["model"] == "opus" and run["version"] == version:
            rows, _ = text_of(stage, run["page"])
            count.update((s.shown, s.written) for s in compare(rows, answer_of(run["run"]))
                         if s.written and s.shown != s.written)
    return [[a, b, n] for (a, b), n in count.most_common(top)]


def collect() -> dict:
    return {
        "pair": [{"name": "crisp", "family": "crisp", "label": "Crisp letters, as pxpipe draws them"},
                 {"name": "soft", "family": "soft", "label": "Soft letters, as softprint draws them"}],
        "pages": pages("last-chart"),
        "mixups": {"crisp": mixups("last-chart", "crisp"), "soft": mixups("last-chart", "last")},
        "change": fewer("last-chart", "opus", "last", "crisp"),
        "curve": {"lines": curve(),
                  "note": "Opus 5.6 on the same six pages in ten versions (five pages for 24 pixels). Each step "
                          "up the scale is about three times more mistakes. The soft line is one design in five "
                          "sizes. The crisp line joins four pixel fonts: from X11 with 24, 35 and 60 pixels, from "
                          "pxpipe with 40, and pxpipe's again with two empty rows, 50."},
        "charts": [
            chart("last-chart", "opus", "Random letters and digits, read by {}",
                  "Each dot is one page with 1,620 random letters and digits, read once by a fresh reader. "
                  "All versions show the same 30 pages and cost the same. Left is better."),
            chart("last-room", "opus", "The same pages at pxpipe's own setting, read by {}",
                  "For Opus 5.6 pxpipe leaves two empty rows of pixels under each line. Here both kinds of "
                  "letters have this room: 50 pixels for a letter instead of 40."),
            chart("last-effort", "opus", "The same again, with high effort, read by {}",
                  "The readers above had low effort. The dot far to the right is an answer that stopped in the "
                  "middle of its page."),
            chart("last-sonnet", "sonnet", "The small letters again, read by {}", "Each dot is one page."),
            chart("last-log", "opus", "Commit hashes copied from real project logs by {}",
                  "Each dot is one page with about 200 log entries. The reader had to copy ten commit hashes "
                  "of 40 characters. Shown: the share that has at least one wrong character."),
            chart("last-effort-log", "opus", "The larger log pages again, with high effort, read by {}",
                  "Each dot is one page."),
            chart("last-log", "sonnet", "The same log pages, read by {}", "Each dot is one page."),
        ],
    }


if __name__ == "__main__":
    (HERE.parent / "softprint" / "demo.json").write_text(
        json.dumps(collect(), ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8", newline="\n")
