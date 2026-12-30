import json,numpy as np,datetime as D
R=json.load(open("/home/claude/pm/mem.json"))["referee"]; A=R["chal"]["blitz"]["acct"]; C=sorted(A["closed"],key=lambda c:c["exitT"]); 
import time; dec9=next(i for i,c in enumerate(C) if c["exitT"]>1796774400+18*3600)
eq=500.;E=[500.]
for c in C: eq+=c["usd"]; E.append(eq)
E=np.array(E); p=int(E.argmax()); print("path by closing time: peak",round(E[p],2),"after trade",p,D.datetime.fromtimestamp(C[p-1]["exitT"],D.UTC),"| now",round(E[-1],2),"| fall %.1f%%"%(100*(E[-1]/E[p]-1)),"cash",A["cash"]); cu=A["curve"]; print("page curve top",max(cu,key=lambda z:z[1] if isinstance(z,list) else z.get("eq",0)),cu[-1])
def st(x,n):
    r=np.array([c["usd"]/c["margin"] for c in x]); g=np.log1p(.3*r); w=r>0; hrs=np.array([c.get("hours") or 0 for c in x]); fee=np.array([c.get("feeMirrored") or .0016 for c in x])*20; print(f"{n}: {len(x)} trades, won {w.mean():.0%}, avg win {100*r[w].mean():+.1f}% / avg loss {100*r[~w].mean():+.1f}% of margin -> needs {(-r[~w].mean())/(r[w].mean()-r[~w].mean()):.0%} wins; growth a trade {100*g.mean():+.2f}% (t {g.mean()/g.std()*len(g)**.5:.1f}); costs {100*fee.mean():.1f}% of margin a trade = {30*fee.mean():.2f}% of the account; costs together x{np.exp(np.log1p(-.3*fee).sum()):.2f}; biggest 5 losses together {100*(np.exp(np.sort(g)[:5].sum())-1):.0f}%, share of fall {np.sort(g)[:5].sum()/g.sum():.0%}")
    return g
U=st(C[:p],"UP"); W=st(C[p:],"DOWN")
x=[c for c in C if c.get("prob") and c.get("be")]; print("Arbiter's own odds: ",len(x),"with odds; said below break-even:",sum(c["prob"]<c["be"] for c in x)); y=[c for c in C[p:] if c.get("prob")]; print("after the top: promised hit %.0f%%, target hit %.0f%%, needed (full stop) %.0f%%"%(100*np.mean([c["prob"] for c in y]),100*np.mean([str(c["how"]).startswith("target") for c in y]),100*np.mean([c["be"] for c in y])))
d=C[p:]; print("shorts",sum(c["side"]=="SHORT" for c in d),"| trades that were first in profit by 0.5%+ and lost:",sum((c.get("mfe") or 0)>=.005 and c["usd"]<0 for c in d),"of",sum(c["usd"]<0 for c in d),"losers")
by={}
for c in d: by.setdefault(D.datetime.fromtimestamp(c["exitT"],D.UTC).strftime("%m-%d"),[]).append(np.log1p(.3*c["usd"]/c["margin"]))
print({k:(len(v),round(100*(np.exp(sum(v))-1))) for k,v in by.items()})
np.save("/home/claude/pm/blitz.npy",np.array([[c["exitT"],c["usd"]/c["margin"],p] for c in C]))
F=json.load(open("/home/claude/pm/fivex.json")); print("5x: exposure now",[(o["c"],o["usd"],round(o["usd"]/F["pot"],2)) for o in F["open"]])
