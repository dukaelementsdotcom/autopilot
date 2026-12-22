from ex6 import *
def judge(sig,lo,hi,cost=.0006,gross=6.,step=24,uni=None):
    R_=[];I=[];F_=[];dead=0
    for off in range(0,24,4):
        E,TT,i=sim2(sig,lo,hi,step=step,off=off%step,cap=.04,uni=uni,cost=cost,gross=gross); dead+=i.get("dead",0); s=pd.Series(E,index=TT); s=s[~s.index.duplicated()].reindex(np.arange(lo+26,TT[-1]+1)).ffill().bfill(); d=s.values[::24]; R_.append(np.diff(d)/d[:-1]); F_.append((1-E/np.maximum.accumulate(E)).max()); I.append(i.get("chg",0))
    n=min(map(len,R_)); r=np.mean([x[:n] for x in R_],0); l=np.log1p(np.maximum(r,-.99)); w=np.array([l[i:i+7].sum() for i in range(0,n-6,7)]); rg=np.random.default_rng(0); p=np.mean(w[rg.integers(0,len(w),(10000,len(w)))].mean(1)<=0); eq=np.cumprod(1+r); y=Y[lo+26+24*np.arange(1,n+1)]
    m=np.array([l[i:i+30].sum() for i in range(0,n-29,30)])
    return f"Sharpe {r.mean()/r.std()*365**.5:+.2f} growth x{np.exp(l.mean()*365):.2f}/yr p {p:.4f} | "+" ".join(f"{q}: {np.expm1(l[y==q].sum())*100:+.0f}%" for q in sorted(set(y)))+f" | averaged account fall {(1-eq/np.maximum.accumulate(eq)).max()*100:.0f}%, single starts median {np.median(F_)*100:.0f}% worst {max(F_)*100:.0f}% wiped {dead} | months + {np.mean(m>0)*100:.0f}% typical {np.expm1(np.median(m))*100:+.0f}% worst {np.expm1(m.min())*100:.0f}% | changes/day {np.mean(I):.0f}"
if __name__=="__main__":
    import sys; w=wild[(.25,.12)]; A,B_=(kof("2025-01-01"),nh) if sys.argv[-1]=="JUDGE" else (a,b); S=np.load("S0.npy")
    print(sys.argv[-1]); print("frozen  ",judge(S,A,B_,uni=w)); print("harder  ",judge(S,A,B_,uni=w,cost=.00125)); 
    V=votes_h()
    for n in("trend","positioning"): print(f"{n:9s}",judge(V[n],A,B_,uni=w))
    T,Po=V["trend"],V["positioning"]; print("agree   ",judge(np.where(np.sign(T)==np.sign(Po),T+Po,0),A,B_,uni=w)); print("clash,tr",judge(np.where(np.sign(T)!=np.sign(Po),T,0),A,B_,uni=w))
    for g in(4.,3.): print(f"size {g:.0f}x ",judge(S,A,B_,uni=w,gross=g))
