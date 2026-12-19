"""Deposits and withdrawals are not profit or loss: Binance TRANSFER income feeds the money-in figure and the kill floor."""
import inspect, subprocess, re, pytest
from rm import realcopy as RC, report
from rm.test_realcopy import FakeBinance, blitz, env, H

NOW = 1_800_000_000
START_MS = NOW * 1000


class TFake(FakeBinance):
    def __init__(self, transfers=None, fail=False, **kw):
        super().__init__(**kw); self.transfers = list(transfers or []); self.fail = fail; self.income_calls = []
    def __call__(self, method, path, signed=True, **p):
        if path == "/fapi/v1/income" and p.get("incomeType") == "TRANSFER":
            self.income_calls.append(dict(p))
            if self.fail: raise IOError("HTTP 503 /fapi/v1/income: busy")
            noise = [{"tranId": 9, "time": START_MS + 1, "income": "-0.5", "asset": "USDT", "incomeType": "FUNDING_FEE"},
                     {"time": START_MS + 2, "income": "-0.01", "asset": "USDT", "incomeType": "COMMISSION"},
                     {"time": START_MS + 3, "income": "0.7", "asset": "USDT", "incomeType": "REALIZED_PNL"},
                     {"tranId": 10, "time": START_MS + 4, "income": "50", "asset": "BNB", "incomeType": "TRANSFER"}]
            rows = [r for r in self.transfers + noise if r["time"] >= int(p["startTime"])]
            return sorted(rows, key=lambda r: r["time"])[:int(p.get("limit", 1000))]
        return super().__call__(method, path, signed, **p)


def tr(i, usd, dt=100, **kw):
    return {"tranId": i, "time": START_MS + dt * 1000 + i, "income": str(usd), "asset": "USDT", "incomeType": "TRANSFER", **kw}

def nolog(*a): pass

def start(env, wallet=6.12, **kw):
    fb = env(TFake(wallet=wallet, **kw)); R = {"chal": {"blitz": {"acct": {"open": []}}}}
    RC.run(R, log=nolog, now=NOW); assert R["real"]["start"] == wallet
    return fb, R

def step(R, k=1): RC.run(R, log=nolog, now=NOW + 300 * k)


def test_deposit_raises_floor_and_is_not_profit(env):
    fb, R = start(env)
    fb.transfers = [tr(1, 4.0)]; fb.wallet = 10.12 + 0.30            # deposit 4 plus 0.30 real profit
    step(R); X = R["real"]
    assert X["netDeposits"] == 4.0 and RC.money_in(X) == 10.12 and X["killFloor"] == 5.06 and not X.get("paused")
    X["equity"] = 10.42; f = report.real_floor(X)
    assert f["trading"] == round(10.42 - 6.12 - 4.0, 4) == 0.3 and f["deposits"] == 4.0 and f["withdrawals"] == 0 and f["floor"] == 5.06


def test_withdrawal_lowers_floor_and_does_not_pause(env):
    fb, R = start(env)
    fb.transfers = [tr(1, -4.0)]; fb.wallet = 2.12                    # below the old floor of 3.06
    step(R); X = R["real"]
    assert not X.get("paused") and X["netDeposits"] == -4.0 and X["killFloor"] == 1.5      # (6.12-4)/2 = 1.06 -> code minimum 1.5
    X["equity"] = 2.12; f = report.real_floor(X)
    assert f["trading"] == 0 and f["withdrawals"] == 4.0 and f["deposits"] == 0


def test_withdrawal_floor_halves_the_withdrawal(env):
    fb, R = start(env, wallet=20.0)
    fb.transfers = [tr(1, -6.0)]; fb.wallet = 14.0; step(R)
    assert R["real"]["killFloor"] == 7.0 and not R["real"].get("paused")        # (20-6)/2


def test_trading_loss_still_pauses_after_a_withdrawal(env):
    fb, R = start(env, wallet=20.0)
    fb.transfers = [tr(1, -6.0)]; fb.wallet = 3.0; step(R)             # 14 left after withdrawal, lost 11 -> well below floor 7
    X = R["real"]; assert X["paused"] and "below $7.00" in X["paused"] and "money you put in" in X["paused"]


def test_kill_switch_pauses_on_real_loss_below_half(env):
    fb, R = start(env)
    fb.wallet = 3.0; step(R); assert R["real"]["paused"] and "3.06" in R["real"]["paused"]
    R["chal"] = blitz(NOW + H)["chal"]; step(R, 3); assert not R["real"]["pos"]


def test_other_income_types_and_assets_are_not_counted(env):
    fb, R = start(env); fb.transfers = []; step(R)
    assert R["real"]["netDeposits"] == 0 and R["real"]["transfers"] == []
    assert fb.income_calls[0]["incomeType"] == "TRANSFER" and fb.income_calls[0]["startTime"] == START_MS and fb.income_calls[0]["limit"] == 1000


