"""README.md and the plan must stay true: the numbers that carry a mark, the example, the commands and the links."""
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "experiments"))

import demo_data  # noqa: E402
import stage  # noqa: E402
from softprint import Cut, SoftFace, pages  # noqa: E402
from softprint.__main__ import main  # noqa: E402
from softprint.score import compare, read_answer  # noqa: E402
from softprint.stats import mean_with_range  # noqa: E402
from stages import STAGES  # noqa: E402
from versions import draw, grey_share  # noqa: E402

README = (ROOT / "README.md").read_text("utf-8")
PLAN = (ROOT / "experiments" / "PLAN.md").read_text("utf-8")
BOTH = README + PLAN  # numbers with a mark stand in both
NAME = r"([a-z][a-z0-9-]*) (opus|sonnet|haiku) ([\w-]+)"


def marks(kind: str, pattern: str, least: int) -> list[tuple]:
    """All numbers behind marks of one kind: <!-- kind: ... --> number. None may be written in a way that is missed."""
    found = re.findall(rf"<!-- {kind}{pattern}", BOTH)
    start = rf"<!-- {kind}" if kind else r"<!-- (?!\w+: )"
    assert len(found) == len(re.findall(start, BOTH)) >= least
    return found


def test_marked_shares_are_the_ones_in_the_recordings():
    """<!-- test model version --> stands before a share, and maybe its range behind it."""
    for name, model, version, shown, low, high in marks("", NAME + r" -->\s*\**([\d.]+)%\**(?:(?: \| | \[)([\d.]+)(?: to |, )([\d.]+))?", 55):
        values = stage.shares(name)[0][model, version]
        real = [100 * x for x in mean_with_range([values[p] for p in sorted(values)])]
        assert float(shown) == pytest.approx(real[0], abs=0.051), (name, model, version)
        if low:
            assert (float(low), float(high)) == pytest.approx(real[1:], abs=0.16), (name, model, version)


def test_marked_counts_of_exact_hashes_are_the_ones_in_the_recordings():
    for name, model, version, shown in marks("exact: ", NAME + r" -->\s*\**(\d+)", 10):
        assert int(shown) == round(sum(10 * (1 - x) for x in stage.shares(name)[0][model, version].values()))
    for name, model, version, shown, asked in marks("wrong: ", NAME + r" -->\s*(\d+) of (\d+)", 6):
        found = stage.shares(name)[0][model, version].values()
        assert (int(shown), int(asked)) == (round(10 * sum(found)), 10 * len(found))


def test_marked_shares_of_added_letters_are_the_ones_in_the_recordings():
    for name, model, version, shown in marks("added: ", NAME + r" -->\s*([\d.]+)%", 7):
        shares = []
        for run in stage.load(name)[1]:
            if (run["model"], run["version"]) == (model, version):
                rows, answer = stage.text_of(STAGES[name], run["page"])[0], stage.answer_of(run["run"])
                seen = compare(rows, answer)
                wrote = len(re.sub(r"\s", "", "".join(read_answer(answer))))
                shares.append((wrote - sum(s.written != "" for s in seen)) / len(seen))
        assert float(shown) == pytest.approx(100 * np.mean(shares), abs=0.051), (name, model, version)


def test_marked_prices_and_grey_shares_are_the_ones_of_the_pages():
    for name, version, shown in marks("tokens: ", r"([a-z-]+) ([\w-]+) -->\s*([\d,]+)", 4):
        assert {run["tokens"] for run in stage.load(name)[0].values() if run["version"] == version} == {
            int(shown.replace(",", ""))}
    rows, _ = stage.text_of(STAGES["last-chart"], 0)
    for version, shown in marks("grey: ", r"([\w-]+) -->\s*(\d+)%", 6):
        assert int(shown) == round(100 * grey_share(draw(version, rows))), version


def test_a_full_page_holds_and_costs_what_the_readme_says():
    letters, tokens, rate = re.search(r"A full one holds\s+([\d,]+) letters and\s+costs ([\d,]+) image tokens, (\d+) letters", README).groups()
    larger = int(re.search(r"With `--area 50`.*?(\d+) letters for one token", README, re.S)[1])
    for face, expected in ((SoftFace(), int(rate)), (SoftFace(Cut().scaled(50 ** 0.5 * (5 / 8) ** 0.5)), larger)):
        page = next(pages("x" * 30_000, face))
        assert round(page.letters / page.tokens) == expected and page.tokens == int(tokens.replace(",", ""))
    assert next(pages("x" * 30_000)).letters == int(letters.replace(",", ""))


