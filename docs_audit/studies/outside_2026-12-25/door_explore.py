"""SEOUL OPENS THE DOOR: short the perpetual at the first full hour after the first won trade. Exits compared before 2025 only"""
from open_look import *
def take(ex,a,b,where,cost=.0025):
    tp,sl,hz=ex; out=[]
    for t,j,x,c in EV:
        if x not in where or not ts(a)<=t<ts(b) or not usable(t,j): continue
        r=run(np.array([(t-T0)//H]),np.array([j]),np.array([-1.]),X["o"],X["h"],X["l"],X["c"],tp,sl,hz,1)
        if r: out.append((t,j,x,c,r[0][3]-cost,r[0][4]))
    return pd.DataFrame(out,columns=["t","j","x","c","r","h"])
def show(tag,d):
    m=d.groupby(d.t//604800).r.sum(); print(f"{tag:34s} n {len(d):3d} won {100*(d.r>0).mean():.0f}% net {100*d.r.mean():+.2f}% median {100*d.r.median():+.2f} hold {d.h.mean():.0f} h t(week) {m.mean()/m.std(ddof=1)*len(m)**.5:+.2f} without best 3 {100*np.sort(d.r)[:-3].mean():+.2f}")
if __name__=="__main__":
    for w in(("upbit",),("bithumb",),("upbit","bithumb")):
        for ex in((.03,.03,12),(.05,.05,12),(.05,.05,24),(.08,.05,24),(.10,.05,24),(.10,.08,24),(.10,.10,24)): show(f"{'+'.join(w)} {100*ex[0]:.0f}/{100*ex[1]:.0f}/{ex[2]}h",take(ex,"2021-06-01","2025-01-01",w))
