from app.benchmarking.stats import summarize


def test_empty_and_small_samples_are_none_not_fabricated():
    assert summarize([])["mean"] is None
    s = summarize([2.0])
    assert s["mean"] == 2.0 and s["stdev"] is None and s["p95"] is None


def test_p95_needs_enough_samples():
    assert summarize([float(i) for i in range(19)])["p95"] is None
    s = summarize([float(i) for i in range(1, 101)])
    assert s["p95"] == 95.0 and s["median"] == 50.5 and s["n"] == 100
