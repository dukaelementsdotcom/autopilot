from sim import *; D=pd.read_parquet("D.parquet"); D["day"]=D.te//86400
def tt(x,d):
    g=x.groupby(d).sum(); return g.mean()/g.std()*len(g)**.5 if len(g)>2 and g.std()>0 else np.nan
rows=[]
for(v,t),g in D.groupby(["var","trigger"]):
    for w,q in((0,g[~g.w1]),(1,g[g.w1])):
        q=q[q.MICRO_r.notna()]; rows.append(dict(var=v,trig=t,w="W1" if w else "before",n=len(q),**{s:q[f"{s}_r"].mean() for s in("MICRO","MID","RUNNER")},tRun=tt(q.RUNNER_r,q.day),win=100*(q.RUNNER_r>0).mean(),**{f"d{h}":q[f"d{h}"].mean() for h in(5,15,60,240,1440)},m240=q.m240.mean(),t240=tt(q.m240,q.day)))
R=pd.DataFrame(rows); print(R.round(2).to_string(index=False))
