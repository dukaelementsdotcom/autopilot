"""Pattern mining over every closed trade (archive kind "tradefeatures"): which entry conditions, regimes, grades, rules and exits
earn money after costs. Buckets are reported with their sample size so a thin bucket is never read as a finding."""
from collections import defaultdict

def _stats(xs):
    n = len(xs)
    if not n: return None
    nets = [x["net"] for x in xs]
    return {"n": n, "meanNet": round(sum(nets) / n, 2), "winShare": round(sum(v > 0 for v in nets) / n * 100, 1),
            "hitTarget": round(sum(bool(x.get("hitTarget")) for x in xs) / n * 100, 1), "meanHours": round(sum(x.get("hours") or 0 for x in xs) / n, 1),
            "meanMFE": round(sum(x.get("mfe") or 0 for x in xs) / n, 2), "meanMAE": round(sum(x.get("mae") or 0 for x in xs) / n, 2)}

def _hold_bucket(h):
    h = float(h or 0)
    return "under 2h" if h < 2 else "2-4h" if h < 4 else "4-8h" if h < 8 else "8-12h" if h < 12 else "12h or more"

def _mfe_bucket(m):
    m = float(m or 0)   # % of margin, the best it got to
    return "never +5%" if m < 5 else "+5 to +10%" if m < 10 else "+10 to +15%" if m < 15 else "+15% or more"

def summary(rows, min_n=20):
    """rows: the archived trade records. Returns bucket statistics per dimension; buckets under min_n are dropped."""
    rows = [r for r in rows if r.get("net") is not None]
    for r in rows:                     # Dec 9: older records carry no entry hour / session (they showed as "00:00" and "unknown"): rebuild them from the exit time and hours held
        if r.get("hourUTC") is None and r.get("exitT") and r.get("hours") is not None:
            t0 = int(r["exitT"] - float(r["hours"]) * 3600)
            r["hourUTC"] = (t0 // 3600) % 24
            if not r.get("session"):
                try:
                    from .referee import _session_name; r["session"] = _session_name(t0)
                except Exception: pass
    dims = {"side": lambda r: r.get("side"), "grade": lambda r: r.get("grade"), "regime": lambda r: r.get("regime") or "unknown",
            "session": lambda r: r.get("session") or "unknown", "entry hour UTC": lambda r: f"{int(r['hourUTC']):02d}:00" if r.get("hourUTC") is not None else "unknown",
            "time held": lambda r: _hold_bucket(r.get("hours")), "best move reached": lambda r: _mfe_bucket(r.get("mfe")),
            "exit": lambda r: (r.get("how") or "").split(" (")[0].split(" +")[0], "witnesses": lambda r: f"for {min(r.get('nFor') or 0, 5)}",
            "fill": lambda r: r.get("fill"), "lev": lambda r: f"{r.get('lev')}x"}
    out = {"n": len(rows), "net": _stats(rows), "by": {}, "rules": {}}
    for d, f in dims.items():
        g = defaultdict(list)
        for r in rows: g[str(f(r))].append(r)
        out["by"][d] = {k: _stats(v) for k, v in g.items() if len(v) >= min_n}
    g = defaultdict(list)
    for r in rows:
        for name in set(r.get("rules") or []): g[str(name)].append(r)
    out["rules"] = {k: _stats(v) for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])) if len(v) >= min_n}
    return out
