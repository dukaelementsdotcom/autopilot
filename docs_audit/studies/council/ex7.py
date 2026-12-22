import sys; from ex6 import *
def many(sig,lo,hi,steps=(8,24),**kw):
    out=[]
    for st_ in steps:
        o=[]
        for off in range(0,st_,4):
            E,TT,i=sim2(sig,lo,hi,step=st_,off=off,**kw); d=E[23::24]; r=np.diff(d)/d[:-1]; g=np.log(d[-1])/(len(d)/365) if d[-1]>0 else -9; o.append((g,(1-E/np.maximum.accumulate(E)).max(),r.mean()/r.std()*365**.5,i.get("chg",0),i.get("dead",0)))
        o=np.array(o,float); out.append(f"[{st_}h: x{np.exp(np.median(o[:,0])):.1f}/yr (worst start x{np.exp(o[:,0].min()):.1f}) Sharpe {np.median(o[:,2]):.2f} fall {np.median(o[:,1])*100:.0f}% (worst {o[:,1].max()*100:.0f}%) chg {o[:,3].mean():.0f} dead {int(o[:,4].sum())}/{len(o)}]")
    return " ".join(out)
if __name__=="__main__":
    print("no veto        ",many(S0,a,b,cap=.04))
    for x,w in wild.items(): print("veto",x,many(S0,a,b,cap=.04,uni=w),flush=True)
    w=wild[(.35,.2)]
    for n,kw in (("cap 2.5%",dict(cap=.025)),("cap 6%",dict(cap=.06)),("no beta",dict(cap=.04,neutral=None)),("smooth .7",dict(cap=.04,smooth=.7)),("smooth .3",dict(cap=.04,smooth=.3)),("vol^1.5",dict(cap=.04,volp=1.5)),("vol^.5",dict(cap=.04,volp=.5)),("harder costs",dict(cap=.04,cost=.00125)),("4x",dict(cap=.04,gross=4.)),("3x",dict(cap=.04,gross=3.))): print(f"veto .35 {n:12s}",many(S0,a,b,uni=w,**kw),flush=True)
