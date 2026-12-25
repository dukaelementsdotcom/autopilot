import sys; sys.path[:0]=["/home/claude/autopilot/docs_audit/studies/outside_2026-12-25","/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"]; from kr import *; import lightgbm as lgb, time
P={"objective":"regression","learning_rate":.03,"num_leaves":31,"min_data_in_leaf":2000,"feature_fraction":.5,"bagging_fraction":.5,"bagging_freq":1,"lambda_l2":50,"verbose":-1,"num_threads":2}
@njit
def outcome(e,j,s,o,h,l,c,tp,sl,hz):
    r=np.full(len(e),np.nan,np.float32); b=np.zeros(len(e),np.int16)
    for q in range(len(e)):
        t=e[q]; k=j[q]
        if t+hz>=len(o): continue
        p=o[t,k]
        if not p>0: continue
        x=np.nan; n=hz
        for a in range(t,t+hz):
            if not h[a,k]>0: continue
            if (s>0 and l[a,k]<=p*(1-sl)) or (s<0 and h[a,k]>=p*(1+sl)): x=-sl; n=a-t+1; break
            if (s>0 and h[a,k]>=p*(1+tp)) or (s<0 and l[a,k]<=p*(1-tp)): x=tp; n=a-t+1; break
        if x!=x and c[t+hz-1,k]>0: x=s*(c[t+hz-1,k]/p-1)
        r[q]=x; b[q]=n
    return r,b
