"""end to end with the real code (follow, enter, walk, close, both readers) on fake 5-minute markets"""
import sys,time; sys.path.insert(0,'.')
import numpy as np
from rm import impulse_fast as F, impulse_auto as A, impulse_live as L, impulse as I
NC=14; coins=[f'C{i}' for i in range(NC)]
class X:
    tape={}
    def check(s,*a): return None
def world(seed,days,per_day,drift,half_life=12,trig=('FUEL_LONG','FUEL_SHORT')):
    """drift = expected extra move (fraction) after a signal, spread over the next hours; 0 = no edge"""
    g=np.random.default_rng(seed); n=days*288; lv=np.zeros(n)
    for i in range(1,n): lv[i]=.99*lv[i-1]+.06*g.standard_normal()
    s=.0016*np.exp(lv-.09); r=s[:,None]*(.6*g.standard_t(4,n)[:,None]/1.41+.8*g.standard_t(4,(n,NC))/1.41); r=np.clip(r,-.05,.05)
    sigs=[]; i=0
    while True:
        i+=int(g.exponential(288*2.0/per_day))+1                               # waves of about 2 signals
        if i>=n-2: break
        d=g.integers(0,2)
        for c in g.choice(NC,1+g.integers(0,3),replace=False): sigs.append((i,int(c),d)); k=np.arange(1,min(n-i,72)); r[i+k,c]+=(1 if d==0 else -1)*drift*(1-.5**(1/half_life))*.5**((k-1)/half_life)
    P=100*np.exp(np.vstack([np.zeros(NC),np.cumsum(r,0)])); wig=np.abs(g.standard_normal((n,NC,2)))*s[:,None,None]*.3; return g,P,wig,s,sigs,trig
def play(seed,days,per_day,drift,**k):
    g,P,wig,s,sigs,trig=world(seed,days,per_day,drift,**k); T0=1_800_000_000//86400*86400; S=L.prepare({},T0); by={}
    for x in sigs: by.setdefault(x[0],[]).append(x)
    fast=exam=None; fam=trig[0].split('_')[0].capitalize()
    for i in range(1,days*288):
        now=T0+300*i; M={}                                                                    # bar i-1 has just closed; its 'minute' ends on a 5-minute mark
        o,c=P[i-1],P[i]
        for j in range(NC): M[coins[j]]=np.array([[now-60,o[j],max(o[j],c[j])*(1+wig[i-1,j,0]),min(o[j],c[j])*(1-wig[i-1,j,1]),c[j]]])
        F.replay(S,M,now,L.walk); L.settle(S,M,{},now)
        if i in by:
            q={coins[j]:(P[i,j],.0002,False,'X') for j in range(NC)}; L.handle(S,[{"trigger":trig[d],"variant":"BASE","coin":coins[j],"te":now,"m":{}} for _,j,d in by[i]],now,q,X(),lambda c:float(s[i-1]*np.sqrt(12)),'x')
        L.mark(S); F.update(S,now,log=lambda *a:None); A.referee(S,now,log=lambda *a:None)
        if fast is None and S["fast"]["passed"]: fast=i/288
        if exam is None and any(a["status"]=="passed" for a in S["arms"].values()): exam=i/288
        if fast and exam: break
    Z=S["fast"]; return dict(fast=fast,exam=exam,top=Z["fam"][fam]["top"],money=Z["fam"][fam].get("money"),n=Z["fam"][fam]["n"],arms=[F.evidence(Z["arms"][a]["w"]) for a in F.CORE_ARMS[fam]],lo=[F.evidence(Z["arms"][a]["lo"]) for a in F.CORE_ARMS[fam]],mean=[round(100*S["arms"][a]["sumR"]/max(1,S["arms"][a]["n"]),3) for a in F.CORE_ARMS[fam]],skill=Z["fam"][fam].get("skill"),ret=[a for a,x in S["arms"].items() if x["status"]=="retired"],los=list(Z["losing"]))
if __name__=='__main__':
    t=time.time(); r=play(0,30,16,0.0); print(round(time.time()-t,1),'s',{k:v for k,v in r.items()})
