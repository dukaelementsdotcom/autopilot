"""THE LEARNING RECORD (record only, paper, forward): the whole situation at every signal, traded or not, on every coin, and what happened next. Owner, Dec 27 2026: "make sure it saves full conditions".
It never trades, nothing that trades reads it. Its own job, its own branch ("situations"); finished days move to the branch "situations-archive".

WHAT IS A SITUATION (one per coin and 5-minute bar, all its signals together)
  LAB     every signal of the squeeze lab, every variant, taken by an account or not (branch "impulse"; its 49 coins)
  BURST   on EVERY coin: one side's liquidations of the last 30 minutes at least 10 times their 7-day normal, 90% or more of the total, $100,000 or more; once in 2 hours a coin and side
  JUMP    on EVERY coin: Surest First saw it cross 10, 15, 20, 30 or 45% in 24 hours for the first time in 48
  LOT     ten coins an hour drawn by lot: ordinary moments, to know whether a condition says something about signals or only about the market
WHAT IS SAVED  119 readings, see GROUPS. A reading is taken AS OF the signal's time; what only exists live (order book, the exchange's own ticker) carries the seconds it came after the signal ("late").
  Missing or too old = null, never a guess. "ages" says how old the slow ones were (seconds before the signal).
RESULT  price against the signal's price after 5, 15, 60, 240 minutes, 24 and 72 hours, furthest up and down within 1, 4, 24, 72 hours, and the same for a basket of ten large coins.
LEARNING (frozen Dec 27 2026, before the first row)  outcome = move minus the basket's move, cut at +-30%, after 4 h and 24 h. Two questions for every number: ALL = does the coin rise or fall after this condition (every
  situation), WIN = does a squeeze-lab signal win (its own direction; LAB only). Upper third against lower third (when one value fills more than a third: that value against the rest); a DAY counts once: day by day when both thirds exist on 60% of the days, otherwise days against days.
  Only days whose results are complete count. watching -> SUSPECT: at least 15 days and p below 0.0025 (with some 400 questions one such find is luck). SUSPECT -> REAL: only NEW days count, cut points and direction frozen; looked at after 10, 20 and 30 new days, p below 0.005.
  Only the last 120 days are looked at. Not real after 30 new days: watching again, and it needs 15 fresh days. REAL is looked at again every 30 days: when the difference has turned round it is watching again."""
import gzip, hashlib, json, math, os, random, statistics as st, subprocess, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import rm.inventions as I

