"""AUDIT Dec 25: births x who holds them. Cut decided on 2022-2024 only"""
from pool import *; import json,urllib.request
Z=build(); names=[str(x) for x in load()["names"]]; g=json.load(urllib.request.urlopen(urllib.request.Request("https://api.bitget.com/api/v2/mix/market/contracts?productType=USDT-FUTURES",headers={"User-Agent":"x"}),timeout=20))["data"]; rwa={x["symbol"][:-4]:x["isRwa"]=="YES" for x in g}
B=Z[Z.strat=="birth"].copy(); B["share"]=[rwa.get(names[j],False) for j in B.j]; B["r"]=np.exp(B.crowd); e=B[(B.t<ts("2025-01-01"))&np.isfinite(B.crowd)]; print("before 2025: n",len(e),"thirds of the ratio",np.round(np.quantile(e.r,[1/3,2/3]),2))
for nm,a,b in(("2022-24","2022-01-01","2025-01-01"),("2025","2025-01-01","2026-01-01"),("2026","2026-01-01","2026-12-01"),("2025-26","2025-01-01","2026-12-01")):
    q=B[(B.t>=ts(a))&(B.t<ts(b))]; wk=(ts(b)-ts(a))/86400/7
    for tag,k in(("all",q.r>-1),("known ratio",np.isfinite(q.r)),("ratio below 1.3",q.r<1.3),("ratio 1.3 or more",q.r>=1.3),("ratio 1.3+, coins only",(q.r>=1.3)&~q.share),("ratio 1.3+, shares",(q.r>=1.3)&q.share),("below 1.3, coins only",(q.r<1.3)&~q.share)):
        x=q[k] if tag!="all" else q
        if len(x)>=8: print(f"{nm:8s} {tag:24s} n {len(x):3d} ({len(x)/wk:.1f} a week) {100*x.y.mean():+.2f}% t {tw(x.y.values,x.t.values)[1]:+.1f} won {100*(x.y>0).mean():.0f}%")
