import numpy as np; from combo import *; FU=np.load("FU.npy"); lo_=np.log(np.load("out1.npz")["O"]); Cc=np.load("out1.npz")["C"]
def sim(sig,a,b,step=24,off=0,smooth=.5,cost=.0006,gross=6.,k=None,band=.0,cap=None,tilt=None,volp=1.):
    """account at real size, marked every hour. margin 30% x 20x = 6x gross, cross margin, long and short halves equal (tilt shifts them)"""
    kk=np.arange(a+(off-a)%step,min(b,nh)-step-2,step); sm=np.zeros(nc); pos=np.zeros(nc); eq=1.; E=[];TT=[]; n=0; tr=0.; days=[]; op=0; peak=1.; LS=[]
    P=np.exp(lo_); sm_=smooth**(step/24.)
    for t in kk:
        s=np.where(liq[:,t]&np.isfinite(sig[:,t])&np.isfinite(lo_[:,t+1]),sig[:,t],np.nan); g=np.isfinite(s)
        if g.sum()>=10:
            s=np.where(g,s-np.nanmean(s),0.)
            if k: o=np.argsort(-np.abs(s)); keep=np.zeros(nc,bool); q=np.argsort(-np.where(g,s,-9))[:k]; keep[q]=1; q=np.argsort(np.where(g,s,9))[:k]; keep[q]=1; s=np.where(keep,s,0)
            w=np.where(g,s/np.maximum(vol[:,t],.003)**volp,0); w=np.where(w>0,w/max(w[w>0].sum(),1e-9),np.where(w<0,w/max(-w[w<0].sum(),1e-9),0))*.5
            if cap: w=np.clip(w,-cap,cap)
            sm=sm_*sm+(1-sm_)*w; G=np.abs(sm).sum(); tgt=sm/max(G,1e-9)*gross*eq; mv=np.abs(tgt-pos)>band*gross*eq; mv|=(np.abs(tgt)<1e-4*eq)&(np.abs(pos)>0); new=np.where(mv,tgt,pos); d=np.abs(new-pos); c=d.sum()*cost; eq-=c; tr+=d.sum()/max(eq,1e-9); n+=int((d>.005*gross*eq).sum()); op+=int(((np.abs(pos)<1e-3*eq)&(np.abs(new)>1e-3*eq)).sum()); pos=new
        p0=P[:,t+1]; base=pos.copy(); e0=eq
        for j in range(1,step+1):
            p1=P[:,t+1+j]; rr=np.where(np.isfinite(p1)&np.isfinite(p0),p1/np.where(p0>0,p0,1)-1,0.); fu=(pos*(1+rr)*FU[:,t+1+j]).sum(); eq=e0+(base*rr).sum()-fu; e0-=fu; E.append(eq); TT.append(t+1+j)
            if eq<=.05: E+= [0.]; return np.array(E),np.array(TT+[t]),dict(dead=True)
        pos=base*(1+rr)
    E=np.array(E); D=(kk[-1]-kk[0])/24; TT=np.array(TT); return E,TT,dict(changes=n/D,opens=op/D,turn=tr/D)
def stats(E,TT):
    d=E[23::24]; r=np.diff(np.log(np.r_[1,np.maximum(d,1e-6)])); y=Y[TT[23::24]]; dd=(1-E/np.maximum.accumulate(np.r_[1,E])[1:]).max(); m=np.array([r[i:i+30].sum() for i in range(0,len(r)-29,30)]); w=np.array([r[i:i+7].sum() for i in range(0,len(r)-6,7)]); rg=np.random.default_rng(0); bs=w[rg.integers(0,len(w),(4000,len(w)))].mean(1)
    sr=np.diff(np.r_[1,d])/np.r_[1,d][:-1]
    return f"Sharpe {sr.mean()/sr.std()*365**.5:+.2f} growth/yr x{np.exp(r.mean()*365):.2f} deepest fall {dd*100:.0f}% p(growth<=0) {np.mean(bs<=0):.4f} months + {np.mean(m>0)*100:.0f}% worst month {np.expm1(m.min())*100:.0f}% worst day {sr.min()*100:.0f}% | by year "+" ".join(f"{q}: {np.expm1(r[y==q].sum())*100:+.0f}%" for q in sorted(set(y)))
if __name__=="__main__":
    V=votes_h(); S0=V["trend"]+V["positioning"]; np.save("S0.npy",S0.astype(np.float32))
    for nm,kw in (("size 1x",dict(gross=1.)),("BLITZ SIZE 6x",dict()),("6x harder costs",dict(cost=.00125)),("6x 8h steps",dict(step=8)),("6x 12h steps",dict(step=12)),("6x 5+5 coins",dict(k=5)),("6x 8+8 coins",dict(k=8)),("6x leg cap 12%",dict(cap=.06)),("6x smooth .7",dict(smooth=.7)),("6x smooth .3",dict(smooth=.3)),("6x band .5%",dict(band=.005)),("6x start 08:00",dict(off=8)),("6x start 16:00",dict(off=16)),("4x",dict(gross=4.)),("6x vol^1.5",dict(volp=1.5))):
        E,TT,i=sim(S0,a,b,**kw); print(f"{nm:18s}",stats(E,TT),{x:round(float(y),2) for x,y in i.items()},flush=True)
