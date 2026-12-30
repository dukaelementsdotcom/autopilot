"""Dec 30 2026: the profit sweep and the brake."""
import numpy as np, rm.ratchet as K
def go(r, goal=None):
    S = K.new(500., goal); v = [500.]
    for x in r:
        m, _ = K.size(S)
        if m > 0: K.book(S, m, x)
        K.shadow(S, x); v.append(K.total(S))
    return S, np.array(v)
def test_never_more_than_half_is_given_back_whatever_comes():
    r = np.random.default_rng(0)
    for i in range(400):
        x = r.choice([-1., -.6, -.3, .2, .4], 300, p=r.dirichlet(np.ones(5))); _, v = go(x, [None, 2500.][i % 2]); assert (v / np.maximum.accumulate(v)).min() >= .5 - 1e-9
def test_half_is_banked_at_each_doubling_without_a_goal_and_everything_at_the_goal():
    S, _ = go([.4] * 14); assert S["bank"] > 0 and S["log"] and S["pot"] < 2 * S["base"]
    S, v = go([.4] * 60, 2500.); assert S["over"].startswith("goal") and S["pot"] == 0 and S["bank"] >= 2500 and not S["log"] and K.size(S)[0] == 0
def test_half_size_first_then_the_brake_follows_the_shadows():
    S = K.new(500.); assert K.size(S)[0] == 75
    for _ in range(20): K.shadow(S, .2)
    assert K.size(S)[0] == 150
    for _ in range(12): K.shadow(S, -.3)
    assert K.size(S)[0] == 0 and "brake" in K.size(S)[1]
    for _ in range(14): K.shadow(S, .3)
    assert K.size(S)[0] == 150                                               # it wakes up by itself when the signals earn again
def test_open_trades_count_for_the_floor():
    S = K.new(500.); assert K.size(S, at_risk=200.) == (0.0, "floor: waiting for the open trades") and not S["over"]
