from cond_wf import *
@njit
def playT(e,j,s,o,h,l,c,T,S,lim):
    """like play(), own target and stop for every trade; entry = open of bar e"""
    n=len(e); r=np.full(n,np.nan); b=np.zeros(n,np.int64)
    for q in range(n):
        a=e[q]; k=j[q]
        if a+lim>=len(o): continue
        p=o[a,k]
        if not p>0 or not T[q]>0: continue
        tp=p*(1+s*T[q]); sl=p*(1-s*S[q]); d=0
        for t in range(a,a+lim):
            hi=h[t,k]; lo=l[t,k]
            if not hi>0: continue
            if (s>0 and lo<=sl) or (s<0 and hi>=sl): r[q]=-S[q]-.0014; d=1
            elif (s>0 and hi>=tp*1.0001) or (s<0 and lo<=tp*.9999): r[q]=T[q]-.0009; d=1
            if d: b[q]=t-a+1; break
        if not d:
            x=c[a+lim-1,k]
            if x>0: r[q]=s*(x/p-1)-.0014; b[q]=lim
    return r,b
def ruler(Y,nm): return np.clip(.8*Y[:,nm.index("vol")]*Y[:,nm.index("volup")]*96**.5,.01,.06).astype("float64")
def rank(p,e,days=30):
    """|score| as its place among the last `days` days, sign kept"""
    d=e//288; o=np.argsort(e,kind="stable"); ab=np.abs(p); out=np.full(len(p),np.nan); u=np.unique(d); st=np.searchsorted(d,np.arange(u.max()+2))
    for x in u:
        v=ab[st[max(x-days,0)]:st[x]]; v=np.sort(v[np.isfinite(v)])
        if len(v)>5000: s=slice(st[x],st[x+1]); out[s]=np.sign(p[s])*np.searchsorted(v,ab[s])/len(v)
    return np.where(np.isfinite(p),out,np.nan)
def deadline(p,e,j,start,end,shift=288,look=30,q=50,gap=96):
    """one pick per shift; returns row numbers"""
    S=shift//6; g0=(start//288-look-1)*288; n=(end-g0)//6; best=np.full(n,np.nan); arg=np.full(n,-1); ok=np.flatnonzero(np.isfinite(p)&(e>=g0)&(e<end)); ok=ok[np.argsort(np.abs(p[ok]),kind="stable")]; b=(e[ok]-g0)//6; best[b]=np.abs(p[ok]); arg[b]=ok
    D=np.nan_to_num(best,nan=-1).reshape(-1,S); rest=np.maximum.accumulate(D[:,::-1],1)[:,::-1]; per=288//shift; out=[]; last={}
    for r in range(look*per+per,len(D)):
        a=g0+r*shift
        if a<start: continue
        hist=rest[r-look*per:r]; hist=hist[(r-np.arange(r-look*per,r))%per==0] if per>1 else hist
        for i in range(S):
            if D[r,i]<=0: continue
            later=np.percentile(hist[:,i+1],q) if i+1<S else -1
            if D[r,i]>=later: out.append(arg[r*S+i]); break
    return np.array(out)
def show(tag,ix,p,e,j,L,S,hl,hs,YR):
    sd=np.sign(p[ix]); r=np.where(sd>0,L[ix],S[ix]); hh=np.where(sd>0,hl[ix],hs[ix]); q=np.isfinite(r); t=np.c_[e[ix],j[ix],sd,r,hh][q]; rep(tag,t,YR); return t
def acct(t,L=10,mx=1):
    eq=pk=500.;dd=0;busy=[]
    for a,_,_,r,h in t[np.argsort(t[:,0])]:
        busy=[x for x in busy if x>a]
        if len(busy)>=mx: continue
        busy.append(a+h); eq*=max(1+.3*L*r,0); pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return f"$500 -> ${eq:,.0f}, fell {100*dd:.0f}%"
def results(X,Y,nm,e,j,T,S):
    o,h,l,c=X["o"],X["h"],X["l"],X["c"]; L,hl=playT(e+1,j,1.,o,h,l,c,T,S,96); s,hs=playT(e+1,j,-1.,o,h,l,c,T,S,96); return L,s,hl,hs
if __name__=="__main__":
    z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j,nm=z["Y"],z["e"],z["j"],[str(x) for x in z["nm"]]; end=idx(2025,1,1); X=data(end); st=idx(2024,1,1); old=np.load("/home/claude/inv/cond_wf24.npz")["p"]; T=ruler(Y,nm); print("ruler",np.percentile(T,(5,25,50,75,95)).round(4)); Q=qstart((2023,10),(2024,10)); c3=np.full(len(e),.03)
    R=results(X,Y,nm,e,j,c3,c3)
    for sh in(288,96):
        ix=deadline(old,e,j,st,end,sh); t=show(f"old score +3/-3, shift {sh//12}h",ix,old,e,j,*R,(2024,)); print("     ",acct(t))
    for f,m in(("a stop 1",1.),("b stop 2",2.)):
        R=results(X,Y,nm,e,j,T,T*m); y=(R[0]-R[1])/T; p=wf(Y,e,y,Q,end,seeds=(1,2)); np.save(f"/home/claude/inv/daily24_{f[0]}.npy",p); mix=rank(p,e)+rank(old,e)
        for n,pp in(("new",p),("new x size",p*T),("mix",mix),("old score",old)):
            for sh in(288,96): ix=deadline(pp,e,j,st,end,sh); t=show(f"{f} {n}, shift {sh//12}h",ix,pp,e,j,*R,(2024,)); print("     ",acct(t),"avg target",round(100*T[ix].mean(),2))
