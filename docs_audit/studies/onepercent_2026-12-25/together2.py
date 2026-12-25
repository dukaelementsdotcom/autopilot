"""one account for the three, marked every hour: 30% margin over eight places; both legs of a pair share its margin"""
from together import *
names=[str(x) for x in X["names"]]; c=X["c"]; o=X["o"]
def rows(a,b,bar,mins):
    L=[]
    if mins: L=[(x[0]+1,x[1],x[2],x[3]+1,sum(z)) for x,z in pickle.load(open("/home/claude/op/min_300.pkl","rb")) if x[5]>=bar]
    else:
        D=deep(); D=D[D.t<ts("2025-01-01")].reset_index(drop=True); L=[(x[0]+1,x[1],x[2],x[3]+1,x[4]) for x in pick(D,np.load("/home/claude/op/d24_ten.npy"),"ten",bar,a,b,8,range(6),4)]
    nm={}
    for x in BB.born():
        if not x[4]: nm[int(x[0]//H*H)+24*H]=x[1]
    L+=[((t-T0)//H,-1,s,(t-T0)//H+int(h),r) for t,r,h,s in births(a,b,1)]+[(int(t-T0)//H,-1,s,int(t-T0)//H+max(1,int(np.ceil(h))),r) for t,r,h,s in doors(a,b,1)]; return sorted(L,key=lambda x:(x[0],-x[1]))
def acc(L,lev,tot=.30,places=8,side=4):
    """lev = leverage on both legs; margin of a place carries both, so dollars of coin = margin x lev / 2"""
    eq=pk=500.;dd=0;op=[];q=0;t=L[0][0];n=0;days=set();res=[];wk={}
    while q<len(L) or op:
        for x in [x for x in op if x[3]<=t]: eq+=x[5]*x[4]; op.remove(x)
        m=0.
        for x in op:
            if x[1]>=0 and x[6]>0 and c[t-1,x[1]]>0: m+=x[5]*(x[2]*(c[t-1,x[1]]/x[6]-1)-x[2]*(np.exp(G[t-1]-G[x[0]-1])-1))
        v=eq+m; pk=max(pk,v); dd=max(dd,1-v/pk); wk[t//168]=v
        while q<len(L) and L[q][0]<=t:
            x=L[q]; q+=1
            if len(op)>=places or (x[1]>=0 and sum(y[2]==x[2] for y in op)>=side) or v<5: continue
            op.append((*x,v*tot/places*lev/2,o[x[0],x[1]] if x[1]>=0 else 0.)); n+=1; days.add(t//24); res.append(x[4])
        t+=1
    w=np.diff(np.log(list(wk.values()))); return eq,dd,n,len(days),np.mean(res),(w>0).mean()
if __name__=="__main__":
    for a,b,mins in(("2023-01-01","2025-01-01",0),("2025-01-01","2026-12-01",1)):
        nd=(ts(b)-ts(a))/86400
        for bar in(.01,.0125):
            L=rows(a,b,bar,mins)
            for lev in(10,15,20): e,d,n,k,r,w=acc(L,lev); print(f"{a[:4]} {'minutes' if mins else 'hours  '} bar {100*bar:g}% leverage {lev}: {n} trades, {7*n/nd:.1f} a week on {7*k/nd:.1f} days, {100*r:+.2f}% real = {100*r*lev/2:+.1f}% on the margin of both legs; $500 -> ${e:,.0f}, deepest fall {100*d:.0f}%, weeks up {100*w:.0f}%, a month {100*((e/500)**(30.44/nd)-1):+.1f}%",flush=True)
