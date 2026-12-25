"""the joined table on Bitget's bars"""
from customs import *
B_="/home/claude/bg/k/"
def bitget():
    c=f"{F}/bgpanel.npz"
    if os.path.exists(c): z_=np.load(c); return {k:z_[k] for k in z_}
    X=load(); full={str(x):i for i,x in enumerate(X["names"])}; fs=sorted(f for f in os.listdir(B_) if f.endswith(".npz")); a0=(ts("2021-12-01")-T0)//H; n=(ts("2026-12-24")-T0)//H-a0; P_={k:np.full((n,len(fs)),np.nan,"float32") for k in "ohlcvu"}; ok=[];nm=[]
    for q,f in enumerate(fs):
        s=f[:-4]; z_=np.load(B_+f); k=z_["k"]; i=((k[:,0]-T0)//H).astype(int)-a0; g=(i>=0)&(i<n)&(k[:,4]>0)
        for a,x in enumerate("ohlcv"): P_[x][i[g],q]=k[g,a+1]
        # same coin? hourly moves must match Binance's
        b=X["c"][a0:,full[s]]; m=min(n,len(b)); u=np.diff(np.log(P_["c"][:m,q])); w=np.diff(np.log(b[:m])); e_=np.isfinite(u)&np.isfinite(w); r=np.corrcoef(u[e_],w[e_])[0,1] if e_.sum()>200 else 0
        fz=np.load(f"{F}/z/{s}USDT.npz")["f"]; fb=z_["f"]; allf={int(t)//H*H:v for t,v in fz}
        for t,v in fb: allf[int(t)//H*H]=v                              # Bitget's own payments where they exist (the last months), Binance's before
        for t,v in allf.items():
            y=(t-T0)//H-a0
            if 0<=y<n: P_["u"][y,q]=v
        ok.append(r>.9); nm.append(str(z_["name"]))
        if r<=.9: print("left out",s,nm[-1],round(float(r),2),flush=True)
    ok=np.array(ok); P_={k:v[:,ok] for k,v in P_.items()}; P_["names"]=np.array(nm)[ok]; P_["binance"]=np.array([f[:-4] for f in fs])[ok]; P_["a0"]=a0; np.savez(c,**P_); return P_
def table_bg(G,top=120,every=2,save="/home/claude/inv/bg_Y.npy",stables=None):
    """G: o h l c v u (toll payments) on hours x coins, names, a0 -> readings; the live lane calls the same function on its last weeks"""
    a0=int(G["a0"]); n,J=G["c"].shape; names=[str(x) for x in G["names"]]; O={k:G[k] for k in "ohlc"}; v=np.nan_to_num(G["v"]); lc=np.log(G["c"]).astype("float32"); first=np.array([np.flatnonzero(np.isfinite(G["c"][:,q]))[0] if np.isfinite(G["c"][:,q]).any() else 10**9 for q in range(J)]); born=G["born"]-a0 if "born" in G else first
    age=np.arange(n)[:,None]-first[None]; v7=roll(v,168); v7=np.where((age>=168)&np.isfinite(G["c"])&np.isfinite(shift(G["c"],168)),v7,np.nan); rk=pd.DataFrame(-v7).rank(axis=1).values; lv=rk<=top; rows=lv.copy(); rows[:24*8]=False; rows[(np.arange(n)+a0)%every!=0]=False; e,j=np.nonzero(rows); Y=np.lib.format.open_memmap(save,"w+","float32",(len(e),70)) if save else np.empty((len(e),70),"float32"); nm=[]
    def add(name,x): Y[:,len(nm)]=x[e,j] if x.ndim==2 else x[e]; nm.append(name)
    r=lambda x,k:x-shift(x,k)
    for k in(1,3,12,24,72,168): add(f"own_r{k}",r(lc,k))
    r1=np.nan_to_num(r(lc,1)); vol=np.sqrt(roll(r1**2,24)/24); add("own_vol",vol); add("own_volup",vol/np.sqrt(roll(r1**2,168)/168)); add("own_vol7",np.sqrt(roll(r1**2,168)/168)); add("own_busy",z(np.log(roll(v,3)+1),168,3)); t24=roll(G["u"],24); add("own_toll24",t24); add("own_toll72",roll(G["u"],72)); add("own_size",rk); add("own_age",np.minimum(np.arange(n)[:,None]-born[None],24*400))
    m=np.nanmedian(np.where(lv,r(lc,24),np.nan),1); add("own_mkt24",m); add("own_mkt3",np.nanmedian(np.where(lv,r(lc,3),np.nan),1)); b=names.index("BTC"); add("own_btc24",r(lc,24)[:,b]); add("own_btc168",r(lc,168)[:,b]); add("own_rel24",r(lc,24)-m[:,None]); add("own_hour",(np.arange(n)+a0)%24)
    for tag in("up","bi","us"):
        C,V=G[tag+"_c"],G[tag+"_v"]; C=np.log(C).astype("float32"); C=pd.DataFrame(C).ffill(limit=2).values; Pm=C-lc; fx=np.nanmedian(np.where(lv,Pm,np.nan),1,keepdims=True); usd=np.nan_to_num(V)/np.exp(np.nan_to_num(fx,nan=0.)); isl=Pm-fx; V24=roll(usd,24); real=V24>1e5; w=lambda x:np.where(real,x,np.nan); isl=w(isl); s3=np.log(roll(usd,3)/np.maximum(roll(v,3),1)+1e-4); s24=np.log(V24/np.maximum(roll(v,24),1)+1e-4)
        add(tag+"_share3",w(s3)); add(tag+"_share24",w(s24)); add(tag+"_shareZ",w(z(s3,168,3))); add(tag+"_shareZ12",w(z(np.log(roll(usd,12)/np.maximum(roll(v,12),1)+1e-4),168,12))); add(tag+"_busy",w(z(np.log(roll(usd,3)+1e3),168,3))); add(tag+"_prem",isl); add(tag+"_premdev",isl-pd.DataFrame(isl).rolling(24,min_periods=8).median().shift(1).values); add(tag+"_prem3d",isl-pd.DataFrame(isl).rolling(72,min_periods=24).median().shift(1).values); add(tag+"_led1",r(C,1)-r(lc,1)); add(tag+"_led3",r(C,3)-r(lc,3))
        g=np.log(np.nansum(np.where(lv,V24,0),1)/np.maximum(np.nansum(np.where(lv,roll(v,24),0),1),1)+1e-6); add(tag+"_all_shareup",g-pd.Series(g).rolling(168,min_periods=72).mean().shift(1).values); add(tag+"_all_prem24",fx[:,0]-shift(fx,24)[:,0])
    return Y,nm,e,j,lv
def outside(G):
    """Upbit, Bithumb, Coinbase on Bitget's contract names; Coinbase's volume is in coins: x price"""
    a0=int(G["a0"]); n=len(G["c"]); D=dict(names=G["names"],c=np.zeros((a0+n,len(G["names"])),"float32"))
    for tag,d in(("up","u60"),("bi","b60"),("us","c60")):
        C,V=krw(D,f"/home/claude/kr/{d}/"); 
        if tag=="us":
            mult=np.array([1e6 if s.startswith("1000000") else 1e3 if s.startswith("1000") else 1. for s in map(str,G["names"])]); V=V*np.nan_to_num(C)/mult[None]
        G[tag+"_c"],G[tag+"_v"]=C[a0:],V[a0:]
    return G
if __name__=="__main__":
    G=bitget(); G=dict(G); print("coins",len(G["names"]),G["c"].shape); X=load(); full={str(x):i for i,x in enumerate(X["names"])}; G["born"]=np.array([(np.load(f"{F}/z/{s}USDT.npz")["k"][0,0]-T0)/H for s in G["binance"]]); X=None; G=outside(G); Y,nm,e,j,lv=table_bg(G); Y.flush(); print(Y.shape,len(nm),"rows a day",round(len(e)/(len(np.unique(e))/12)/12,1)); np.savez(F+"/bg_rows.npz",e=e,j=j,nm=np.array(nm),names=G["names"],a0=int(G["a0"])); a=np.array(Y[::50,nm.index("us_share24")]); print("Coinbase share of the volume, middle coin:",round(float(np.exp(np.nanmedian(a))),3))
