"""THE DAILY CHECK OF THE 5X ACCOUNTS (owner, Dec 31 2026: "schedule a daily check on everything related to this account: data, the display, the trades taken"). Reads only: it changes no lane, no pot, no trade.

    python3 -m rm.potcheck            prints one line a check and, at the end, "ALL OK" or "n PROBLEMS" (then it ends with 1)
    python3 -m rm.potcheck --save     also adds today's numbers to docs_audit/potcheck.jsonl; tomorrow's check adds up the money from there

DATA     every lane behind the pots ran lately, often enough and without errors
MONEY    the cash = yesterday's cash + every trade closed since; the pot = cash + open trades
TRADES   every trade of the feeding lanes was looked at; sizes and margin inside the limits; every entry and exit of the last day and a bit is a price that Bitget really had in that minute; no target or stop was passed without closing
DISPLAY  the public page answers, is fresh, and ITS OWN script gives the same dollars as this file from the same prices"""
import json, os, re, shutil, subprocess, sys, tempfile, time
import rm.fivex as F, rm.inventions as I, rm.sheriff as SF
LANES = ("sheriff", "draft", "liquid", "fivex", "fivexl", "netshield"); POTS = {"fivex": ("The 5x Run", ("sheriff", "draft")), "fivexl": ("The 5x Run, liquid", ("sheriff", "liquid"))}
PAGE, BOOK = "https://dukaelementsdotcom.github.io/autopilot/", "docs_audit/potcheck.jsonl"; MIN, H, DAY, BACK, OFF = 60, 3600, 86400, 27 * 3600, .004; JOINFIX = 1798833600      # Jan 1 2027, 20:00 UTC: from here on a pot joins at the price of that moment

def key(l, p): return f"{l}|{p['c']}|{p['at']}"
def data(S, now):
    out = []
    for l in LANES:
        s = S.get(l)
        if not s: out.append((False, f"{l}: its state could not be read")); continue
        ats = s["ats"]; age = (now - ats[-1]) / 60 if ats else 9e9; gap = max([b - a for a, b in zip(ats, ats[1:])] or [0]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 30 else []) + ([f"a hole of {gap:.0f} min between two runs"] if gap > 40 else []) + ([f"errors {json.dumps(s['errors'])[:200]}"] if s.get("errors") else [])
        out.append((not bad, f"{l}: " + ("; ".join(bad) or f"last run {age:.0f} min ago, {len(ats)} runs in a day, longest gap {gap:.0f} min")))
    return out

def gains(S):
    """what the pot's own log says each closed trade brought, newest first"""
    return [(-1 if m[1] == "−" else 1) * float(m[2].replace(",", "")) for m in (re.search(r"%, ([+−])\$([\d,.]+), pot", x["text"]) for x in S["log"] if x["text"].startswith("closed ")) if m]
def money(name, S, old):
    """old = yesterday's line of the check"""
    same = old and old.get("runs") == len(S["runs"]) and old["n"] <= S["n"]; a, k = (old["cash"], S["n"] - old["n"]) if same else (S.get("start", F.START), S["n"]); g = gains(S)
    if len(g) < k: return [(True, f"{name}: cash ${S['cash']:,.2f}; {k} trades closed since the last saved line, the log keeps {len(g)}, so not added up this time")]
    miss = S["cash"] - a - sum(g[:k]); return [(abs(miss) <= .01 * k + .02, f"{name}: ${a:,.2f} and {k} closed trades make ${a + sum(g[:k]):,.2f}, its cash is ${S['cash']:,.2f}")]

