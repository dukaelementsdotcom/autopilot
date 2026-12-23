from lib import *
W,v=load(CUT); X=table(W,v); st=1609459200+0; print("explore rows",len(X),"to",pd.to_datetime(X.t.max(),unit="s"))
for h in (1,3):
    y=X[f"y{h}"].to_numpy(); ok0=np.isfinite(y)&(X.t.values>=st); res={}
    cand={"last 7 days repeat":X.lv7.to_numpy(),"HAR coin alone":walk(X,HAR,f"y{h}",h,st)}
    for nm,c in {"HAR+6h,3d":["lv6h","lv1","lv3","lv7","lv30"],"+market,btc":FULL[:12],"+shape":FULL[:19],"+dvol":FULL[:22],"+weekday=FULL":FULL}.items(): cand[nm]=walk(X,c,f"y{h}",h,st)
    for a in (3,300,3000): cand[f"FULL ridge {a}"]=walk(X,FULL,f"y{h}",h,st,alpha=a)
    cand["FULL last 2 years"]=walk(X,FULL,f"y{h}",h,st,years=2)
    ok=ok0&np.all([np.isfinite(q) for q in cand.values()],0); vy=np.var(y[ok]); print(f"--- next {h} day(s), {ok.sum()} rows")
    for n,q in cand.items(): e=(y-q)[ok]; print(f"{n:22s} mse {np.mean(e**2):.4f}  R2 {1-np.mean(e**2)/vy:.3f}")
