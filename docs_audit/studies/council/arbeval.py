import numpy as np, sys; from voters import *; import sim as S
z=np.load("out1.npz"); O,C,stp=z["O"],z["C"],z["stp"]; d_=np.load("matrix.npz"); Hi,Lo=[np.where(row>=0,d_[q][np.maximum(row,0)],np.nan) for q in("H","L")]; FU=np.load("FU.npy"); Y=np.load("Y.npy")
tr50=np.where(row[btc]>=0,Q[ci["tr50"]][np.maximum(row[btc],0)],255); mid=json.loads(str(Z["meta"]))["info"]["tr50"]["mid"]; pv=np.where(row[btc]>=0,Q[ci["p_vol24"]][np.maximum(row[btc],0)],255)
REG=np.where(tr50>mid,"up","down").astype(object)+np.where((pv<255)&(pv>=.7*254),"-wild","-calm"); hc=S.cap(((t0//H)+np.arange(nh))%24)
def exits(c,k,sd,kind):
    """one trade: signal hour k, filled at the open of k+1. returns gross return, exit hour"""
    e=O[c,k+1]; s=stp[c,k]; T,hold,trail,start,half=kind; hold=int(hc[k]) if hold=="s" else hold; best=0.; st=-s; done=0.; left=1.; sm=s
    for j in range(k+1,min(k+1+hold-(1 if kind[1]=="s" else 0),nh)):
        if not np.isfinite(C[c,j]): return done+left*(sd*(O[c,j]/e-1) if np.isfinite(O[c,j]) else 0.),j
        up=sd*((Hi if sd>0 else Lo)[c,j]/e-1); dn=sd*((Lo if sd>0 else Hi)[c,j]/e-1); hs=dn<=st; ht=T is not None and up>=T
        if hs and ht: return done+left*sd*(O[c,j]/e-1),j
        if hs: return done+left*min(st,sd*(O[c,j]/e-1)) if j>k+1 else done+left*st,j
        if ht:
            if half and left==1.: done+=.5*T; left=.5; T=None; st=max(st,.002)
            else: return done+left*T,j
        best=max(best,up)
        if trail and best>=start: st=max(st,best-trail*sm)
    return done+left*sd*(C[c,j]/e-1),j
KINDS={"Blitz now (+1.125%, session)":(.01125,"s",None,0,False),"+1.125%, 24 h":(.01125,24,None,0,False),"+2%, session":(.02,"s",None,0,False),"+2%, 48 h":(.02,48,None,0,False),"half at +1.125%, rest trails, 24 h":(.01125,24,.5,.01125,True),"trail half a stop after +1%, 24 h":(None,24,.5,.01,False),"trail 1 stop after +1.5%, 48 h":(None,48,1.,.015,False),"+4%, 48 h":(.04,48,None,0,False),"no target, 24 h":(None,24,None,0,False)}
def book(sc,need,lo,hi,kind,slots=1,cache={}):
    """sc [2,coin,hour] value; up to `slots` trades at once, never the same coin twice"""
    tr=[];open_=[]
    order=np.where(np.isfinite(sc),sc,-9)
    for k in range(lo,min(hi,nh-60)):
        open_=[x for x in open_ if x[1]>=k]
        while len(open_)<slots:
            v=order[:,:,k].copy()
            for x in open_: v[:,x[0]]=-9
            i=int(v.argmax()); s,c=divmod(i,nc)
            if v[s,c]<=need or not np.isfinite(O[c,k+1]) or not np.isfinite(stp[c,k]): break
            key=(c,k,s,kind)
            if key not in cache: cache[key]=exits(c,k,1 if s==0 else -1,KINDS[kind])
            r,j=cache[key]; tr.append((k,c,s,r,j)); open_.append((c,j))
    return np.array(tr) if tr else np.zeros((0,5))
def rep(tr,lo,hi,slots,cost,lab="",seed=0):
    if len(tr)<5: return f"{lab:34s} {len(tr)} trades"
    r=tr[:,3]-cost; o=np.argsort(tr[:,4]); eq=1.;pk=1.;dd=0.
    for q in r[o]: eq*=max(1+6./slots*q,.01); pk=max(pk,eq); dd=max(dd,1-eq/pk)
    days=(min(hi,nh)-lo)/24; w=((t0//H+tr[:,0])//168).astype(int); u,i=np.unique(w,return_inverse=True); s=np.bincount(i,r); n=np.bincount(i); g=np.random.default_rng(seed).integers(0,len(u),(4000,len(u))); b=s[g].sum(1)/n[g].sum(1)
    return f"{lab:34s} n {len(r):5d} {len(r)/days:4.1f}/day long {np.mean(tr[:,2]==0)*100:3.0f}% win {np.mean(r>0)*100:3.0f}% avg {r.mean()*100:+.3f}% p {np.mean(b<=0):.3f} account x{eq:.2g} fall {dd*100:.0f}%"
