"""opened once: 2025-01-01 to 2026-12-22. usage: judge.py <data>"""
import sys,json; from combo import *; from scipy.stats import t as Tt
def patient(sc,lv,k=5,out=12):
    T,J=sc.shape; H=np.zeros((T,J)); cur={1:[],-1:[]}
    for a in range(T):
        i=np.flatnonzero(lv[a]&np.isfinite(sc[a]))
        if len(i)<2*out: H[a]=H[a-1] if a else 0; continue
        o=i[np.argsort(sc[a,i],kind="stable")]
        for sd,rk in((1,o[::-1]),(-1,o)):
            keep=[c for c in cur[sd] if c in set(rk[:out])]; cur[sd]=(keep+[c for c in rk[:k] if c not in keep])[:k]; H[a,cur[sd]]=sd*.5/k
    return H
def pay(H,r8,cost=COST):
    g=(H*np.nan_to_num(r8)).sum(1); tn=np.abs(np.diff(np.vstack([np.zeros(H.shape[1]),H]),axis=0)).sum(1); return g-tn*cost/2,g,tn,H
def narrow(D,names,E):
    N=np.full((len(E),len(names)),np.nan); M=N.copy()
    for j,s in enumerate(names):
        d=D[s]; b=d["b"]; ex=np.log(d["oi"]/(b[:,3]+b[:,6])); lc=d["lc"]
        for a,e in enumerate(E):
            q=ex[np.arange(e-4032,e,72)]; now=ex[e-12:e]
            if np.isfinite(q).sum()>30 and np.isfinite(now).any(): N[a,j]=(np.nanmean(now)-np.nanmean(q))/(np.nanstd(q)+1e-9)
            M[a,j]=(lc[e-1]-lc[e-865])/(np.nanstd(d["r12"][e-2016:e])*24**.5*3**.5)
    return N,M
if __name__=="__main__":
    F=sys.argv[1]; lo,hi,end=idx(2025,1,1),idx(2026,12,22),idx(2026,12,24); names,D,E,SS,LV,R=books(F,lo,hi,end); N,M=narrow(D,names,E); np.savez("/home/claude/inv/concepts_judge.npz",E=E,LV=LV,R8=R[96],N=N,M=M,**SS)
    z=lambda x:np.array([np.nan_to_num(zx(np.where(l,v,np.nan))) for v,l in zip(x,LV)]); w=lambda x:np.where(LV,x,np.nan); r=R[96]; wk=E//2016; yr=np.where(E<idx(2026,1,1),2025,2026); Y=(2025,2026)
    A=patient(w(SS["door"]),LV); B=patient(w((z(SS["habit"])+z(SS["weight"])+z(SS["reason"]))*np.maximum(np.clip(N,-3,3),0)),LV); O={}
    for nm,H in(("EXIT DOOR",A),("WITNESSES IN THE DOORWAY",B),("HALF AND HALF",(A+B)/2)):
        x=pay(H,r); show(nm,x,wk,yr,Y); s=np.array([x[0][wk==u].sum() for u in np.unique(wk)]); O[nm]=[float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),float(x[0][yr==2026].mean())]
        l=np.nan_to_num(r)*H; print("      long leg / short leg a year, before costs",round(float((l*(H>0)).sum(1).mean()*109500),1),round(float((l*(H<0)).sum(1).mean()*109500),1))
    print("-- comparison only"); show("plain 3-day momentum",pay(patient(w(M),LV),r),wk,yr,Y); L=SS["door"]; show("gross check: door 24h",held(w(L),LV,r,5,3),wk,yr,Y)
    for k in KEYS: show("   "+k+" 24h",held(w(SS[k]),LV,r,5,3),wk,yr,Y)
    p=0
    for i,k in enumerate(sorted(O,key=lambda k:O[k][0])): p=max(p,min(1,O[k][0]*(3-i))); print(k,"p",round(O[k][0],4),"Holm",round(p,4),"PASS" if p<=.05 and O[k][1]>0 else "fail")
