"""Turns the raw records of the readers into clean recordings.

usage: python experiments/collect.py OUT.jsonl ROOT PRIVATE RECORD_DIR...

Kept: the task, the effort and the tokens, what the model said, its tool calls and their results. A
picture is kept as its sha256 only, so everybody can check that the model got exactly the page that
is rebuilt from here. Dropped: system text, thinking, notes, lists of tools, error messages.
The file PRIVATE has a sentence from the text of this project in its first line: a record with this
sentence is marked, because a reader must not know the project. Below stand private words, one in
each line. They and all folder paths become "<folder>".
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

HOME = re.compile(r"(?:[A-Za-z]:|/[a-z])?[\\/]+Users[\\/]+[^\s\"'`<>|*?:,;)\]}]*", re.I)
MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


class Cleaner:
    def __init__(self, root: str, words: list[str]):
        forms = {root, root.replace("/", "\\"), root.replace("/", "\\\\")}
        self.root = [re.compile(re.escape(form), re.I) for form in forms]
        self.words = re.compile("|".join(map(re.escape, words)), re.I) if words else None

    def text(self, value: str) -> str:
        for form in self.root:
            value = form.sub("<folder>", value)
        value = MAIL.sub("<folder>", HOME.sub("<folder>", value))
        return self.words.sub("<folder>", value) if self.words else value

    def any(self, value):
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.any(v) for v in value]
        if isinstance(value, dict):
            return {k: self.any(v) for k, v in value.items()}
        return value


def result(part: dict, clean: Cleaner) -> dict:
    if part.get("type") == "text":
        return {"text": clean.text(part["text"])}
    if part.get("type") == "image":
        raw = base64.b64decode(part.get("source", {}).get("data", ""))
        return {"image_sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    return {"other": part.get("type")}


def extract(path: Path, clean: Cleaner, secret: str) -> dict:
    raw = path.read_text("utf-8")
    steps, model, effort, task, days, tokens = [], None, None, None, [], {}
    for line in raw.splitlines():
        row = json.loads(line)
        if row.get("type") not in ("user", "assistant") or "message" not in row:
            continue
        days.append(row.get("timestamp", "")[:10])
        message, content = row["message"], row["message"].get("content")
        if row["type"] == "assistant":
            model, effort = message.get("model") or model, row.get("effort") or effort
            usage = message.get("usage") or {}  # every part of one answer repeats the same count
            tokens[row.get("requestId")] = (usage.get("output_tokens", 0), (usage.get("output_tokens_details") or {}).get("thinking_tokens", 0))
            for part in content if isinstance(content, list) else []:
                if part["type"] == "text" and part["text"].strip():
                    steps.append({"say": clean.text(part["text"])})
                elif part["type"] == "tool_use":
                    steps.append({"call": part["name"], "input": clean.any(part["input"])})
        elif isinstance(content, str):
            if task is None:
                body = re.sub(r"\A.*?follows:\n(?=  )", "", content, count=1, flags=re.S)  # the frame around the task
                task = clean.text(re.sub(r"^  ", "", body, flags=re.M)).strip()
        else:
            for part in content:
                if part.get("type") == "tool_result":
                    inner = part.get("content")
                    if part.get("is_error"):
                        inner = "(an error message)"
                    if isinstance(inner, str):
                        inner = [{"type": "text", "text": inner}]
                    steps.append({"result": [result(p, clean) for p in inner or []],
                                  "error": bool(part.get("is_error"))})
    output, thinking = (sum(column) for column in zip(*tokens.values())) if tokens else (0, 0)
    return {"model": model, "effort": effort, "output_tokens": output, "thinking_tokens": thinking,
            "day": max(days, default=""), "poisoned": secret in raw, "task": task, "steps": steps}


def main(out: str, root: str, private: str, *folders: str) -> None:
    secret, *words = [line for line in Path(private).read_text("utf-8").split("\n") if line.strip()]
    clean = Cleaner(root, words)
    runs = [extract(path, clean, secret) for folder in folders for path in sorted(Path(folder).glob("agent-*.jsonl"))]
    runs = [run for run in runs if run["task"]]
    runs.sort(key=lambda run: run["task"])
    text = "".join(json.dumps(run, ensure_ascii=False) + "\n" for run in runs)
    Path(out).write_text(text, "utf-8", newline="\n")
    print(len(runs), "runs,", sum(run["poisoned"] for run in runs), "knew the project,", len(text), "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:])
