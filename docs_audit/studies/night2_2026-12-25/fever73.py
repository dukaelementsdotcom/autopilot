from field2 import *; sys.path.insert(0,"/home/claude/autopilot"); from rm import config as CF
K=set(CF.COINS)|set(CF.WIDE); full=[str(x) for x in X["names"]]
print("coins of the hourly run on Upbit's list:",len([s for s in full if s in K and os.path.exists(f"/home/claude/kr/u60/{s[4:] if s.startswith('1000') else s}.npy")]))
for per,(A,B) in {"before 2025":("2022-01-15","2025-01-01"),"2025-26":("2025-01-01","2026-12-01")}.items():
    P_=[p for p in prices(per,A,B) if ex in p]; print("==",per,"of",(ts(B)-ts(A))//86400,"days")
    for tag,Q in (("the 73 coins",[p for p in P_ if p["kind"]=="fever" and full[p["j"]] in K]),("all other coins",[p for p in P_ if p["kind"]=="fever" and full[p["j"]] not in K])):
        t=[p["t"] for p in Q]; h=[p[ex][1] for p in Q]; r=(np.array([p[ex][0] for p in Q])+np.array([p[ex][2] for p in Q]))/2; w=pd.Series(r).groupby((np.array(t)//604800).astype(int)).sum(); e,dd,sh,mo,_=curve(list(zip(t,h,r)),5,.06); y=pd.to_datetime(t,unit="s").year; print(f"  {tag:16s} n {len(r)} days {len({int(x//86400) for x in t})} per dollar {100*r.mean():+.3f}% won {100*(r>0).mean():.0f}% weekly t {w.mean()/w.std()*len(w)**.5:+.2f} | $500 -> ${e:,.0f} fall {100*dd:.0f}% | {[(int(a),round(100*r[y==a].mean(),2)) for a in sorted(set(y))]}")
