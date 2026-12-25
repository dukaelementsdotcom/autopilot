"""top-grade shorts: live since Nov 9 and two years of the copy, the Arbiter's own +2% / 48 h measure and holding wider"""
import json,gzip,numpy as np,pandas as pd,sys
d=pd.read_parquet("/home/claude/arb/calls_core.parquet"); print(d.columns.tolist()); d=d[np.isfinite(d.arb)]
for g,n in((2,"A"),(1,"B"),(0,"none")):
    q=d[d.g==g]; day=q.groupby(q.t//86400).arb.mean(); print("copy, shorts in calm falling markets, grade",n,len(q),"on",len(day),"days: won",round(100*(q.arb>0).mean()),"each",round(100*q.arb.mean(),2),"%, day t",round(day.mean()/day.std()*len(day)**.5,1),"by year",{y:round(100*q.arb[pd.to_datetime(q.t,unit='s').dt.year==y].mean(),2) for y in(2025,2026)})
