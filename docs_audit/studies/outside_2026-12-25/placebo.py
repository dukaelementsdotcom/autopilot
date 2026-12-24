"""the same coins at the same clock time 3, 7 and 14 days before the door opened (after it was already liquid), same exits, minute prices and funding"""
from door_minutes import *
if __name__=="__main__":
    E=events(); FU={j:funding(j) for j in {e[1] for e in E}}
    for back in(0,3,7,14):
        ev=[(e[0]-back*86400,e[1]) for e in E if usable(e[0]-back*86400,e[1])]
        with ThreadPoolExecutor(12) as pool: B=list(pool.map(lambda e:bars(*e),ev))
        r=[];last={};T_=[]
        for (t,j),b in zip(ev,B):
            if len(b)<100 or t-last.get(j,-1e12)<=48*3600: continue
            last[j]=t; s=short(b,FU[j],(t//3600+1)*3600,.05,.05,12,.001)
            if s: r.append(s[0]); T_.append(t)
        r=np.array(r); T_=np.array(T_); 
        for nm_,q in(("before 2025",T_<CUT),("2025-26",T_>=CUT)): print(f"{back:2d} days before the door, {nm_:11s} n {q.sum():3d} won {100*(r[q]>0).mean():.0f}% net {100*r[q].mean():+.2f}%",flush=True)
