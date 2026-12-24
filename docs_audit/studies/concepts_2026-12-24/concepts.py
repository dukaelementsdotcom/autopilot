"""the eight concepts. grid = 5 minutes from T0 (2022-12-01). Every value at decision index e uses bars < e only."""
import numpy as np, os, calendar, time, warnings; warnings.simplefilter("ignore")
T0=calendar.timegm((2022,12,1,0,0,0)); DAY=288; idx=lambda y,m,d=1:(calendar.timegm((y,m,d,0,0,0))-T0)//300
O,Hh,Lw,C_,V,TB,CNT=range(7); OI,CTOP,PTOP,CALL,TKR=range(5)
KEYS=("heal","promise","habit","weight","reason","door")
def coins(F): return sorted(f[:-4] for f in os.listdir(F+"/bd") if f.endswith(".npy") and os.path.exists(F+"/k5/"+f) and os.path.exists(F+"/me/"+f))
def ff(x,lim=24):
    """last known value, at most `lim` bars old"""
    x=np.asarray(x,float); n=np.arange(len(x)); ok=np.isfinite(x)&(x>0); i=np.where(ok,n,-10**9); i=np.maximum.accumulate(i); return np.where(n-i<=lim,x[np.maximum(i,0)],np.nan)
def load(F,names,end):
    D={}
    for s in names:
        k=np.load(f"{F}/k5/{s}.npy",mmap_mode="r")[:end].astype(float); m=np.load(f"{F}/me/{s}.npy",mmap_mode="r")[:end]; b=np.load(f"{F}/bd/{s}.npy",mmap_mode="r")[:end]
        D[s]=dict(k=k,c=ff(k[:,C_],3),v=np.nan_to_num(k[:,V]),oi=ff(m[:,OI]),ct=ff(m[:,CTOP]),pt=ff(m[:,PTOP]),ca=ff(m[:,CALL]),b=np.stack([ff(b[:,j],6) for j in range(10)],1).astype("float32"))
    return D
def cumdepth(bk,side,x):
    """coins waiting within x% of the price (x = array of %), straight line between the measured 0,1,2,3,4,5%"""
    cols=(4,3,2,1,0) if side=="bid" else (5,6,7,8,9); Q=np.concatenate([np.zeros((len(bk),1)),np.maximum.accumulate(bk[:,cols],1)],1); x=np.clip(np.nan_to_num(x),0,5); i=np.minimum(x.astype(int),4); a=np.take_along_axis(Q,i[:,None],1)[:,0]; b=np.take_along_axis(Q,i[:,None]+1,1)[:,0]; return a+(b-a)*(x-i)
def pre(D):
    for s,d in D.items():
        lc=np.log(d["c"]); d["lc"]=lc; n=len(lc); r3=np.full(n,np.nan); r3[3:]=lc[3:]-lc[:-3]; d["r3"]=r3; r12=np.full(n,np.nan); r12[12:]=lc[12:]-lc[:-12]; d["r12"]=r12
        # kept promises, at every full hour h (index = first bar after it): what is there now against what was promised one hour ago at the same prices
        h=np.arange(12,n,12); now=d["b"][h-1]; old=d["b"][np.maximum(h-13,0)]; x=(np.exp(r12[h-1])-1)*100; dn=(x<=-.4)&(x>=-3); up=(x>=.4)&(x<=3); p=np.full(len(h),np.nan)
        exb=cumdepth(old,"bid",np.abs(x)+1)-cumdepth(old,"bid",np.abs(x)); exa=cumdepth(old,"ask",np.abs(x)+1)-cumdepth(old,"ask",np.abs(x)); q=np.log(now[:,4]/exb); p=np.where(dn,q,np.nan); d["pb"]=p; d["pa"]=np.where(up,np.log(now[:,5]/exa),np.nan); d["ph"]=h
        # hourly series
        d["hl"]=np.log(np.where(d["ca"]>0,d["ca"],np.nan))
        with np.errstate(all="ignore"): d["w"]=np.log(d["pt"]/d["ct"])
        d["cv"]=np.cumsum(np.r_[0,d["v"]])
def zx(x):
    m=np.nanmean(x); s=np.nanstd(x); return np.clip((x-m)/(s+1e-12),-3,3)
