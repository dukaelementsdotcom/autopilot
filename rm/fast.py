"""FAST LANE (every few minutes, takes seconds): books what the own server saw to the minute on open trades (target reached -> half
taken and the stop to break-even; stop reached -> closed), re-marks the accounts, hands the new stops back to the server and refreshes the
dashboard. No research, no training, no new entries: those stay with the hourly run. If nothing happened it changes nothing."""
import os, sys, json, time
from . import config as C

def main():
    mp = f"{C.STATE_DIR}/memory.json"
    if not os.path.exists(mp): print("fast lane: no memory yet"); return 0
    mem = json.load(open(mp)); R = mem.get("referee") or {}
    if not R.get("chal") and not R.get("real"): print("fast lane: no accounts yet"); return 0      # Dec 12: the one-a-day account (R['acct']) is removed; never a reason to skip
    from . import guard, referee as RF, integrity as IG
    res = guard.apply(R, print); print("fast lane:", res)
    try:
        from . import demo; dm = demo.mirror(R, print); print("demo account:", dm)
        if dm.get("actions"): res["booked"] = (res.get("booked") or 0) + len(dm["actions"])
    except Exception as e: print("demo account failed:", str(e)[:200]); R.setdefault("demo", {})["error"] = str(e)[:200]; R["demo"]["errorAt"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    try:                                                      # owner, Dec 9: REAL money, Blitz copied on the owner's Binance account (rm/realcopy.py)
        from . import realcopy; rc = realcopy.run(R, print); print("real account:", rc)
        if rc.get("actions") or rc.get("changed"): res["booked"] = (res.get("booked") or 0) + max(1, len(rc.get("actions") or []))
    except Exception as e:
        print("real account failed:", str(e)[:200]); X = R.setdefault("real", {})
        if X.get("error") != str(e)[:200]: res["booked"] = (res.get("booked") or 0) + 1      # a NEW error is saved so it shows (the same one is not re-saved every 5 min)
        X["error"] = str(e)[:200]; X["errorAt"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    try:                                                      # owner, Dec 10: paper trades of flow-lab rules that passed their unseen-days test
        from . import flowlab; fl = flowlab.trade(R, print)
        if fl: print("flow lab:", fl[:6]); res["booked"] = (res.get("booked") or 0) + len(fl)
    except Exception as e: print("flow lab failed:", str(e)[:200])
    n_open = len((R.get("acct") or {}).get("open", [])) + sum(len(c["acct"].get("open", [])) for c in (R.get("chal") or {}).values() if c.get("acct"))
    if not res.get("booked") and not res.get("stopsMoved"):
        if n_open and not res.get("watching") and "error" not in res: print("fast lane: the server was restarted; handing it the open trades again:", guard.sync(R, print))
        return 0
    accts = ([R["acct"]] if R.get("acct") else []) + [c["acct"] for c in (R.get("chal") or {}).values() if c.get("acct")]
    for A in accts:
        try: RF._mark(A)
        except Exception as e: print("mark failed:", e)
    for b in res.get("last", []): IG.audit(R, "fast_lane", f"{b['account']} {b['coin']}: {b['what']} at {b['px']} ({b['at']} UTC)")
    try: R["guardSync"] = guard.sync(R, print)
    except Exception as e: print("guard sync failed:", e)
    try: IG.observe(mem, None, print)
    except Exception as e: print("observe failed:", e)
    json.dump(mem, open(mp + ".tmp", "w"), separators=(",", ":")); os.replace(mp + ".tmp", mp)
    try:                                                      # dashboard: the hourly page's data with the accounts refreshed
        from . import report
        sp = f"{C.STATE_DIR}/docs/summary.json"; d = json.load(open(sp)); rf = d.get("referee") or {}
        rf.update(report.acct_views(R))          # main account AND every contestant's open trades, closes and balance (was: balances only)
        rf["obs"] = R.get("obs"); rf["demoAcct"] = (R.get("demo") or {}).get("acct"); rf["demoSync"] = (R.get("demo") or {}).get("sync"); rf["real"] = R.get("real"); d["referee"] = rf; d["fastAt"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        for n, c in (R.get("chal") or {}).items():
            if c.get("acct") and n in (rf.get("chal") or {}): rf["chal"][n]["acct"] = {k: c["acct"].get(k) for k in ("cash", "equity", "start")}
        import shutil; shutil.copytree(f"{C.STATE_DIR}/docs", C.DOCS_DIR, dirs_exist_ok=True)      # health report and the rest stay on the site
        blob = json.dumps(d, separators=(",", ":")).replace("</", "<\\/")
        for out in (f"{C.STATE_DIR}/docs", C.DOCS_DIR):
            os.makedirs(out, exist_ok=True)
            open(f"{out}/index.html", "w", encoding="utf-8").write(report._tokens(report.PAGE, mem).replace("__DATA__", blob))      # Dec 12: placeholders like +[TARGET]% were left raw on every 5-minute rebuild; json.dump(d, open(f"{out}/summary.json", "w"))
    except Exception as e: print("dashboard refresh failed:", e)
    open("fast_changed", "w").write("1"); return 0

if __name__ == "__main__": sys.exit(main())
