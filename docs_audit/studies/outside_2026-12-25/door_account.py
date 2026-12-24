"""the door alone on the owner's account: 30% margin, 10x, minute prices, funding, 0.1% slippage each side; a loss never exceeds the margin"""
from door_minutes import *; from together import account
if __name__=="__main__":
    E=events()
    with ThreadPoolExecutor(12) as pool: B=list(pool.map(lambda e:bars(e[0],e[1]),E))
    FU={j:funding(j) for j in {e[1] for e in E}}; rng=np.random.default_rng(0)
    for wh in(("upbit",),("upbit","bithumb")):
        for ex in((.03,.03,12),(.05,.05,12),(.10,.05,24)):
            for late in(0,300):
                for nm_,lo,hi in(("before 2025",0,CUT),("2025-26",CUT,9e12)):
                    R=[];last={}
                    for e,b in zip(E,B):
                        t,j,x,c=e
                        if x not in wh or len(b)<100: continue
                        if t-last.get(j,-1e12)<=48*3600: continue
                        last[j]=t; s=short(b,FU[j],(t//3600+1)*3600+late,*ex,.001)
                        if s and lo<=t<hi: R.append((t,t+s[2]*3600+3600,s[0],"d"))
                    r=np.array([x[2] for x in R]); a1=account(R,1,10); a3=account(R,3,10); sh=[account([(k,k+.5,v,"") for k,v in enumerate(rng.permutation(r))],1,10) for _ in range(500)]
                    yrs=(max(x[0] for x in R)-min(x[0] for x in R))/86400/365
                    print(f"{'+'.join(wh):14s} {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]} {late//60} min late, {nm_:11s} n {len(r):3d} won {100*(r>0).mean():.0f}% net {100*r.mean():+.2f}% | $500 -> ${a1[0]:,.0f}, deepest fall {100*a1[1]:.0f}% | up to 3 open ${a3[0]:,.0f}, fall {100*a3[1]:.0f}% | same trades in random order: fall in 9 of 10 cases under {100*np.percentile([x[1] for x in sh],90):.0f}% | {yrs:.1f} years",flush=True)
