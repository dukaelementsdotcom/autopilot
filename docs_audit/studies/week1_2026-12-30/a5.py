from sim import *; D=pd.read_parquet("D.parquet"); F=pd.read_parquet("F.parquet"); rng=np.random.default_rng(0)
G={"sqz long (all windows)":[("n1x10","SQZ_LONG"),("n3x10","SQZ_LONG"),("n6x6","SQZ_LONG")],"cool long":[("phys","COOL_LONG")],"cool short":[("phys","COOL_SHORT")],"snap short":[("n1x10","SNAP_SHORT"),("n3x10","SNAP_SHORT"),("n6x6","SNAP_SHORT")],"ising short":[("phys","ISING_SHORT")],"bounce long":[("n1x10","BOUNCE_LONG"),("n3x10","BOUNCE_LONG"),("n6x6","BOUNCE_LONG")],"flush short":[("n1x10","FLUSH_SHORT"),("n3x10","FLUSH_SHORT"),("n6x6","FLUSH_SHORT")],"hawkes long":[("phys","HAWKES_LONG")],"hawkes short":[("phys","HAWKES_SHORT")],"spring long":[("phys","SPRING_LONG")],"spring short":[("phys","SPRING_SHORT")]}
def ic(x,y,d):
    """rank link of a reading with the result, and its t over days"""
    ok=np.isfinite(x)&np.isfinite(y)
    if ok.sum()<8: return np.nan,np.nan
    a=pd.Series(x[ok]).rank().values; b=pd.Series(y[ok]).rank().values; a=(a-a.mean())/a.std(); b=(b-b.mean())/b.std(); p=pd.Series(a*b).groupby(d[ok]).sum(); return (a*b).mean(),p.sum()/np.sqrt((p**2).sum())
tot={}
for nm,ks in G.items():
    q=np.zeros(len(D),bool)
    for v,t in ks: q|=((D["var"]==v)&(D.trigger==t)).values
    q&=D.RUNNER_r.notna().values; rows=[]
    for f in F:
        a=[ic(F[f].values[q&m],D.RUNNER_r.values[q&m],(D.te//86400).values[q&m]) for m in(D.w1.values,~D.w1.values)]; w=q&D.w1.values; y=D.RUNNER_r.values
        rows.append((f,F[f].values[w&(y>0)],F[f].values[w&(y<=0)],*a[0],*a[1]))
    R=pd.DataFrame([(f,np.nanmedian(x) if len(x) else np.nan,np.nanmedian(z) if len(z) else np.nan,i1,t1,i0,t0) for f,x,z,i1,t1,i0,t0 in rows],columns=["reading","W1 winners","W1 losers","link W1","t","link before","t before"]); R["same"]=np.where((np.sign(R["link W1"])==np.sign(R["link before"])),"yes","no"); R["k"]=R["t before"].abs(); print(f"\n== {nm}: W1 {int((q&D.w1.values).sum())} events, before {int((q&~D.w1.values).sum())}"); print(R.sort_values("k",ascending=False).drop(columns="k").head(9).round(2).to_string(index=False))
