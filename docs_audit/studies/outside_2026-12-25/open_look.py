"""learning years only (openings before 2025): what the Binance perpetual does around the first won trade"""
from kr import *; import collections
X=load(); nm=[str(x) for x in X["names"]]; ix={}
for j,s in enumerate(nm):
    for m in("1000000","1000"):
        if s.startswith(m): s=s[len(m):]; break
    ix.setdefault(s,j)
EV=[]
for x in("upbit","bithumb"):
    for c,(t,v) in json.load(open(f"/home/claude/kr/open_{x}.json")).items():
        if c in ix: EV.append((t,ix[c],x,c))
def usable(t,j,pre=49): i=(t-T0)//H; return i>pre and i<N-50 and np.isfinite(X["c"][i-pre:i,j]).all() and np.nansum(X["v"][i-24:i,j])>=5e6
if __name__=="__main__":
    E=[e for e in EV if ts("2021-06-01")<=e[0]<ts("2025-01-01") and usable(e[0],e[1])]; print("openings before 2025 with a live perpetual",len(E),collections.Counter((e[2],pd.to_datetime(e[0],unit="s").year) for e in E)); print("clock hours UTC",collections.Counter((e[0]//3600)%24 for e in E).most_common(8))
    K=(-24,-12,-6,-3,-1,1,2,4,8,12,24,48)
    for x in("upbit","bithumb"):
        P=[]
        for t,j,y,c in E:
            if y!=x: continue
            i=(t-T0)//H+1; o=X["o"][:,j]; b=o[i]; P.append([np.log(o[i+k]/b) if o[i+k]>0 else np.nan for k in K])     # base = first full hour's open AFTER the opening: the first price we could trade
        P=100*np.array(P); print(x,len(P),"\n  hours ",K,"\n  mean  ",np.nanmean(P,0).round(1),"\n  median",np.nanmedian(P,0).round(1),"\n  share falling",(P<0).mean(0).round(2))