def z(x,n,lag): D=pd.DataFrame(x).rolling(n,min_periods=n//2); return ((x-shift(D.mean().values,lag))/(shift(D.std().values,lag)+1e-6)).astype("float32")
def build(start="2022-01-01"):
    X=load(); a0=(ts(start)-T0)//H-24*32; K={u:krw(X,f"/home/claude/kr/{u}/") for u in("u60","b60","c60")}; cb=K["c60"]
    has=(np.isfinite(K["u60"][0]).sum(0)>500)|(np.isfinite(K["b60"][0]).sum(0)>500)|(np.isfinite(cb[0]).sum(0)>500); cut=lambda v:v[a0:][:,has]
    names=X["names"][has]; K={u:(cut(a),cut(b)) for u,(a,b) in K.items()}; cb=None
    fu=np.full(X["c"].shape,np.nan,"float32"); birth=np.full(len(X["names"]),np.nan)
    for q,s in enumerate(X["names"]):
        zf=np.load(f"{F}/z/{s}USDT.npz"); birth[q]=(zf["k"][0,0]-T0)/H; f=zf["f"]; i=((f[:,0]-T0)//H).astype(int); g=(i>=0)&(i<N); fu[i[g],q]=f[g,1]
    fund=pd.DataFrame(fu).ffill(limit=12).values; O={x:cut(X[x]) for x in "ohlc"}; v=cut(X["v"]).copy(); tb=cut(X["b"]).copy(); lv=cut(X["live"]).copy(); fund=cut(fund).astype("float32"); O={k:q.copy() for k,q in O.items()}; X=None; fu=None; import gc; gc.collect(); birth=birth[has]-a0; n,J=v.shape
    lc=np.log(O["c"]).astype("float32"); door=np.full((2,J),np.nan)
    for a,ex in enumerate(("upbit","bithumb")):
        d=json.load(open(f"/home/claude/kr/open_{ex}.json"))
        for q,s in enumerate(names):
            s=str(s); s=s[7:] if s.startswith("1000000") else s[4:] if s.startswith("1000") else s
            if s in d: door[a,q]=(d[s][0]-T0)/H-a0
    rows=np.zeros_like(lv); rows[24*32:]=lv[24*32:]; rows[(np.arange(n)+a0)%2==1]=False; e,j=np.nonzero(rows); Y=np.lib.format.open_memmap("/home/claude/inv/customs_Y.npy","w+","float32",(len(e),90)); nm=[]
    def add(name,x): Y[:,len(nm)]=x[e,j] if x.ndim==2 else x[e]; nm.append(name)
    r=lambda x,k:x-shift(x,k); own=len
    for k in(1,3,12,24,72,168): add(f"own_r{k}",r(lc,k))
    r1=np.nan_to_num(r(lc,1)); vol=np.sqrt(roll(r1**2,24)/24); add("own_vol",vol); add("own_volup",vol/np.sqrt(roll(r1**2,168)/168)); add("own_busy",z(np.log(roll(v,3)+1),168,3)); add("own_taker",roll(tb,3)/np.maximum(roll(v,3),1)); add("own_taker24",roll(tb,24)/np.maximum(roll(v,24),1)); add("own_toll",fund); add("own_toll72",pd.DataFrame(fund).rolling(72,min_periods=24).mean().values); add("own_size",np.log(roll(v,168)+1)); add("own_age",np.minimum(np.arange(n)[:,None]-birth[None],24*400))
    m=np.nanmedian(np.where(lv,r(lc,24),np.nan),1); add("own_mkt24",m); add("own_mkt3",np.nanmedian(np.where(lv,r(lc,3),np.nan),1)); b=[str(x) for x in names].index("BTC"); add("own_btc24",r(lc,24)[:,b]); add("own_btc168",r(lc,168)[:,b]); add("own_rel24",r(lc,24)-m[:,None]); add("own_hour",(np.arange(n)+a0)%24)
    tot={}
    for tag,(C,V) in (("up",K["u60"]),("bi",K["b60"]),("us",K["c60"])):
        C,V=np.log(C).astype("float32"),np.nan_to_num(V); C=pd.DataFrame(C).ffill(limit=2).values; Pm=C-lc; fx=np.nanmedian(np.where(lv,Pm,np.nan),1,keepdims=True); usd=V/np.exp(np.nan_to_num(fx,nan=0.)); isl=Pm-fx; V24=roll(usd,24); real=V24>1e5; isl=np.where(real,isl,np.nan); s3=np.log(roll(usd,3)/np.maximum(roll(v,3),1)+1e-4); s24=np.log(V24/np.maximum(roll(v,24),1)+1e-4); w=lambda x:np.where(real,x,np.nan)
        add(tag+"_share3",w(s3)); add(tag+"_share24",w(s24)); add(tag+"_shareZ",w(z(s3,168,3))); add(tag+"_shareZ12",w(z(np.log(roll(usd,12)/np.maximum(roll(v,12),1)+1e-4),168,12))); add(tag+"_busy",w(z(np.log(roll(usd,3)+1e3),168,3))); add(tag+"_prem",isl); ha=pd.DataFrame(isl).rolling(24,min_periods=8).median().shift(1).values; add(tag+"_premdev",isl-ha); add(tag+"_prem3d",isl-pd.DataFrame(isl).rolling(72,min_periods=24).median().shift(1).values); add(tag+"_led1",r(C,1)-r(lc,1)); add(tag+"_led3",r(C,3)-r(lc,3))
        T_=roll(usd,24).sum(1); W_=roll(v,24).sum(1); g=np.log(T_/np.maximum(W_,1)+1e-6); add(tag+"_all_share",g); add(tag+"_all_shareup",g-pd.Series(g).rolling(168,min_periods=72).mean().shift(1).values); x=fx[:,0]; add(tag+"_all_prem3",x-shift(x[:,None],24)[:,0]); tot[tag]=x
    ut=np.load("/home/claude/kr/u60/USDT.npy"); u=np.full(N,np.nan); i=((ut[:,0]-T0)//H).astype(int); g=(i>=0)&(i<N); u[i[g]]=np.log(ut[g,4]); u=pd.Series(u).ffill(limit=6).values[a0:]; add("up_wondollar",tot["up"]-u); add("up_wondollar24",u-shift(u[:,None],24)[:,0])
    for a,ex in enumerate(("up","bi")): d=np.arange(n)[:,None]-door[a][None]; add(ex+"_door",np.where(d>=0,np.minimum(d,24*60),np.nan))
    Y.flush(); return Y,nm,e,j,O,names,a0
def wf(Y,cols,e,y,a0,qs,end,seeds=(1,2),hz=12):
    p=np.full(len(e),np.nan); Yc=Y[:,cols]
    for a,b in zip(qs,qs[1:]+[end]):
        tr=(e<a-hz-1)&np.isfinite(y); te=(e>=a)&(e<b); D=lgb.Dataset(Yc[tr],y[tr],free_raw_data=True); D.construct(); p[te]=0
        for s in seeds: p[te]+=lgb.train({**P,"seed":s},D,250).predict(Yc[te])/len(seeds)
        print("  quarter",a,round(time.time()-T_0),"s",flush=True)
    return p
T_0=time.time(); hr=lambda s,a0:(ts(s)-T0)//H-a0
quarters=lambda a,b,a0:[hr(f"{y}-{m:02d}-01",a0) for y in range(a[0],b[0]+1) for m in(1,4,7,10) if a<=(y,m)<=b]
if __name__=="__main__":
    Y,nm,e,j,O,names,a0=build(); print(Y.shape,len(nm),len(names),round(time.time()-T_0),"s",flush=True); L,_=outcome(e+1,j,1.,O["o"],O["h"],O["l"],O["c"],.05,.05,12); S,_=outcome(e+1,j,-1.,O["o"],O["h"],O["l"],O["c"],.05,.05,12); np.savez("/home/claude/inv/customs.npz",e=e,j=j,L=L,S=S,nm=np.array(nm),names=names,a0=a0); print("saved",round(time.time()-T_0),flush=True)
