"""Compares what a model wrote with what the page showed, letter by letter.

A model that skips one letter or one row must not get every later letter wrong, and a model that
breaks its lines at other places has read the page all the same. So both sides are taken as one
long string without white space, and the program looks for the cheapest way to turn one into the
other (Needleman-Wunsch): a wrong letter costs 10, a skipped or an extra letter costs 8.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

WRONG, OTHER_CASE, GAP = 10, 9, 8  # "k" for "K" is a little closer than "x" for "K". Both count as wrong.


class Seen(NamedTuple):
    row: int
    column: int
    shown: str
    written: str  # "" when the model left it out


def align(shown: str, wrote: str) -> list[tuple[int | None, int | None]]:
    """Pairs of positions. None on one side means: only the other side has this letter."""
    n, m = len(shown), len(wrote)
    codes, small = (np.array([ord(c) for c in text], int) for text in (wrote, _lower(wrote)))
    steps = GAP * np.arange(m + 1)
    price = np.zeros((n + 1, m + 1), int)  # what the first i letters shown and j written cost at least
    best = np.empty((n + 1, m + 1), int)
    best[0] = steps
    for i, (char, low) in enumerate(zip(shown, _lower(shown)), 1):
        price[i, 1:] = np.where(codes == ord(char), 0, np.where(small == ord(low), OTHER_CASE, WRONG))
        here = np.append(i * GAP, np.minimum(best[i - 1, :-1] + price[i, 1:], best[i - 1, 1:] + GAP))
        best[i] = np.minimum.accumulate(here - steps) + steps  # extra letters: any number of steps to the right
    pairs, i, j = [], n, m
    while i or j:
        if i and j and best[i, j] == best[i - 1, j - 1] + price[i, j]:
            i, j = i - 1, j - 1
            pairs.append((i, j))
        elif i and best[i, j] == best[i - 1, j] + GAP:
            i -= 1
            pairs.append((i, None))
        else:
            j -= 1
            pairs.append((None, j))
    return pairs[::-1]


def _lower(text: str) -> str:
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


def read_answer(answer: str) -> list[str]:
    """The rows in the last code block of an answer, or all of it when there is no block."""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", answer, re.S)
    body = blocks[-1] if blocks else answer
    return [row.strip() for row in body.splitlines() if row.strip()]


def compare(shown_rows: Sequence[str], answer: str) -> list[Seen]:
    """One entry for every letter on the page. White space and line breaks are ignored on both sides."""
    places = [(r, c, char) for r, row in enumerate(shown_rows) for c, char in enumerate(re.sub(r"\s+", "", row))]
    wrote = re.sub(r"\s+", "", "".join(read_answer(answer)))
    got = [""] * len(places)
    for i, j in align("".join(char for _, _, char in places), wrote):
        if i is not None and j is not None:
            got[i] = wrote[j]
    return [Seen(*place, written) for place, written in zip(places, got)]


def wrong_share(seen: Sequence[Seen]) -> float:
    return sum(s.shown != s.written for s in seen) / len(seen) if seen else 0.0
