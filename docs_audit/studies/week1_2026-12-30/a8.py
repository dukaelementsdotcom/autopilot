from sim import *; D=pd.read_parquet("D.parquet"); F=pd.read_parquet("F.parquet"); d=(D.te//86400).values; ok=D.RUNNER_r.notna().values
def tt(x,dd): g=pd.Series(x).groupby(dd).sum(); return g.mean()/g.std()*len(g)**.5 if len(g)>2 else 0
def show(nm,q,cols=("MICRO_r","MID_r","RUNNER_r")):
    q=q&ok; o=[]
    for w in(False,True): m=q&(D.w1.values==w); o.append(f"{'W1' if w else 'before'} n {m.sum():4d}/{len(set(d[m]))}d "+" ".join(f"{c.split('_')[0]} {D[c].values[m].mean():+.2f}" for c in cols)+f" (t {tt(D.RUNNER_r.values[m],d[m]):+.1f}) vsmkt4h {np.nanmean(D.m240.values[m]):+.2f}" if m.sum()>3 else "few")
    print(f"{nm:60s}"," | ".join(o),flush=True)
T_=lambda v,t:((D["var"]==v)&(D.trigger==t)).values; f=lambda k:F[k].values
print("--- the owner's W5 / W10 with live book and flow confirmation")
for v,n in(("n1x10","W5"),("n2x10","W10"),("n3x10","W15"),("n6x10","W30")):
    for t in("SQZ_LONG","FLUSH_SHORT","SNAP_SHORT","BOUNCE_LONG"):
        q=T_(v,t); conf=(f("bookchg")>0)&(f("book")>.03)&(f("taker5m")>3); show(f"{n} {t} + book turning, flow",q&conf)
print("--- one coin alone, or a wave over the market")
for t in("SQZ_LONG","FLUSH_SHORT","BOUNCE_LONG","SNAP_SHORT"):
    q=T_("n1x10",t)|T_("n3x10",t); 
    for a,b in((0,2),(3,9),(10,60)): show(f"W5/W15 {t}, {a}-{b} coins bursting",q&(f("coins_bursting")>=a)&(f("coins_bursting")<=b))
print("--- with or against the day")
for t in("SQZ_LONG","FLUSH_SHORT","BOUNCE_LONG","SNAP_SHORT","COOL_LONG","COOL_SHORT","HAWKES_LONG","HAWKES_SHORT","SPRING_LONG","SPRING_SHORT"):
    v="phys" if t.split("_")[0] in("COOL","HAWKES","SPRING") else "n3x10"
    for nm,m in(("market's day with it",f("mkt24h")>1),("market's day against it",f("mkt24h")<-1)): show(f"{t}, {nm}",T_(v,t)&m)
