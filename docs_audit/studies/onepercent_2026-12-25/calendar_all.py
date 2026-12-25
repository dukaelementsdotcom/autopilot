"""the calendar of doors: Seoul's door, every birth, the full boat; 2025 - Nov 2026, each rule as it was frozen"""
import sys; sys.path[:0]=["../outside_2026-12-25","../night2_2026-12-25"]; from disbelief import *; import birth as BB; import door_minutes as DM
a,b="2025-01-01","2026-12-01"; z=np.load("/home/claude/op/judge2.npz"); nm=[str(x) for x in load()["names"]]
boat=[(int(t),r[0],r[1],nm[int(j)],"boat") for t,r,j in zip(z["tb"],z["rb"],z["jb"])]
birth=[(int(x[0]//H*H+24*H),*s,x[1],"birth") for x in BB.born() if not x[4] and len(x[2])>30 and ts(a)<=x[0]<ts(b) for s in [BB.short(x[2],x[3],24,.15,.05,72)] if s]
door=[];last={}
for t,j,x,c in DM.events():
    if t-last.get(j,-1e12)<=48*3600: continue
    last[j]=t
    if not ts(a)<=t<ts(b): continue
    B=DM.bars(t,j); s=DM.short(B,DM.funding(j),(t//3600+1)*3600,.05,.05,12,.001) if len(B)>100 else None
    if s: door.append((int(t//3600+1)*3600,s[0],s[2],str(c),"door"))
def show(tag,L):
    L=sorted(L); r=np.array([x[1] for x in L]); t=np.array([x[0] for x in L]); m,tt=tw(r,t); nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month>6).astype(int)]).mean(); R=np.c_[r,[x[2] for x in L]]; g=[acct(t,R,p) for p in(1,2,3,5)]; s=np.sort(r)
    print(f"{tag:24s} n {len(r):4d} = {7*len(r)/nd:.1f} a week on {7*len(np.unique(t//86400))/nd:.1f} days, won {100*(r>0).mean():.0f}%, a trade {m:+.2f}% (t {tt:+.1f}) half-years {[float(round(100*v,1)) for v in hy]} | $500 at 30%x10 in 1/2/3/5 places "+" ".join(f"${x[0]:,.0f}({100*x[1]:.0f}%)" for x in g),flush=True)
show("door",door); show("birth",birth); show("full boat",boat); show("door + birth",door+birth); show("all three",door+birth+boat)
S=[(int(x[0]),x[1],x[2],"","sheriff") for x in np.load("/home/claude/op/SHERIFF-2.npy")]
show("SHERIFF-2",S); show("door+birth+SHERIFF-2",door+birth+S)
for n,(p,q) in {"2025":(ts("2025-01-01"),ts("2026-01-01")),"2026":(ts("2026-01-01"),ts("2026-12-01"))}.items():
    for tag,L in(("door+birth",door+birth),("with SHERIFF-2",door+birth+S)): r=np.array([x[1] for x in L if p<=x[0]<q]); d={x[0]//86400 for x in L if p<=x[0]<q}; print(n,tag,len(r),"trades,",round(7*len(d)/((q-p)/86400),1),"days a week, a trade",round(100*r.mean(),2),"%")
# control for the birth: at the same hours, the same short on ten ordinary coins
X=load(); A=fund_panel(X); rng=np.random.default_rng(1); v=[]; w=[]
for x in birth:
    i=(x[0]-T0)//H-1; J=np.flatnonzero(X["live"][i]); j=rng.choice(J,10,replace=False); y=sim(np.full(10,i),j,-np.ones(10),X["o"],X["h"],X["l"],X["c"],A,.15,.05,72)+.0005; v.append(x[1]-np.nanmean(y)); w.append(np.nanmean(y))
v=np.array(v); t=np.array([x[0] for x in birth]); print("birth control: ordinary coins %+.2f%%, the newborn adds %+.2f%% (t %+.1f)"%(100*np.mean(w),*tw(v,t)))
