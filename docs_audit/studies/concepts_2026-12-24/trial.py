"""usage: trial.py <data> explore|judge ; explore never loads a bar after Dec 31 2024 (the last holds need 24 h: decisions stop on Dec 30)"""
import sys,json; from concepts import *
COST=.0014
def tst(x,w):
    x=np.asarray(x,float); w=np.asarray(w); u=np.unique(w)
    if len(u)<5: return dict(n=len(x))
    s=np.array([x[w==k].sum() for k in u]); return dict(n=len(x),weeks=len(u),mean=round(1e4*x.mean(),1),t=round(float(s.mean()/s.std(ddof=1)*len(s)**.5),2),won=round(100*float((x>0).mean()),1))
def books(F,lo,hi,end,cache=None):
    names=coins(F); D=load(F,names,end); pre(D); O_=np.stack([D[s]["k"][:,O] for s in names],1); E=np.arange(lo,hi,96); R={h:np.full((len(E),len(names)),np.nan) for h in(96,288)}; SS={k:np.full((len(E),len(names)),np.nan) for k in KEYS}; LV=np.zeros((len(E),len(names)),bool)
    for a,e in enumerate(E):
        S,l=score_at(D,names,e); LV[a]=l
        for k in KEYS: SS[k][a]=S[k]
        for h in R:
            if e+1+h<end: R[h][a]=O_[e+1+h]/O_[e+1]-1
    return names,D,E,SS,LV,R
def book(sc,lv,r,k=5,gate=None):
    """per decision: mean of the long leg and of the short leg, before costs"""
    out=np.full((len(sc),2),np.nan)
    for a in range(len(sc)):
        i=np.flatnonzero(lv[a]&np.isfinite(sc[a])&np.isfinite(r[a]))
        if len(i)<15: continue
        o=i[np.argsort(sc[a,i],kind="stable")]; L=o[-k:]; S=o[:k]
        if gate is not None: L=L[gate[a,L]>0]; S=S[gate[a,S]<0]
        out[a]=[r[a,L].mean() if len(L) else np.nan, -r[a,S].mean() if len(S) else np.nan]
        if gate is None: m=r[a,i].mean(); 
    return out
def tribunal(SS,LV,sign,use):
    Z={k:np.array([zx(np.where(l,x*sign.get(k,1),np.nan)) for x,l in zip(SS[k],LV)]) for k in KEYS}; B={"book":("heal","promise"),"crowd":("habit","weight"),"choir":("reason","door")}
    W=[np.nansum([Z[k] for k in v if k in use],0) for v in B.values() if any(k in use for k in v)]; s=np.sum(W,0); g=np.where(np.all([w>0 for w in W],0),1,np.where(np.all([w<0 for w in W],0),-1,0)); return s,g
if __name__=="__main__":
    F=sys.argv[1]; lo,hi,end=idx(2023,1,20),idx(2024,12,30),idx(2025,1,1); names,D,E,SS,LV,R=books(F,lo,hi,end); wk=E//(7*288); yr=np.where(E<idx(2024,1,1),2023,2024)
    np.savez("/home/claude/inv/concepts_explore.npz",E=E,LV=LV,R8=R[96],R24=R[288],**SS); print("coins",len(names),"tradable (first, middle, last decision)",LV[0].sum(),LV[len(LV)//2].sum(),LV[-1].sum(),"decisions",len(E))
    for h in(96,288):
        for k in KEYS:
            b=book(SS[k],LV,R[h]); m=np.nanmean(b,1); q=np.isfinite(m); print(f"{k:8s} hold {h//12:2d}h gross bp",tst(m[q],wk[q]),"| net if this way",round(1e4*(m[q].mean()-COST),1),"other way",round(1e4*(-m[q].mean()-COST),1),"| legs",np.round(1e4*np.nanmean(b,0),1),"| years",[round(1e4*m[q&(yr==y)].mean(),1) for y in(2023,2024)],flush=True)
    ev=standoff(D,names,lo,hi)
    for h in(96,288):
        x=[s*(D[names[j]]["k"][e+1+h,O]/D[names[j]]["k"][e+1,O]-1) for e,j,s in ev if e+1+h<end]; w=[e//2016 for e,j,s in ev if e+1+h<end]; print("standoff hold",h//12,"gross bp",tst(np.nan_to_num(x),w))
