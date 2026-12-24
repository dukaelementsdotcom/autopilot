"""who else is out of breath? the number of coins already past the line decides. explore years. All entries at the NEXT open (no use of the touch bar)"""
from lines import *
def crowd(X,M,lo):
    """distance from the session open in expected breaths, signed, of every coin at every bar (close)"""
    c,o=X["c"],X["o"]; N=len(c); D=np.full(c.shape,np.nan,"float32")
    for d in range(lo//288,N//288):
        for s in range(4):
            a,b=d*288+SS[s],d*288+SS[s+1]; D[a:b]=(c[a:b]/o[a]-1)/M[a]
    D[~X["live"]]=np.nan; return D
def cap(e,j,s,n):
    """in order of time, at most n entries a day (ties: as they come)"""
    o=np.lexsort((j,e)); cnt={}; keep=np.zeros(len(e),bool)
    for q in o:
        k=e[q]//288; cnt[k]=cnt.get(k,0)+1
        if cnt[k]<=n: keep[q]=True
    return keep
if __name__=="__main__":
    end=idx(2025,1,1); X=data(end); lo=idx(2023,1,20); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; M=expected(o,h,l,np.array(SS)); D=crowd(X,M,lo); nv=np.maximum(np.isfinite(D).sum(1),1)
    for m in(2.,3.,4.):
        R=touch(o,h,l,c,X["live"],M,lo,np.array(SS),m); e,j,s=uniq([x[:3] for x in R]); nx=o[e,j]; sh=np.where(s>0,(D[e-1]<=-1.5).sum(1),(D[e-1]>=1.5).sum(1))/nv[e-1]
        for sd,nm in((1,"BUY"),(-1,"SHORT")):
            print(f"== {nm} at {m:g} breaths, by share of all coins already past 1.5 breaths the same way")
            for a,b in((0,.06),(.06,.2),(.2,.5),(.5,.8),(.8,1.01)):
                q=(s==sd)&(sh>=a)&(sh<b)
                if q.sum()>80: full(f"   {100*a:.0f}-{100*b:.0f}% of coins",e[q],j[q],s[q],nx[q],X,.015,.06,48,.0007)
    print("== tradeable: first n a day, any crowd")
    for m in(2.,3.):
        R=touch(o,h,l,c,X["live"],M,lo,np.array(SS),m); e,j,s=uniq([x[:3] for x in R]); nx=o[e,j]
        for sd,nm in((1,"BUY"),(-1,"SHORT")):
            q0=s==sd
            for n in(1,3): q=np.zeros(len(e),bool); i=np.flatnonzero(q0); q[i]=cap(e[i],j[i],s[i],n); full(f"   {nm} {m:g} breaths, first {n} a day",e[q],j[q],s[q],nx[q],X,.015,.06,48,.0007)
