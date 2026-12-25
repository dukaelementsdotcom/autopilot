"""the add-on voters (data families) in the live ledger: the odds with each one added, against the odds without it: does its push point the right way?"""
import json,gzip,collections,ast,numpy as np
m=json.load(open("/tmp/aud/memory.json")); L=[json.loads(x) for x in gzip.open("/tmp/aud/ledger.gz","rt")]; A={(x["t"],x["coin"],x["side"]):x for x in L}
for x in m["referee"]["ledger"]: k=(x["t"],x["coin"],x["side"]); A[k]={**A.get(k,{}),**x}
S=[x for x in A.values() if x.get("ret") is not None and x.get("cp")]
from scipy.stats import spearmanr
W=collections.defaultdict(list)
for x in S:
    c=x["cp"] if isinstance(x["cp"],dict) else ast.literal_eval(x["cp"])
    for k,v in c.items():
        if isinstance(v,dict) and v.get("p") is not None and x.get("prob") is not None: W[k,x["side"]].append((x["t"],v["p"]-x["prob"],x["ret"],v["p"],x["y"]))
print("push = odds with the voter added minus odds without it; correlation inside the hour (which coin) and between days (when)")
for (k,sd),v in sorted(W.items()):
    v=np.array(v); 
    if len(v)<300: continue
    ic=collections.defaultdict(list)
    for t in np.unique(v[:,0]):
        q=v[v[:,0]==t]
        if len(q)>=8 and q[:,1].std()>1e-5 and q[:,2].std()>1e-9: ic[t//86400].append(spearmanr(q[:,1],q[:,2])[0])
    a=np.array([np.nanmean(z) for z in ic.values() if np.isfinite(z).any()]); D=v[:,0]//86400; d=np.array([[v[D==u,1].mean(),v[D==u,2].mean()] for u in np.unique(D)]); c=spearmanr(d[:,0],d[:,1]) if len(d)>7 else (np.nan,np.nan); hi=v[:,1]>=np.quantile(v[:,1],.8)
    print(f"{k:22s} {sd:5s} calls {len(v):5d} days {len(d):3d} | which coin {a.mean() if len(a) else np.nan:+.3f} (t {a.mean()/a.std(ddof=1)*len(a)**.5 if len(a)>3 else np.nan:+.1f}) | when {c[0]:+.2f} (p {c[1]:.2f}) | strongest fifth of pushes {100*v[hi,2].mean():+.2f}% vs rest {100*v[~hi,2].mean():+.2f}%")
