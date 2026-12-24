"""which coins the Jammed Door never saw: every other Binance USDT perpetual while its average day of the last 7 days is $20 million or more (known at the time)"""
import numpy as np,json,os,sys; sys.path.insert(0,"/home/claude/autopilot"); from rm import inventions as I
F="/home/claude/inv"; seen={f[:-4] for f in os.listdir(F+"/bd")}; T0=1669852800; lo,hi=(1735689600-T0)//86400,1484
sh={x.upper() for v in vars(I).values() if isinstance(v,(tuple,list,set,frozenset)) for x in v if isinstance(x,str)}
out={}
for f in sorted(os.listdir(F+"/z")):
    s=f[:-4]
    if s in seen or s[:-4] in sh: continue
    k=np.load(f"{F}/z/{f}")["k"]
    if len(k)<24*15: continue
    d=((k[:,0]-T0)//86400).astype(int); q=d>=0; v=np.bincount(d[q],k[q,5],1500)[:1500]; c=np.r_[0,np.cumsum(v)]; a=np.r_[np.zeros(7),(c[7:-1]-c[:-8])/7][:1500]; r=np.diff(np.log(k[:,4])); vol=np.nanstd(r)
    live=[int(x) for x in np.flatnonzero(a>=2e7) if lo<=x<hi and x>=d.min()+15]
    if len(live)>=20: out[s]=(live,round(float(vol),4))
need=sum(len({y for x in v[0] for y in range(x-15,x+4)}) for v in out.values()); print(len(out),"coins, coin-days live",sum(len(v[0]) for v in out.values()),"days to load",need); print({k:(len(v[0]),v[1]) for k,v in sorted(out.items(),key=lambda x:x[1][1])[:45]}); json.dump({k:v[0] for k,v in out.items()},open(F+"/wide.json","w")); print(sorted(sh)[:80])
