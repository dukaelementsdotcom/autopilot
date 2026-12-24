# information only, after the look: which trades lost, 2025-2026, and the last two months
import sys; sys.argv=["crew.py","again"]; exec(open("crew.py").read())
btc=[i for i,x in enumerate(X["names"]) if str(x).startswith("BTC")][0]
print("\n==== WHY"); a=idx(2026,11,1); R=crew[crew[:,0]>=a]
def line(n,t): print(f"{n:34s} {len(t):4d} trades  won {np.mean(t[:,3]>0):.0%}  net {100*t[:,3].mean():+.2f}%  sum {100*t[:,3].sum():+.0f}%") if len(t) else print(n,0)
for n,t in(("all",crew),("before Nov 2026",crew[crew[:,0]<a]),("Nov-Dec 2026",R)):
    print("--",n)
    for k in(1,2,3): line(f"  seat {k}",t[t[:,5]==k])
    line("  long",t[t[:,2]>0]); line("  short",t[t[:,2]<0])
d=crew[:,0]//288; u=np.unique(d); v=np.array([crew[d==x,3].sum() for x in u]); od=np.argsort(v)[:12]; import datetime
for x in u[od]:
    t=crew[d==x]; b=c[int(x)*288:int(x+1)*288,btc]; print(datetime.date(2022,12,1)+datetime.timedelta(int(x)),f"{100*t[:,3].sum():+.0f}%  {int((t[:,2]>0).sum())} long {int((t[:,2]<0).sum())} short, stops {int((t[:,3]<-.015).sum())}, bitcoin {100*(b[-1]/b[0]-1):+.1f}%, seats {[int((t[:,5]==k).sum()) for k in(1,2,3)]}")
