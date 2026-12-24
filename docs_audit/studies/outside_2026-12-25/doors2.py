"""other doors. usage: doors2.py explore | judge ex1,ex2"""
import door_explore as DE, open_look as OL; from door_explore import *
OTH=("coinbase","binance","okx","bitget","gate","kucoin"); EV2=[]
for x in OTH:
    for c,(t,v) in json.load(open(f"/home/claude/kr/open_{x}.json")).items():
        if c in ix: EV2.append((t,ix[c],x,c))
DE.EV=EV2+EV
def path(d,K=(-24,-12,-6,-3,-1,1,2,4,8,12,24,48)):
    P=[]
    for t,j in zip(d.t,d.j): i=(int(t)-T0)//H+1; o=X["o"][:,int(j)]; P.append([100*np.log(o[i+k]/o[i]) if o[i+k]>0 else np.nan for k in K])
    print("     path -24 -12 -6 -3 -1 | 1 2 4 8 12 24 48 h:",np.nanmean(P,0).round(1))
if __name__=="__main__" and sys.argv[1]=="explore":
    for x in OTH:
        for ex in((.05,.05,12),(.10,.08,24)):
            d=DE.take(ex,"2021-01-15","2025-01-01",(x,)); 
            if len(d)>5: show(f"{x} {100*ex[0]:.0f}/{100*ex[1]:.0f}/{ex[2]}h",d)
        if len(d)>5: path(d)
if __name__=="__main__" and sys.argv[1]=="judge":
    for x,ex in(("coinbase",(.10,.08,24)),("bitget",(.05,.05,12)),("kucoin",(.05,.05,12))):
        d=DE.take(ex,"2025-01-01","2026-12-01",(x,)); show("JUDGE "+x,d); s=d.groupby(d.t//604800).r.sum().values; print("     p",round(float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),4)); path(d)
        for y in(2025,2026): show(f"     {y}",d[pd.to_datetime(d.t,unit="s").dt.year==y])
