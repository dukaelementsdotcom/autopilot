import pandas as pd,numpy as np; T=pd.read_parquet("/home/claude/liq/audit.parquet"); T["mv"]=T.move.abs(); D=T[T.FIXED.notna()&((T.lane=="surest")|((T.vol>=25e6)&(T.spr<=.0015)))].copy(); D["wk"]=D.t0//604800; ER=("2023-24","2025","2026")
D["end"]=D.t0+D.mins*60; fall=lambda x,t:(lambda c:(np.maximum.accumulate(c)-c).max())(np.r_[0,np.cumsum(np.asarray(x)[np.argsort(t.values,kind="stable")])]); wt=lambda x,w:(lambda z:z.mean()/z.std(ddof=1)*len(z)**.5 if len(z)>4 else np.nan)(x.groupby(w).sum()); nm={"draft":"THE DRAFT (floor, at the hour)","surest":"SUREST FIRST (violent moves, 1.5 min late)"}
def versus(l,V,base,title):
    d=D[D.lane==l]; print(f"\n{nm[l]}: {title}"); 
    for v in [base]+V: print(f"  {v:9s}"+" | ".join(f"{e}: {100*d[v][d.era==e].mean():+.3f}% fall {100*fall(d[v][d.era==e].fillna(0),d.end[d.era==e]):4.0f}" for e in ER))
    w=[g.index.values for _,g in d.groupby("wk")]; pos={k:i for i,k in enumerate(d.index)}; S=np.array([[d.loc[g,v].fillna(0).sum()-d.loc[g,base].sum() for v in V] for g in w]); rng=np.random.default_rng(0); B=np.array([S[rng.integers(0,len(S),len(S))].sum(0) for _ in range(2000)]); p=(B<=0).mean(0); o=np.argsort(p); h=np.empty(len(p)); m=0.
    for i,k in enumerate(o): m=max(m,min(1.,p[k]*(len(p)-i))); h[k]=m
    for v,hh in zip(V,h):
        up=[d[v][d.era==e].mean()>d[base][d.era==e].mean() for e in ER]; dn=[fall(d[v][d.era==e].fillna(0),d.end[d.era==e])<=fall(d[base][d.era==e],d.end[d.era==e])+1e-9 for e in ER]; print(f"    {v:9s} better profit in {sum(up)} of 3, fall not deeper in {sum(dn)} of 3, corrected p {hh:.3f} -> {'WINNER' if all(up) and all(dn) and hh<=.05 else 'no'}")
print("trades",D.groupby(["lane","era"]).size().to_dict())
print("\n===== 1 ENTRY =====")
for l in nm:
    versus(l,["M2","M5"],"FIXED","taker at once (FIXED) against a resting order with a taker after 2 / 5 minutes")
    for e in ER:
        d=D[(D.lane==l)&(D.era==e)]; print(f"  {e}: "+" | ".join(f"{w} min: filled {100*d[f'f{w}'].mean():.0f}%, those trades at once {100*d.FIXED[d[f'f{w}']==1].mean():+.2f}% / resting {100*d[f'M{w}'][d[f'f{w}']==1].mean():+.2f}%; NOT filled: at once {100*d.FIXED[d[f'f{w}']==0].mean():+.2f}%, late taker {100*d[f'M{w}'][d[f'f{w}']==0].mean():+.2f}%; no fallback, a signal {100*d[f'S{w}'].fillna(0).mean():+.2f}%" for w in(2,5)))
print("\n===== 2 PARTS =====")
def parts(d,G,tot):
    c=d.sort_values("end",kind="stable"); y=np.r_[0,np.cumsum(c.x)]; k=int((np.maximum.accumulate(y)-y).argmax()); a=int(y[:k+1].argmax()); seg=c.iloc[a:k]; F=y[a]-y[k]
    for g in G: q=d[d.part==g]; r=d[d.part!=g]; print(f"    {g:26s} {len(q):5d} trades {100*q.x.mean():+.2f}% (t {wt(q.x,q.wk):+.1f}) total {100*q.x.sum():+6.0f} | carries {100*-seg.x[seg.part==g].sum()/F:4.0f}% of the deepest fall ({100*F:.0f}) | lane without it {100*r.x.mean() if len(r) else np.nan:+.2f}%, fall {100*fall(r.x,r.end) if len(r) else np.nan:.0f}")
d=D[D.lane=="draft"].assign(x=lambda z:z.FIXED); 
for t,f in(("sure / usual",lambda z:np.where(z.sure>=.01,"sure","usual")),("side",lambda z:np.where(z.s>0,"long","short")),("both",lambda z:np.where(z.sure>=.01,"sure ","usual ")+np.where(z.s>0,"long","short").astype(object)),("plan",lambda z:z.x_.map({0:"10/8/24",1:"15/8/48",2:"8/4/24"}))):
    d["x_"]=T.loc[d.index,"x"] ; d["part"]=f(d); print("  THE DRAFT by",t)
    for e in ER: print("   ",e); parts(d[d.era==e],sorted(d.part.unique()),0)
s=D[D.lane=="surest"].assign(x=lambda z:z.FIXED)[["x","end","t0","wk","era","mv","s"]].assign(kind="violent move"); P=pd.read_pickle("/home/claude/op/pool.pkl"); P=P[P.strat.isin(["birth","door"])&(P.t>=1672531200)&P.y.notna()]; P["era"]=np.where(pd.to_datetime(P.t,unit="s").dt.year<2025,"2023-24",pd.to_datetime(P.t,unit="s").dt.year.astype(str)); q=pd.DataFrame(dict(x=P.y,t0=P.t,end=P.t+(P.b-P.i)*3600,wk=P.t//604800,era=P.era,s=-1,mv=np.nan,kind=P.strat.map({"birth":"newborn contract","door":"Seoul opening"}))); s=pd.concat([s,q]).reset_index(drop=True); s["part"]=s.kind; print("  SUREST FIRST by kind (newborn and Seoul: hourly prices, flat cost)")
for e in ER: print("   ",e); parts(s[s.era==e],["violent move","newborn contract","Seoul opening"],0)
v=s[s.kind=="violent move"].copy()
for t,f in(("size of the move",lambda z:pd.cut(z.mv,[0,.2,.45,99],labels=["10-20%","20-45%","over 45%"]).astype(str)),("side",lambda z:np.where(z.s>0,"long","short"))):
    v["part"]=f(v); print("  VIOLENT MOVES by",t)
    for e in ER: print("   ",e); parts(v[v.era==e],sorted(v.part.unique()),0)
print("\n===== 3 EXIT =====")
for l in nm: versus(l,["SPREAD","LOCK5","LOCK3","REVERSED","CROWD","HALF","LONG"],"FIXED","exits")
print("\nhow the fixed exit ends:",{(l,e):(lambda z:{k:f"{100*(z.how==i).mean():.0f}% ({100*z.FIXED[z.how==i].mean():+.1f}%)" for i,k in enumerate(("stop","target","clock"))})(D[(D.lane==l)&(D.era==e)]) for l in nm for e in ER})
print("REVERSED could act on",round(D.revok.mean(),2),"of trades, CROWD on",round(D.crowdok.mean(),2))
