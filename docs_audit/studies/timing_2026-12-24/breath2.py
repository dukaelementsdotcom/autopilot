"""OUT OF BREATH: how far, alone or with the market, and when exactly. explore years only"""
from eng import *
@njit
def over(o,h,l,c,lv,med,lo,SB,mult,wait):
    """a coin has travelled `mult` expected breaths from its session's open. wait = 0: at the touch; wait = w: at the first moment the extreme of the move is w bars old. one event per coin, session and direction. returns entry, coin, fade side, distance in breaths at entry, move % at entry"""
    out=[(0,0,0,0.,0.)]; N,J=c.shape
    for k in range(J):
        for d in range(N//288):
            for s in range(4):
                a=d*288+SB[s]; b=d*288+SB[s+1]; p=o[a,k]; E=med[a,k]
                if a<lo or not (E>.003) or not p>0 or not lv[a,k]: continue
                for u in range(2):
                    best=0.; at=-1; armed=False
                    for t in range(a,min(b+48,N-1)):
                        if not h[t,k]>0: continue
                        x=(h[t,k]/p-1) if u==0 else (1-l[t,k]/p)
                        if t<b and x>best: best=x; at=t
                        if best>=mult*E and not armed and t<b: armed=True
                        if armed and t-at>=wait:
                            now=(c[t,k]/p-1) if u==0 else (1-c[t,k]/p); out.append((t+1,k,-1 if u==0 else 1,best/E,now)); break
    return out[1:]
@njit
def expected(o,h,l,SB):
    """median distance travelled in the last 20 same sessions x square root of how wild the previous session was; written at the session's first bar"""
    N,J=o.shape; M=np.full((N,J),np.nan)
    for k in range(J):
        H=np.full((4,20),np.nan); n=np.zeros(4,np.int64); prev=np.nan
        for d in range(N//288):
            for s in range(4):
                a=d*288+SB[s]; b=d*288+SB[s+1]; p=o[a,k]; x=H[s][np.isfinite(H[s])]; m=np.median(x) if len(x)>=10 else np.nan
                if m==m and prev==prev: M[a,k]=m*np.sqrt(prev)
                r=0.
                for t in range(a,b):
                    if h[t,k]>0 and p>0: r=max(r,h[t,k]/p-1,1-l[t,k]/p)
                prev=min(max(r/m,.3),3.) if m>0 else np.nan
                if r>0: H[s,n[s]%20]=r; n[s]+=1
    return M
def ctx(X,e,j,s):
    """share of the session's move that the middle coin made as well (over the last 2 h), change of open positions over 2 h"""
    c,oi=X["c"],X["oi"]; a=np.maximum(e-25,0); own=c[e-1,j]/c[a,j]-1; mk=np.array([np.nanmedian(c[x-1][X["live"][x-1]]/c[y][X["live"][x-1]]-1) if X["live"][x-1].any() else np.nan for x,y in zip(e,a)]); return mk*-s,own*-s,oi[e-1,j]/oi[a,j]-1
def simple(nm,e,j,s,X,q):
    if q.sum()<60: print(f"{nm:46s} n {q.sum()}"); return
    drift(nm,(e[q],j[q],s[q]),X)
if __name__=="__main__":
    end=idx(2025,1,1); X=data(end); lo=idx(2023,1,20); o,h,l,c=X["o"],X["h"],X["l"],X["c"]; M=expected(o,h,l,np.array(SS)); 
    for w in(0,3):
        for m in(2.,3.,4.,6.):
            r=over(o,h,l,c,X["live"],M,lo,np.array(SS),m,w); e,j,s=uniq([x[:3] for x in r]); drift(f"over {m:g} breaths, "+("at the touch" if w==0 else "extreme 15 min old"),(e,j,s),X)
    r=over(o,h,l,c,X["live"],M,lo,np.array(SS),3.,3); e,j,s=uniq([x[:3] for x in r]); mk,own,doi=ctx(X,e,j,s); print("-- 3 breaths, extreme 15 min old")
    simple("alone (market did < 25% of it)",e,j,s,X,mk<.25*own); simple("half with the market",e,j,s,X,(mk>=.25*own)&(mk<.6*own)); simple("with the market",e,j,s,X,mk>=.6*own)
    for nm,q in(("after a fall (buy)",s>0),("after a rise (short)",s<0)):
        simple(nm,e,j,s,X,q); simple("   positions closed > 3% in 2 h",e,j,s,X,q&(doi<-.03)); simple("   positions opened > 3% in 2 h",e,j,s,X,q&(doi>.03)); simple("   with the market",e,j,s,X,q&(mk>=.6*own)); simple("   alone",e,j,s,X,q&(mk<.25*own))
    for i,nm in enumerate(("ASIA","LONDON","NEW YORK","LATE")): t=(e-4)%288; simple("   session "+nm,e,j,s,X,(t>=SS[i])&(t<SS[i+1]))
