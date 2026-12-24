from door_explore import *
def once(d):
    d=d.sort_values("t"); last={}; k=[]
    for t,j in zip(d.t,d.j): k.append(t-last.get(j,-1e12)>48*3600); last[j]=t if k[-1] else last[j]
    return d[k]
for nm_,ex,w in(("DOOR-U",(.10,.08,24),("upbit",)),("DOOR-ALL",(.05,.05,12),("upbit","bithumb"))):
    d=once(take(ex,"2025-01-01","2026-12-01",w)); show(nm_,d); s=d.groupby(d.t//604800).r.sum().values; print("   p",round(float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),5))
    for a,b in(("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2026-12-01")): show("   "+a,d[(d.t>=ts(a))&(d.t<ts(b))])
    for x in w: show("   "+x,d[d.x==x])
    d.to_parquet(F+f"/{nm_}.parquet")
