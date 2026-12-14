"""Dec 14: a Blitz paper trade that mirrors a REAL trade takes the real fill and exit (slippage already inside) and pays only Binance's commissions:
entry taker 0.05%, exit maker 0.02% when the real take-profit limit order filled, else taker 0.05%. Paper trades with no real counterpart keep config.FEE."""
import pytest
from rm import realcopy as RC, referee as RF, config as C
from rm.test_realcopy import _R, _rich, H

T0 = 1_800_000_000 // H * H
REAL = {"coin": "HBAR", "side": "SHORT", "fill": 0.0470, "pid": f"HBAR|{T0}"}

def test_constants_sit_next_to_fee():
    assert C.FEE_TAKER == 0.0005 and C.FEE_MAKER == 0.0002 and C.FEE == 0.0025

def test_mirror_fee_by_exit_kind():
    assert RC.mirror_fee("target: limit order filled (maker fee)") == pytest.approx(0.0007)
    for how in ("stop", "target: take-profit trigger", "time limit (server, at 10:00:00 UTC, to the second)", "closed by Binance (stop or target)", "closed with Blitz", "LIQUIDATED by Binance"):
        assert RC.mirror_fee(how) == pytest.approx(0.0010), how

def _open_close(how, ex=0.0465):
    R = _R(T0); A = R["chal"]["blitz"]["acct"]
    out = RC.sync_paper(R, dict(REAL), ex, how, T0 + 2 * H)
    assert out["paper"] == "closed at the real exit"
    return A, A["closed"][-1]

def test_open_mirrored_trade_pays_only_commissions_maker_vs_taker():
    gross = 600.0 * (-1) * (0.0465 / 0.0470 - 1)
    A, c = _open_close("target: limit order filled (maker fee)")
    assert c["usd"] == pytest.approx(round(gross - 600 * 0.0007, 2), abs=0.011) and c["feeMirrored"] == 0.0007
    A2, c2 = _open_close("stop")
    assert c2["usd"] == pytest.approx(round(gross - 600 * 0.0010, 2), abs=0.011) and c2["feeMirrored"] == 0.001
    assert c["usd"] - c2["usd"] == pytest.approx(600 * 0.0003, abs=0.011)           # maker saves exactly 0.03% of the position
    assert c["usd"] > round(gross - 600 * C.FEE, 2)                                  # and both are cheaper than the assumed 0.25%
    assert A["cash"] == pytest.approx(1000.0 + c["usd"], abs=0.011)

def test_unmirrored_paper_trade_still_pays_config_fee():
    A = _R(T0)["chal"]["blitz"]["acct"]; p = A["open"][0]
    RF._close(A, p, 0.0465, "target (paper only)", T0 + 2 * H)                       # no real counterpart: the default
    gross = 600.0 * (-1) * (0.0465 / 0.0471 - 1)
    assert A["closed"][-1]["usd"] == pytest.approx(round(gross - 600 * C.FEE, 2), abs=0.011)

def test_closed_first_trade_is_rebooked_with_commissions_only_and_once():
    R = _R(T0); A = R["chal"]["blitz"]["acct"]; b = A["open"].pop()
    RF._close(A, b, 0.0465, "target (paper)", T0 + H); A["closed"][-1]["notional"] = 600.0; usd_old = A["closed"][-1]["usd"]; cash_old = A["cash"]
    out = RC.sync_paper(R, dict(REAL), 0.0466, "target: limit order filled (maker fee)", T0 + 2 * H)
    c = A["closed"][-1]; new = round(600 * -1 * (0.0466 / 0.0470 - 1) - 600 * 0.0007, 2)
    assert out["paper"] == "re-booked at the real prices" and c["usd"] == new and c["realSynced"] and A["cash"] == round(cash_old + new - usd_old, 2)
    assert RC.sync_paper(R, dict(REAL), 0.0466, "stop", T0 + 3 * H) is None          # never re-booked twice

def test_restored_trade_uses_commissions_too():
    R = _R(T0); A = R["chal"]["blitz"]["acct"]; A["open"] = []
    p = {**REAL, "adopted": True, "lev": 20}
    out = RC.sync_paper(R, p, 0.0465, "BINANCE", T0 + 2 * H)
    assert out["paper"] == "restored from the real trade"
    c = A["closed"][-1]; n = c["notional"]
    assert c["usd"] == pytest.approx(round(n * -1 * (0.0465 / 0.0470 - 1) - n * 0.0010, 2), abs=0.011) and c["feeMirrored"] == 0.001
