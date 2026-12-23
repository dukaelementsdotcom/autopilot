"""the inventions' measurements. Everything for day d uses hours < d*24 only. mkt = middle coin's move each hour."""
import numpy as np, json, os
from lib import *
HERE=os.path.dirname(os.path.abspath(__file__)); W8=json.load(open(HERE+"/weekend_ratio.json"))
SHARE=sorted(s for s,v in W8.items() if v[1] is not None and v[1]<.5)                     # quiet at the weekend = anchored to a real exchange
NOT=set("USDCUSDT BTCDOMUSDT DEFIUSDT FOOTBALLUSDT BLUEBIRDUSDT USDBRLUSDT USDEXUSDT FRAXUSDT BUSDUSDT".split())
def coins(): return sorted(s for s,v in W8.items() if v[1] is not None and v[1]>=.5 and s not in NOT and not s.startswith("HK") and s not in {x+"USDT" for x in "HYUNDAI KODEX200 GIGADEV ZHIPU SAMSUNGEM SONY ZCSH BYD ANTHROPIC XLE POPMART UNITREE MEITUAN EWZ OPENAI MINIMAX KUAISHOU EWJ XIAOMI NAVER HANMI LGELECTRONICS CSOPSAMSUNG2L CSOPSKHYNIX2L".split()})
def zc(x,live):
    x=np.where(live,x,np.nan)
    with np.errstate(all="ignore"): return np.clip((x-np.nanmean(x,1,keepdims=True))/(np.nanstd(x,1,keepdims=True)+1e-12),-3,3)
def prep(X,live,btc):
    c=X["c"]; r=np.full_like(c,np.nan); r[1:]=np.log(c[1:]/c[:-1]); lv=np.repeat(live,D,0)[:len(r)]; r=r[:len(lv)]
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore"); mk=np.nanmedian(np.where(lv,r,np.nan),1)
    mk=np.where(np.isfinite(mk),mk,np.nan_to_num(r[:,btc])); return r,(r-mk[:,None]).astype("float32"),r[:,btc].copy()
def scores(X,live,btc,only=None):
    r,u,b=prep(X,live,btc); nd=len(live); nc=u.shape[1]; S={k:np.full((nd,nc),np.nan) for k in ("hand","lose","feet","listen","bleed","stone","teflon")}
    v=X["v"]; tb=X["tb"]; n=X["n"]; c=X["c"]; fu=X["fund"]
    for d in range(32,nd):
        j=np.flatnonzero(live[d])
        if len(j)<20: continue
        e=d*D; w7=slice(e-168,e); w3=slice(e-72,e); w1=slice(e-24,e); w14=slice(e-336,e); w30=slice(e-720,e)
        U7=np.nan_to_num(u[w7][:,j]); vol=U7.std(0)+1e-9; R7=np.nan_to_num(r[w7][:,j]); V7=np.nan_to_num(v[w7][:,j]); T7=np.nan_to_num(tb[w7][:,j]); B7=np.nan_to_num(b[w7])
        # 2 hidden hand: 3 days of pushing beyond the coin's own habit, that the price did not reward
        fl=lambda s:(2*np.nansum(tb[s][:,j],0)/(np.nansum(v[s][:,j],0)+1)-1)
        push=fl(w3)-fl(w30); ret=np.nansum(u[w3][:,j],0)/(vol*72**.5); zp=(push-push.mean())/(push.std()+1e-12); zr=(ret-ret.mean())/(ret.std()+1e-12); zp=np.clip(zp,-3,3); zr=np.clip(zr,-3,3)
        S["hand"][d,j]=-(zp-np.dot(zp,zr)/(np.dot(zr,zr)+1e-9)*zr)
        # 3 paying to lose: rent beyond the normal 0.03% a day (3 days) x how far the price is on the wrong side of the crowd's 7-day average entry
        rent=np.nansum(fu[w3][:,j],0)-.0009; own=np.log(c[e-1,j]/(np.nansum(V7,0)/(np.nansum(V7/np.where(c[w7][:,j]>0,c[w7][:,j],np.nan),0)+1e-12)))/(vol*168**.5)
        S["lose"][d,j]=np.where((rent>0)&(own<0),-np.sqrt(np.maximum(rent,0)*np.maximum(-own,0)),0)+np.where((rent<0)&(own>0),np.sqrt(np.maximum(-rent,0)*np.maximum(own,0)),0)
        # 4 big feet, small feet: hours with the biggest third of average trade size against the smallest third
        sz=V7/np.maximum(np.nan_to_num(n[w7][:,j]),1); rk=np.argsort(np.argsort(sz,0),0); big=rk>=112; small=rk<56
        f=lambda m:2*(T7*m).sum(0)/((V7*m).sum(0)+1)-1
        S["feet"][d,j]=f(big)-f(small)
        # 5 stops listening: drop of the tie to Bitcoin x the coin's own drift of that day (sign: follow or fade is chosen on the explore years)
        R14=np.nan_to_num(r[w14][:,j]); B14=np.nan_to_num(b[w14]); cr=lambda A,q:((A-A.mean(0))*(q-q.mean())[:,None]).mean(0)/(A.std(0)*q.std()+1e-12)
        c14=cr(R14,B14); c1=cr(R14[-24:],B14[-24:]); be=((R14-R14.mean(0))*(B14-B14.mean())[:,None]).mean(0)/(B14.var()+1e-12)
        own1=(R14[-24:].sum(0)-be*B14[-24:].sum())/(R14.std(0)*24**.5+1e-9); S["listen"][d,j]=np.maximum(c14-c1,0)*own1
        # 6 the bleeder: the 8 biggest hours of the week against the other 160
        o=np.argsort(-np.abs(U7),0)[:8]; bg=np.take_along_axis(U7,o,0).sum(0); S["bleed"][d,j]=-(bg-(U7.sum(0)-bg))/(vol*168**.5)
        # 8 air and stone: 3 days of own move split by how busy the hour was against the same hour of the day over 14 days
        V14=np.nan_to_num(v[w14][:,j]); hab=V14.reshape(14,24,-1).mean(0); q=V14[-72:]/(np.tile(hab,(3,1))+1); rk=np.argsort(np.argsort(q,0),0); U3=U7[-72:]
        S["stone"][d,j]=((U3*(rk>=48)).sum(0)-(U3*(rk<24)).sum(0))/(vol*72**.5)
        # 9 teflon: share of Bitcoin's rises caught minus share of its falls caught
        up=B7>0; S["teflon"][d,j]=R7[up].sum(0)/(B7[up].sum()+1e-9)-R7[~up].sum(0)/(B7[~up].sum()-1e-9)
    return S
