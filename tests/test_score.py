"""The scorer: one slip must stay one slip."""
import random

import pytest

from softprint.score import GAP, OTHER_CASE, WRONG, align, compare, read_answer, wrong_share
from softprint.stats import change_with_range, mean_with_range

PAGE = ["abcde FGHIJ 01234", "klmno PQRST 56789", "uvwxy ZABCD 13579"]


def wrong(answer):
    return [(s.row, s.column, s.shown, s.written) for s in compare(PAGE, answer) if s.shown != s.written]


def test_a_perfect_answer_has_no_errors():
    assert wrong("```\n" + "\n".join(PAGE) + "\n```") == []


def test_small_for_capital_counts_as_wrong():
    assert wrong("\n".join(PAGE).replace("K", "k").replace("PQRST", "pQRST")) == [(1, 5, "P", "p")]


def test_a_skipped_letter_costs_one_letter_only():
    assert wrong("\n".join(PAGE).replace("FGHIJ", "FGIJ")) == [(0, 7, "H", "")]


def test_a_skipped_row_costs_one_row_only():
    marks = wrong("\n".join([PAGE[0], PAGE[2]]))
    assert len(marks) == 15 and {m[0] for m in marks} == {1} and {m[3] for m in marks} == {""}


def test_an_extra_row_costs_nothing_else():
    assert wrong("\n".join([PAGE[0], "zzzzz zzzzz zzzzz", *PAGE[1:]])) == []


def test_other_line_breaks_cost_nothing():
    """Some readers wrote the whole page on one line, or ten groups in a row instead of nine."""
    assert wrong(" ".join(PAGE)) == []
    groups = " ".join(PAGE).split()
    assert wrong("\n".join(" ".join(groups[i:i + 4]) for i in range(0, len(groups), 4))) == []


def test_the_cheapest_way_is_really_the_cheapest():
    """Compared with a slow, simple version of the same rule on random short strings."""
    draw = random.Random(5)

    def slow(a, b):
        if not a or not b:
            return GAP * (len(a) + len(b))
        pair = 0 if a[0] == b[0] else OTHER_CASE if a[0].lower() == b[0].lower() else WRONG
        return min(pair + slow(a[1:], b[1:]), GAP + slow(a[1:], b), GAP + slow(a, b[1:]))

    for _ in range(60):
        a, b = ("".join(draw.choices("aAbB1", k=draw.randrange(7))) for _ in range(2))
        price = sum(GAP if None in (i, j) else 0 if a[i] == b[j] else OTHER_CASE if a[i].lower() == b[j].lower()
                    else WRONG for i, j in align(a, b))
        assert price == slow(a, b), (a, b)


def test_only_the_last_code_block_counts():
    assert read_answer("first try\n```\nxx\n```\nbetter:\n```text\nab c\n\n d\n```\ndone") == ["ab c", "d"]


def test_an_empty_answer_is_all_wrong_and_an_empty_page_has_no_mistakes():
    assert wrong_share(compare(PAGE, "")) == 1.0
    assert wrong_share(compare([], "abc")) == 0.0


def test_letters_whose_small_form_is_longer_do_not_stop_the_scorer():
    """The small form of \u0130 has two characters."""
    assert align("AB", "\u0130B") == [(0, 0), (1, 1)]


def test_the_costs_make_sense():
    """A wrong letter is cheaper than one left out and one too many. So a page keeps its places."""
    assert 0 < OTHER_CASE < WRONG < 2 * GAP


def test_ranges_use_pages_in_pairs():
    old = [0.30, 0.10, 0.50, 0.20]
    change, low, high = change_with_range([x / 2 for x in old], old)
    assert change == low == high == pytest.approx(-0.5)  # every page is halved: no doubt at all
    with pytest.raises(ValueError):
        change_with_range([0.1], old)
    mean, low, high = mean_with_range(old)
    assert low < mean < high
