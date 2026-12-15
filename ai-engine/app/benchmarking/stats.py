"""Summary statistics for repeated benchmark runs. Values that need more samples are None, never invented."""
from __future__ import annotations

import math
import statistics

MIN_SAMPLES_P95 = 20


def summarize(values: list[float]) -> dict[str, float | int | None]:
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "median": None, "stdev": None, "p95": None, "min": None, "max": None}
    s = sorted(values)
    p95 = None
    if n >= MIN_SAMPLES_P95:
        p95 = s[min(n - 1, math.ceil(0.95 * n) - 1)]  # nearest-rank
    return {"n": n, "mean": statistics.fmean(s), "median": statistics.median(s),
            "stdev": statistics.stdev(s) if n >= 2 else None, "p95": p95, "min": s[0], "max": s[-1]}
