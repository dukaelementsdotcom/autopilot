"""python ../audit3_2026-12-31/sim.py (inside factory_2026-12-27): every trade of three eras, minute by minute, every entry and exit variant -> /home/claude/liq/audit.parquet"""
import os,sys,time; sys.path.insert(0,os.getcwd()); from factory import *; from numba import njit
L="/home/claude/liq/"; L2="/home/claude/liq24/"; X=load(); A=np.nan_to_num(fund_panel(X)); G=shields(X,fund_panel(X))["ten"]; n=[str(x) for x in X["names"]]; C=pd.DataFrame(X["c"]).ffill(limit=48).values
a=pd.read_parquet(L+"trades.parquet").assign(d=L); b=pd.read_parquet(L2+"trades.parquet").assign(d=L2); T=pd.concat([b,a]).sort_values(["t0","lane"]).reset_index(drop=True); I,J,S=T.i.values.astype(np.int64),T.j.values.astype(np.int64),T.s.values.astype(float); k_=np.full(len(T),-1); er=np.full(len(T),9.)
for k,e in enumerate(EXS):
    p=path(I,J,S,X["o"],X["h"],X["l"],X["c"],fund_panel(X),*e); bb=np.nan_to_num(p[:,1]).astype(int); y=p[:,0]-.0035-S*(np.exp(G[bb]-G[I])-1); z=np.where(bb==T.b.values,np.abs(y-T.r.values),9); u=z<er-1e-9; k_[u]=k; er[u]=z[u]
T["x"]=k_; print("exit rule found",(er<1e-6).mean().round(4),flush=True)
Dp=pd.concat([pd.read_parquet(L+"depth.parquet"),pd.read_parquet(L2+"depth.parquet")]); Dp=Dp[Dp.ok=="ok"].drop_duplicates(["c","t"]); N=pd.read_parquet(L+"now.parquet").set_index("c"); q=N.join(Dp[Dp.t==1798588200].set_index("c")[["b1","a1"]].mean(axis=1).rename("d1"),how="inner").dropna(); q=q[q.d1>0]; fit={}
for s in("spr","s200"): f=np.polyfit(np.log(q.d1),np.log(q[s].clip(lower=1e-6)),1); fit[s]=(f,float(np.exp(np.log(q[s].clip(lower=1e-6))-np.polyval(f,np.log(q.d1))).mean()))
est=lambda s,x:np.exp(np.polyval(fit[s][0],np.log(np.maximum(x,500.))))*fit[s][1]
W={(c,t):(x,y) for c,t,x,y in zip(Dp.c,Dp.t,Dp.b1,Dp.a1)}; g=lambda c,t,k:(lambda v:v if v==v and v>0 else np.nan)(W.get((c,t),(np.nan,np.nan))[k])
T["din"]=[g(r.c,r.t0,1 if r.s>0 else 0) for r in T.itertuples()]; T["dout"]=[g(r.c,r.t1,0 if r.s>0 else 1) for r in T.itertuples()]; m=T[["din","dout"]].mean(axis=1); T["din"]=T.din.fillna(m); T["dout"]=T.dout.fillna(m); T["known"]=T.din.notna(); T["spr"]=est("spr",T.din); T["win"]=est("s200",T.din); T["wout"]=est("s200",T.dout)
for c in("spr","win","wout"): T[c]=T[c].fillna(T.groupby("lane")[c].transform("median"))
P=panel(X,["2022-07-01","2025-01-01"])
CR=pd.DataFrame(P["crowd"]).ffill(limit=6).values; CM=pd.DataFrame(P["crowd"]).rolling(72,min_periods=24).mean().values; print("crowd known at entry",np.isfinite(CR[I,J]).mean().round(2),flush=True)
@njit
def sim(o,h,l,c,st,E,s,tp,sl,hz,G,g0,mode,rev,cr,cm,filled):
    """from minute st; returns hedgeless coin result, minute of exit, reason. mode: 0 fixed 1 spread 2 lock5 3 lock3 4 reversed 5 crowd"""
    best=0.; armed=False; arm=.05 if mode==2 else .03
    for k in range(st,min(hz,len(o))):
        if not c[k]>0: continue
        lo,hi,op=(l[k]/E-1,h[k]/E-1,o[k]/E-1) if s>0 else (1-h[k]/E,1-l[k]/E,1-o[k]/E)
        if lo<=-sl: return (min(-sl,op) if k>st else -sl),k,0
        if mode!=1 and hi>=tp and (k>st or not filled): return tp,k,1
        if (k+1)%60==0:
            q=(k+1)//60; now=s*(c[k]/E-1)-s*(np.exp(G[min(q,len(G)-1)]-g0)-1)
            if mode==1 and (now>=tp or now<=-sl): return s*(c[k]/E-1),k,3
            if mode in(2,3):
                best=max(best,now)
                if best>=arm: armed=True
                if armed and now<=.5*best: return s*(c[k]/E-1),k,3
            if mode==4 and rev>0 and ((c[k]>=rev) if s>0 else (c[k]<=rev)): return s*(c[k]/E-1),k,3
            if mode==5 and cm>0 and q-1<len(cr) and cr[q-1]>0 and ((cr[q-1]>=cm) if s>0 else (cr[q-1]<=cm)): return s*(c[k]/E-1),k,3
    k=min(hz,len(o))-1; return s*(c[k]/E-1),k,2