def pot(name, S, feeds, L, now):
    out = []; done = set(S["done"]); T = {key(l, p): (l, p) for l in feeds for p in L[l]["open"] + L[l]["closed"] if l != "sheriff" or p["kind"] == "sheriff"}
    lost = [k for k, (l, p) in T.items() if p["at"] >= S["born"] and now - p["at"] > 20 * MIN and k not in done]; out.append((not lost, f"{name}: " + (f"never looked at {lost[:5]}" if lost else f"all {sum(p['at'] >= S['born'] for _, p in T.values())} trades of its lanes were looked at, {len(S['open'])} open, {S['n']} closed in this run")))
    left = [x["text"] for x in S["log"] if "left out" in x["text"] and now - x["t"] < BACK]; out.append((not any("no margin" not in x for x in left), f"{name}: " + (f"left out: {'; '.join(left)[:300]}" if left else "nothing left out in the last day")))
    v = F.worth(S); u = F.used(S); names = [p["c"] for p in S["open"].values()]; bad = []
    if len(set(names)) < len(names): bad.append("one coin twice")
    if len(names) > F.PLACES: bad.append(f"{len(names)} trades open")
    if any(p["lev"] > F.LEV for p in S["open"].values()): bad.append("more than 20x")
    if S["t0"] and now - S["t0"] > F.DAYS * DAY + H: bad.append("the 30 days are over but the run goes on")
    for k, p in S["open"].items():
        if k not in T: bad.append(f"{p['c']} is not in its lane any more"); continue
        x = T[k][1]
        if x.get("exit") and now - x["exit"] > 40 * MIN: bad.append(f"{p['c']} closed in its lane at {SF.hm(x['exit'])}, still open here")
        elif not x.get("exit") and L[T[k][0]]["ats"][-1] <= S["ats"][-1] and abs(x["now"] - F.OPENCOST - p["base"] - p.get("slip", 0) - p["r"]) > .05: bad.append(f"{p['c']}: {100 * p['r']:.2f}% here, {100 * (x['now'] - F.OPENCOST - p['base'] - p.get('slip', 0)):.2f}% by its lane")
    out.append((not bad, f"{name}: " + ("; ".join(bad) or f"pot ${v:,.2f} = cash ${S['cash']:,.2f} + open trades ${v - S['cash']:+,.2f}, margin in use {100 * u / v if v > 0 else 0:.0f}%"))); return out

