"""the lab's two long rules year by year on the Arbiter copy's panel, with the lab's own trade engine; the same exit bought at the same hours on every other coin is the yardstick. Cost 0.25% a trade."""
import sys; sys.path.insert(0,"../arbiter_wide_2026-12-24"); from replica import *; import pyarrow.parquet as pq
M=json.load(open("/tmp/aud/memory.json"))["tests"]; names=pq.ParquetFile(D+"panel.parquet").schema.names; print("invented measurements in the panel:",[c for c in names if "u_crowd" in c])
R={"232":M["b7881acc46996e85"]["h"],"439":M["53746641fc85d425"]["h"]}
f="panel" if "p_u_crowd_vs_smart_div_f3f0" in names else "core"; P=pd.read_parquet(D+f+".parquet"); J=judge(P); allx=[]
for n,h in R.items():
    if any(w["f"] not in P for w in h["when"]): print(n,"needs a measurement that is not in this panel",[w["f"] for w in h["when"] if w["f"] not in P]); h={**h,"when":[w for w in h["when"] if w["f"] in P]}; print("   shown without it")
    t,r=J.trades(h); k=J._last_keep; x=pd.DataFrame({"t":t,"coin":J.coin[k],"r":r}); e=h["exit"]; i=k
    lo=np.array([np.nanmin(J.L[a:min(a+72,J.last[a])+1])/J.O[a]-1 for a in i]); x["worst"]=lo                              # deepest point within the 72 h (upper bound of the pain: also after an earlier exit)
    hb=h.copy(); hb["when"]=[w for w in h["when"] if w["f"]=="p_stab7"]; tb,rb=J.trades(hb); base=pd.Series(rb).groupby(tb//86400).mean()
    x["y"]=pd.to_datetime(x.t,unit="s").dt.year; x["rel"]=x.r-base.reindex(x.t//86400).values; print(f"\nrule {n}: {len(x)} trades")
    for y,g in list(x.groupby("y"))+[("all",x),("live window",x[x.t>=ts("2026-11-06")])]:
        d=g.groupby(g.t//86400).r.mean(); w=len(set(g.t//604800)); print(f"  {y}: trades {len(g):4d} days {len(d):3d} in {w} weeks | won {100*(g.r>0).mean():.0f}% each {100*g.r.mean():+.2f}% (day t {d.mean()/d.std(ddof=1)*len(d)**.5 if len(d)>3 else np.nan:+.1f}) | better than buying any coin those days {100*g.rel.mean():+.2f}% | fell 4.5%+ on the way {100*(g.worst<-.045).mean():.0f}%, 9%+ {100*(g.worst<-.09).mean():.0f}%")
    d=x.groupby(x.t//604800).r.agg(["sum","size"]).sort_values("sum"); print("  best three weeks bring",round(100*d["sum"].tail(3).sum()),"of",round(100*d["sum"].sum()),"points in total")
