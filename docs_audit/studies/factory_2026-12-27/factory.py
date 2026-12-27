import sys,os,glob,pickle; HERE=os.getcwd(); sys.path[:0]=["../onepercent_2026-12-25","../outside_2026-12-25"]; os.chdir("../onepercent_2026-12-25"); from shield import *; os.chdir(HERE)
HP="/home/claude/op/hp/"; KEYS=("oi","oiusd","topacc","big","crowd","tak")
def panel(X,after):
    """hourly records of every coin; `after` = files whose period may be used"""
    n=[str(x) for x in X["names"]]; P={k:np.full(X["c"].shape,np.nan,"float32") for k in KEYS}
    for j,s in enumerate(n):
        for y in after:
            f=f"{HP}{s}_{y}.npy"
            if not os.path.exists(f): continue
            a=np.load(f); i=((a[:,0]-T0)//H).astype(int)-1; q=(i>=0)&(i<len(X["c"]))
            for k,v in zip(KEYS,a[q,1:].T): P[k][i[q],j]=v
    for k in KEYS[:5]: P[k][~(P[k]>0)]=np.nan
    return P
back=lambda a,h:np.vstack([np.full((h,a.shape[1]),np.nan,a.dtype),a[:-h]])
def moments(X,P):
    c=X["c"]; m=c/back(c,24)-1; quiet=np.abs(m)<.05; v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values; ok=(v24>=2e7)&(np.cumsum(np.isfinite(c),0)>72)&quiet; oi=P["oi"]/back(P["oi"],24)-1; cr=np.log(P["crowd"]/back(P["crowd"],24)); sp=np.log(P["big"]/P["crowd"]); sp=sp-back(sp,24); E={}
    for nm,on,val in(("LOADED",oi>=.20,oi),("EMPTIED",oi<=-.20,oi),("CROWD TURN",np.abs(cr)>=np.log(1.35),cr),("SPLIT",np.abs(sp)>=.40,sp)):
        on=on&ok; q=pd.DataFrame(on.astype("float32")).rolling(48,min_periods=1).sum().shift(1).values; i,j=np.nonzero(on&~(q>0)); E[nm]=[(int(a),int(b),1 if val[a,b]>0 else -1,float(val[a,b])) for a,b in zip(i,j) if a*H+T0>=ts("2022-07-08")]
    return E
def table(X,A,G,P,E,J):
    """the Sheriff's readings and results for these moments; J = the jumps, for the state of the market"""
    I=np.array([e[0] for e in E]); K=np.array([e[1] for e in E]); D=feats(X,E,A); at=lambda k,b:P[k][np.maximum(I-b,0),K]; v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values[I,K]
    with np.errstate(all="ignore"):
        L=np.log; D["oi24"]=at("oi",0)/at("oi",24)-1; D["oi3"]=at("oi",0)/at("oi",3)-1; D["oi_vol"]=at("oiusd",0)/v24; D["crowd"]=L(at("crowd",0)); D["crowd24"]=L(at("crowd",0)/at("crowd",24)); D["big"]=L(at("big",0)); D["big24"]=L(at("big",0)/at("big",24)); D["topacc"]=L(at("topacc",0)); D["big_crowd"]=D.big-D.crowd; D["big_crowd24"]=D.big24-D.crowd24; D["crowd3"]=L(at("crowd",0)/at("crowd",3)); D["big3"]=L(at("big",0)/at("big",3)); D["taker3"]=(at("tak",0)+at("tak",1)+at("tak",2))/3
    D=D.replace([np.inf,-np.inf],np.nan); D["i"]=I; D["j"]=K; D["step"]=[e[3] for e in E]; n=len(X["c"]); up=np.bincount(J.i[J.step>0],minlength=n+1)[:n]; dn=np.bincount(J.i[J.step<0],minlength=n+1)[:n]; cs=lambda x,k:np.cumsum(x)-np.concatenate([np.zeros(k),np.cumsum(x)[:-k]])
    for k in(24,72): D[f"ups{k}"]=cs(up,k)[I]; D[f"downs{k}"]=cs(dn,k)[I]
    c=np.where(X["live"],X["c"],np.nan); m24=np.full(n,np.nan); m24[24:]=np.nanmedian(c[24:]/X["c"][:-24]-1,1); m7=np.full(n,np.nan); m7[168:]=np.nanmedian(c[168:]/X["c"][:-168]-1,1); D["mid24"]=m24[I]; D["mid7"]=m7[I]; b=X["c"][:,list(X["names"]).index("BTC")]; D["btc7"]=b[I]/b[I-168]-1; D["rel24"]=D.move-D.mid24
    s=pd.Series(J.midcrowd.values,index=J.i.values).groupby(level=0).last().reindex(np.arange(n)).ffill().values; D["midcrowd"]=s[I]; D["relcrowd"]=D.crowd-D.midcrowd
    for k,(sd,e) in enumerate(ACTS):
        r=path(I.astype(np.int64),K.astype(np.int64),sd*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*EXS[e]); D[f"g{k}"]=r[:,0]; D[f"b{k}"]=r[:,1]; b=np.nan_to_num(r[:,1]).astype(int); D[f"ten{k}"]=-sd*(np.exp(G["ten"][b]-G["ten"][I])-1)
    D["t"]=I*H+T0; return D[np.isfinite(D.crowd)&np.isfinite(D.oi24)].reset_index(drop=True)
def week(R): t=np.array([x[0] for x in R])*H+T0; return pd.Series([x[4] for x in R]).groupby(t//604800).sum()
def tell(n,R,a,b):
    if len(R)<30: print(f"{n:34s} trades {len(R)}"); return -9
    r=np.array([x[4] for x in R]); t=np.array([x[0] for x in R])*H+T0; s=np.array([x[2] for x in R]); w=week(R); wt=w.mean()/w.std(ddof=1)*len(w)**.5; nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s").year
    print(f"{n:34s} trades {len(r):5d}, {len(r)/nd*7:.1f} a week on {7*len(np.unique(t//86400))/nd:.1f} days, won {100*(r>0).mean():.0f}% each {100*r.mean():+.2f}% week t {wt:+.1f} | "+" ".join(f"{u}: {100*r[y==u].mean():+.2f}" for u in sorted(set(y)))+f" | long {100*r[s>0].mean() if (s>0).any() else 0:+.2f} ({(s>0).sum()}) short {100*r[s<0].mean() if (s<0).any() else 0:+.2f}",flush=True); return wt
