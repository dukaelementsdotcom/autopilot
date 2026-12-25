"""the fever read from Bitget + Upbit only; prices for the result also Bitget's; hourly bars, costs as in the control above"""
import sys; sys.path[:0]=["/home/claude/autopilot/docs_audit/studies/outside_2026-12-25","/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"]; from customs_bg import *; from fever import fever; ex=(.15,.08,48)
def world():
    G=dict(bitget()); a0=int(G["a0"]); n=len(G["c"]); D=dict(names=G["names"],c=np.zeros((a0+n,len(G["names"])),"float32")); C,V=krw(D,"/home/claude/kr/u60/"); C,V=C[a0:],V[a0:]; lc=np.log(G["c"]); v=np.nan_to_num(G["v"]); v7=roll(v,168)/7; Pm=np.log(C)-lc; big=v7>=np.nanpercentile(np.where(v7>0,v7,np.nan),50,axis=1,keepdims=True); fx=np.nanmedian(np.where(big,Pm,np.nan),1,keepdims=True); usd=np.nan_to_num(V/np.exp(fx)); return G,a0,v,v7,usd,np.isfinite(C).sum(0)>200
if __name__=="__main__":
    G,a0,v,v7,usd,kor=world(); X=load(); full={str(s):i for i,s in enumerate(X["names"])}; cut=(ts("2025-01-01")-T0)//H-a0; ix=np.array([full[str(s)] for s in G["binance"]]); m=min(len(v),N-a0); vb=X["v"][a0:a0+m][:,ix]; lb=X["live"][a0:a0+m][:,ix]
    q=lb[:cut]&(v[:cut]>0); ra=roll(np.nan_to_num(vb),168)[:cut]/np.maximum(roll(v,168)[:cut],1); R=float(np.nanmedian(ra[q])); print("Binance trades",round(R,1),"times Bitget (middle, before 2025); 2025-26",round(float(np.nanmedian((roll(np.nan_to_num(vb),168)[cut:m]/np.maximum(roll(v,168)[cut:m],1))[lb[cut:m]])),1)); sB=roll(usd,3)[:m]/np.maximum(roll(np.nan_to_num(vb),3),1)
    b=[str(s) for s in G["names"]].index("BTC"); o=G["o"]; rng=np.random.default_rng(2); I_={k:np.nan_to_num(G[k],nan=0.).astype("float32") for k in "ohlc"}
    onB,zB,_=fever({"v":np.nan_to_num(vb),"live":lb},usd[:m],3,2.5,99.,.15)
    for lvl,minv in ((.15*R,2e7/R),(.15*R,1e6),(.30,3e6),(.15*R,3e6)):
        lv=(v7>=minv)&np.isfinite(G["c"])&kor[None]; lv&=np.cumsum(np.isfinite(G["c"]),0)>=360; on,z_,s_=fever({"v":v,"live":lv},usd,3,2.5,99.,lvl); on[:,b]=False; i,j=np.nonzero(on); w=(i>400)&(i<len(o)-60); i,j=i[w],j[w]
        near=np.zeros(m,int); hit=np.mean([onB[max(0,a-3):a+4,c].any() for a,c in zip(i,j) if a<m-4]); print(f"\n== share >= {100*lvl:.0f}% of Bitget, coins >= ${minv/1e6:.1f}m a day on Bitget: {len(i)} fevers; {100*hit:.0f}% also seen on Binance's volumes")
        def one(a,c):
            x=run(np.array([a]),np.array([c]),np.array([-1.]),I_["o"],I_["h"],I_["l"],I_["c"],*ex,1)
            if not x: return np.nan
            k=min(a+1+int(x[0][4]),len(o)-1); return (x[0][3]-.0032+o[k,b]/o[a+1,b]-1-.001)/2
        me=[];ot=[];free={}
        keep=[]
        for a,c in zip(i,j):
            if a<free.get(c,0): continue
            free[c]=a+24; J=np.flatnonzero(lv[a]); J=J[(J!=c)&(J!=b)]
            if len(J)<8: continue
            me.append(one(a,c)); ot.append(np.nanmean([one(a,k) for k in rng.choice(J,min(10,len(J)),replace=False)])); keep.append(a)
        me,ot,keep=np.array(me),np.array(ot),np.array(keep)
        for nm,qq in(("before 2025",keep<cut),("2025-26",keep>=cut)):
            g=qq&np.isfinite(me)&np.isfinite(ot); d=(me-ot)[g]; t=keep[g]+a0; f=lambda x:(lambda s:s.mean()/s.std()*len(s)**.5)(pd.Series(x).groupby(t//168).sum()); print(f"  {nm:12s} n {g.sum():5d} on {len(np.unique(t//24)):4d} days | fever against Bitcoin {100*me[g].mean():+.3f}% (t {f(me[g]):+.2f}) | others {100*ot[g].mean():+.3f}% | adds {100*d.mean():+.3f}% (t {f(d):+.2f})",flush=True)
