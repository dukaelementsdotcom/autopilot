import numpy as np,json; D="/home/claude/book/"; X=np.load(D+"X.npy"); N=json.load(open(D+"names.json")); Z=np.load(D+"g.npz"); g=Z["g"]; o=Z["k_o"]; day=g//86400; T=len(g)
def fwd(n): r=np.full(o.shape,np.nan); r[:T-1-n]=o[1+n:]/o[1:T-n]-1; return r
H={n:fwd(n) for n in(1,5,15,60)}; ix=N.index
def sh(name,sig):
    """sig: +1 expect up, -1 expect down. gross move in the expected direction in basis points, t over days"""
    out=[]
    for n in(1,5,15,60):
        a,b=np.nonzero(sig!=0); y=sig[a,b]*H[n][a,b]*1e4; f=np.isfinite(y); u,i=np.unique(day[a][f],return_inverse=True); s=np.bincount(i,y[f]); c=np.bincount(i); m=y[f].mean(); se=np.sqrt(((s-m*c)**2).sum())/f.sum(); out.append(f"{n}m {m:+.1f} (t {m/se:.1f})")
    print(f"  {name}: {int((sig!=0).sum())} times | "+" | ".join(out))
x=lambda n:X[:,:,ix(n)]; q=lambda v,p:np.nanquantile(v[::3],p); S=lambda up,dn:np.where(up,1,0)-np.where(dn,1,0)
print("GROSS MOVE IN THE EXPECTED DIRECTION, basis points (a taker round trip costs 12 or more, maker in + taker out about 9)")
b,a=x("bid left 60m"),x("ask left 60m"); L=np.log(.4); sh("one side fell below 40% of its hour, the other did not -> towards the thin side",S((a<L)&(b>np.log(.8)),(b<L)&(a>np.log(.8))))
b5,a5=x("bid left 5m"),x("ask left 5m"); sh("one side lost half within minutes -> towards the thin side",S((a5<np.log(.5))&(b5>np.log(.8)),(b5<np.log(.5))&(a5>np.log(.8))))
p=x("pull while price stands still"); sh("orders pulled on one side while the price stands still, strongest 1%",S(p>=q(p,.99),p<=q(p,.01)))
t=x("three books agree"); sh("all three exchanges lean the same way, strongest 1%",S(t>=q(t,.99),t<=q(t,.01))); sh("  same, strongest 5%",S(t>=q(t,.95),t<=q(t,.05)))
l=x("others lead: lean turn 5m"); sh("Bybit and OKX books turned, Binance not yet, strongest 1%",S(l>=q(l,.99),l<=q(l,.01)))
v=x("others' price ahead"); sh("Bybit/OKX price ahead of Binance, strongest 1%",S(v>=q(v,.99),v<=q(v,.01))); w=x("OKX ahead of Bybit"); sh("OKX price ahead of Bybit, strongest 1%",S(w>=q(w,.99),w<=q(w,.01)))
e=x("lean vs hour"); sh("Binance book leans, strongest 1%",S(e>=q(e,.99),e<=q(e,.01)))
