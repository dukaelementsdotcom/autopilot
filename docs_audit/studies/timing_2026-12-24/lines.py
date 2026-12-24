"""the snap back at the outer breath lines: strict view. explore years"""
from breath2 import *
@njit
def touch(o,h,l,c,lv,med,lo,SB,mult):
    """first bar of a session that reaches the line (open -/+ mult x expected breath). returns: entry bar (next open), coin, side, line price, bar index of the touch"""
    out=[(0,0,0,0.,0)]; N,J=c.shape
    for k in range(J):
        for d in range(N//288):
            for s in range(4):
                a=d*288+SB[s]; b=d*288+SB[s+1]; p=o[a,k]; E=med[a,k]
                if a<lo or not (E>.003) or not p>0 or not lv[a,k]: continue
                for u in range(2):
                    L=p*(1+mult*E) if u==0 else p*(1-mult*E)
                    if L<=0: continue
                    for t in range(a,min(b,N-1)):
                        if h[t,k]>0 and ((u==0 and h[t,k]>=L) or (u==1 and l[t,k]<=L)): out.append((t+1,k,-1 if u==0 else 1,L,t)); break
    return out[1:]
@njit
def play2(e,j,s,px,o,h,l,c,T,S,lim,cin):
    """like play(), entry price given (px); the first bar after entry counts from bar e on"""
    n=len(e); r=np.full(n,np.nan); b=np.zeros(n,np.int64); w=np.zeros(n,np.int64); mae=np.zeros(n)
    for q in range(n):
        a=e[q]; k=j[q]; p=px[q]
        if not p>0 or a+lim>=len(o): continue
        tp=p*(1+s[q]*T); sl=p*(1-s[q]*S); d=0
        for t in range(a,a+lim):
            hi=h[t,k]; lo=l[t,k]
            if not hi>0: continue
            mae[q]=max(mae[q],(1-lo/p) if s[q]>0 else (hi/p-1))
            if (s[q]>0 and lo<=sl) or (s[q]<0 and hi>=sl): r[q]=-S-cin-.0007; w[q]=-1; d=1
            elif (s[q]>0 and hi>=tp*1.0001) or (s[q]<0 and lo<=tp*.9999): r[q]=T-cin-.0002; w[q]=1; d=1
            if d: b[q]=t-a+1; break
        if not d:
            x=c[a+lim-1,k]
            if x>0: r[q]=s[q]*(x/p-1)-cin-.0007; b[q]=lim
    return r,b,w,mae
def dayt(x,e):
    ok=np.isfinite(x); x=x[ok]; d=e[ok]//288; u,i=np.unique(d,return_inverse=True); m=np.bincount(i,x)/np.bincount(i); return len(u),m.mean(),m.mean()/m.std(ddof=1)*len(m)**.5,np.median(m)
def full(nm,e,j,s,px,X,T,S,lim,cin,Y=(2023,2024)):
    r,b,w,mae=play2(e,j,s,px,X["o"],X["h"],X["l"],X["c"],T,S,lim,cin); a=tw(r,e); d=dayt(r,e); y=[round(100*np.nanmean(r[(e>=idx(v,1))&(e<idx(v+1,1))]),2) for v in Y]
    print(f"{nm:44s} n {a[0]:5d} net {100*a[1]:+.2f}% won {100*a[3]:3.0f}% wk-t {a[2]:+.2f} | days {d[0]:4d} day-mean {100*d[1]:+.2f}% day-median {100*d[3]:+.2f}% day-t {d[2]:+.2f} | held {np.nanmean(b)*5/60:.1f}h | years {y}",flush=True); return r
if __name__=="__main__":
    end=idx(2025,1,1); X=data(end); lo=idx(2023,1,20); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; M=expected(o,h,l,np.array(SS))
    for m in(2.,3.,4.,5.,6.):
        R=touch(o,h,l,c,X["live"],M,lo,np.array(SS),m); e,j,s=uniq([x[:3] for x in R]); L=np.array([x[3] for x in R]); nx=o[e,j]; print(f"== line at {m:g} breaths; next open against the line, in our favour: {100*np.nanmean(s*(L/nx-1)):+.2f}%")
        full("next open, +1.5/-6%, 4 h",e,j,s,nx,X,.015,.06,48,.0007); full("next open, +3/-6%, 4 h",e,j,s,nx,X,.03,.06,48,.0007); full("limit ON the line, +1.5/-6%, 4 h",e-1,j,s,L,X,.015,.06,48,.0002)
        q=s>0; full("  buys only, next open +1.5/-6%",e[q],j[q],s[q],nx[q],X,.015,.06,48,.0007); q=s<0; full("  shorts only, next open +1.5/-6%",e[q],j[q],s[q],nx[q],X,.015,.06,48,.0007)
