from sim import *; D=pd.read_parquet("D.parquet"); t0,P=panel(); D=D[D.trigger.str.startswith(("FUEL","SPRING"))].reset_index(drop=True); d=D.te//86400; X=D.copy(); X["sd"]=-X["sd"]
def tt(x,d): g=x.groupby(d).sum(); return g.mean()/g.std()*len(g)**.5 if len(g)>2 else 0
for s in("MID","RUNNER"):
    r=run(P,t0,X,SH[s]).r
    for t in sorted(D.trigger.unique()):
        print(f"{t} UPSIDE DOWN {s}: "+" | ".join(f"{'W1' if w else 'before'} n {q.sum()} {100*r[q].mean():+.2f}% (t {tt(r[q].dropna(),d[q]):+.1f}), against the market 4h {-D.m240[q].mean():+.3f}%" for w in(False,True) for q in[(D.trigger==t)&(D.w1==w)] if q.sum()))
