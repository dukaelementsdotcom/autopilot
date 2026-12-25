"""inside the disbelief (most accounts short while the coin has risen), 2022-2024: size of the move, and what makes it better"""
from look2 import *
X=load(); A=fund_panel(X); EX=[(.10,.08,24),(.15,.10,48),(.20,.10,72),(.15,.05,48),(.30,.10,96)]
def L_(I,J,s,ex): return sim(I,J,s*np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex)
for lim in(.10,.15,.20,.30,.45):
    E=[e for e in events(X,lim) if ts("2022-01-01")<=e[0]*H+T0<CUT-5*86400 and e[2]>0]; D=hold(X,E); I=np.array([e[0] for e in E]); J=np.array([e[1] for e in E]); t=I*H+T0; r=np.exp(D.crowd.values); y=pd.to_datetime(t,unit="s").year.values
    for nm,q in (("<0.6",r<.6),("<0.7",r<.7),("0.7-0.9",(r>=.7)&(r<.9)),(">2.5",r>2.5)):
        s=-1 if nm==">2.5" else 1; R=[L_(I[q],J[q],s,ex) for ex in EX]; print(f"+{100*lim:.0f}% ratio {nm:8s} n {q.sum():4d} days {len(np.unique(t[q]//86400)):3d} {'short' if s<0 else 'long'} "+" ".join("%+.2f(%+.1f)"%tw(x,t[q]) for x in R)+" | 15/10/48 by year "+str([float(round(100*np.nanmean(R[1][y[q]==a]),1)) for a in(2022,2023,2024)]),flush=True)
    if lim==.20:
        F_=pd.concat([feats(X,E,A),D],axis=1); q=r<.8; Z=F_[q].reset_index(drop=True); a=L_(I[q],J[q],1,EX[1]); b=L_(I[q],J[q],1,EX[0]); keep=[]
        for f in Z:
            x=Z[f].values; m=np.nanmedian(x); lo,hi=x<=m,x>m; keep.append((f,"10/8/24 low %+.2f(%+.1f) high %+.2f(%+.1f)"%(*tw(b[lo],t[q][lo]),*tw(b[hi],t[q][hi])),"15/10/48 low %+.2f(%+.1f) high %+.2f(%+.1f)"%(*tw(a[lo],t[q][lo]),*tw(a[hi],t[q][hi])),m))
        KEEP=keep
print("inside ratio <0.8 after +20%, halves:"); [print(f"  {k[0]:11s} median {k[3]:.4g} {k[1]} | {k[2]}") for k in KEEP]
