"""How much of every pixel does a letter cover? Exact, without taking samples.

Think of one edge of the outline inside one row of pixels. Everything to its right is inside
the letter as far as this edge knows. The part of the row that lies right of the edge and left
of the line x = c has the area

    dy * mean(max(c - x, 0))        for x along the edge,

and that mean has a closed form, because x moves evenly along a straight edge. Take the area
for every pixel border c, subtract neighbours, and each pixel has its share of this edge.
Going up counts as plus, going down as minus. So the sum over all edges is the covered share:
1 inside, 0 outside, and everything between on the border.

This is why the letters are "soft": a pixel that is half covered becomes half grey.
"""
from __future__ import annotations

import numpy as np

UPRIGHT = 1e-7  # an edge that moves less than this sideways counts as upright (no division by 0)


def coverage(edges: np.ndarray, width: int, height: int) -> np.ndarray:
    """edges: rows (x0, y0, x1, y1) in pixels, y grows downwards. Returns height x width, 0 to 1."""
    x0, y0, x1, y1 = np.asarray(edges, float).T
    top = np.arange(height)[:, None]
    # The piece of every edge that lies in every row: from y = start to y = stop.
    start = np.clip(np.minimum(y0, y1), top, top + 1)
    stop = np.clip(np.maximum(y0, y1), top, top + 1)
    rise = (stop - start) * np.sign(y1 - y0)
    level = y1 == y0  # level edges have no height, so they add nothing
    slope = np.where(level, 0.0, (x1 - x0) / np.where(level, 1.0, y1 - y0))
    left, right = x0 + (start - y0) * slope, x0 + (stop - y0) * slope

    border = np.arange(width + 1)[:, None, None]
    run = right - left
    upright = np.abs(run) < UPRIGHT
    ramp = (np.maximum(border - left, 0) ** 2 - np.maximum(border - right, 0) ** 2) / (
        2 * np.where(upright, 1.0, run))
    flat = np.maximum(border - (left + right) / 2, 0)
    area = (rise * np.where(upright, flat, ramp)).sum(axis=2)  # borders x rows
    return np.clip(np.abs(np.diff(area, axis=0)), 0, 1).T