def test_two_runs_do_not_double_count(env):
    fb, R = start(env); fb.transfers = [tr(1, 4.0), tr(2, -1.0)]; fb.wallet = 9.12
    step(R); step(R, 2); step(R, 3)
    X = R["real"]; assert X["netDeposits"] == 3.0 and len(X["transfers"]) == 2 and X["transfers"][0]["id"] == "1"
    X["transferCursor"] = None; step(R, 4); assert R["real"]["netDeposits"] == 3.0          # even a lost cursor cannot double count


def test_transfer_before_start_ignored_and_no_tranid_fallback(env):
    fb, R = start(env)
    fb.transfers = [{"time": START_MS - 5000, "income": "9", "asset": "USDT", "incomeType": "TRANSFER", "tranId": 77},
                    {"time": START_MS + 5000, "income": "2", "incomeType": "TRANSFER"}]            # asset missing = USDT
    step(R); step(R, 2); X = R["real"]
    assert X["netDeposits"] == 2.0 and X["transfers"][0]["id"] == f"{START_MS + 5000}|2"


def test_fetch_failure_keeps_old_values_and_run_continues(env):
    fb, R = start(env); fb.transfers = [tr(1, 4.0)]; fb.wallet = 10.12; step(R)
    assert R["real"]["netDeposits"] == 4.0
    fb.fail = True; R["chal"] = blitz(NOW + 600 - H)["chal"]; fb.wallet = 10.12
    RC.run(R, log=nolog, now=NOW + 600); X = R["real"]
    assert X["netDeposits"] == 4.0 and X["transfersError"] and X["transfersErrorAt"] and "HBARUSDT" in X["pos"]        # an entry still happened
    assert report.real_floor(X)["transfersError"]
    fb.fail = False; step(R, 5); assert "transfersError" not in R["real"] and R["real"]["netDeposits"] == 4.0


