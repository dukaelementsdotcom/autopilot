"""Dec 9: a data witness may shift the Arbiter's odds by at most MAX_SHIFT log-odds; constant columns carry no signal."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from rm import livew as LW

def test_shift_capped():
    rng = np.random.default_rng(0); n = 400
    base = np.full(n, 0.5); x = rng.normal(size=n) * 50; y = (x > 0).astype(float)
    Xc = np.column_stack([LW._lg(base), x]); m = LogisticRegression(C=100, max_iter=500).fit(Xc, y)
    p = LW._capped(m, base, Xc); lo, hi = 1 / (1 + np.e), 1 / (1 + np.exp(-1))
    assert p.min() >= lo - 1e-9 and p.max() <= hi + 1e-9

def test_constant_column_gives_zero_z():
    X = np.column_stack([np.ones(10), np.arange(10.0), np.full(10, np.nan)])
    sd = LW._sd(X); assert np.isinf(sd[0]) and np.isfinite(sd[1]) and np.isinf(sd[2])
