"""FEVER AGAINST BITCOIN: numbers, stress, and the control: any other coin of the Korean list shorted against Bitcoin at the same moments"""
from field import *
ex=(.15,.08,48)
def line(tag,t,h,r):
    r=np.array(r); w=pd.Series(r).groupby((np.array(t)//604800).astype(int)).sum(); e,dd,sh,mo,_=curve(sorted(zip(t,h,r)),5,.06); print(f"{tag:46s} n {len(r)} days {len({int(x//86400) for x in t})} per dollar {100*r.mean():+.3f}% won {100*(r>0).mean():.0f}% weekly t {w.mean()/w.std()*len(w)**.5:+.2f} | $500 -> ${e:,.0f}, fall {100*dd:.0f}%, months up {100*mo:.0f}%",flush=True)
if __name__=="__main__":
    full=[str(x) for x in X["names"]]; O_,H_,L_,C_,lv=X["o"],X["h"],X["l"],X["c"],X["live"]; b=full.index("BTC"); kr_=np.array([os.path.exists(f"/home/claude/kr/u60/{s[7:] if s.startswith('1000000') else s[4:] if s.startswith('1000') else s}.npy") for s in full]); rng=np.random.default_rng(1)
    for per,(A,B) in {"before 2025":("2022-01-15","2025-01-01"),"2025-26":("2025-01-01","2026-12-01")}.items():
        P_=[p for p in prices(per,A,B) if ex in p]; print("==",per); t=[p["t"] for p in P_]; h=[p[ex][1] for p in P_]; s=np.array([p[ex][0] for p in P_]); bt=np.array([p[ex][2] for p in P_]); k=np.array([p["kind"] for p in P_]); line("fever + door against Bitcoin",t,h,(s+bt)/2)
        for q in("fever","door"): m=k==q; line("  only "+q,np.array(t)[m],np.array(h)[m],((s+bt)/2)[m])
        line("  0.3% slippage each side instead of 0.1%",t,h,(s+bt)/2-.002); 
        if per!="before 2025":
            for a,c in(("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2026-12-01")): m=(np.array(t)>=ts(a))&(np.array(t)<ts(c)); line("  "+a[:7],np.array(t)[m],np.array(h)[m],((s+bt)/2)[m])
        # control on hourly bars: same moments, same rules, hedge and costs
        def hourly(i,j): x=run(np.array([i]),np.array([j]),np.array([-1.]),O_,H_,L_,C_,*ex,1); return (x[0][3]-.0032,int(x[0][4])) if x else None
        me=[];ot=[];tt=[]
        for p in P_:
            if p["kind"]!="fever": continue
            i=int((p["t"]-T0)//H)-1; J=np.flatnonzero(lv[i]&kr_); J=J[(J!=p["j"])&(J!=b)]; x=hourly(i,p["j"])
            if x is None or len(J)<10: continue
            v=[]
            for j in rng.choice(J,min(12,len(J)),replace=False):
                y=hourly(i,j)
                if y: v.append((y[0]+O_[min(i+1+y[1],len(O_)-1),b]/O_[i+1,b]-1-.001)/2)
            me.append((x[0]+O_[min(i+1+x[1],len(O_)-1),b]/O_[i+1,b]-1-.001)/2); ot.append(np.nanmean(v)); tt.append(p["t"])
        me,ot=np.array(me),np.array(ot); q=np.isfinite(me)&np.isfinite(ot); d=(me-ot)[q]; w=pd.Series(d).groupby((np.array(tt)[q]//604800).astype(int)).sum(); print(f"  control (hourly bars): fever coin {100*me[q].mean():+.3f}% | other Korean coins, same hours {100*ot[q].mean():+.3f}% | the fever adds {100*d.mean():+.3f}% per dollar, weekly t {w.mean()/w.std()*len(w)**.5:+.2f}",flush=True)
