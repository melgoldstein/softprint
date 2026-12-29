"""The published numbers must come from the recordings, and the recordings from our own pages."""
import base64
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "experiments"))

import collect  # noqa: E402
import demo_data  # noqa: E402
import same_letters  # noqa: E402
import stage  # noqa: E402
from softprint.page import Page  # noqa: E402
from softprint.score import read_answer  # noqa: E402
from stages import STAGES, hashes_wrong  # noqa: E402
from versions import draw  # noqa: E402


def pixels(png: bytes) -> np.ndarray:
    """Reads back a PNG file that softprint wrote: grey, 8 bit, no filters."""
    wide, high = (int.from_bytes(png[i:i + 4], "big") for i in (16, 20))
    start = png.index(b"IDAT") + 4
    size = int.from_bytes(png[start - 8:start - 4], "big")
    raw = np.frombuffer(zlib.decompress(png[start:start + size]), np.uint8)
    return raw.reshape(high, wide + 1)[:, 1:]


@pytest.mark.parametrize("name, version", [("last-chart", "crisp"), ("last-chart", "last"), ("last-room", "last-50")])
def test_the_model_saw_the_page_that_this_code_draws(name, version):
    """A stored page has the fingerprint from the recording, and looks like a page drawn now.

    In last-50 the letters start at fractions of a pixel, in the other two at whole ones."""
    stored = (ROOT / "tests" / "pages" / f"{name}-{version}.png").read_bytes()
    key, runs, _ = stage.load(name)
    run = next(r for r in runs if (r["version"], r["page"]) == (version, 0))
    seen = [part["image_sha256"] for step in run["run"]["steps"] for part in step.get("result", [])
            if "image_sha256" in part]
    assert seen == [run["sha256"]] == [hashlib.sha256(stored).hexdigest()]
    rows, _ = stage.text_of(STAGES[name], 0)
    now = draw(version, rows).pixels().astype(int)
    assert np.abs(now - pixels(stored)).max() <= 1


DARKNESS = json.loads((ROOT / "tests" / "pages" / "darkness.json").read_text("utf-8"))


@pytest.mark.parametrize("name", DARKNESS)
def test_every_version_is_drawn_as_the_readers_saw_it(name):
    """The mean and the mean square of the ink on page 0, measured on pages with the recorded fingerprint.

    Left out: versions of tune1 and tune2 in other weights. Their font files are not in this repository."""
    key, rows = stage.load(name)[0], stage.text_of(STAGES[name], 0)[0]
    for version, known in DARKNESS[name].items():
        page = draw(version, rows)
        dark = 255 - page.pixels().astype(float)
        assert [dark.mean(), (dark ** 2).mean() ** 0.5] == pytest.approx(known, abs=0.05), version
        assert next(run["size"] for run in key.values() if run["version"] == version) == list(page.size)
    left_out = {run["version"] for run in key.values()} - set(DARKNESS[name])
    assert left_out <= {"weight500", "weight700", "w500-ink10", "w400-ink10"}


def test_the_demo_shows_what_the_recordings_say(tmp_path, monkeypatch):
    kept = json.loads((ROOT / "softprint" / "demo.json").read_text("utf-8"))
    fresh = demo_data.collect()
    assert json.loads(json.dumps(fresh)) == kept


def test_the_plan_names_the_right_number_of_runs():
    plan = (ROOT / "experiments" / "PLAN.md").read_text("utf-8")
    last = ["last-chart", "last-log", "last-sonnet", "last-room", "curve"]
    for title, names in (("tune1: result", ["tune1"]), ("tune2: result", ["tune2"]), ("The last test: results", last),
                         ("The readers with high effort: results", ["last-effort", "last-effort-log"])):
        said = re.search(rf"## {title} \((\d+) of (\d+) runs count\)", plan).groups()
        key, runs = zip(*(stage.load(name)[:2] for name in names))
        assert tuple(map(int, said)) == (sum(map(len, runs)), sum(map(len, key))), title


