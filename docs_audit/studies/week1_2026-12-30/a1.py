from load import *
print("trades",len(T),"from",T.hr.min(),"to",T.hr.max(),"| distinct entries",T.drop_duplicates(["coin","side","t"]).shape[0]); A=S["arms"]
R=pd.DataFrame([{"arm":a,"n":x["n"],"win":round(100*x["wins"]/x["n"]) if x["n"] else None,"r%":round(100*x["sumR"]/x["n"],3) if x["n"] else None,"gross%":round(100*x["sumGross"]/x["n"],3) if x["n"] else None,"eq20":round(x["lev"]["20"]["mtm"],1),"eq15":round(x["lev"]["15"]["mtm"],1),"dd20":round(100*x["lev"]["20"]["dd"]),"st":x["status"],"looks":len(x["looks"]),"skipped":x["skipped"]} for a,x in A.items()]).sort_values("eq20",ascending=False); print(R.to_string(index=False))
print("\nRETIRED"); [print(a,"|",x["n"],"|",x["retired"]["why"]) for a,x in A.items() if x["status"]=="retired"]
print("\nn with trades",(R.n>0).sum(),"above 500 at 20x:",((R.n>0)&(R.eq20>500)).sum())
Z=S["fast"]; print("\nFAST READER need",FR.NEED)
for f,F in Z["fam"].items(): print(f"{f:8s} signals {F['n']} (long {F['long']}) days {len(F['days'])} done {F['done']} edge {100*F['score']/max(F['done'],1):+.3f}% | skill e now {FR.evidence(F['w']):.3f} top {F['top']:.3f} | money e {F.get('money',1):.3f} | arms:",{a.split('|')[0]+'|'+a.split('|')[2]:round(FR.evidence(Z['arms'][a]['w']),2) for a in FR.CORE_ARMS[f]})
lo={a:round(FR.evidence(x["lo"]),1) for a,x in Z["arms"].items()}; print("losing evidence top:",sorted(lo.items(),key=lambda x:-x[1])[:12],"marked",Z["losing"])
