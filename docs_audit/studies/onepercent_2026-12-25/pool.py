"""every trade any strategy wants, in one table: signal hour i (closed), coin j, side, exit, net result with shield, last bar"""
import sys; sys.path[:0]=["../outside_2026-12-25","../night2_2026-12-25","../timing_2026-12-24"]
sys.path.insert(0,"/home/claude/autopilot"); from shield import *; from getme import one as getday, ThreadPoolExecutor; import birth as BB, door_minutes as DM, pickle, datetime as dt
C_="/home/claude/op/pool.pkl"; COST=.0035+.001
def marketstate(X,D):
    n=len(X["c"]); up=np.bincount(D.i[D.step>0],minlength=n+1)[:n]; dn=np.bincount(D.i[D.step<0],minlength=n+1)[:n]; cs=lambda x,k:np.cumsum(x)-np.concatenate([np.zeros(k),np.cumsum(x)[:-k]]); M={}
    for k in(24,72): M[f"ups{k}"]=cs(up,k); M[f"downs{k}"]=cs(dn,k)
    c=np.where(X["live"],X["c"],np.nan); a=np.full(n,np.nan); a[24:]=np.nanmedian(c[24:]/X["c"][:-24]-1,1); b=np.full(n,np.nan); b[168:]=np.nanmedian(c[168:]/X["c"][:-168]-1,1); t=X["c"][:,list(X["names"]).index("BTC")]; q=np.full(n,np.nan); q[168:]=t[168:]/t[:-168]-1; lr=np.diff(np.log(t),prepend=np.nan); vol=pd.Series(lr).rolling(72).std().values
    M.update(mid24=a,mid7=b,btc7=q,btcvol=vol); s=pd.Series(D.crowd.values,index=D.i.values); M["midcrowd"]=pd.Series(s.groupby(level=0).median()).reindex(range(n)).rolling(72,min_periods=5).median().values; return pd.DataFrame(M)
def build():
    if os.path.exists(C_): return pd.read_pickle(C_)
    X=load(); A=fund_panel(X); G=shields(X,A)["ten"]; D=deep(); full=[str(x) for x in X["names"]]; L=[]
    for f,a,b in(("d24_ten","2023-01-01","2025-01-01"),("d26_ten","2025-01-01","2026-12-01")):
        d=D[D.t<ts("2025-01-01")].reset_index(drop=True) if a[:4]=="2023" else D; P=np.load(f"/home/claude/op/{f}.npy"); m=np.isfinite(P[:,0]); k=np.where(np.isfinite(P),P,-9).argmax(1); z=P[np.arange(len(P)),k]; q=np.flatnonzero(m&(z>=.005)&(d.t.values>=ts(a))&(d.t.values<ts(b))); L+=[("sheriff",int(d.i.values[n]),int(d.j.values[n]),ACTS[k[n]][0],*EXS[ACTS[k[n]][1]],float(z[n])) for n in q]
    for x in BB.born():
        if not x[4] and x[1] in full and x[0]>=ts("2022-01-01"): L.append(("birth",int(x[0]//H*H+24*H-T0)//H-1,full.index(x[1]),-1,.15,.05,72,np.nan))
    last={}
    for t,j,x,c in DM.events():
        if t-last.get(j,-1e12)<=48*3600: continue
        last[j]=t
        if t>=ts("2022-01-01"): L.append(("door",int((t//3600+1)*3600-T0)//H-1,int(j),-1,.05,.05,12,np.nan))
    for f in("2022","2025"):
        for p in pickle.load(open(f"/home/claude/inv/split_{f}.pkl","rb")):
            if p["kind"]=="fever": L.append(("fever",int((p["t"]-T0)//H)-1,int(p["j"]),-1,.15,.08,48,float(p["z"])/100))
    import cond_wf as W; from eng import idx; from rm import config as CC; ex=np.load("/home/claude/inv/cond_ex.npz"); w=np.load("/home/claude/inv/cond_wf24.npz"); e,j=ex["e"],ex["j"]; B0=ts("2025-01-01")-int(idx(2025,1,1))*300; q=np.where(e>=idx(2024,1,1),w["p"],np.nan); t1=W.trade(q,W.bar(w["p"],e,1.),e,j,w["Lo"],w["Sh"],(w["hl"],w["hs"]),3); NM=NAMES()
    for r in np.vstack([t1,np.load("/home/claude/inv/CONDUCTOR.npy")]):
        c=NM[int(r[1])]; t=int(r[0])*300+B0
        if c in full: L.append(("conductor",-(-(t-T0)//H)-1,full.index(c),int(r[2]),.03,.03,8,np.nan))
    a=pd.read_parquet("/home/claude/arb/calls_core.parquet"); a=a[a.g>0].sort_values("t"); busy={}
    for t,c,s,p in zip(a.t,a.coin,a.side,a.p-a.be):
        if c in full and t>=busy.get(c,0): busy[c]=t+24*H; L.append(("arbiter",int(t-T0)//H-1,full.index(c),int(s),.02,.03,48,float(p)/10))
    Z=pd.DataFrame(L,columns="strat i j s tp sl hz conf".split()); Z=Z[(Z.i>800)&(Z.i<N-80)].sort_values("i").reset_index(drop=True); r=np.full((len(Z),2),np.nan)
    for (tp,sl,hz),g in Z.groupby(["tp","sl","hz"]): r[g.index]=path(g.i.values.astype(np.int64),g.j.values.astype(np.int64),g.s.values.astype(float),X["o"],X["h"],X["l"],X["c"],A,tp,sl,int(hz))
    Z["b"]=r[:,1]; b=np.nan_to_num(r[:,1]).astype(int); sh=np.where(Z.strat=="arbiter",0,1); Z["y"]=r[:,0]-COST+sh*(-Z.s.values*(np.exp(G[b]-G[Z.i.values])-1))+(1-sh)*.001; Z=Z[np.isfinite(Z.y)].reset_index(drop=True)
    E=[(int(i),int(j),1,float(X["c"][i,j]/X["c"][i-24,j]-1)) for i,j in zip(Z.i,Z.j)]; ds=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d"); J=sorted({(full[j],ds((i+1)*H+T0-60-k)) for i,j,_,_ in E for k in(0,86400)})
    with ThreadPoolExecutor(32) as p: print("position records",len(J),"failed",sum(p.map(getday,J)),flush=True)
    Z=pd.concat([Z,feats(X,E,A),hold(X,E),marketstate(X,D).iloc[Z.i.values].reset_index(drop=True)],axis=1); Z["t"]=Z.i*H+T0; Z.to_pickle(C_); return Z
def NAMES():
    from concepts import coins; return [x.replace('USDT','') for x in coins('/home/claude/inv')]      # the order the Conductor used
if __name__=="__main__":
    Z=build(); print(Z.groupby(["strat",pd.to_datetime(Z.t,unit="s").dt.year]).y.agg(["size",lambda x:round(100*x.mean(),2),lambda x:round(100*(x>0).mean())]).unstack(0).to_string())