def prices(lane, L, now, bars=I.candles, fund=SF.toll):
    """entries, exits and forgotten exits against Bitget's minutes"""
    bad, seen = [], 0
    for p in L["open"] + [x for x in L["closed"] if x["exit"] > now - BACK]:
        s, end = p["s"], p.get("exit") or int(now) // MIN * MIN; c = p["c"]
        try: B = bars(c, "1m", p["at"] // MIN * MIN, end + MIN)
        except Exception as e: bad.append(f"{c}: Bitget's minutes could not be read ({type(e).__name__})"); continue
        if not B: bad.append(f"{c}: Bitget has no minutes for it"); continue
        seen += 1; near = [b for b in B if b[0] <= p["at"] + 2 * MIN]
        if not near or not min(b[3] for b in near) * (1 - OFF) <= p["in"] <= max(b[2] for b in near) * (1 + OFF): bad.append(f"{c}: entry {p['in']:.6g} at {SF.hm(p['at'])} is not a price of those minutes")
        if p.get("exit"):
            last = [b for b in B if abs(b[0] - p["exit"]) <= MIN]; how = p["how"]
            if how != "late" and (not last or not min(b[3] for b in last) * (1 - OFF) <= p["out"] <= max(b[2] for b in last) * (1 + OFF)): bad.append(f"{c}: exit {p['out']:.6g} at {SF.hm(p['exit'])} is not a price of that minute")
            if how == "late": bad.append(f"{c}: closed late, its prices were missing")
            try: f = -s * fund(c, p["at"], p["exit"])
            except Exception as e: bad.append(f"{c}: its funding could not be read ({type(e).__name__})"); continue
            r = s * (p["out"] / p["in"] - 1) - 2 * SF.FEE + f
            if abs(r - p["coin"]) > .0005: bad.append(f"{c}: booked {100 * p['coin']:.2f}% on the coin, its prices, fees and funding make {100 * r:.2f}%")
            if abs(p["coin"] + p["shield"] - p["r"]) > 2e-5: bad.append(f"{c}: coin and shield do not add up to its result")
            up = p["out"] if how == "target" else None; dn = p["out"] / (1 - s * SF.STOPSLIP) if how == "stop" else None
            early = [b for b in B if p["at"] // MIN * MIN + MIN <= b[0] < p["exit"] and ((up and (b[2] >= up * 1.0002 if s > 0 else b[3] <= up * .9998)) or (dn and (b[3] < dn * .9998 if s > 0 else b[2] > dn * 1.0002)))]
            if early: bad.append(f"{c}: its {how} was already reached at {SF.hm(early[0][0])}, booked at {SF.hm(p['exit'])}")
        else:
            tp, sl, _ = p["x"]; up, dn = p["in"] * (1 + s * tp), p["in"] * (1 - s * sl); hit = [b for b in B if p["at"] // MIN * MIN + MIN <= b[0] < min(now - 25 * MIN, p["out"]) and ((b[3] <= dn or b[2] >= up * 1.0002) if s > 0 else (b[2] >= dn or b[3] <= up * .9998))]
            if hit: bad.append(f"{c}: target or stop reached at {SF.hm(hit[0][0])}, still open")
            if now > p["out"] + 30 * MIN: bad.append(f"{c}: should have closed at {SF.hm(p['out'])}")
    return [(not bad, f"{lane}: " + ("; ".join(bad) or f"{seen} open and lately closed trades agree with Bitget's minutes"))]

def joins(name, S, feeds, L, now, bars=I.candles):
    """did the pot join every trade at the price of that moment? (Jan 1 2027: it often used one about four minutes old, and this check did not look)"""
    who = {v: k for k, v in F.LANES.items()}; bad, seen, shut, opened = [], 0, {}, []
    for x in S["log"]:                                                                     # newest first: a closing is met before its opening
        m = re.match(r"closed (\S+): ([+-][\d.]+)%", x["text"]); o = re.match(r"(?:bought|shorted) \S+ of (\S+) with its shield \((.+?)\)(?:, ([\d.]+)% for its size)?", x["text"])
        if m: shut.setdefault(m[1], []).append(float(m[2]) / 100)
        if o: q = shut.get(o[1]); opened.append((x["t"], o[1], who.get(o[2]), float(o[3] or 0) / 100, q.pop() if q else None))
    for t, c, l, slip, r in opened:
        if l not in feeds or t < max(JOINFIX, now - BACK): continue
        p = next((p for p in L[l]["open"] + L[l]["closed"] if p["c"] == c and p["at"] <= t <= p["at"] + F.SEEN), None); k = p and S["open"].get(key(l, p))
        if not p or (not k and (r is None or not p.get("exit"))): continue
        base = k["base"] if k else p["r"] - r - slip
        if p.get("exit", now) <= t:                                                          # over before the pot joined: it counts with its lane's whole result
            seen += 1
            if not k and abs(base) > .0005: bad.append(f"{c}: over in its lane before the pot joined, but not booked with its lane's result")
            continue
        try: B = [b for b in bars(c, "1m", t // MIN * MIN - 2 * MIN, t // MIN * MIN + 2 * MIN)]
        except Exception as e: bad.append(f"{c}: Bitget's minutes could not be read ({type(e).__name__})"); continue
        if not B: bad.append(f"{c}: Bitget has no minutes for it"); continue
        w = sorted(p["s"] * (q / p["in"] - 1) for q in (min(b[3] for b in B), max(b[2] for b in B))); seen += 1
        if not w[0] - .008 <= base <= w[1] + .008: bad.append(f"{c}: joined at {SF.hm(t)} as if it had made {100 * base:.2f}% by then, Bitget says {100 * w[0]:.2f} to {100 * w[1]:.2f}%")      # 0.8%: what the shield can do in those minutes
    return [(not bad, f"{name}: " + ("; ".join(bad) or f"{seen} trades of the last day joined at the price of that moment"))]

def dollars(o, x, P):
    """one open trade in dollars, the way the card must show it"""
    return o["usd"] * (o["s"] * (P[o["c"]] / x["in"] - 1) - o["s"] * SF.shield(x["ten"], [P[c] for c in SF.TEN]) - F.OPENCOST - o["off"])
def display(html, V, L, P, now):
    """html = the public page, V = {pot: its live.json}, L = {lane: its live.json}, P = middle prices of this moment"""
    m = max(re.findall(r"<script[^>]*>(.*?)</script>", html, re.S) or [""], key=len); out = []
    if "const HG=" not in m or "[data-hgs]" not in m: return [(False, "the page: the live cards are not on it")]
    try: t = int(re.search(r'"fivex": ?\{"at": ?(\d+)', m).group(1)); age = (now - t) / 3600; out.append((age < 5, f"the page: built {age:.1f} hours ago (the cards refresh themselves every 5 minutes)"))
    except Exception: out.append((False, "the page: the 5x card's data is not in it"))
    if not shutil.which("node"): return out + [(True, "the page: no node here, its script was not run")]
    i = m.index("const HG="); hg = m[i:m.index("})();", m.index("return{html,calc,sum")) + 5]
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "all.js"), os.path.join(d, "hg.js"); open(a, "w").write(m); c = subprocess.run(["node", "--check", a], capture_output=True, text=True); out.append((c.returncode == 0, "the page: its script " + ("reads without a mistake" if c.returncode == 0 else f"is broken: {c.stderr[-200:]}")))
        O = [(k, o) for k in V for o in V[k]["open"] if any(x["c"] == o["c"] and x["at"] == o["at"] for x in L[o["k"]]["open"])]
        open(b, "w").write("globalThis.setInterval=()=>0;globalThis.fetch=async()=>({ok:false});const RF=" + json.dumps({l: L[l] for l in ("sheriff", "draft", "liquid")}) + ",esc=String;" + hg + "Object.assign(HG.P," + json.dumps(P) + ");console.log(JSON.stringify(" + json.dumps([o for _, o in O]) + ".map(o=>(HG.calc(o)||{}).all)));")
        r = subprocess.run(["node", b], capture_output=True, text=True)
    try: got = json.loads(r.stdout)
    except ValueError: return out + [(False, f"the page: the live card's script fails: {r.stderr[-200:]}")]
    bad = [f"{o['c']}: card {g}, right {w:.2f}" for (_, o), g in zip(O, got) for w in [dollars(o, next(x for x in L[o["k"]]["open"] if x["c"] == o["c"] and x["at"] == o["at"]), P)] if g is None or abs(g - w) > .02]
    return out + [(not bad, "the cards: " + ("; ".join(bad) or f"{len(O)} open trades show the right dollars"))]

def main(save=False):
    from rm.team import branch_json
    now = time.time(); S, V, R = {}, {}, []
    for l in LANES:
        try: S[l] = branch_json(l, "state.json.gz"); V[l] = json.loads(subprocess.run(["git", "show", "FETCH_HEAD:live.json"], check=True, timeout=30, capture_output=True).stdout)      # both from the same moment
        except Exception as e: R.append((False, f"{l}: could not be read ({type(e).__name__})"))
    old = {}
    if os.path.exists(BOOK):
        for x in open(BOOK): old = json.loads(x)
    def part(fn):
        try: R.extend(fn())
        except Exception as e: R.append((False, f"a check itself failed: {type(e).__name__}: {str(e)[:160]}"))
    part(lambda: data(S, now))
    for k, (name, feeds) in POTS.items(): part(lambda: money(name, S[k], (old.get("pots") or {}).get(k))); part(lambda: pot(name, S[k], feeds, S, now)); part(lambda: joins(name, S[k], ("sheriff", "draft") if k == "fivex" else ("sheriff",), S, now))
    for l in ("sheriff", "draft", "liquid"): part(lambda: prices(l, S[l], now))
    def page():
        Q = I.quotes(I.get("tickers")); P = {c: (q[0] + q[1]) / 2 for c, q in Q.items()}
        return display(SF.web(PAGE + f"?{int(now)}", 40, True), {k: V[k] for k in POTS}, V, P, now)
    part(page); bad = sum(not ok for ok, _ in R)
    for ok, t in R: print("ok      " if ok else "PROBLEM ", t)
    print("ALL OK" if not bad else f"{bad} PROBLEMS")
    if save and all(k in S for k in POTS):
        with open(BOOK, "a") as f: f.write(json.dumps({"t": int(now), "bad": [t for ok, t in R if not ok], "pots": {k: {"cash": S[k]["cash"], "n": S[k]["n"], "runs": len(S[k]["runs"]), "pot": round(F.worth(S[k]), 2)} for k in POTS}}) + "\n")
    return bad
if __name__ == "__main__": sys.exit(1 if main("--save" in sys.argv) else 0)