def test_track_transfers_never_raises(monkeypatch):
    monkeypatch.setattr(RC, "req", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    X = {"start": 1, "startedAt": "garbage"}; RC.track_transfers(X, NOW); RC.track_transfers({"startMs": 1}, NOW); RC.track_transfers(None, NOW)


def test_size_unchanged():
    now_src = inspect.getsource(RC.size)
    old = subprocess.run(["git", "show", "HEAD:rm/realcopy.py"], capture_output=True, text=True, cwd=RC.__file__.rsplit("/rm/", 1)[0]).stdout
    m = re.search(r"def size\(.*?\n(?=\n)", old, re.S); assert m and m.group(0).strip() == now_src.strip()
    I = {"step": 1, "minQty": 1, "minNotional": 5}
    assert RC.size(3.0, 0.3, 20, 0.0471, I) == (382.0, None)
    assert RC.size(0.1, 0.3, 20, 0.0471, I)[0] == 0.0
    assert RC.size(6.12, 0.3, 20, 0.5, {"step": 0.1, "minQty": 0.1, "minNotional": 5})[0] == 73.4


def test_after_resume_floor_is_half_wallet_plus_half_later_deposits(env, monkeypatch):
    fb, R = start(env)
    fb.wallet = 3.0; step(R); assert R["real"]["paused"]
    monkeypatch.setattr(RC, "_resume_at", lambda: "9999"); step(R, 2)
    X = R["real"]; assert not X.get("paused") and X["floor"] == 1.5 and X["resumedAtMs"] == (NOW + 600) * 1000
    fb.transfers = [{"tranId": 5, "time": (NOW + 900) * 1000, "income": "4", "asset": "USDT", "incomeType": "TRANSFER"}]; fb.wallet = 7.0
    RC.run(R, log=nolog, now=NOW + 1200); assert R["real"]["killFloor"] == 3.5 == report.real_floor(R["real"])["floor"]           # 1.5 + 4/2
    fb.transfers.append({"tranId": 6, "time": (NOW + 1000) * 1000, "income": "-2", "asset": "USDT", "incomeType": "TRANSFER"}); fb.wallet = 5.0
    RC.run(R, log=nolog, now=NOW + 1500); assert R["real"]["killFloor"] == 2.5 and not R["real"].get("paused")
    fb.transfers.append({"tranId": 4, "time": (NOW + 100) * 1000, "income": "30", "asset": "USDT", "incomeType": "TRANSFER"})      # before the resume: not counted
    RC.run(R, log=nolog, now=NOW + 1800); assert R["real"]["killFloor"] == 2.5


def test_old_state_without_new_fields(env):
    fb = env(TFake(wallet=3.0)); R = {"chal": {"blitz": {"acct": {"open": []}}}, "real": {"mode": RC.MODE, "pos": {}, "closed": [], "log": [], "skipped": {},
        "start": 6.12, "startedAt": "2026-12-09 12:35", "resumedAt": "2026-12-18 19:45", "floor": 1.4305}}
    assert RC.kill_floor(R["real"]) == (1.5, 0.0)
    RC.run(R, log=nolog, now=NOW); X = R["real"]
    assert X["killFloor"] == 1.5 and not X.get("paused") and X["startMs"] and X["netDeposits"] == 0
    assert fb.income_calls[0]["startTime"] == RC._stamp_ms("2026-12-09 12:35") and report.real_floor(X)["floor"] == 1.5


def test_pagination_counts_more_than_1000_once(env):
    fb, R = start(env); fb.transfers = [tr(i, 0.01, dt=i // 10) for i in range(1, 1251)]; fb.wallet = 6.12 + 12.5
    step(R); X = R["real"]
    assert len(X["transfers"]) == 300 and X["transferArch"]["n"] == 950
    assert X["netDeposits"] == 12.5; assert len(fb.income_calls) >= 2
    step(R, 2); assert R["real"]["netDeposits"] == 12.5


def test_archive_keeps_totals(env):
    fb, R = start(env); fb.transfers = [tr(i, 1.0 if i % 2 else -0.5, dt=i) for i in range(1, 401)]; fb.wallet = 100.0
    step(R); X = R["real"]; A = X["transferArch"]
    assert len(X["transfers"]) == 300 and A["n"] == 100 and len(A["ids"]) <= 500 and X["netDeposits"] == 100.0
    assert round(report.real_floor(X)["withdrawals"], 4) == 100.0 and RC.kill_floor(X)[1] == 100.0
    step(R, 2); assert R["real"]["netDeposits"] == 100.0


def test_empty_account_resets_transfer_state(env):
    fb, R = start(env); R["real"].update({"transfers": [{"id": "1", "t": START_MS + 1, "usd": 3.0}], "netDeposits": 3, "transferArch": {"n": 1}, "transferCursor": 5})
    R["real"]["start"] = 0.5; fb.wallet = 0.0; step(R)
    assert not any(k in R["real"] for k in ("start", "startMs", "transfers", "netDeposits", "transferArch", "transferCursor"))
    fb.wallet = 4.0; step(R, 2); X = R["real"]; assert X["startMs"] == (NOW + 600) * 1000 and X["transfers"] == [] and X["netDeposits"] == 0


def test_board_pct_uses_money_in():
    from rm import board
    import datetime
    R = {"real": {"start": 6.0, "netDeposits": 4.0, "equity": 11.0, "startedAt": "2026-12-09 12:35", "closed": [], "pos": {}}}
    out = board._live(R, datetime.datetime(2026, 12, 19)); assert out[0]["pct"] == 10.0


def test_withdrawal_gives_no_extra_credit_to_the_trigger(env):
    """review Dec 19: the trigger is the plain floor (half of the money put in), so a withdrawal never loosens it by more than half"""
    fb, R = start(env, wallet=20.0)
    fb.transfers = [tr(1, -6.0)]; fb.wallet = 6.5; step(R)            # floor 7: between the old buggy trigger (4) and the floor
    assert R["real"]["killFloor"] == 7.0 and R["real"]["paused"]


def test_failed_deposit_check_defers_a_new_pause_but_blocks_entries(env):
    fb, R = start(env); fb.fail = True; fb.wallet = 2.9                # below 3.06, but the deposit check failed
    R["chal"] = blitz(NOW + 300 - H)["chal"]; step(R); X = R["real"]
    assert not X.get("paused") and not X["pos"] and any("pauseDeferred" in d for d in X["log"])
    step(R, 2); assert not R["real"].get("paused")
    step(R, 3); assert R["real"]["paused"]                             # after 2 deferred runs the pause happens anyway


def test_failed_check_then_deposit_seen_no_pause(env):
    fb, R = start(env); fb.fail = True; fb.wallet = 2.9 + 4.0; fb.transfers = [tr(1, 4.0)]     # wallet includes a deposit... but above floor
    step(R); assert not R["real"].get("paused")
    fb.fail = False; step(R, 2); assert R["real"]["netDeposits"] == 4.0 and not R["real"].get("paused")


def test_late_record_with_earlier_time_is_still_counted(env):
    fb, R = start(env); fb.transfers = [tr(1, 1.0, dt=3000)]; fb.wallet = 7.12; step(R)
    fb.transfers.append(tr(2, 2.0, dt=2000)); fb.wallet = 9.12; step(R, 2)     # Binance publishes it later, stamped earlier
    assert R["real"]["netDeposits"] == 3.0
