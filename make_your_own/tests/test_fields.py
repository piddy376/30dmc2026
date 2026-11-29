import numpy as np
from make_your_own.fields import STEPS, hex_accumulations, series

class FakeIndex:
    def reduce(self, f): return f.ravel()[:3].copy()

def test_steps():
    assert STEPS[:3] == [0, 3, 6] and STEPS[-2:] == [234, 240] and len(STEPS) == 65

def test_accumulation_monotonic():
    mm = np.array([[[0, 1, 2]], [[1, 0.9, 2]], [[2, 3, -1]]], float)   # [step, 1, 3]
    acc = hex_accumulations(FakeIndex(), mm)
    assert (np.diff(acc, axis=0) >= 0).all() and acc.min() >= 0

def test_series_constant_rate():
    steps = np.array(STEPS); acc = np.outer(steps * 0.5, [1.0, 2.0])  # 0.5 and 1 mm/h
    t, rate, total = series(acc, steps, fph=2)
    assert len(t) == 481 and np.allclose(rate[:, 0], 0.5) and np.allclose(rate[:, 1], 1.0)
    assert np.isclose(total[-1, 1], 240.0)


def test_retrieve_retries_then_succeeds(monkeypatch):
    from make_your_own import fields
    calls = []

    class Flaky:
        def __init__(self, *_): pass
        def retrieve(self, **kw):
            calls.append(kw)
            if len(calls) < 3: raise OSError("dropped")
            return "ok"

    monkeypatch.setattr(fields, "Client", Flaky)
    monkeypatch.setattr(fields.time, "sleep", lambda s: None)
    assert fields._retrieve_with_retry(param="tp") == "ok" and len(calls) == 3


def test_retrieve_gives_up_after_three(monkeypatch):
    import pytest
    from make_your_own import fields

    class Dead:
        def __init__(self, *_): pass
        def retrieve(self, **kw): raise OSError("down")

    monkeypatch.setattr(fields, "Client", Dead)
    monkeypatch.setattr(fields.time, "sleep", lambda s: None)
    with pytest.raises(OSError):
        fields._retrieve_with_retry(param="tp")


def test_latest_run_retries(monkeypatch):
    from datetime import datetime
    from make_your_own import fields
    calls = []

    class Flaky:
        def __init__(self, *_): pass
        def latest(self, **kw):
            calls.append(kw)
            if len(calls) < 3: raise OSError("dropped")
            return datetime(2026, 11, 29, 12)

    sleeps = []
    monkeypatch.setattr(fields, "Client", Flaky)
    monkeypatch.setattr(fields.time, "sleep", sleeps.append)
    assert fields.latest_run("tp") == datetime(2026, 11, 29) and len(calls) == 3 and sleeps == [60.0, 60.0]
