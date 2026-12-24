"""before 2025 only: path after the first bar and before the last bar of every contract"""
import sys, time; sys.path.insert(0,"/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"); from base import *
B=[];D=[]
for f in sorted(os.listdir(F+"/z")):
    k=np.load(f"{F}/z/{f}")["k"]; s=f[:-8]
    if len(k)<60: continue
    B.append((k[0,0],s,k[:80])); D.append((k[-1,0],s,k[-80:]))
A,CUT=ts("2021-01-15"),ts("2025-01-01"); last=max(d[0] for d in D)
print("births by year",pd.Series([time_ for time_,_,_ in B]).pipe(lambda x:pd.to_datetime(x,unit="s").dt.year.value_counts().sort_index().to_dict())); print("ends by year",pd.Series([t for t,_,_ in D if t<last-86400*2]).pipe(lambda x:pd.to_datetime(x,unit="s").dt.year.value_counts().sort_index().to_dict()))
K=(1,2,3,4,6,8,12,24,48,72)
for st in(1,2,4,8,24):
    P=[]
    for t,s,k in B:
        if A<=t<CUT and s not in NOT and len(k)>75 and st+48<len(k): o=k[:,1]; P.append([100*np.log(o[st+h]/o[st]) if st+h<len(k) else np.nan for h in K])
    P=np.array(P); print(f"birth, from hour {st}: n {len(P)} hours {K}\n   mean  ",np.nanmean(P,0).round(1),"\n   median",np.nanmedian(P,0).round(1),"\n   falling",(P<0).mean(0).round(2))
P=[]
for t,s,k in D:
    if A<=t<CUT and s not in NOT: c=k[:,4]; P.append([100*np.log(c[-1]/c[-1-h]) for h in(1,2,4,6,8,12,24,48,72)])
P=np.array(P); print("last day: move until the end from h hours before (1,2,4,6,8,12,24,48,72): n",len(P)); print("   mean",P.mean(0).round(1),"median",np.median(P,0).round(1),"rising",(P>0).mean(0).round(2))
