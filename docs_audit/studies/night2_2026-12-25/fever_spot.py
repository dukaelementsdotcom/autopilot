from fever_bg import *
def spot(G,a0):
    n=len(G["c"]); W=np.zeros(G["c"].shape,"float32"); has=np.zeros(W.shape[1],bool); base=lambda s:s[7:] if s.startswith("1000000") else s[4:] if s.startswith("1000") else s
    for q,s in enumerate(map(str,G["names"])):
        f=f"/home/claude/bs/k/{base(s)}.npy"
        if os.path.exists(f): x=np.load(f); i=((x[:,0]-T0)//H).astype(int)-a0; g=(i>=0)&(i<n); W[i[g],q]=x[g,2]; has[q]=True
    return W,has
if __name__=="__main__":
    G,a0,v,v7,usd,kor=world(); W,has=spot(G,a0); X=load(); full={str(s):i for i,s in enumerate(X["names"])}; cut=(ts("2025-01-01")-T0)//H-a0; ix=np.array([full[str(s)] for s in G["binance"]]); m=min(len(v),N-a0); vb=np.nan_to_num(X["v"][a0:a0+m][:,ix]); lb=X["live"][a0:a0+m][:,ix]; onB,zB,_=fever({"v":vb,"live":lb&kor[None]},usd[:m],3,2.5,99.,.15)
    b=[str(s) for s in G["names"]].index("BTC"); o=G["o"]; I_={k:np.nan_to_num(G[k],nan=0.).astype("float32") for k in "ohlc"}
    for tag,w,cols in (("spot only",W,has),("spot + Bitget",W+v,has)):
        q=lb[:cut]&cols[None]&(roll(w,168)[:cut]>0); R=float(np.nanmedian((roll(vb,168)[:cut]/np.maximum(roll(w,168)[:cut],1))[q])); R2=float(np.nanmedian((roll(vb,168)[cut:m]/np.maximum(roll(w,168)[cut:m],1))[lb[cut:m]&cols[None]&(roll(w,168)[cut:m]>0)])); w7=roll(w,168)/7
        for lvl,minv in((.15*R,2e7/R),(.15*R,5e6)):
            lv=(w7>=minv)&np.isfinite(G["c"])&kor[None]&cols[None]; lv&=np.cumsum(np.isfinite(G["c"]),0)>=360; on,z_,s_=fever({"v":w,"live":lv},usd,3,2.5,99.,lvl); on[:,b]=False; i,j=np.nonzero(on); g=(i>400)&(i<len(o)-60); i,j=i[g],j[g]; hit=np.mean([onB[max(0,a-3):a+4,c].any() for a,c in zip(i,j) if a<m-4]); back=np.mean([on[max(0,a-3):a+4,c].any() for a,c in zip(*np.nonzero(onB)) if a>400]); print(f"\n== {tag}: Binance contracts trade {R:.1f} times this before 2025 ({R2:.1f} after); share >= {100*lvl:.0f}%, coins >= ${minv/1e6:.1f}m: {len(i)} fevers, {100*hit:.0f}% also in the original, {100*back:.0f}% of the original found"); rng=np.random.default_rng(2)
            def one(a,c):
                x=run(np.array([a]),np.array([c]),np.array([-1.]),I_["o"],I_["h"],I_["l"],I_["c"],*ex,1)
                if not x: return np.nan
                k=min(a+1+int(x[0][4]),len(o)-1); return (x[0][3]-.0032+o[k,b]/o[a+1,b]-1-.001)/2
            me=[];ot=[];keep=[];free={}
            for a,c in zip(i,j):
                if a<free.get(c,0): continue
                free[c]=a+24; J=np.flatnonzero(lv[a]); J=J[(J!=c)&(J!=b)]
                if len(J)<8: continue
                me.append(one(a,c)); ot.append(np.nanmean([one(a,k) for k in rng.choice(J,min(12,len(J)),replace=False)])); keep.append(a)
            me,ot,keep=map(np.array,(me,ot,keep))
            for nm,qq in(("before 2025",keep<cut),("2025-26",keep>=cut)):
                g=qq&np.isfinite(me)&np.isfinite(ot); d=(me-ot)[g]; t=keep[g]+a0; f=lambda x:(lambda s:s.mean()/s.std()*len(s)**.5)(pd.Series(x).groupby(t//168).sum()); print(f"  {nm:12s} n {g.sum():5d} on {len(np.unique(t//24)):4d} days | fever against Bitcoin {100*me[g].mean():+.3f}% (t {f(me[g]):+.2f}) | others {100*ot[g].mean():+.3f}% | adds {100*d.mean():+.3f}% (t {f(d):+.2f})",flush=True)
