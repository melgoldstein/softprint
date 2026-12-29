"""How sure is a difference? Whole pages are drawn again and again, never single letters.

Letters on one page share their fate: when a model loses its way, a hundred go wrong at once.
So the page is the unit. Both versions show the same texts, so the pages stay in pairs.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

DRAWS = 10_000


def mean_with_range(values: Sequence[float], seed: int = 1) -> tuple[float, float, float]:
    """Mean and the middle 95% of 10,000 redrawn means."""
    x = np.asarray(values, float)
    pick = np.random.default_rng(seed).integers(0, len(x), (DRAWS, len(x)))
    low, high = np.percentile(x[pick].mean(axis=1), [2.5, 97.5])
    return float(x.mean()), float(low), float(high)


def change_with_range(new: Sequence[float], old: Sequence[float], seed: int = 1
                      ) -> tuple[float, float, float]:
    """new / old - 1 for pages in pairs: -0.6 means 60% fewer errors."""
    a, b = np.asarray(new, float), np.asarray(old, float)
    if len(a) != len(b):
        raise ValueError("the pages must come in pairs")
    pick = np.random.default_rng(seed).integers(0, len(a), (DRAWS, len(a)))
    low, high = np.percentile(a[pick].sum(axis=1) / b[pick].sum(axis=1) - 1, [2.5, 97.5])
    return float(a.sum() / b.sum() - 1), float(low), float(high)
