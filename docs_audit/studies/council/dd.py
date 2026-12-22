from full import *; import time, pandas as pd
S0=np.load("S0.npy"); P=np.exp(lo_); coins=m["coins"]
lr=np.nan_to_num(np.diff(lo_,axis=1,prepend=np.nan)); bt=pd.Series(lr[btc]); 
bc="beta.npy"
import os
if not os.path.exists(bc):
    vb=bt.ewm(halflife=24*30,min_periods=24*20).var().values; B=np.stack([pd.Series(x).ewm(halflife=24*30,min_periods=24*20).cov(bt).values/vb for x in lr]); np.save(bc,B.astype(np.float32))
B=np.nan_to_num(np.load(bc),nan=1.)
z1_=np.load("out1.npz")
def sim2(sig,a,b,step=8,off=0,smooth=.5,cost=.0006,gross=6.,cap=.06,neutral="beta",stop=None,volp=1.,dd_note=False,agree=None,uni=None,mktcap=None):
    """like full.sim, with a cap per coin (share of the total), beta-neutral halves, and a stop on each leg (hourly high / low, filled at the stop, 0.1% worse)"""
    U=liq if uni is None else uni; kk=np.arange(a+(off-a)%step,min(b,nh)-step-2,step); sm=np.zeros(nc); pos=np.zeros(nc); eq=1.; E=[];TT=[]; n=0; tr=0.; sm_=smooth**(step/24.); ent=np.zeros(nc); H_,L_=HL; stops=0; banned=np.zeros(nc); legs=[]
    for t in kk:
        s=np.where(U[:,t]&np.isfinite(sig[:,t])&np.isfinite(lo_[:,t+1]),sig[:,t],np.nan); g=np.isfinite(s)
        if g.sum()>=10:
            s=np.where(g,s-np.nanmean(s),0.); w=np.where(g,s/np.maximum(vol[:,t],.003)**volp,0)
            for _ in range(4):
                w=np.where(w>0,w/max(w[w>0].sum(),1e-9),np.where(w<0,w/max(-w[w<0].sum(),1e-9),0))*.5
                if cap: w=np.clip(w,-cap,cap)
            if neutral=="beta":
                be=np.clip(B[:,t],.2,3.); l=(w[w>0]*be[w>0]).sum(); h=-(w[w<0]*be[w<0]).sum(); q=(l/max(h,1e-9))**.5; w=np.where(w>0,w/q,w*q); w/=max(np.abs(w).sum(),1e-9)
            sm=sm_*sm+(1-sm_)*w; tgt=sm/max(np.abs(sm).sum(),1e-9)*gross*eq; tgt=np.where((banned>t)&(np.sign(tgt)==np.sign(ent*1.)),0,tgt); d=np.abs(tgt-pos); eq-=d.sum()*cost; tr+=d.sum()/max(eq,1e-9); n+=int((d>.005*gross*eq).sum()); pos=tgt
        legs.append((np.abs(pos)>.005*gross*eq).sum()); p0=P[:,t+1].copy(); base=pos.copy(); e0=eq; alive=np.ones(nc,bool); lock=0.
        for j in range(1,step+1):
            k=t+1+j; p1=P[:,k]; rr=np.where(np.isfinite(p1)&np.isfinite(p0),p1/np.where(p0>0,p0,1)-1,0.)
            if stop:
                sg=np.sign(base); hi,lw=H_[:,k-1],L_[:,k-1]; adv=np.where(sg>0,lw/p0-1,-(hi/p0-1)); hit=alive&(base!=0)&(adv<=-stop[0]) if np.isscalar(stop[0]) else None
                if hit.any(): lock+=(np.abs(base[hit])*-(stop[0]+.001+cost)).sum(); alive&=~hit; stops+=int(hit.sum()); tr+=np.abs(base[hit]).sum()/eq
            fu=(base*alive*(1+rr)*FU[:,k]).sum(); eq=e0+lock+(base*alive*rr).sum()-fu; e0-=fu; E.append(eq); TT.append(k)
            if eq<=.05: return np.array(E),np.array(TT),dict(dead=1)
        pos=base*(1+rr)*alive
    D=(kk[-1]-kk[0])/24; return np.array(E),np.array(TT),dict(chg=n/D,turn=tr/D,stops=stops/D,legs=float(np.mean(legs)))
d_=np.load("matrix.npz"); r_=row; HL=[]
for q in("H","L"): x=d_[q]; HL.append(np.where(r_>=0,x[np.maximum(r_,0)],np.nan))
if __name__=="__main__":
    E,TT,i=sim(S0,a,b,step=12); print("wiped out at",time.strftime("%F %H",time.gmtime((t0+TT[-1]*3600))))
    E,TT,i=sim(S0,a,b,step=8); r=np.diff(np.log(E[23::24])); w=np.argsort(r)[:8]; print("worst days",[(time.strftime("%F",time.gmtime(t0+int(TT[23::24][k+1])*3600)),round(float(np.expm1(r[k])*100))) for k in w])
    for nm,kw in (("8h base capped 12%",dict(neutral=None)),("+beta neutral",dict()),("cap 8%",dict(cap=.04)),("cap 20%",dict(cap=.10)),("beta, stop 4% (Blitz's)",dict(stop=(.04,))),("beta, stop 8%",dict(stop=(.08,))),("beta, stop 12%",dict(stop=(.12,))),("4h steps",dict(step=4)),("12h",dict(step=12)),("24h",dict(step=24)),("harder costs",dict(cost=.00125)),("offset 4h",dict(off=4))):
        E,TT,i=sim2(S0,a,b,**kw); print(f"{nm:26s}",stats(E,TT),{x:round(float(y),2) for x,y in i.items()},flush=True)
