"""Dec 9: scheduled market movers - parsing, learned weights, features without look-ahead, event-aware sizing."""
import numpy as np, pandas as pd, datetime as dt
from rm import events as EV

H, DAY = 3600, 86400

def test_parse_fed_calendar_and_new_york_time():
    html = '<div class="fomc-meeting__month col-xs-5"><strong>March</strong></div><div class="fomc-meeting__date col-xs-4">17-18*</div>' \
           '<div class="fomc-meeting__month"><strong>Apr/May</strong></div><div class="fomc-meeting__date">30-1</div>' \
           '<div class="fomc-meeting__month"><strong>August</strong></div><div class="fomc-meeting__date">22</div>'
    d = EV.parse_fomc(html, 2026); assert d == [dt.date(2026, 3, 18), dt.date(2026, 5, 1)]         # a one-day entry (call / notation vote) is not a meeting
    assert EV._ny(dt.date(2026, 12, 9), "14:00") == int(pd.Timestamp("2026-12-09 19:00", tz="UTC").timestamp())    # winter: New York = UTC-5
    assert EV._ny(dt.date(2026, 6, 17), "14:00") == int(pd.Timestamp("2026-06-17 18:00", tz="UTC").timestamp())    # summer: UTC-4

def test_classify():
    assert EV.classify("CPI m/m") == "cpi" and EV.classify("Federal Funds Rate") == "fomc" and EV.classify("Non-Farm Employment Change") == "jobs" and EV.classify("ISM Services PMI") == "other_high"

def btc(n_days=400, seed=0, events=(), boost=4.0):
    rng = np.random.default_rng(seed); t = 1_600_000_000 // DAY * DAY + np.arange(n_days * 24) * H
    r = rng.normal(0, 0.003, len(t)); ix = {int(x): i for i, x in enumerate(t)}
    for e in events:
        i = ix[int(e)]; r[i:i + 4] *= boost                                  # bigger moves in the 4 hours after each event
    return t, 100 * np.exp(np.cumsum(r))

def test_study_learns_weights_and_shrinks():
    t0 = 1_600_000_000 // DAY * DAY
    big = [t0 + (40 + 7 * k) * DAY + 14 * H for k in range(40)]; none_ = [t0 + (41 + 7 * k) * DAY + 3 * H for k in range(40)]
    t, c = btc(events=big)
    E = pd.DataFrame({"t": big + none_ + big[:2], "kind": ["fomc"] * 40 + ["claims"] * 40 + ["gdp"] * 2})
    s = EV.study(t, c, E)
    assert s["fomc"]["after4"] > 2.0 and abs(s["claims"]["after4"] - 1) < 0.25          # the real effect is found; no effect stays near 1
    assert s["gdp"]["after4"] < s["fomc"]["after4"]                                     # two examples are shrunk hard toward "no effect"
    s2 = EV.study(t, c, E, t_max=big[10]); assert s2["fomc"]["n"] == 10                 # walk-forward users can learn from the past only

def test_features_no_lookahead():
    t0 = 1_700_000_000 // H * H; P = pd.DataFrame({"t": np.repeat(t0 + np.arange(200) * H, 2), "coin": ["BTC", "ETH"] * 200})
    E = pd.DataFrame({"t": [t0 + 50 * H, t0 + 120 * H], "kind": ["cpi", "cpi"], "surprise": [0.3, np.nan]})
    EV.add_features(P, E); b = P[P.coin == "BTC"].set_index("t")
    assert b.loc[t0 + 40 * H, "ev_to_cpi"] == 10 and b.loc[t0 + 60 * H, "ev_since_cpi"] == 10
    assert b.loc[t0 + 49 * H, "ev_surprise"] == 0 and b.loc[t0 + 50 * H, "ev_surprise"] == 0.3 and b.loc[t0 + 80 * H, "ev_surprise"] == 0   # known only after the release, for 24 h
    assert (P.groupby("t").ev_to_cpi.nunique() == 1).all()                                # the same for every coin

def test_size_mult():
    R = {"events": {"impact": {"fomc": {"after4": 4.0, "after24": 2.25}}, "upcoming": [{"t": 100 * H, "kind": "fomc"}, {"t": 99 * H, "kind": "unlock", "coin": "ARB"}]}}
    assert EV.size_mult(R, 95 * H) == 0.5 and abs(EV.size_mult(R, 103 * H) - 1 / 1.5) < 1e-9 and EV.size_mult(R, 50 * H) == 1.0 and EV.size_mult({}, 0) == 1.0

def test_champion_has_events_off():
    from rm import challengers as CH, referee as RF
    assert CH.CHAMP["events"] is False and RF.CHAMP_DEFAULT["events"] is False and "events-aware" not in CH.registry(None)      # owner, Dec 13: no sizing in the Arbiter

def test_expiry_rule():
    e = EV.expiries(dt.date(2026, 12, 9)); last = {pd.Timestamp(x["t"], unit="s").strftime("%Y-%m-%d %H:%M"): x["kind"] for x in e}
    assert last["2026-12-25 08:00"] == "expiry_q" and last["2026-11-27 08:00"] == "expiry_m" and "2026-03-27 08:00" in last

def test_coin_events_are_per_coin_and_never_early():
    t0 = 1_700_000_000 // H * H; P = pd.DataFrame({"t": np.repeat(t0 + np.arange(100) * H, 2), "coin": ["ARB", "ETH"] * 100})
    E = pd.DataFrame({"t": [t0 + 50 * H, t0 + 20 * H], "kind": ["unlock", "bn_delist"], "coin": ["ARB", "ETH"], "size": [0.03, np.nan], "surprise": [np.nan, np.nan]})
    EV.add_features(P, E); a = P[P.coin == "ARB"].set_index("t"); e = P[P.coin == "ETH"].set_index("t")
    assert a.loc[t0 + 40 * H, "ev_to_unlock"] == 10 and abs(a.loc[t0 + 40 * H, "ev_unlock_size"] - 0.03) < 1e-6 and e.loc[t0 + 40 * H, "ev_to_unlock"] == 72
    assert e.loc[t0 + 19 * H, "ev_since_bn_delist"] == 72 and e.loc[t0 + 25 * H, "ev_since_bn_delist"] == 5 and a.loc[t0 + 25 * H, "ev_since_bn_delist"] == 72

def test_coin_events_measured_on_their_coin():
    t0 = 1_600_000_000 // DAY * DAY; ev = [t0 + (30 + 5 * k) * DAY + 10 * H for k in range(30)]
    t, cb = btc(events=[]); _, ca = btc(seed=1, events=ev, boost=5)
    E = pd.DataFrame({"t": ev, "kind": ["unlock"] * 30, "coin": ["ARB"] * 30, "surprise": [np.nan] * 30})
    s = EV.study(t, cb, E, coin_series={"ARB": (t, ca)}); assert s["unlock"]["after4"] > 2

def test_coin_event_sizes_only_its_coin():
    R = {"events": {"impact": {"unlock": {"after4": 4.0}}, "upcoming": [{"t": 100 * H, "kind": "unlock", "coin": "ARB"}]}}
    assert EV.size_mult(R, 95 * H, "ARB") == 0.5 and EV.size_mult(R, 95 * H, "ETH") == 1.0
