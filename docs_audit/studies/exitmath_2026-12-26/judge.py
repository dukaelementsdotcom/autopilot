from engine import *
X=pickle.load(open("/home/claude/op/exit_paths.pkl","rb")); c,base=pickle.load(open("/home/claude/op/exit_pick.pkl","rb")); t=np.array([x[0] for x in X]); E=t>=1767225600; R=run(X,c); r=R[:,0]; d=r-base; print("frozen",c)
def line(n,y,q): u=y[q]; print(f"{n:34s} trades {q.sum():4d} won {100*(u>0).mean():.0f}% each {100*u.mean():+.2f}% middle {100*np.median(u):+.2f}% worst {100*u.min():+.1f}% week t {wt(u,t[q]):+.1f}")
for nm,q in(("2025",~E),("2026 (judge)",E)): line("today's exit "+nm,base,q); line("new exit "+nm,r,q); print(f"     difference {100*d[q].mean():+.2f}% a trade, week t {wt(d[q],t[q]):+.2f}, hours held {R[q,1].mean()/60:.0f}")
rng=np.random.default_rng(0); w=pd.Series(d[E]).groupby(t[E]//604800).sum().values; print("2026 p (sign flips by week)",np.mean([(w*rng.choice([-1,1],len(w))).sum()>=w.sum() for _ in range(20000)]))
S=pickle.load(open("/tmp/sh/six.pkl","rb")); print("\nTHE SIX (net on the full trade; DYM and unfinished ones at the last price)")
for nm,k in(("today",(0,.01,0,.10,.08)),("new",c)): z=run(S,k); print(nm,[(s[1],round(100*v[0],1),int(v[3])) for s,v in zip(S,z)],"average",round(100*z[:,0].mean(),2))
allw=[]
for k in itertools.product((0,.5,1,2,4),(.01,.025),(0,.02,.04),(.01,.015,.02,.025,.03,.04,.05,.07,.10,0),(.08,.10,.12,.15)):
    z=run(S,k)[:,0]
    if (z>0).all(): allw.append((z.mean(),k))
allw.sort(reverse=True); print("\nsettings where all six win:",len(allw))
for m,k in allw[:3]+[min(allw,key=lambda z:z[1][3] or 9)]: P=run(X,k)[:,0]; print(k,"six average",round(100*m,2),[round(100*v,1) for v in run(S,k)[:,0]]," past: 2025",round(100*P[~E].mean(),2),"won",round(100*(P[~E]>0).mean()),"| 2026",round(100*P[E].mean(),2),"won",round(100*(P[E]>0).mean()))
