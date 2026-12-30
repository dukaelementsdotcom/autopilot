from sim import *; D=pd.read_parquet("D.parquet"); F=pd.read_parquet("F.parquet"); d=(D.te//86400).values; ok=D.RUNNER_r.notna().values; w=D.w1.values
def tt(x,dd): g=pd.Series(x).groupby(dd).sum(); return g.mean()/g.std()*len(g)**.5 if len(g)>4 else 0
R=[]
for t in I.TRIGGERS:
    if t.startswith(("FUEL","CHAIR","KYLE")): continue
    for v in(["phys"] if t.split("_")[0] in("COOL","HAWKES","SPRING","ISING") else["n1x10","n2x10","n3x10","n6x10"]):
        q=((D["var"]==v)&(D.trigger==t)).values&ok
        for k in F:
            if k in("funddisp","oichg1h","cbprem_vs_day","weekend"): continue
            x=F[k].values; a,b=np.nanquantile(x[q],[1/3,2/3])
            for nm,m in((f"low <{a:.2f}",x<=a),(f"high >{b:.2f}",x>=b)):
                for s in("MID_r","RUNNER_r"):
                    y=D[s].values; m0,m1=q&m&~w,q&m&w
                    if m0.sum()<40 or m1.sum()<4: continue
                    R.append((t,v,k,nm,s[:3],m0.sum(),y[m0].mean(),tt(y[m0],d[m0]),m1.sum(),y[m1].mean(),tt(y[m1],d[m1]),np.nanmean(D.m240.values[m0])))
R=pd.DataFrame(R,columns="trig var reading part exit n0 r0 t0 n1 r1 t1 vsmkt0".split()); print("splits looked at",len(R),"| positive in both",((R.r0>0)&(R.r1>0)).sum(),"| t0>2 and W1 positive",((R.t0>2)&(R.r1>0)).sum(),"| t0<-2",(R.t0<-2).sum(),"| t0>2",(R.t0>2).sum())
print(R[(R.t0>1.3)&(R.r1>0)].sort_values("t0",ascending=False).head(30).round(2).to_string(index=False))
