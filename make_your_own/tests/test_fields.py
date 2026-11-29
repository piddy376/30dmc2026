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
