"""dry run of the judge on the INVENTION minutes (not proof: the rules were found here)"""
import sys,glob,json,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/autopilot"); import rm.bookrules as BR
D="/home/claude/book/"; f=sorted(glob.glob(D+"b/days/*.parquet"))+sorted(glob.glob(D+"b/book/2026-12-29/*.parquet")); B=pd.concat([pd.read_parquet(x).astype({"c":str,"venue":str}) for x in f]).drop_duplicates(["t","c","venue"]); K=pd.concat([pd.read_parquet(x).rename(columns={"c":"close"}).assign(c=x.split("/")[-1].split("_")[0]) for x in glob.glob(D+"k/*.parquet")]); S=BR.fresh(); d0=int(pd.Timestamp("2026-11-10").timestamp()); BR_days=BR.DAYS
for i in range(49):                                                              # Nov 10 - Dec 28: every day whose trades end inside the rescued minutes
    d=d0+i*BR.DAY; w=lambda x:x[(x.t>=d-BR.DAY)&(x.t<d+BR.DAY+5*3600)]; BR.add(S,d,*BR.judge_day(w(B),w(K),d))
R=BR.score(S); n3=22
for e in R: print(f"{e['rule']:21s} {e['how']}: {e['sent']} signals, {e['n']} trades on {e['days']} days | net {e['r']:+.3f}% | growth a trade {e['g']:+.2f}% at 20x, {e['g15']:+.2f}% at 15x | p {e['p']:.3f}, against drift p {e['pdrift']:.3f} | $500 with 3 places -> ${e['eq20']:,.0f} at 20x, ${e['eq15']:,.0f} at 15x")