def test_answers_that_stopped_early_are_named_in_the_plan():
    """Letters that a reader left out count as misread, so one such answer can move a mean."""
    plan = (ROOT / "experiments" / "PLAN.md").read_text("utf-8")
    named = re.findall(r"^\| `([\w-]+)` \| `([\w-]+)` \| (\d+) \| (\d+) of 36 \|", plan, re.M)
    found = []
    for name in ("tune1", "tune2", "last-chart", "last-sonnet", "last-room", "last-effort", "curve"):
        for run in stage.load(name)[1]:
            rows = read_answer(stage.answer_of(run["run"]))
            if len("".join(rows)) - "".join(rows).count(" ") < 0.9 * 1620:
                found.append((name, run["version"], str(run["page"]), str(len(rows))))
    assert sorted(named) == sorted(found) and len(found) == 5
    haiku = [len(re.sub(r"\s", "", "".join(read_answer(stage.answer_of(run["run"])))))
             for run in stage.load("first")[1] if run["model"] == "haiku"]
    assert (sum(n < 0.9 * 1200 for n in haiku), len(haiku), min(haiku)) == tuple(map(int, re.search(
        r"(\d+) of the (\d+) answers of Haiku 5.5 hold less than nine tenths of the letters. The shortest has (\d+)", plan).groups()))


def test_grade_prints_the_numbers_of_the_readme(capsys):
    stage.grade("last-room")
    said = capsys.readouterr().out
    assert "60 of 60 runs count. Dropped: 0" in said
    assert re.search(r"last-50 +2\.4% \[ 2\.2,  2\.6\] n=30 +-77% \[ -79,  -75\] against crisp-gap2", said)
    assert re.search(r"crisp-gap2 +10\.4% \[10\.0, 10\.9\] n=30\n", said)


def test_every_test_can_be_graded(capsys):
    """In "first" and "curve" some pages are missing, so not all versions have the same pages."""
    for name in STAGES:
        stage.grade(name)
        assert f"of {len(stage.load(name)[0])} runs count" in capsys.readouterr().out, name