def bars(d,c,t0,nm):
    o=[]
    for D in range(int(t0)//86400,int(t0+nm*60)//86400+1):
        f=f"{d}k/{c}_{time.strftime('%Y-%m-%d',time.gmtime(D*86400))}.npy"
        if os.path.exists(f): o.append(np.load(f))
    if not o: return None
    z=np.concatenate(o); z=z[(z[:,0]>=t0)&(z[:,0]<t0+nm*60)]; out=np.full((nm,4),np.nan); out[((z[:,0]-t0)//60).astype(int)]=z[:,1:5]; return out
MODES=[("FIXED",0,1.),("SPREAD",1,1.),("LOCK5",2,1.),("LOCK3",3,1.),("REVERSED",4,1.),("CROWD",5,1.),("HALF",0,.5),("LONG",0,1.5)]; O=[]
for r in T.itertuples():
    tp,sl,hz=EXS[r.x] if r.x>=0 else (np.nan,)*3; row={}; z=bars(r.d,r.c,r.t0,int(min(hz*1.5,48))*60) if r.x>=0 else None; O.append(row)
    if z is None or not np.isfinite(z[:5]).all() or np.isfinite(z[:hz*60,3]).mean()<.8: continue
    o,h,l,c=(np.ascontiguousarray(z[:,k]) for k in range(4)); s=float(r.s); i,j=int(r.i),int(r.j); st=0 if r.lane=="draft" else 2; E=o[0] if st==0 else (o[1]+c[1])/2; GG=G[i:i+75]; g0=G[i]
    def net(g,k,Ein,cin): q=k//60; f=-s*A[i+2:i+2+q,j].sum(); return g+f-s*(np.exp(G[min(i+1+q,len(G)-1)]-g0)-1)-cin-r.wout-.0006-.0014
    mv=C[i,j]/C[max(i-24,0),j]-1; rev=(C[i-24,j]+C[i,j])/2 if s*mv<0 else 0.; cm=CM[i,j] if np.isfinite(CM[i,j]) and np.isfinite(CR[i,j]) and s*(CR[i,j]-CM[i,j])<0 else 0.; cr=np.nan_to_num(CR[i+1:i+75,j]); tk=r.win+.0006
    for nm,md,f in MODES:
        mm=int(hz*60*f) if not(nm=="LONG" and hz==48) else hz*60; g,k,w=sim(o,h,l,c,st,E,s,tp,sl,mm,GG,g0,md,rev,cr,cm,False); row[nm]=net(g,k,E,tk)
        if nm=="FIXED": row["how"]=w; row["mins"]=k
    sp=r.spr; lim=E*(1-s*sp/2)
    for w in(2,5):
        fl=-1
        for k in range(st,st+w):
            if (l[k]<=E*(1-1.5*sp)) if s>0 else (h[k]>=E*(1+1.5*sp)): fl=k; break
        row[f"f{w}"]=float(fl>=0)
        if fl>=0: g,k,_=sim(o,h,l,c,fl,lim,s,tp,sl,hz*60,GG,g0,0,0.,cr,0.,True); row[f"M{w}"]=row[f"S{w}"]=net(g,k,lim,.0002)
        else:
            E2=o[st+w]; g,k,_=sim(o,h,l,c,st+w,E2,s,tp,sl,hz*60,GG,g0,0,0.,cr,0.,False); row[f"M{w}"]=net(g,k,E2,tk); row[f"S{w}"]=np.nan
    row["move"]=mv; row["crowdok"]=float(cm>0); row["revok"]=float(rev>0)
T=pd.concat([T,pd.DataFrame(O)],axis=1); T["era"]=np.where(pd.to_datetime(T.t0,unit="s").dt.year<2025,"2023-24",pd.to_datetime(T.t0,unit="s").dt.year.astype(str)); T.to_parquet(L+"audit.parquet"); print(T.groupby(["lane","era"]).agg(n=("c","size"),replayed=("FIXED","count"),depth=("known","mean"),study=("r","mean"),fixed=("FIXED","mean")).round(4).to_string())
