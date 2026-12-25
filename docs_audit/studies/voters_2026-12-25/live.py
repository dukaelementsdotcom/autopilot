import json,gzip,collections,numpy as np,time
m=json.load(open("/tmp/aud/memory.json")); R=m["referee"]; L=[json.loads(x) for x in gzip.open("/tmp/aud/ledger.gz","rt")]; A={(x["t"],x["coin"],x["side"]):x for x in L}
for x in R["ledger"]: k=(x["t"],x["coin"],x["side"]); A[k]={**A.get(k,{}),**x}
S=[x for x in A.values() if x.get("ret") is not None and x.get("fams")]; F=["positioning","flow","trend","volatility","leverage","realmoney","mood","invented","similar"]
from scipy.stats import spearmanr
B=R["model"]; print("brain keys",list(B)); print({k:(v if not isinstance(v,dict) else list(v)[:12]) for k,v in B.items()} if len(json.dumps(B))<4000 else json.dumps(B)[:3000])
def dayt(v): v=np.array(v); v=v[np.isfinite(v)]; return v.mean(),v.mean()/v.std(ddof=1)*len(v)**.5,len(v)
for sd in("short","long"):
    s=[x for x in S if x["side"]==sd]; h=collections.defaultdict(list); [h[x["t"]].append(x) for x in s]; print(f"== {sd}s: {len(s)} calls in {len(h)} hours, {len({x['t']//86400 for x in s})} days; middle result {100*np.mean([x['ret'] for x in s]):+.2f}%, hit {100*np.mean([x['y'] for x in s]):.0f}%")
    for f in F+["ARBITER"]:
        g=(lambda x:x["prob"]) if f=="ARBITER" else (lambda x:x["fams"].get(f))
        w=collections.defaultdict(list)                                       # which coin: inside the hour, rank correlation with the result
        for t,q in h.items():
            v=[(g(x),x["ret"]) for x in q if g(x) is not None]
            if len(v)>=5 and np.std([a for a,_ in v])>1e-6: w[t//86400].append(spearmanr(*zip(*v))[0])
        a=dayt([np.nanmean(z) for z in w.values()]); d=collections.defaultdict(list); [d[x["t"]//86400].append((g(x),x["ret"])) for x in s if g(x) is not None]; dv=np.array([np.mean(z,0) for z in d.values()]); c=spearmanr(dv[:,0],dv[:,1]); v=np.array([(g(x),x["y"]) for x in s if g(x) is not None])
        hi=v[:,0]>=np.quantile(v[:,0],.8); print(f"  {f:12s} which coin {a[0]:+.3f} (t {a[1]:+.1f}) | which day {c[0]:+.2f} (p {c[1]:.2f}) | says {100*v[:,0].mean():.0f}% on average, spread {100*v[:,0].std():.1f} | its top fifth: said {100*v[hi,0].mean():.0f}% hit {100*v[hi,1].mean():.0f}%")
V=np.array([[x["fams"].get(f,np.nan) for f in F] for x in S if x["side"]=="short"],float); q=np.isfinite(V).all(1); print("how alike the voters are (shorts):"); C=np.corrcoef(V[q].T); [print("  ",F[i],[f"{F[j]} {C[i,j]:+.2f}" for j in np.argsort(-C[i]) if j!=i][:3]) for i in range(9)]