M, H, DAY = 60, 3600, 86400
REPO = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/"
TEN = ("ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "LTC", "DOT", "BCH")
MARKS = (300, 900, 3600, 14400, DAY, 3 * DAY); PER_RUN, QUEUE_LIFE, LOTS, LOTVOL = 32, 45 * M, 10, 1e6
XMIN, SHARE, USD, COOL, FLOOR = 10., .90, 1e5, 2 * H, 1000.
SNAP = 20 * M                       # the hourly tables name a reading by its hour, but it was taken up to 20 minutes after that
DIR = lambda: os.environ.get("RM_SITUATIONS_STATE", "situations_state")
day = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
GROUPS = {
 "the signal": "side x usd30 share30 ran30",
 "price": "r5 r15 r60 r240 r24 r72 r168 rel1 rel24 place high30 low30 jump streak",
 "volume": "vol24 surge surge1 take1 take4 take24 spot_share spot_take30 spot_take1 spot_take24 bg_vol24",
 "indicators": "rsi macd bbz adx ema tr50 don20 wild24 wild_ratio forecast forecast_ratio",
 "who holds it": "oi oi1 oi4 oi24 oi_vol crowd crowd4 crowd24 top_acc big big24 big_crowd taker30 taker3 whale_long whale_usd",
 "funding": "fund fund24 fund_gap fund_lead basis next_fund",
 "order book": "spread book02 book05 book1 book2 depth1",
 "liquidations": "liqL30 liqS30 liqL24 liqS24 mkt_liqL1 mkt_liqS1 mkt_liqx",
 "stablecoins": "usdt_mint24 usdt_burn24 usdt_net7 usdc_net24 usdc_net7 usdt_sup1 usdt_sup7 usdt_sup30 usdc_sup7 stab_sup1 stab_sup7 stab_sup30 usdt_px",
 "big money": "cb_prem cb_prem_chg opt_vol opt_skew opt_skew_chg opt_pc opt_gex btc_dom btc_dom_chg eth_dom mcap24 dollar1 dollar24",
 "market mood": "fear fear7 btc1 btc4 btc24 btc168 eth24 mid24 ups downs calm falling",
 "time": "hour weekday big_news_in big_news_ago coin_days"}
NAMES = [n for g in GROUPS.values() for n in g.split()]
PLAIN = dict(side="signal side (+1 buy, -1 short)", x="burst against its normal", usd30="dollars liquidated in the burst, 30 min", share30="share of one side in the burst", ran30="move during the last 30 min",
 r5="move 5 min", r15="move 15 min", r60="move 1 h", r240="move 4 h", r24="move 24 h", r72="move 3 days", r168="move 7 days", rel1="1 h against BTC", rel24="24 h against the middle coin", place="place in the day's range",
 high30="below the 30-day high", low30="above the 30-day low", jump="biggest hour's share of the day", streak="hours in a row up / down", vol24="traded in 24 h, $", surge="volume against its last 3 days", surge1="last hour against the day",
 take1="aggressive buying 1 h", take4="aggressive buying 4 h", take24="aggressive buying 24 h", spot_share="spot share of trading", spot_take30="spot buying 30 min", spot_take1="spot buying 1 h", spot_take24="spot buying 24 h", bg_vol24="traded on Bitget, $",
 rsi="RSI", macd="MACD", bbz="Bollinger position", adx="ADX", ema="moving average gap", tr50="against the 50-day average", don20="place in the 20-day channel", wild24="how wild, 24 h", wild_ratio="wild against the week", forecast="weather forecast", forecast_ratio="weather against usual",
 oi="open interest, $", oi1="open interest 1 h", oi4="open interest 4 h", oi24="open interest 24 h", oi_vol="open interest against volume", crowd="long/short of all accounts", crowd4="long/short of all accounts, 4 h change", crowd24="long/short of all accounts, 24 h change", top_acc="long/short of top accounts",
 big="long/short of top positions", big24="long/short of top positions, 24 h change", big_crowd="top traders against the crowd", taker30="takers 30 min", taker3="takers 3 h", whale_long="Hyperliquid whales long", whale_usd="Hyperliquid whales, $",
 fund="funding now", fund24="funding 24 h", fund_gap="funding gap between exchanges", fund_lead="Hyperliquid funding lead", basis="futures against spot", next_fund="minutes to funding", spread="spread", book02="book within 0.2%", book05="book within 0.5%", book1="book within 1%", book2="book within 2%",
 depth1="money in the book within 1%, $", liqL30="longs liquidated 30 min", liqS30="shorts liquidated 30 min", liqL24="longs liquidated 24 h", liqS24="shorts liquidated 24 h", mkt_liqL1="market: longs liquidated 1 h", mkt_liqS1="market: shorts liquidated 1 h", mkt_liqx="market liquidations against normal",
 usdt_mint24="USDT minted 24 h", usdt_burn24="USDT burned 24 h", usdt_net7="USDT minted minus burned 7 d", usdc_net24="USDC minted minus burned 24 h", usdc_net7="USDC minted minus burned 7 d", usdt_sup1="USDT supply 1 d", usdt_sup7="USDT supply 7 d", usdt_sup30="USDT supply 30 d", usdc_sup7="USDC supply 7 d",
 stab_sup1="all stablecoins 1 d", stab_sup7="all stablecoins 7 d", stab_sup30="all stablecoins 30 d", usdt_px="price of USDT", cb_prem="Coinbase premium", cb_prem_chg="Coinbase premium against its day", opt_vol="BTC options: expected wildness", opt_skew="BTC options: up against down", opt_skew_chg="BTC options: up against down, 24 h change",
 opt_pc="BTC options: puts per call", opt_gex="BTC options: dealers' gamma", btc_dom="BTC's share of the market", btc_dom_chg="BTC's share, 24 h change", eth_dom="ETH's share of the market", mcap24="whole market 24 h", dollar1="the dollar 1 h", dollar24="the dollar 24 h", fear="fear and greed", fear7="fear and greed 7 d change",
 btc1="BTC 1 h", btc4="BTC 4 h", btc24="BTC 24 h", btc168="BTC 7 d", eth24="ETH 24 h", mid24="middle coin 24 h", ups="coins up 10% or more", downs="coins down 10% or more", calm="market calm (1) or wild (0)", falling="market falling (1) or rising (0)", hour="hour of the day (UTC)", weekday="weekday (0 = Monday)",
 big_news_in="hours to the next big news", big_news_ago="hours since the last big news", coin_days="age of the contract, days (cut at 60)")
LIVE = "spread book02 book05 book1 book2 depth1 bg_vol24 fund basis next_fund mid24 ups downs rel24".split()          # exist only at the moment we look

# ── small mathematics, all of it on what was finished at time t ──────────────────────────────────────────
ok = lambda v: v is not None and isinstance(v, (int, float)) and math.isfinite(v)
def ratio(a, b): return a / b - 1 if ok(a) and ok(b) and b > 0 and a > 0 else None
def ln(a, b=1.0): return math.log(a / b) if ok(a) and ok(b) and a > 0 and b > 0 else None
def sub(a, b): return a - b if ok(a) and ok(b) else None
def ema(v, n):
    k, e = 2 / (n + 1), v[0]; out = []
    for x in v: e += k * (x - e); out.append(e)
    return out
def rsi(c, n=14):
    if len(c) < 4 * n: return None
    u = d = 0.0
    for i, (a, b) in enumerate(zip(c, c[1:])): g = b - a; k = 1 / min(i + 1, n); u += k * (max(g, 0) - u); d += k * (max(-g, 0) - d)
    return 100 * u / (u + d) if u + d > 0 else 50.0
def adx(B, n=14):
    """B = [t, o, h, l, c, ...]"""
    if len(B) < 4 * n: return None
    tr = pd_ = nd = dx = 0.0; k = 1 / n
    for i, (a, b) in enumerate(zip(B, B[1:])):
        up, dn = b[2] - a[2], a[3] - b[3]; tr += k * (max(b[2] - b[3], abs(b[2] - a[4]), abs(b[3] - a[4])) - tr); pd_ += k * ((up if up > dn and up > 0 else 0) - pd_); nd += k * ((dn if dn > up and dn > 0 else 0) - nd)
        if tr > 0 and pd_ + nd > 0: dx += k * (100 * abs(pd_ - nd) / (pd_ + nd) - dx)
    return dx

def from_price(m1, h1, d1, t, m5=()):
    """m1, h1, d1 (and m5) = 1-minute, hourly and daily (and 5-minute) bars [t, o, h, l, c, coins, dollars]; only bars that were finished at t"""
    m1 = [b for b in m1 if b[0] + M <= t]; h1 = [b for b in h1 if b[0] + H <= t]; d1 = [b for b in d1 if b[0] + DAY <= t]; R = {}
    if not m1 or t - m1[-1][0] > 6 * M: return None, R
    px = m1[-1][4]; at = {b[0]: b[4] for b in m1}; five = {b[0]: b[4] for b in m5 if b[0] + 300 <= t}
    def back(sec):                                                                        # price sec seconds before t: the minute bar that ended then, or the 5-minute bar; for 3 and 7 days the hourly bar that ended nearest
        v = at.get((t - sec) // M * M - M)
        v = v or five.get((t - sec) // 300 * 300 - 300)
        if v: return v
        L = [b for b in h1 if abs(b[0] + H - (t - sec)) <= H / 2]; return min(L, key=lambda b: abs(b[0] + H - (t - sec)))[4] if L else None
    for n, s in (("r5", 300), ("r15", 900), ("ran30", 1800), ("r60", H), ("r240", 4 * H), ("r24", DAY), ("r72", 3 * DAY), ("r168", 7 * DAY)): R[n] = ratio(px, back(s))
    if len(h1) >= 24 and h1[-1][0] + 2 * H > t:
        D = h1[-24:]; hi, lo = max([b[2] for b in D] + [px]), min([b[3] for b in D] + [px]); c = [b[4] for b in h1] + [px]; R["place"] = (px - lo) / (hi - lo) if hi > lo else None
        r = [math.log(b / a) for a, b in zip(c, c[1:]) if a > 0 and b > 0]; R["jump"] = max(map(abs, r[-24:])) / max(sum(map(abs, r[-24:])), 1e-9); s = 0
        for x in reversed(r[:-1]):
            if x == 0 or (s and (x > 0) != (s > 0)): break
            s += 1 if x > 0 else -1
        R["streak"] = s; R["wild24"] = st.pstdev(r[-24:]); w = st.pstdev(r) if len(r) >= 120 else 0; R["wild_ratio"] = R["wild24"] / w if w > 0 else None
        R["rsi"] = rsi(c); R["adx"] = adx(h1)
        if len(c) >= 60:
            a, b = ema(c, 12), ema(c, 26); q = [x - y for x, y in zip(a, b)]; R["macd"] = (q[-1] - ema(q, 9)[-1]) / px; R["ema"] = b[-1] and a[-1] / b[-1] - 1; m, sd = st.fmean(c[-20:]), st.pstdev(c[-20:]); R["bbz"] = (px - m) / sd if sd > 0 else None
    if d1: R["coin_days"] = min(len(d1), 60)
    if len(d1) >= 20: a, b = max([x[2] for x in d1[-20:]] + [px]), min([x[3] for x in d1[-20:]] + [px]); R["don20"] = (px - b) / (a - b) if a > b else None
    if len(d1) >= 30: R["high30"] = px / max([x[2] for x in d1[-30:]] + [px]) - 1; R["low30"] = px / min([x[3] for x in d1[-30:]] + [px]) - 1
    if len(d1) >= 50: R["tr50"] = px / st.fmean(x[4] for x in d1[-50:]) - 1
    return px, R

def from_flow(k, m, spot, t, px, spot1=None):
    """k = Binance futures hours [t, o, h, l, c, coins, coins bought aggressively]; m = 5-minute positions [t, open interest $, all accounts, top accounts, top positions, takers]; spot = hours [t, dollars, dollars bought]"""
    R = {}; k = [b for b in k if b[0] + H <= t]; usd = lambda L: sum(b[5] * b[4] for b in L); buy = lambda L: sum(b[6] * b[4] for b in L); fresh = bool(k) and t - k[-1][0] < 2 * H + 10 * M
    if fresh and len(k) >= 24:
        a = usd(k[-24:]); R["vol24"] = a
        if a > 0:
            R["surge1"] = usd(k[-1:]) * 24 / a
            for n, h in (("take1", 1), ("take4", 4), ("take24", 24)): v = usd(k[-h:]); R[n] = buy(k[-h:]) / v if v > 0 else None
            if len(k) >= 90: b = usd(k[-95:-24]) / (len(k[-95:-24]) / 24); R["surge"] = a / b if b > 0 else None
    s = [b for b in spot or [] if b[0] + H <= t][-24:]
    if fresh and len(s) == 24 and t - s[-1][0] < 2 * H + 10 * M and R.get("vol24"):
        v = sum(b[1] for b in s); R["spot_share"] = v / (v + R["vol24"]); R["spot_take24"] = sum(b[2] for b in s) / v if v > 0 else None; R["spot_take1"] = s[-1][2] / s[-1][1] if s[-1][1] > 0 else None
    s = [b for b in spot1 or [] if t - 1800 <= b[0] < t]; v = sum(b[1] for b in s)
    if len(s) >= 27 and v > 0: R["spot_take30"] = sum(b[2] for b in s) / v
    S = {j: [(b[0], b[j]) for b in sorted(m, key=lambda b: b[0]) if b[j] is not None and b[0] + (300 if j == 5 else 0) <= t] for j in range(1, 6)}                              # takers: the reading named T covers T to T + 5 minutes
    def near(j, back, far):                                                               # the last reading at that time, not older than far
        L = [v for u, v in S[j] if t - back - far < u <= t - back]; return L[-1] if L else None
    now, old = {j: near(j, 0, 20 * M) for j in range(1, 6)}, lambda j, h: near(j, h * H, 20 * M); P = {b[0] + H: b[4] for b in k}
    def coins(v, u): p = P.get(u // H * H) or P.get(u // H * H + H); return v / p if ok(v) and p else None                       # open interest in coins: its own price moves are taken out
    R["oi"] = now[1]; a = now[1] / px if ok(now[1]) and px else None
    for n, h in (("oi1", 1), ("oi4", 4), ("oi24", 24)): R[n] = ratio(a, coins(old(1, h), t - h * H))
    R["oi_vol"] = now[1] / R["vol24"] if ok(now[1]) and R.get("vol24") else None; R["crowd"], R["top_acc"], R["big"] = ln(now[2]), ln(now[3]), ln(now[4])
    R["crowd4"], R["crowd24"], R["big24"], R["big_crowd"] = ln(now[2], old(2, 4)), ln(now[2], old(2, 24)), ln(now[4], old(4, 24)), sub(ln(now[4]), ln(now[2]))
    for n, w in (("taker30", 30 * M), ("taker3", 3 * H)):
        L = [math.log(min(max(v, .05), 20)) for u, v in S[5] if u >= t - w]; R[n] = sum(L) / len(L) if len(L) >= .7 * w / 300 else None
    return R

def from_book(*books):
    """books = the same book, finest first; imbalance of the money within a distance of the middle price: +1 all buyers, -1 all sellers; null when no copy reaches that far"""
    L = [([[float(x) for x in r[:2]] for r in b.get("bids") or []], [[float(x) for x in r[:2]] for r in b.get("asks") or []]) if b else ([], []) for b in books]; R = {}
    if not L or not L[0][0] or not L[0][1]: return R                                      # without the finest copy the middle price is not known well enough
    mid = (L[0][0][0][0] + L[0][1][0][0]) / 2; R["spread"] = (L[0][1][0][0] - L[0][0][0][0]) / mid
    for n, w in (("book02", .002), ("book05", .005), ("book1", .01), ("book2", .02)):
        B, A = next((z for z in L if z[0] and z[1] and z[0][-1][0] <= mid * (1 - w) and z[1][-1][0] >= mid * (1 + w)), (None, None))
        if not B: continue
        x, y = sum(p * q for p, q in B if p >= mid * (1 - w)), sum(p * q for p, q in A if p <= mid * (1 + w)); R[n] = (x - y) / (x + y) if x + y > 0 else None
        if n == "book1": R["depth1"] = x + y
    return R

def burst(rows, normal, t):
    """rows = the recorder's minutes of one coin [t, longs $, shorts $] of the last 30 minutes; normal = its 30-minute average of 7 days (longs, shorts)"""
    L, S = (sum(r[j] for r in rows if t - 1800 <= r[0] < t) for j in (1, 2)); T = L + S; nL, nS = (max(v, FLOOR) for v in normal); side = -1 if L >= S else 1; big, n = (L, nL) if side < 0 else (S, nS)
    return {"liqL30": L, "liqS30": S, "x": big / n, "share30": big / T if T > 0 else None, "usd30": T}, side

# ── the slow tables of the state branch: value at t, null when older than its limit ─────────────────────────────
class Slow:
    def __init__(self, folder):
        self.d, self.c, self.lost = folder, {}, []
    def table(self, n):
        if n not in self.c:
            try: import pandas as pd; self.c[n] = pd.read_parquet(os.path.join(self.d, n + ".parquet"))
            except Exception: self.c[n] = None; self.lost.append(n)
        return self.c[n]
    def series(self, n, col, where=None, known=0):
        """sorted [(time it was known, value)]"""
        k = (n, col, where, known)
        if k not in self.c:
            d = self.table(n)
            if d is not None and where: d = d[d[where[0]] == where[1]]
            self.c[k] = [] if d is None or col not in d else sorted((int(a) + known, float(b)) for a, b in zip(d.t, d[col]) if b == b and b is not None)
        return self.c[k]
def last(L, t, limit):
    """(value, age) of the newest entry known at t"""
    from bisect import bisect_right
    i = bisect_right(L, (t, float("inf"))) - 1
    return (L[i][1], t - L[i][0]) if i >= 0 and t - L[i][0] <= limit else (None, None)

def from_slow(W, coin, t):
    R, A = {}, {}
    def put(name, L, limit, back=None, mode=None, tag=None, far=None):
        v, a = last(L, t, limit)
        if back is not None and v is not None: o, _ = last(L, t - a - back, far or limit); v = (ratio(v, o) if mode == "ratio" else sub(v, o))
        R[name] = v
        if a is not None and tag: A[tag] = int(a)
    hl = coin.replace("1000", "k", 1) if coin.startswith("1000") else coin
    d = W.table("hl_whales")
    if d is not None:
        key = ("whale", hl)
        if key not in W.c: q = d[d.coin.isin((hl, coin))]; W.c[key] = sorted((int(a) + SNAP, float(b), float(c)) for a, b, c in zip(q.t, q.wLong, q.wShort))
        L = [x for x in W.c[key] if x[0] <= t and t - x[0] <= 3 * H]
        if L and L[-1][1] + L[-1][2] > 0: R["whale_long"], R["whale_usd"], A["whales"] = L[-1][1] / (L[-1][1] + L[-1][2]), L[-1][1] + L[-1][2], int(t - L[-1][0])
    put("fund_gap", W.series("fund_disp", "disp", ("coin", coin), SNAP), 3 * H, tag="funding of the exchanges"); put("fund_lead", W.series("fund_disp", "lead", ("coin", coin), SNAP), 3 * H)
    d = W.table("stables_mints")
    if d is not None:
        end = W.c.get("covered") or {}                                                    # an hour is finished one hour after its start; no row inside the covered time = really nothing
        def total(c, col, back):
            g = [k for k in end if k.startswith(c)]
            if not g or min(end[k] for k in g) + 3 * H < t: return None
            q = d[(d.coin == c) & (d.t + H <= t) & (d.t + H > t - back)]; return float(q[col].sum())
        for n, c, col, b in (("usdt_mint24", "usdt", "minted_usd", DAY), ("usdt_burn24", "usdt", "burned_usd", DAY), ("usdt_net7", "usdt", "net_usd", 7 * DAY), ("usdc_net24", "usdc", "net_usd", DAY), ("usdc_net7", "usdc", "net_usd", 7 * DAY)): R[n] = total(c, col, b)
        if end: A["minting"] = int(max(0, t - min(end.values())))
    for n, col, b in (("usdt_sup1", "usdt_all", 1), ("usdt_sup7", "usdt_all", 7), ("usdt_sup30", "usdt_all", 30), ("usdc_sup7", "usdc_all", 7), ("stab_sup1", "tot_all", 1), ("stab_sup7", "tot_all", 7), ("stab_sup30", "tot_all", 30)):
        put(n, W.series("stables_daily", col, None, 12 * H), 2.5 * DAY, b * DAY, "ratio", "stablecoin supply", DAY)                 # a day's figure is used 12 hours after the day began at the earliest
    put("usdt_px", W.series("stable_px", "c", ("a", "usdt"), H), 4 * H, tag="price of USDT")
    P = W.series("cb_prem5", "prem", ("coin", "BTC"), 300); put("cb_prem", P, 3 * H, tag="Coinbase"); L = [v for u, v in P if t - DAY < u <= t]; R["cb_prem_chg"] = sub(R["cb_prem"], st.fmean(L)) if len(L) >= 150 else None
    for n, col in (("opt_vol", "atm7"), ("opt_skew", "rr25_7"), ("opt_pc", "pcoi"), ("opt_gex", "gex")): put(n, W.series("deribit_opt", col, ("cur", "BTC"), SNAP), 4 * H, tag="options")
    put("opt_skew_chg", W.series("deribit_opt", "rr25_7", ("cur", "BTC"), SNAP), 4 * H, DAY)
    for n, col in (("btc_dom", "btc_dom"), ("eth_dom", "eth_dom"), ("mcap24", "mcap_chg24")): put(n, W.series("mk_dominance", col, None, SNAP), 4 * H, tag="market size")
    put("btc_dom_chg", W.series("mk_dominance", "btc_dom", None, SNAP), 4 * H, DAY); D = W.series("macro5", "c", ("coin", "DXY"), 300); put("dollar1", D, 3 * H, H, "ratio", "the dollar"); put("dollar24", D, 3 * H, DAY, "ratio", None, 6 * H)
    d = W.table("events")
    if d is not None:
        if "news" not in W.c: W.c["news"] = sorted(int(x) for x in d[d.kind.isin(("fomc", "cpi", "jobs", "pce", "ppi"))].t)
        a, b = [u for u in W.c["news"] if u > t], [u for u in W.c["news"] if u <= t]; R["big_news_in"] = min((a[0] - t) / H, 240.) if a else None; R["big_news_ago"] = min((t - b[-1]) / H, 240.) if b else None
    X = W.c.get("weather") or {}
    if X and 0 <= t - X["at"] <= 4 * H and coin in X["coins"]: R["forecast"], R["forecast_ratio"] = X["coins"][coin][:2]
    G = W.c.get("regime")
    if G and G[1] and 0 <= t - G[0] <= 4 * H: R["calm"], R["falling"] = float("calm" in G[1]), float(G[1].startswith("down"))
    return R, A

# ── asking ───────────────────────────────────────────────────────────────────────────────────────────────
STEP = {"1m": M, "5m": 300, "1H": H, "1Dutc": DAY}
def bars(name, gran, a, b, fetch=I.get):
    """[t, o, h, l, c, coins, dollars] with a <= t < b"""
    out, step, s = {}, STEP[gran], a
    while s < b:
        e = min(b, s + 190 * step); old = time.time() - s > 25 * DAY if gran in ("1m", "5m") else False
        for x in fetch("history-candles" if old else "candles", symbol=name + "USDT", granularity=gran, startTime=int(s - step) * 1000, endTime=int(e) * 1000, limit=200) or []:
            u = int(x[0]) // 1000
            if a <= u < b: out[u] = [u, *(float(v) for v in x[1:7])]
        s = e
    return [out[u] for u in sorted(out)]
def web(url, wait=12):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-machine/1.0"}), timeout=wait) as r: return json.load(r)
def spot_bars(coin, t, gran="1h"):
    """[t, dollars, dollars bought aggressively] of Binance's spot market: 30 hours, or the 90 minutes from half an hour before t on"""
    base = coin[4:] if coin.startswith("1000") else coin; a = (t // H - 26) * H if gran == "1h" else t - 1800
    return [[int(x[0]) // 1000, float(x[7]), float(x[10])] for x in web(f"https://data-api.binance.vision/api/v3/klines?symbol={base}USDT&interval={gran}&startTime={a * 1000}&limit={30 if gran == '1h' else 90}")]
def fear(): return sorted((int(x["timestamp"]), float(x["value"])) for x in web("https://api.alternative.me/fng/?limit=12")["data"])
def market(T, rwa):
    """from one ticker call: the middle coin, how many are far up or down, the ten large coins"""
    L = [I.f_(x.get("change24h")) for x in T if x["symbol"].endswith("USDT") and not rwa.get(x["symbol"][:-4], 1) and I.f_(x.get("usdtVolume")) >= 3e5]
    return {"mid24": st.median(L), "ups": sum(v >= .1 for v in L), "downs": sum(v <= -.1 for v in L)} if len(L) >= 100 else {}

def capture(q, now, X):
    """one situation. q = {c, t, kinds, side, m}; X = everything asked for this run. Returns the row, or None when the coin has no price at that time"""
    c, t, b = q["c"], q["t"], X["name"](q["c"]); px, R = from_price(*(X["bars"].get((b, g), []) for g in ("1m", "1H", "1Dutc")), t, X["bars"].get((b, "5m"), []))
    if px is None: return None
    # Binance trades a thousand PEPE as one contract, Bitget a single one: open interest is counted with Binance's price
    F = X["feed"].get(c) or {"k": [], "m": []}; R.update(from_flow(F["k"], F["m"], X["spot"].get(c), t, px * (1000 if c.startswith("1000") and not b.startswith("1000") else 1), X["spot1"].get(c))); s, A = from_slow(X["slow"], c, t); R.update(s)
    x = X["tick"].get(b); late = now - t
    if x and late <= 15 * M:
        R.update(X["market"]); R["bg_vol24"], R["fund"], i = I.f_(x.get("usdtVolume")), I.f_(x.get("fundingRate")), I.f_(x.get("indexPrice")); R["basis"] = I.f_(x.get("markPrice")) / i - 1 if i > 0 and I.f_(x.get("markPrice")) > 0 else None; R["rel24"] = sub(R.get("r24"), R.get("mid24")); R.update(from_book(*(X["book"].get(b) or ())))
        n = X["every"].get(b) or 8; R["next_fund"] = (n * H - t % (n * H)) / M
    L = [r for r in X["paid"].get(b) or [] if t - DAY < r[0] <= t]; R["fund24"] = sum(r[1] for r in L) if L else None
    rows = X["liq"].get(c); n = X["normal"].get(c, (0., 0.))
    if X["liq_ok"](t):
        z, side = burst(rows or [], n, t); R.update(z); D = X["liq24"].get(c, []); live = X["liq_from"]
        for k, j in (("liqL24", 1), ("liqS24", 2)): R[k] = sum(r[j] for r in D if t - DAY <= r[0] < live) + sum(r[j] for r in rows or [] if live <= r[0] < t)
        a, e = (sum(r[j] for r in X["liq_all"] if t - H <= r[0] < t) for j in (1, 2)); R["mkt_liqL1"], R["mkt_liqS1"] = a, e; R["mkt_liqx"] = (a + e) / X["mkt_normal"] if X["mkt_normal"] > 0 else None
        if "BURST" not in q["kinds"] and not any(k.split("|")[0] in ("SQZ_LONG", "FLUSH_SHORT", "SNAP_SHORT", "BOUNCE_LONG") for k in q["kinds"]): R["x"] = R["share30"] = None                                  # only a burst has a burst size
    B = X["bars"].get(("BTC", "1m"), []), X["bars"].get(("BTC", "1H"), []); _, z = from_price(*B, [], t, X["bars"].get(("BTC", "5m"), []))
    R.update(btc1=z.get("r60"), btc4=z.get("r240"), btc24=z.get("r24"), btc168=z.get("r168")); R["rel1"] = sub(R.get("r60"), R["btc1"]); _, z = from_price(X["bars"].get(("ETH", "1m"), []), X["bars"].get(("ETH", "1H"), []), [], t, X["bars"].get(("ETH", "5m"), [])); R["eth24"] = z.get("r24")
    f, a = last(X["fear"], t, 2 * DAY); R["fear"] = f; g, _ = last(X["fear"], t - 7 * DAY, 2 * DAY); R["fear7"] = sub(f, g); R["side"] = q.get("side"); u = time.gmtime(t); R["hour"], R["weekday"] = u.tm_hour + u.tm_min / 60, u.tm_wday
    return {"id": f"{c}|{t}", "c": c, "b": b, "t": t, "late": int(late), "px": px, "kinds": sorted(q["kinds"]), "sids": q.get("sids") or [], "taken": q.get("taken", 0), "m": q.get("m") or {}, "f": {n: float(f"{R[n]:.6g}") if ok(R.get(n)) else None for n in NAMES}, "ages": A}

# ── what happened next ───────────────────────────────────────────────────────────────────────────────────
def path(px, t, five, hours=None):
    """five = 5-minute bars from the signal on; hours = hourly bars after the first day"""
    out = {}; five = [b for b in five if b[0] >= t]
    for s in MARKS[:5]:
        L = [b for b in five if b[0] + 300 <= t + s]
        if len(L) >= .9 * s / 300 and L and t + s - L[-1][0] <= 900: out[f"r{s // 60}"] = L[-1][4] / px - 1
    for h in (1, 4, 24):
        L = [b for b in five if b[0] + 300 <= t + h * H]
        if len(L) >= .9 * h * 12: out[f"up{h}"], out[f"dn{h}"] = max(b[2] for b in L) / px - 1, min(b[3] for b in L) / px - 1
    if hours is not None and "up24" in out:
        L = [b for b in hours if t + DAY - H < b[0] and b[0] + H <= t + 3 * DAY + H / 2]
        if len(L) >= 44: out["r4320"] = L[-1][4] / px - 1; out["up72"], out["dn72"] = max([b[2] for b in L] + [px * (1 + out["up24"])]) / px - 1, min([b[3] for b in L] + [px * (1 + out["dn24"])]) / px - 1
    return {k: float(f"{v:.5g}") for k, v in out.items()}
def basket(T, a, b):
    """mean move of the ten large coins between two of our own snapshots, each at most 10 minutes off"""
    x, y = (min(T, key=lambda r: abs(r[0] - u), default=None) for u in (a, b))
    if not x or abs(x[0] - a) > 600 or abs(y[0] - b) > 600: return None
    L = [q / p - 1 for p, q in zip(x[1:], y[1:]) if p and q]; return float(f"{sum(L) / len(L):.5g}") if len(L) >= 8 else None
def settle(S, now, stop, ask=bars, limit=60):
    """three visits to a situation: after 4 hours, 24 hours and 3 days"""
    done, jobs = [], {}
    for p in S["wait"]:
        due = (4 * H, DAY, 3 * DAY)[p["n"]] + 6 * M
        if now >= p["t"] + due and len(jobs) < limit and now >= p.get("not", 0): jobs[p["id"]] = p
    def look(p):
        n = p["n"]; five = ask(p["b"], "5m", p["t"], p["t"] + (4 * H, DAY, DAY)[n]); return five, (ask(p["b"], "1H", (p["t"] + DAY) // H * H, p["t"] + 3 * DAY + H) if n == 2 else None)
    G = I.many({k: (lambda p=p: look(p)) for k, p in jobs.items()}, stop, 8)
    for k, p in jobs.items():
        n = p["n"]; r = path(p["px"], p["t"], *G[k]) if k in G else {}; want = ("r240", "r1440", "r4320")[n]
        if want not in r:
            p["miss"] = p.get("miss", 0) + 1; p["not"] = now + 20 * M * p["miss"]
            if p["miss"] < 6: continue
        for m in MARKS:
            if f"r{m // 60}" in r and f"b{m // 60}" not in p["r"]: v = basket(S["ten"], p["t"], p["t"] + m); r.update({f"b{m // 60}": v} if v is not None else {})
        p["r"].update(r); p["n"] += 1; p["miss"] = 0; done.append({"id": p["id"], "n": p["n"], "r": p["r"]})
    S["wait"] = [p for p in S["wait"] if p["n"] < 3]; return done

# ── new signals ──────────────────────────────────────────────────────────────────────────────────────────
def add(S, c, t, kind, side=None, m=None, sid=None, taken=0):
    q = S["queue"].setdefault(f"{c}|{t}", {"c": c, "t": t, "kinds": [], "sids": [], "taken": 0, "m": {}, "side": None})
    if kind not in q["kinds"]: q["kinds"].append(kind)
    if sid and sid not in q["sids"]: q["sids"].append(sid)
    if m: q["m"][kind.split("|")[0]] = {k: v for k, v in m.items() if ok(v)}
    if side: q["side"] = side if q["side"] in (None, side) else 0                          # a long and a short signal in the same bar: no side
    q["taken"] += taken
def from_lab(S, L, now):
    """signals of the squeeze lab we have not seen; their number only grows, so none is missed as long as we come by within its last 400"""
    from rm.impulse import TRIGGERS
    new = [x for x in L if x["sid"] > S["sid"]]
    if S["sid"] and new and min(x["sid"] for x in new) > S["sid"] + 1: S["lost"] += min(x["sid"] for x in new) - S["sid"] - 1
    for x in new:
        if now - x["t"] <= QUEUE_LIFE: add(S, x["coin"], x["t"], f"{x['trigger']}|{x['variant']}", TRIGGERS.get(x["trigger"]), x.get("m"), x["sid"], x.get("entered") or 0)
        elif S["sid"]: S["lost"] += 1
    if L: S["sid"] = max(S["sid"], max(x["sid"] for x in L))
def from_bursts(S, rows, normal, t, known):
    for c, R in rows.items():
        if not known(c): continue
        z, side = burst(R, normal.get(c, (0., 0.)), t); k = f"{c}|{side}"
        if z["x"] >= XMIN and (z["share30"] or 0) >= SHARE and max(z["liqL30"], z["liqS30"]) >= USD and t - S["cool"].get(k, 0) >= COOL: S["cool"][k] = t; add(S, c, t, "BURST", None, {"x": z["x"], "flushed": side})
    S["cool"] = {k: v for k, v in S["cool"].items() if t - v < COOL}
def from_jumps(S, log, now, known):
    for h, c, step in log:
        k = f"{h}|{c}"
        if h > S["jump"] - 2 * H and k not in S["seen"] and now - h <= QUEUE_LIFE and known(c): S["seen"].append(k); add(S, c, h, "JUMP", None, {"step": step})
    S["seen"] = S["seen"][-400:]; S["jump"] = max([S["jump"]] + [x[0] for x in log])
def from_lot(S, T, rwa, t, hour):
    if S["lot"] >= hour: return
    L = sorted(x["symbol"][:-4] for x in T if x["symbol"].endswith("USDT") and not rwa.get(x["symbol"][:-4], 1) and I.f_(x.get("usdtVolume")) >= LOTVOL); random.Random(hour).shuffle(L); S["lot"] = hour
    from rm.sheriff import binance_name
    for c in L[:LOTS]: add(S, binance_name(c), t, "LOT")

# ── learning ─────────────────────────────────────────────────────────────────────────────────────────────
def compare(P, lo, hi, sg=0):
    """P = [(day, condition, outcome)] or three arrays; upper against lower part; a day counts once. Returns {d, p, days, hi, lo, n}; p two-sided, or one-sided in the direction sg"""
    import numpy as np
    D, X, Y = P if isinstance(P, tuple) else (np.array(v, float) for v in (zip(*P) if P else ([], [], []))); out = {"days": 0, "n": 0, "hi": None, "lo": None, "d": None, "p": 1.0}
    if not lo < hi: return out
    k = (X >= hi) | (X <= lo); D, X, Y = D[k], X[k] >= hi, Y[k]
    if not len(D): return out
    u, i = np.unique(D, return_inverse=True); m = []
    for side in (X, ~X): n = np.bincount(i[side], minlength=len(u)); z = np.bincount(i[side], Y[side], len(u)); m.append(np.where(n > 0, z / np.maximum(n, 1), np.nan))
    a, b, both = m[0][np.isfinite(m[0])], m[1][np.isfinite(m[1])], (m[0] - m[1])[np.isfinite(m[0] - m[1])]; out.update(days=len(u), n=int(len(D)), hi=float(a.mean()) if len(a) else None, lo=float(b.mean()) if len(b) else None)
    if len(both) >= max(5, .6 * len(u)): d, se, df = float(both.mean()), float(both.std(ddof=1)) / math.sqrt(len(both)), len(both) - 1
    elif len(a) >= 5 and len(b) >= 5: v, w = float(a.var(ddof=1)) / len(a), float(b.var(ddof=1)) / len(b); d = float(a.mean() - b.mean()); se = math.sqrt(v + w); df = (v + w) ** 2 / (v * v / (len(a) - 1) + w * w / (len(b) - 1)) if v + w > 0 else 1
    else: return out
    if se <= 0: return out
    t = d / se; tail = I.t_sf(abs(t), df); out["d"] = d; out["p"] = min(1., 2 * tail) if not sg else (tail if d * sg > 0 else 1 - tail); return out
def questions(): return [(w, n, h) for w in ("ALL", "WIN") for n in NAMES for h in (240, 1440) if not (w == "WIN" and n == "side")]
def cuts(X):
    """the limits of the lower and upper third; when one value fills more than a third (yes/no, mostly nothing): that value against what lies above it, or, if it is the highest, below it"""
    import numpy as np
    v = np.sort(X); n = len(v) // 3; lo, hi = v[n], v[-n - 1]
    if lo == hi: up, dn = v[v > lo], v[v < lo]; lo, hi = (lo, up[0]) if len(up) else (dn[-1], hi) if len(dn) else (lo, hi)
    return float(lo), float(hi)
def columns(Z):
    """everything once: days, one row of numbers a situation, the four outcomes (nan = unknown)"""
    import numpy as np
    nan = float("nan"); D = np.array([z["t"] // DAY for z in Z], float); X = np.array([[nan if z["f"].get(n) is None else z["f"][n] for n in NAMES] for z in Z], float).reshape(len(Z), len(NAMES)); Y = {}
    side = np.array([(z["f"].get("side") or nan) if any("|" in k for k in z["kinds"]) else nan for z in Z], float)
    for h in (240, 1440): y = np.array([nan if z["r"].get(f"r{h}") is None or z["r"].get(f"b{h}") is None else max(-.3, min(.3, z["r"][f"r{h}"] - z["r"][f"b{h}"])) for z in Z], float); Y["ALL", h] = y; Y["WIN", h] = y * side
    return D, X, Y
SHOW = ("n", "days", "hi", "lo", "d", "p")
def learn(K, Z, today, stop=None):
    """K = {question: {s, from, ...}}, kept from look to look. Only days whose 24-hour results are complete count: up to the day before yesterday"""
    import numpy as np
    Z = [z for z in Z if z["t"] // DAY <= today - 2]; out = {}
    if not Z: return K
    DD, XX, YY = columns(Z)
    for w, n, h in questions():
        q = f"{w}|{n}|{h}"; k = dict(K.get(q) or {"s": "watching", "from": 0})
        if stop and time.time() > stop: out[q] = k; continue                                  # out of time: as it was yesterday
        x, y = XX[:, NAMES.index(n)], YY[w, h]; g = np.isfinite(x) & np.isfinite(y); f = g & (DD >= k["from"]); P, new = (DD[g], x[g], y[g]), (DD[f], x[f], y[f]); m = len(new[0])
        if len(P[0]) < 60: k.update(n=len(P[0]), days=len(np.unique(P[0]))); out[q] = k; continue
        if k["s"] == "watching":
            L = new if m >= 60 else P; c = cuts(L[1]); v = compare(L, *c); k.update({a: v[a] for a in SHOW}, cut=list(c))
            if m >= 60 and v["days"] >= 15 and v["p"] < .0025: k.update(s="suspect", since=today, looks=0, sg=1 if v["d"] > 0 else -1, first={a: v[a] for a in SHOW}, **{"from": int(new[0].max()) + 1})
        else:
            v = compare(new, *k["cut"], k["sg"]); k.update({a: v[a] for a in SHOW}); t = v["days"] // 10
            if k["s"] == "suspect" and t > k["looks"]:
                k["looks"] = t
                if v["p"] < .005: k.update(s="real", proven=today, looks=0, first={a: v[a] for a in SHOW}, **{"from": int(new[0].max()) + 1})
                elif t >= 3: k = {"s": "watching", "from": int(new[0].max()) + 1, "was": "suspect"}
            elif k["s"] == "real" and v["days"] >= 30:
                if (v["d"] or 0) * k["sg"] <= 0: k = {"s": "watching", "from": int(new[0].max()) + 1, "was": "real"}
                else: k.update(first={a: v[a] for a in SHOW}, **{"from": int(new[0].max()) + 1})
        out[q] = k
    return out

# ── files ────────────────────────────────────────────────────────────────────────────────────────────────
def append(d, name, rows):
    """a gzip file may consist of several pieces: adding never rewrites what is there"""
    if rows:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name), "ab") as f: f.write(gzip.compress("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode(), mtime=0))
def read(p):
    if not os.path.exists(p): return []
    with gzip.open(p, "rt") as f: return [json.loads(l) for l in f if l.strip()]
def gather(*folders, since=0):
    """every finished situation: rows joined with their newest result"""
    Z, R = {}, {}
    for d in folders:
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if "-" in n and n.split("-", 1)[1][:10] < day(since): continue
            if n.startswith("rows-"): Z.update({r["id"]: r for r in read(os.path.join(d, n))})
            if n.startswith("results-"):
                for r in read(os.path.join(d, n)):
                    if r["n"] >= R.get(r["id"], {"n": 0})["n"]: R[r["id"]] = r
    return [{**z, "r": R[i]["r"]} for i, z in Z.items() if i in R]
def fresh(now): return {"born": int(now), "sid": 0, "sha": "", "jump": 0, "lot": 0, "seen": [], "cool": {}, "queue": {}, "wait": [], "ten": [], "lost": 0, "late": 0, "nopx": 0, "n": 0, "done": 0, "by": {}, "filled": {}, "ats": [], "info": {}, "know": {}, "learnt": 0, "errors": {}, "recent": []}

# ── one look ─────────────────────────────────────────────────────────────────────────────────────────────
def live_from(slow, t):
    """from which hour on the recorder itself is read: the newest saved hour was still running when it was saved"""
    d = slow.table("rec_liq"); n = int(d.t.max()) if d is not None and len(d) else 0; return min((t - 100 * M) // H * H, n) if t - n <= 6 * H else (t - 100 * M) // H * H
def liquidations(slow, rows, t, live_t):
    """recorder minutes and the saved, finished hours -> per coin; normal = 30-minute average of the 7 days that ended an hour before t (hours without any liquidation count as nothing, at least 48 recorded hours)"""
    live, every = {}, {}
    for r in rows:
        u, c, a, b = int(r["t"]), r.get("c"), I.f_(r.get("long")), I.f_(r.get("short"))
        if c and u < t: live.setdefault(c, []).append([u, a, b]); z = every.setdefault(u, [u, 0., 0.]); z[1] += a; z[2] += b
    d = slow.table("rec_liq"); D, N, first, hours, total = {}, {}, 0, 0, 0.
    if d is not None and len(d):
        d = d[(d.t > t - 9 * DAY) & (d.t < live_t)]; w = d[(d.t + H <= t - H) & (d.t + H > t - H - 7 * DAY)]; hours = w.t.nunique()
        if hours >= 48: g = w.groupby("coin")[["liqL", "liqS"]].sum() / hours / 2; N = {c: (float(a), float(b)) for c, a, b in zip(g.index, g.liqL, g.liqS)}; total = float((w.liqL.sum() + w.liqS.sum()) / hours)
        z = d[d.t > t - 26 * H]
        for c, u, a, b in zip(z.coin, z.t, z.liqL, z.liqS): D.setdefault(c, []).append([int(u), float(a), float(b)])
    return {"live": live, "all": list(every.values()), "hours": D, "normal": N, "total": total, "enough": hours >= 48}

def run(S, now, d, slow, lab, jumps, recorder, stop, fetch=I.get, feed=None, clock=time.time, ask=bars, spot=spot_bars, mood=fear):
    from rm.sheriff import binance_name, feed as F
    S = S or fresh(now); S["errors"] = {}; E = S["errors"]
    if now - S["info"].get("at", 0) > 6 * H: C = fetch("contracts"); S["info"] = {"at": int(now), "rwa": {x["symbol"][:-4]: int(x.get("isRwa") == "YES") for x in C}, "every": {x["symbol"][:-4]: int(I.f_(x.get("fundInterval")) or 8) for x in C}}
    rwa, tick = S["info"]["rwa"], fetch("tickers"); TK = {x["symbol"][:-4]: x for x in tick if x["symbol"].endswith("USDT")}
    if len(TK) < 200: raise RuntimeError(f"only {len(TK)} prices")
    name = lambda c: c if c in TK else (c[4:] if c.startswith("1000") and c[4:] in TK else None); known = lambda c: name(c) is not None and not rwa.get(name(c), 1)
    mid = lambda c: (I.f_(TK[c].get("bidPr")) + I.f_(TK[c].get("askPr"))) / 2 if c in TK else 0.; S["ten"] = [r for r in S["ten"] if r[0] > now - 74 * H] + [[int(now), *(mid(c) for c in TEN)]]
    t5 = int(now) // 300 * 300
    live_t = live_from(slow, t5)
    try: rows = recorder(live_t); beat = max((int(r["t"]) for r in rows), default=0)
    except Exception as e: rows, beat = [], 0; E["recorder"] = type(e).__name__
    Lq = liquidations(slow, rows, t5, live_t); alive = beat >= t5 - 15 * M and Lq["enough"]                       # some coin somewhere is liquidated every few minutes: silence means the recorder is down
    if not alive: E.setdefault("recorder", "silent")
    else: from_bursts(S, Lq["live"], Lq["normal"], t5, known)
    for nm, fn in (("squeeze lab", lambda: from_lab(S, lab(), now)), ("jumps", lambda: from_jumps(S, jumps(), now, known))):
        try: fn()
        except Exception as e: E[nm] = type(e).__name__
    from_lot(S, tick, rwa, t5, int(now) // H * H)
    old = [k for k, q in S["queue"].items() if now - q["t"] > QUEUE_LIFE]; S["late"] += len(old); [S["queue"].pop(k) for k in old]
    todo = sorted(S["queue"], key=lambda k: (S["queue"][k]["kinds"] == ["LOT"], S["queue"][k]["t"]))[:PER_RUN]; Qs = [S["queue"][k] for k in todo]; new = []
    if Qs:
        coins = {q["c"]: name(q["c"]) for q in Qs}; B = sorted({b for b in coins.values() if b} | {"BTC", "ETH"}); t0 = min(q["t"] for q in Qs); jobs = {}
        for b in B: jobs[(b, "1m")] = lambda b=b: ask(b, "1m", t0 - 250 * M, int(now)); jobs[(b, "5m")] = lambda b=b: ask(b, "5m", t0 // 300 * 300 - DAY - 900, int(now)); jobs[(b, "1H")] = lambda b=b: ask(b, "1H", (t0 // H - 180) * H, int(now)); jobs[(b, "1Dutc")] = lambda b=b: ask(b, "1Dutc", (t0 // DAY - 61) * DAY, int(now))
        for b in coins.values():
            if b: jobs[(b, "book")] = lambda b=b: fetch("merge-depth", symbol=b + "USDT", limit="max"); jobs[(b, "book1")] = lambda b=b: fetch("merge-depth", symbol=b + "USDT", limit="max", precision="scale1"); jobs[(b, "book2")] = lambda b=b: fetch("merge-depth", symbol=b + "USDT", limit="max", precision="scale2"); jobs[(b, "paid")] = lambda b=b: [[int(x["fundingTime"]) // 1000, I.f_(x["fundingRate"])] for x in fetch("history-fund-rate", symbol=b + "USDT", pageSize=30)]
        for c in coins: jobs[(c, "spot")] = lambda c=c: spot(c, t0); jobs[(c, "spot1")] = lambda c=c: spot(c, t0, "1m")
        with ThreadPoolExecutor(2) as ex: a = ex.submit(I.many, jobs, stop, 12); b = ex.submit(feed or F, list(coins), stop, clock); G = a.result(); fd = b.result() if not b.exception() else {}
        try: fg = mood()
        except Exception: fg = []; E["fear and greed"] = "no answer"
        if not fd: E["positions"] = "no answer"
        X = {"name": lambda c: coins.get(c) or c, "bars": G, "feed": fd, "spot": {c: G.get((c, "spot")) for c in coins}, "spot1": {c: G.get((c, "spot1")) for c in coins}, "slow": slow, "tick": TK, "market": market(tick, rwa), "every": S["info"]["every"], "book": {b: tuple(G.get((b, n)) for n in ("book", "book1", "book2")) for b in B}, "paid": {b: G.get((b, "paid")) for b in B}, "fear": fg,
             "liq": Lq["live"], "normal": Lq["normal"], "liq24": Lq["hours"], "liq_all": Lq["all"], "mkt_normal": Lq["total"], "liq_from": live_t, "liq_ok": lambda t: alive and t - H >= live_t}
        for k, q in zip(todo, Qs):
            r = capture(q, clock(), X) if (coins[q["c"]], "1m") in G else None
            if r is None:
                q["tries"] = q.get("tries", 0) + 1
                if q["tries"] >= 3 or coins[q["c"]] is None: S["queue"].pop(k); S["nopx"] += 1
                continue
            S["queue"].pop(k); new.append(r); S["wait"].append({"id": r["id"], "b": r["b"], "t": r["t"], "px": r["px"], "n": 0, "r": {}}); S["n"] += 1
            for g in {x.split("|")[0] if "|" in x else x for x in r["kinds"]}: S["by"][g] = S["by"].get(g, 0) + 1
            for n in NAMES: z = S["filled"].setdefault(n, [0, 0]); z[0] += r["f"][n] is not None; z[1] += 1
        S["recent"] = ([[r["t"], r["c"], [k for k in r["kinds"]][:4], sum(v is not None for v in r["f"].values())] for r in reversed(new)] + S["recent"])[:12]
        for r in new: append(d, f"rows-{day(r['t'])}.jsonl.gz", [r])
    if slow.lost: E["tables"] = ", ".join(sorted(slow.lost))
    done = settle(S, now, stop, ask); S["done"] += sum(x["n"] == 1 for x in done); by = {}
    for x in done: by.setdefault(day(int(x["id"].split("|")[1])), []).append(x)
    for k, L in by.items(): append(d, f"results-{k}.jsonl.gz", L)
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S, new, done

def view(S):
    K = S["know"]; rank = {"real": 0, "suspect": 1, "watching": 2}; L = []
    for q, k in K.items():
        if k["s"] != "watching" and (k.get("d") is None or k["days"] < 10): k = {**k, **k["first"]}                            # the new days are still few: what made it a suspect, or real
        if k.get("d") is None or (k["s"] == "watching" and k["p"] >= .05): continue
        w, n, h = q.split("|"); L.append([w, PLAIN[n], int(h) // 60, k["s"], k["days"], k["n"], round(100 * k["hi"], 2), round(100 * k["lo"], 2), float(f"{k['p']:.2g}"), next(g for g, v in GROUPS.items() if n in v.split())])
    L.sort(key=lambda x: (rank[x[3]], x[8])); f = {n: v[0] / v[1] for n, v in S["filled"].items() if v[1]}
    return {"at": S["ats"][-1] if S["ats"] else S["born"], "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "n": S["n"], "done": S["done"], "waiting": len(S["wait"]), "queue": len(S["queue"]), "lost": S["lost"], "late": S["late"], "nopx": S["nopx"], "by": S["by"], "conditions": len(NAMES),
            "groups": {g: [[PLAIN[n], round(100 * f[n]) if n in f else None] for n in v.split()] for g, v in GROUPS.items()}, "learnt": S["learnt"], "top": L[:sum(x[3] != "watching" for x in L) + 15], "status": {s: sum(k["s"] == s for k in K.values()) for s in rank}, "questions": len(questions()), "recent": S["recent"]}

# ── for the hourly run: looks only ───────────────────────────────────────────────────────────────────────
CLOSED = (PLAIN["dollar1"], PLAIN["dollar24"])                 # the currency market sleeps from Friday to Sunday night: a record born on a weekend cannot have these yet
def hourly(R, log=print):
    V = I.look(REPO + "situations/live.json")
    if V.get("at") and V["at"] >= ((R.get("situations") or {}).get("at") or 0): R["situations"] = V
    log(f"learning record: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {V.get('n')} situations saved")
def health(R, now=None):
    now = now or time.time(); V = R.get("situations") or {}
    if not V.get("at"): return False, "the learning record has not been read yet"
    age = (now - V["at"]) / 60; empty = [n for g in V["groups"].values() for n, p in g if p == 0 and (n not in CLOSED or now - V["born"] > 4 * DAY)] if V["n"] >= 200 else []; miss = V["lost"] + V["late"] + V["nopx"]
    bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else []) + ([f"never filled: {', '.join(empty)[:200]}"] if empty else []) + ([f"{miss} signals not saved"] if miss > .03 * max(V["n"], 200) else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {V['n']} situations saved, {miss} missed, {V['done']} with a result"

# ── the job ──────────────────────────────────────────────────────────────────────────────────────────────
def branch_json(b, f):
    """a file of another lane's branch, from git itself (no web copy that may be minutes old)"""
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", b], check=True, timeout=40, capture_output=True); x = subprocess.run(["git", "show", f"FETCH_HEAD:{f}"], check=True, timeout=30, capture_output=True).stdout
    return json.loads(gzip.decompress(x) if f.endswith(".gz") else x)
def lab_signals(S, wait=45):
    """the squeeze lab runs beside us: wait a little for its new record, so that a signal is seen minutes after it fired and not one round later"""
    end = time.time() + wait; sha = ""
    while True:
        x = subprocess.run(["git", "ls-remote", "origin", "refs/heads/impulse"], timeout=20, capture_output=True, text=True).stdout.split(); sha = x[0] if x else ""
        if (sha and sha != S.get("sha")) or time.time() > end: break
        time.sleep(5)
    L = branch_json("impulse", "state.json.gz")["signals"]; S["sha"] = sha; return L
KEEP_DAYS = 5
def store(p, S):
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p)
def due(d, now):
    """once a day after 00:30 UTC: learn, and move finished days"""
    p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}; return bool(S) and int(now) // DAY > S["learnt"] // DAY and now % DAY > 30 * M
def finished(d, now): return sorted(n for n in os.listdir(d) if n.startswith(("rows-", "results-")) and n.split("-", 1)[1][:10] < day(now - KEEP_DAYS * DAY))
def move(d, arch, now):
    """copies the finished days; what the archive already holds is kept, late results are added behind it"""
    for n in finished(d, now):
        x, q = open(os.path.join(d, n), "rb").read(), os.path.join(arch, n); y = open(q, "rb").read() if os.path.exists(q) else b""
        if not y.endswith(x): open(q, "wb").write(y + x)
def moved(d, arch, now):
    """only after the archive was saved: the copies here may go"""
    for n in finished(d, now):
        q = os.path.join(arch, n)
        if os.path.exists(q) and open(q, "rb").read().endswith(open(os.path.join(d, n), "rb").read()): os.remove(os.path.join(d, n))
def main():
    import sys
    d, arch = DIR(), os.environ.get("RM_SITUATIONS_ARCHIVE", "situations_archive"); word = sys.argv[1] if len(sys.argv) > 1 else ""
    if word == "due": return print("yes" if due(d, time.time()) else "no")
    if word == "move": return move(d, arch, time.time())
    if word == "moved": return moved(d, arch, time.time())
    t0 = time.time(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    folder = os.environ.get("RM_SITUATIONS_TABLES", "state/collect"); slow = Slow(folder); rd = lambda n: json.load(open(os.path.join(folder, n))) if os.path.exists(os.path.join(folder, n)) else {}
    slow.c["covered"] = {k: v["covered"] for k, v in (rd("stables_meta.json").get("streams") or {}).items() if v.get("covered")}; W = rd("impulse_in.json"); slow.c["weather"] = W.get("weather") if (W.get("weather") or {}).get("coins") else {}; slow.c["regime"] = (W.get("at", 0), W.get("regime"))
    from rm.impulse_live import server_rows
    S = S or fresh(t0)
    S, new, done = run(S, t0, d, slow, lambda: lab_signals(S), lambda: branch_json("sheriff", "state.json.gz")["log"], lambda since: server_rows("liq", since, t0), t0 + 150)
    if time.time() - t0 < 120 and int(t0) // DAY > S["learnt"] // DAY and os.path.isdir(arch):                # once a day, when the archive is at hand
        S["learnt"] = int(t0); store(p, S)                                                       # first the record: whatever happens to the learning, it is tried once a day and never holds the record up
        S["know"] = learn(S["know"], [z for z in gather(arch, d, since=t0 - 120 * DAY) if z["t"] > t0 - 120 * DAY], int(t0) // DAY, t0 + 175)
    store(p, S); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":"))
    print(f"learning record: {len(new)} new situations, {len(done)} results, {S['n']} saved, {len(S['wait'])} waiting for their result, {len(S['queue'])} queued, {time.time() - t0:.0f} s" + (f"; {S['errors']}" if S["errors"] else ""))
if __name__ == "__main__": main()
