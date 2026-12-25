"""the chosen form with the door trades beside it; marked every hour; worse fills"""
from patient import *
def run_(A,B,through=1.0002):
    full=[str(x) for x in X["names"]]; bi=full.index("BTC"); fb=funding(bi); P_=[p for p in prices("",A,B)]; out=[]; path=[]
    for p in P_:
        if p["kind"]!="fever": continue
        b,bt=day3(p["t"],p["j"]),day3(p["t"],bi)
        if len(b)<4000 or len(bt)<4000: continue
        x=trade(b,bt,funding(p["j"]),fb,p["t"],.002,180,1)
        if x:
            out.append(x); hrs=np.arange(x[0],x[0]+x[1]*3600+1,3600); i=np.minimum(np.searchsorted(b[:,0],hrs),len(b)-1); k=np.minimum(np.searchsorted(bt[:,0],hrs),len(bt)-1); path.append((hrs,((1-b[i,1]/b[i[0],1])+(bt[k,1]/bt[k[0],1]-1))/2))
    return P_,out,path
if __name__=="__main__":
    for A,B in (("2022-01-15","2025-01-01"),("2025-01-01","2026-12-01")):
        P_,R,path=run_(A,B); nd=(ts(B)-ts(A))//86400; f={int(x[0]//86400) for x in R}; d={int(p["t"]//86400) for p in P_ if p["kind"]=="door"}; print(f"== {A} to {B}: fever days {len(f)}, with door trades {len(f|d)} of {nd} = {7*len(f|d)/nd:.1f} days a week")
        # one account marked every hour
        o=sorted(range(len(R)),key=lambda a:R[a][0]); eq=500.;op=[];pk=500.;dd=0;t=R[o[0]][0]//3600*3600; q=0; end=max(x[0]+x[1]*3600 for x in R)
        while t<=end:
            for z_ in [z_ for z_ in op if R[z_[0]][0]+R[z_[0]][1]*3600<=t]: eq+=z_[1]*max(10*R[z_[0]][2],-1); op.remove(z_)
            while q<len(o) and R[o[q]][0]<=t:
                if len(op)<5: op.append((o[q],eq*.06))
                q+=1
            m=eq+sum(s*max(10*path[a][1][min(int((t-R[a][0])//3600),len(path[a][1])-1)],-1) for a,s in op); pk=max(pk,m); dd=max(dd,1-m/pk); t+=3600
        r=np.array([x[2] for x in R]); print(f"   $500 -> ${eq:,.0f}, deepest fall marked every hour {100*dd:.0f}% | per dollar {100*r.mean():+.3f}% | without the best 20: {100*np.sort(r)[:-20].mean():+.3f}% | 0.05% worse at every step: {100*(r.mean()-.001):+.3f}%",flush=True)