def test_marked_changes_are_the_ones_in_the_recordings():
    """<!-- change: test model new old --> stands before "N% fewer" or "N% more" and its range."""
    range_ = r"\**(\d+)% (fewer|more)\**[^()\[\]\n]*(?:\(range |\[)(\d+)(?: to |, )(\d+)"
    for name, model, new, old, shown, word, low, high in marks("change: ", NAME + r" ([\w-]+) -->\s*" + range_, 20):
        real = [100 * x for x in demo_data.fewer(name, model, new, old)]
        assert (real[0] < 0) == (word == "fewer") and real[1] * real[2] > 0  # the range is on one side of 0
        assert int(shown) == round(abs(real[0])), (name, model, new, old, real)
        assert [int(low), int(high)] == pytest.approx(sorted(map(abs, real[1:])), abs=0.6), (name, model, new, old, real)
    for name, model, new, old, shown in marks("fewer: ", NAME + r" ([\w-]+) -->\s*(\d+)%", 4):
        assert int(shown) == round(-100 * demo_data.fewer(name, model, new, old)[0]), (name, model, new, old)


def test_the_curve_in_the_plan_and_in_the_text_under_the_picture():
    table = PLAN[PLAN.index("| pixels for a letter | 24 |"):]
    for line in demo_data.curve():
        real = [round(100 * point["mean"], 1) for point in line["points"]]
        shown = re.search(rf"^\| {line['family']} \|(.*)\|$", table, re.M)[1]
        assert [float(x) for x in re.findall(r"[\d.]+", shown)] == real, line["family"]
        about_35, at_60 = re.search(r"(\d+)% against (\d+)% at about 35 pixels, ([\d.]+)% against ([\d.]+)% at 60", README).groups()[
            line["family"] == "crisp"::2]
        assert (int(about_35), float(at_60)) == (round(real[1]), real[4])


def test_what_the_readme_says_about_high_effort():
    """Without the page whose crisp answer stopped early, and how long the readers thought."""
    share = stage.shares("last-effort")[0]
    rest = {v: 100 * np.mean([x for p, x in share["opus", v].items() if p != 21]) for v in ("crisp-gap2", "last-50")}
    crisp, soft, fewer = re.search(r"Without this page it is ([\d.]+)% against ([\d.]+)%, or (\d+)% fewer", README).groups()
    assert (float(crisp), float(soft)) == pytest.approx((rest["crisp-gap2"], rest["last-50"]), abs=0.051)
    assert int(fewer) == round(100 - 100 * rest["last-50"] / rest["crisp-gap2"])
    for title, names in (("letters", ("last-room", "last-effort")), ("hashes", ("last-log", "last-effort-log"))):
        shown = re.search(rf"^\| tokens for thinking, {title} \(median\) \| ([\d,]+) \| ([\d,]+) \|", PLAN, re.M).groups()
        for name, text in zip(names, shown):
            tokens = [r["run"]["thinking_tokens"] for r in stage.load(name)[1]
                      if r["model"] == "opus" and r["version"] in ("crisp-gap2", "last-50")]
            assert int(text.replace(",", "")) == pytest.approx(np.median(tokens), abs=0.5), name
    assert "half of the readers used fewer than 50 tokens" in README and "used fewer than 50 tokens" in README
    high, low = re.search(r"about ([\d,]+) tokens with high effort and ([\d,]+) with low effort", README).groups()
    assert (int(low.replace(",", "")), int(high.replace(",", ""))) == tuple(
        round(int(text.replace(",", "")), -2) for text in shown)


def test_the_python_example_runs(tmp_path, monkeypatch, capsys):
    (tmp_path / "README.md").write_text("one line\nand one more\n", "utf-8")
    monkeypatch.chdir(tmp_path)
    exec(re.search(r"```python\n(.*?)```", README, re.S)[1], {})
    assert (tmp_path / "page-1.png").exists() and "21 letters, " in capsys.readouterr().out


def test_every_softprint_command_is_understood(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text("one line", "utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("webbrowser.open", lambda url: None)
    commands = re.findall(r"^uv run softprint (.+)$", README, re.M)
    assert len(commands) >= 2
    assert [main(command.split()) for command in commands] == [0] * len(commands)


def test_every_link_to_a_file_leads_somewhere():
    for target in re.findall(r"\]\((?!http)([^)#]+)", README):
        assert (ROOT / target).exists(), target
