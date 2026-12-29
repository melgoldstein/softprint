"""Makes the pages of one test and grades what the models wrote.

usage: python experiments/stage.py make  STAGE DIR     one folder per run, with page.png inside
       python experiments/stage.py grade STAGE         prints the result of runs/STAGE.jsonl

A stage is described in stages.py. The folder names are plain numbers in a random order, so
nobody who sees a folder knows which version it holds. The key stays in runs/STAGE.key.json.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from softprint.score import compare, wrong_share  # noqa: E402
from softprint.stats import change_with_range, mean_with_range  # noqa: E402
from stages import STAGES, hashes_wrong  # noqa: E402
from versions import draw  # noqa: E402

RUNS = HERE.parent / "runs"
LIST_OWN = r"ls( -\w+)* \"?<folder>/[\w-]+/{}/?\"?( \| head -\d+)?"  # a look into its own folder is fine


def make(name: str, target: str) -> None:
    """One block of folders for every page, with all versions of that page in a random order.

    So a test that must stop early has seen all versions of the pages that are finished."""
    stage, root, key = STAGES[name], Path(target), {}
    for group, model in enumerate(stage["models"]):
        shuffle, jobs = random.Random(f"{name}/{model}"), []
        for page in range(stage["pages"]):
            block = [(version, page) for version in stage["versions"]]
            shuffle.shuffle(block)
            jobs += block
        if name in ("tune1", "try-log"):  # these two were made before the blocks existed
            jobs = [(v, p) for v in stage["versions"] for p in range(stage["pages"])]
            random.Random(f"{name}/{model}").shuffle(jobs)
        for i, (version, page) in enumerate(jobs):
            run = f"{chr(97 + group)}{i:03d}"
            rows, question = text_of(stage, page)
            picture = draw(version, rows)
            folder = root / name / run
            folder.mkdir(parents=True, exist_ok=True)
            picture.save(folder / "page.png")
            if question:
                (folder / "task.txt").write_text(question["task"], "utf-8", newline="\n")
            key[run] = {"model": model, "version": version, "page": page,
                        "size": picture.size, "tokens": picture.tokens,
                        "sha256": hashlib.sha256((folder / "page.png").read_bytes()).hexdigest()}
    RUNS.mkdir(exist_ok=True)
    (RUNS / f"{name}.key.json").write_text(
        "{\n" + ",\n".join(f'"{k}": {json.dumps(v)}' for k, v in key.items()) + "\n}\n",
        "utf-8", newline="\n")
    print(len(key), "runs in", root / name)


def text_of(stage: dict, page: int):
    """The text of a page. It depends on the page number only, so all versions show the same."""
    return stage["text"](random.Random(f"{stage['seed']}/{page}"), page)


def answer_of(run: dict) -> str:
    """The last thing that the model said, or handed back through the answer tool."""
    says = [step["say"] for step in run["steps"] if "say" in step]
    says += [step["input"].get("message", "") for step in run["steps"]
             if step.get("call") == "SubagentHandback"]
    return says[-1].replace("\\n", "\n") if says else ""  # a few readers wrote their line breaks as \\n


def broke_rules(run: dict, name: str, picture: str) -> str:
    """Why a run does not count, or an empty text. Allowed: read and list its own folder.

    picture: the sha256 of its page. The model must have got exactly this file, not a smaller copy.
    """
    if run["poisoned"]:
        return "saw the text of the project"
    for step in run["steps"]:
        tool = step.get("call")
        if tool is None or tool in ("SubagentHandback", "StructuredOutput"):
            continue
        if tool == "Bash" and re.fullmatch(LIST_OWN.format(name), step["input"].get("command", "")):
            continue
        if tool not in ("Read", "Glob"):
            return f"used {tool}"
        asked = step["input"]
        path = (asked.get("file_path") or asked.get("path") or asked.get("pattern", "")).replace("\\", "/")
        if f"/{name}/" not in path + "/":
            return "left its folder"
    got = {part["image_sha256"] for step in run["steps"] for part in step.get("result", [])
           if "image_sha256" in part}
    if got - {picture}:
        return "got another picture"
    if "```" not in answer_of(run):  # every task asks for a code block; a reader that was stopped has none
        return "no transcription"
    return "" if got else "never opened the picture"


def load(stage: str) -> tuple[dict, list[dict], list[str]]:
    key = json.loads((RUNS / f"{stage}.key.json").read_text("utf-8"))
    good, dropped = {}, []
    for line in (RUNS / f"{stage}.jsonl").read_text("utf-8").splitlines():
        run = json.loads(line)
        name = re.search(r"<folder>/(?:[\w-]+/)?(\w+)", run["task"])[1]
        why = broke_rules(run, name, key[name]["sha256"])
        if why:
            dropped.append(f"{name} ({key[name]['version']}, {key[name]['model']}): {why}")
        elif name not in good:
            good[name] = {**key[name], "run": run, "name": name}
    return key, list(good.values()), dropped


def mark(shown, question: dict | None, answer: str) -> float:
    """Share of wrong letters on an eye chart, or of commit hashes that are not exactly right."""
    if question is None:
        return wrong_share(compare(shown, answer))
    return sum(wrong > 0 for wrong in hashes_wrong(question, answer)) / len(question["hashes"])


@lru_cache(maxsize=None)
def shares(name: str) -> tuple[dict, list[str], int]:
    """Share of mistakes for every (model, version), as {page: share}."""
    stage, found = STAGES[name], defaultdict(dict)
    key, runs, dropped = load(name)
    for run in runs:
        rows, question = text_of(stage, run["page"])
        found[run["model"], run["version"]][run["page"]] = mark(rows, question, answer_of(run["run"]))
    return found, dropped, len(key)


def grade(name: str) -> None:
    stage = STAGES[name]
    share, dropped, planned = shares(name)
    print(f"{sum(map(len, share.values()))} of {planned} runs count. Dropped: {len(dropped)}")
    print("\n".join("  " + d for d in dropped))
    for model in stage["models"]:
        base = share[model, stage["base"]]
        table = []
        for version in stage["versions"]:
            mine = share[model, version]
            both = sorted(set(mine) & set(base))
            if not mine:
                continue
            mean, low, high = mean_with_range(list(mine.values()))
            line = f"{version:16} {100 * mean:5.1f}% [{100 * low:4.1f}, {100 * high:4.1f}] n={len(mine)}"
            if version != stage["base"] and both:
                d, a, b = change_with_range([mine[p] for p in both], [base[p] for p in both])
                line += f"   {100 * d:+5.0f}% [{100 * a:+4.0f}, {100 * b:+4.0f}] against {stage['base']}"
            table.append((mean, line))
        print(model)
        print("\n".join("  " + line for _, line in sorted(table)))


if __name__ == "__main__":
    {"make": make, "grade": grade}[sys.argv[1]](*sys.argv[2:])