@pytest.mark.parametrize("name", ["try-log", "last-log"])  # an older order of the folders, and two models
def test_make_gives_every_folder_its_version_and_its_question(name, tmp_path, monkeypatch):
    key = stage.load(name)[0]
    monkeypatch.setattr(stage, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(stage, "draw", lambda version, rows: Page(np.zeros((1, 1)), ("",)))  # the next test draws
    stage.make(name, str(tmp_path))
    made = json.loads((tmp_path / "runs" / f"{name}.key.json").read_text("utf-8"))
    same = ("model", "version", "page")
    assert [(run, *map(entry.get, same)) for run, entry in made.items()] == [
        (run, *map(entry.get, same)) for run, entry in key.items()]
    for run, entry in made.items():
        task = (tmp_path / name / run / "task.txt").read_text("utf-8")
        assert task == stage.text_of(STAGES[name], entry["page"])[1]["task"]


def test_make_draws_the_same_pages_into_the_same_folders_again(tmp_path, monkeypatch):
    """Two of the 30 pages. The recorded key says which version lies in which folder."""
    key = stage.load("last-room")[0]
    monkeypatch.setattr(stage, "RUNS", tmp_path / "runs")
    monkeypatch.setitem(STAGES, "last-room", {**STAGES["last-room"], "pages": 2})
    stage.make("last-room", str(tmp_path))
    made = json.loads((tmp_path / "runs" / "last-room.key.json").read_text("utf-8"))
    assert list(made) == ["a000", "a001", "a002", "a003"]
    for run, entry in made.items():
        png = (tmp_path / "last-room" / run / "page.png").read_bytes()
        assert entry == {**key[run], "sha256": hashlib.sha256(png).hexdigest()}
        assert (pixels(png) == draw(entry["version"], stage.text_of(STAGES["last-room"], entry["page"])[0]).pixels()).all()


def test_the_first_of_two_runs_in_one_folder_counts(tmp_path, monkeypatch):
    first = (stage.RUNS / "last-room.jsonl").read_text("utf-8").splitlines()[0]
    (tmp_path / "last-room.key.json").write_text((stage.RUNS / "last-room.key.json").read_text("utf-8"), "utf-8")
    (tmp_path / "last-room.jsonl").write_text(first + "\n" + first.replace("```", "``` again", 1) + "\n", "utf-8")
    monkeypatch.setattr(stage, "RUNS", tmp_path)
    _, runs, dropped = stage.load("last-room")
    assert len(runs) == 1 and not dropped and "again" not in stage.answer_of(runs[0]["run"])


def test_the_last_words_of_a_reader_are_the_answer():
    steps = [{"say": "first try"}, {"say": "```\\nab\\ncd\\n```"}]
    assert stage.answer_of({"steps": steps}) == "```\nab\ncd\n```"  # some wrote their line breaks as signs
    handed = {"call": "SubagentHandback", "input": {"message": "```\nxy\n```"}}
    assert stage.answer_of({"steps": [handed, *steps]}) == "```\nxy\n```"


SECRET = "a sentence that no reader may know"


def raw_record(path, *messages):
    lines = [{"type": "user", "timestamp": "2026-01-02T03", "message": {"content": "Do it.\n\nThe task follows:\n  Look at\n  C:/work/x/a001 ."}}]
    for n, (kind, content) in enumerate(messages):
        lines.append({"type": kind, "requestId": f"r{n // 2}", "effort": "high", "timestamp": "2026-01-02T04", "message": {
            "model": "some-model", "content": content,
            "usage": {"output_tokens": 100 + n // 2, "output_tokens_details": {"thinking_tokens": 7}}}})
    path.write_text("\n".join(map(json.dumps, lines)), "utf-8")


def test_recordings_hold_no_private_words_and_no_messages_of_the_program(tmp_path):
    (tmp_path / "raw").mkdir()
    (tmp_path / "private").write_text(f"{SECRET}\nMelusine\n", "utf-8")
    say = "C:/work/x/a001 C:\\work\\x\\a001 C:/Users/melusine/b.txt /c/Users/Somebody/b a.b@c.org by Melusine."
    raw_record(tmp_path / "raw" / "agent-1.jsonl",
               ("assistant", [{"type": "text", "text": say}]),
               ("assistant", [{"type": "tool_use", "name": "Read", "input": {"file_path": "C:\\work\\x\\a001\\page.png"}}]),
               ("user", [{"type": "tool_result", "content": [{"type": "image", "source": {"data": "YWJj"}}]}]),
               ("user", [{"type": "tool_result", "is_error": True, "content": "text of the program"}]),
               ("user", [{"type": "tool_result", "content": [{"type": "text", "text": "c:/WORK/x/a001 of melusine"}]}]),
               ("assistant", [{"type": "tool_use", "name": "Other", "input": {"list": [r"C:\\work\\x\\a001", "MELUSINE"]}}]))
    collect.main(str(tmp_path / "out"), "C:/work/x", str(tmp_path / "private"), str(tmp_path / "raw"))
    run = json.loads((tmp_path / "out").read_text("utf-8"))
    assert run == {"model": "some-model", "effort": "high", "output_tokens": 202, "thinking_tokens": 14, "day": "2026-01-02",
                   "poisoned": False, "task": "Look at\n<folder>/a001 .", "steps": [
                       {"say": r"<folder>/a001 <folder>\a001 <folder> <folder> <folder> by <folder>."},
                       {"call": "Read", "input": {"file_path": r"<folder>\a001\page.png"}},
                       {"result": [{"image_sha256": hashlib.sha256(b"abc").hexdigest(), "bytes": 3}], "error": False},
                       {"result": [{"text": "(an error message)"}], "error": True},
                       {"result": [{"text": "<folder>/a001 of <folder>"}], "error": False},
                       {"call": "Other", "input": {"list": [r"<folder>\\a001", "<folder>"]}}]}
    raw_record(tmp_path / "raw" / "agent-1.jsonl", ("assistant", [{"type": "text", "text": SECRET}]))
    collect.main(str(tmp_path / "out"), "C:/work/x", str(tmp_path / "private"), str(tmp_path / "raw"))
    assert json.loads((tmp_path / "out").read_text("utf-8"))["poisoned"] is True


def test_no_recording_holds_a_home_folder_or_an_address():
    for path in sorted((ROOT / "runs").glob("*.jsonl")):
        text = path.read_text("utf-8")
        assert not collect.HOME.search(text) and not collect.MAIL.search(text), path.name


def test_the_readers_had_the_effort_that_the_readme_says():
    for path in sorted((ROOT / "runs").glob("*.jsonl")):
        runs = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
        assert {run["effort"] for run in runs} == {"high" if "effort" in path.name else "low"}, path.name


def test_the_check_of_the_other_project_sees_a_changed_letter(tmp_path, capsys):
    """same_letters.py reads two sheets of letters: one bit for a pixel, and one byte for a pixel."""
    pack = lambda numbers: b"".join(n.to_bytes(4, "little") for n in numbers)  # noqa: E731
    codes, bits = range(33, 127), [k % 3 == 0 for k in range(94 * 40)]
    def sheet(name, prefix, pixels):  # noqa: E306
        parts = {"CODEPOINTS": pack(codes), "OFFSETS": pack(40 * n for n in range(94)), "PIXELS": bytes(pixels)}
        text = "\n".join(f'const {prefix}{part}_B64 = "{base64.b64encode(raw).decode()}"' for part, raw in parts.items())
        (tmp_path / name).write_text(text, "utf-8")
        return str(tmp_path / name)
    one = sheet("one.ts", "", np.packbits(bits).tobytes())
    gray = [255 * bit for bit in bits]
    same_letters.main(one, sheet("same.ts", "GRAY_", gray))
    gray[41] = 90
    same_letters.main(one, sheet("other.ts", "GRAY_", gray))
    assert re.findall(r"\d+ of 94, .*: \d+", capsys.readouterr().out) == [
        "0 of 94, grey pixels in the grey sheet: 0", "1 of 94, grey pixels in the grey sheet: 1"]


def test_all_versions_of_a_page_show_the_same_text():
    for name in ("last-chart", "last-log"):
        one, same = (stage.text_of(STAGES[name], 7) for _ in range(2))
        assert one == same and one != stage.text_of(STAGES[name], 8)


def test_the_other_drawings_differ_from_ours_only_in_what_the_readme_says():
    rows, _ = stage.text_of(STAGES["last-chart"], 0)
    ours = draw("last", rows)
    hard, shrunk, pillow = (draw(name, rows) for name in ("last-bw", "shrunk", "pillow"))
    assert {p.size for p in (hard, shrunk, pillow)} == {ours.size}
    assert set(np.unique(hard.pixels())) == {0, 255}                      # black and white, nothing else
    assert hard.ink.sum() == pytest.approx(ours.ink.sum(), rel=0.02)      # but as much ink as ours
    assert ours.ink[hard.ink == 1].min() >= ours.ink[hard.ink == 0].max()  # on the darkest pixels
    for other, least in ((shrunk, 0.95), (pillow, 0.5)):                  # the same letters in the same places
        assert np.corrcoef(other.ink.ravel(), ours.ink.ravel())[0, 1] > least


HASHES = [f"{n}123456789abcdef0123456789abcdef01234567" for n in range(10)]


@pytest.mark.parametrize("answer, wrong", [
    (HASHES, [0] * 10),
    (["```", *HASHES, "```"], [0] * 10),
    ([f"{n}. {h}" for n, h in enumerate(HASHES, 1)], [0] * 10),
    ([HASHES[0][:-1] + "8", *HASHES[1:]], [1] + [0] * 9),
    ([HASHES[0][:-1], *HASHES[1:]], [1] + [0] * 9),            # one character is missing
    ([HASHES[0] + "7", *HASHES[1:]], [1] + [0] * 9),           # one too many
    (HASHES[:9], [0] * 9 + [40]),
    (HASHES[:3] + HASHES[4:], [0] * 3 + [1] * 6 + [40]),       # a lost line moves all lines behind it
])
def test_a_hash_counts_as_right_only_without_any_mistake(answer, wrong):
    assert hashes_wrong({"hashes": HASHES}, "\n".join(answer)) == wrong


def reads(run="a005", picture="page"):
    return [{"call": "Read", "input": {"file_path": f"<folder>/tune1/{run}/page.png"}},
            {"result": [{"image_sha256": picture, "bytes": 9}], "error": False}]


def shell(command):
    return [{"call": "Bash", "input": {"command": command}}]


SAY = [{"say": "```\nx\n```"}]


@pytest.mark.parametrize("steps, why", [
    (reads() + SAY, ""),
    (shell("ls -la <folder>/tune1/a005") + reads() + SAY, ""),
    (reads() + shell("python zoom.py") + SAY, "used Bash"),
    (shell("ls <folder>/tune1/a005; cat ../key.json") + reads() + SAY, "used Bash"),
    (reads("a006") + SAY, "left its folder"),
    ([{"call": "Glob", "input": {"pattern": "*", "path": "<folder>/tune1/a005"}}] + reads() + SAY, ""),
    ([{"call": "Glob", "input": {"pattern": "**/a005/**", "path": "<folder>"}}] + reads() + SAY, "left its folder"),
    (reads(picture="a smaller copy") + SAY, "got another picture"),
    (reads() + reads(picture="another page") + SAY, "got another picture"),
    (reads(), "no transcription"),
    (reads() + [{"say": "I opened page.png, but then my answer was stopped."}], "no transcription"),
    (SAY, "never opened the picture"),
])
def test_a_run_that_did_more_or_less_than_look_does_not_count(steps, why):
    assert stage.broke_rules({"poisoned": False, "steps": steps}, "a005", "page") == why


def test_a_reader_that_knew_the_project_does_not_count():
    assert stage.broke_rules({"poisoned": True, "steps": reads() + SAY}, "a005", "page")
