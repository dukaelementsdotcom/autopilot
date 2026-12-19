"""Dec 19: a witness whose trained input column is missing from this run's panel gives no opinion ('waiting for its inputs'), never a KeyError in the door."""
import numpy as np, pandas as pd, types
from . import witnesses as W, referee as RF

class _Clf:
    def predict_proba(self, X): return np.column_stack([1 - X[:, 0], X[:, 0]])

def test_missing_column_is_waiting_not_error(monkeypatch):
    m = {"sides": {"long": {"model": _Clf(), "comb": _Clf(), "order": ["a"]}}, "cols": ["e_evoTEST_z"]}
    monkeypatch.setattr(W, "model", lambda name, B: m)
    J = types.SimpleNamespace(P=pd.DataFrame({"t": [1, 2, 3]}))
    RF.DOOR_ERRORS.clear(); W.WAITING_INPUTS.clear()
    p = RF.odds_door("witness:evoTEST", "long", J, np.array([0, 1]), {}, {"trainedAt": 1}, np.array([.5, .5]))
    assert p is None and not RF.DOOR_ERRORS and "waiting for its inputs" in W.WAITING_INPUTS["evoTEST"]