def score_at(D,names,e):
    """{concept: raw score per coin} at decision index e, plus who may be traded"""
    n=len(names); S={k:np.full(n,np.nan) for k in KEYS}; live=np.zeros(n,bool); hr=np.full((336,n),np.nan)
    for j,s in enumerate(names):
        d=D[s]; lc=d["lc"]
        if not np.isfinite(lc[e-1]) or not np.isfinite(lc[e-8*DAY]): continue
        live[j]=(d["cv"][e]-d["cv"][e-7*DAY])/7>=2e7; g=lc[e-1-12*np.arange(336,-1,-1)] if e>4100 else None
        if g is not None: hr[:,j]=np.diff(g)
        # 1 healing
        r=d["r3"][e-7*DAY:e]; sg=np.nanstd(r); w=np.arange(e-DAY,e-6); rr=d["r3"][w]; b=d["b"]; dn=w[rr<=-1.5*sg]; up=w[rr>=1.5*sg]
        if len(dn)>=2 and len(up)>=2: S["heal"][j]=np.nanmean(np.log(b[dn+6,4]/b[dn-3,4]))-np.nanmean(np.log(b[up+6,5]/b[up-3,5]))
        # 2 kept promises
        a=e//12-1; pb=d["pb"][a-48:a]; pa=d["pa"][a-48:a]
        if np.isfinite(pb).sum()>=2 and np.isfinite(pa).sum()>=2: S["promise"][j]=np.nanmean(pb)-np.nanmean(pa)
        # 3 habit break: hourly habit over the 7 days before, surprise over the last 24 h
        t=e-1-12*np.arange(192,-1,-1); L=np.diff(d["hl"][t]); R=np.diff(lc[t]); ok=np.isfinite(L)&np.isfinite(R); A=ok.copy(); A[-24:]=False
        if A.sum()>=120 and ok[-24:].sum()>=20:
            be=(L[A]*R[A]).sum()/(R[A]**2).sum(); u=L-be*R; S["habit"][j]=-np.nansum(np.where(ok,u,0)[-24:])/(np.std(u[A])*24**.5+1e-12)
        # 4 weight per head
        q=d["w"][e-1-DAY*np.arange(8)]; 
        if np.isfinite(q).all(): S["weight"][j]=(q[0]-q[1])/(np.std(np.diff(q))+1e-6)
        # 6 exit door
        o=d["oi"][e-3*DAY:e]; p=np.exp(lc[e-3*DAY:e]); do=np.diff(o); add=np.where(np.isfinite(do)&(do>0),do,0); hist=np.arange(e-14*DAY,e,72); hist=hist[hist>0]
        nar=np.log(d["oi"][hist]/(b[hist,3]+b[hist,6])); now=np.log(d["oi"][e-12:e]/(b[e-12:e,3]+b[e-12:e,6]))
        if add.sum()>0 and np.isfinite(nar).sum()>30 and np.isfinite(now).any():
            ent=np.nansum(add*p[1:])/add.sum(); vol=np.nanstd(d["r12"][e-7*DAY:e])*24**.5; S["door"][j]=np.clip((lc[e-1]-np.log(ent))/vol,-3,3)*max(0,(np.nanmean(now)-np.nanmean(nar))/(np.nanstd(nar)+1e-9))
    # 5 no reason
    if e>4100:
        ok=np.isfinite(hr).all(0)&live; J=np.flatnonzero(ok)
        if len(J)>=12:
            X=hr[:,J]; Z=(X-X.mean(0))/(X.std(0)+1e-12); cr=Z.T@Z/336; np.fill_diagonal(cr,-9); 
            dev=np.empty(len(J)); rs=np.empty(len(J))
            for a,j in enumerate(J):
                f=np.argsort(-cr[a])[:6]; ch=X[:,f].mean(1); be=(X[:,a]*ch).mean()/(ch**2).mean(); u=X[:,a]-be*ch; dev[a]=u[-8:].sum()/(u[:-8].std()*8**.5+1e-12)
                d=D[names[j]]; v8=d["cv"][e]-d["cv"][e-96]; hb=np.array([d["cv"][e-DAY*k]-d["cv"][e-96-DAY*k] for k in range(1,8)]); o=d["oi"]; do=abs(np.log(o[e-1]/o[e-97])); hd=np.array([abs(np.log(o[e-1-DAY*k]/o[e-97-DAY*k])) for k in range(1,8)]); rs[a]=np.log((v8+1)/(hb.mean()+1))+ (do/(np.nanmean(hd)+1e-6) if np.isfinite(do) else np.nan)*.5
            q=np.argsort(np.argsort(np.nan_to_num(rs,nan=np.nanmedian(rs))))/(len(J)-1); S["reason"][J]=dev*(2*q-1)
    return S,live
def standoff(D,names,lo,hi):
    """7: events [index, coin, side]"""
    E=[]
    for j,s in enumerate(names):
        d=D[s]; lc=d["lc"]; oi=np.log(d["oi"]); last=-999
        H_=np.arange(max(lo,31*DAY),hi,12)
        doi=lambda e:oi[e-1]-oi[e-145]
        hist=np.full(len(lc)//12+1,np.nan); rg=hist.copy(); k=d["k"]
        for q in range(13,len(hist)):
            e=q*12
            if e<=len(lc): hist[q]=doi(e); w=lc[e-144:e]; rg[q]=(np.nanmax(w)-np.nanmin(w)) if np.isfinite(w).any() else np.nan
        for e in H_:
            q=e//12-1                                                                      # the loading is measured before the hour that breaks out
            if e-last<DAY or not np.isfinite(hist[q]) or (d["cv"][e]-d["cv"][e-7*DAY])/7<2e7: continue
            h=hist[q-720:q:6]; g=rg[q-720:q:6]
            if hist[q]<np.nanpercentile(h,90) or rg[q]>np.nanpercentile(g,30): continue
            r=lc[e-1]-lc[e-13]; sg=np.nanstd(d["r12"][e-7*DAY:e-12:12])
            if abs(r)>=1.5*sg: E.append((e,j,int(np.sign(r)))); last=e
    return E
