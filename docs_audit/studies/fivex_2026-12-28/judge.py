from run5 import *; a,b="2025-01-01","2026-12-01"; RD,_,RS=pickle.load(open("/home/claude/op/three_lanes.pkl","rb")); K,CAP,MU=1.24,.9,1.5; P,S0=tests(RS+RD,a,b); mean=P[3].mean(); print("trades",len(P[0]),"mean",round(100*mean,2),"| swing now",round(swing(P,a,b),2))
Z=many(P,S0,K,CAP,MU); say("THE 5X RUN, frozen",Z); y=pd.to_datetime(S0*H+T0,unit="s")
for nm,q in(("  2025",y.year==2025),("  2026",y.year==2026),("  started Aug 2026 or later",y>=pd.Timestamp("2026-08-01"))): say(nm,Z[q])
say("  half the edge (what the reviewers expect live)",many(P,S0,K,CAP,MU,shift=mean/2)); say("  no edge",many(P,S0,K,CAP,MU,shift=mean)); print("  spread of the ends: "+", ".join(f"{p}%: {np.percentile(Z[:,0],p):.2f}x" for p in(10,25,50,75,90)))
def bank(shift,f,G=5.,hours=720):
    """one run after the other; every run gets the share f of the bank, the rest waits"""
    out=[]; I,L,M,r,J=P; M2=M-shift*np.minimum(np.arange(1,51)[None]/L[:,None],1)
    for off in range(0,30,2):
        t=S0[0]+off*24; B=1.; n=0; lo=1.; pk=1.
        while t<=S0[-1]: e=run(int(t),hours,G,K,CAP,MU,I,L,M2,J,0,0.); B*=1-f+f*e[0]; pk=max(pk,B); lo=min(lo,B/pk); t+=e[1]+24; n+=1
        out.append((B**(720/(t-S0[0])),n,1-lo))
    o=np.array(out); return np.median(o[:,0]),o[:,0].min(),o[:,1].mean(),np.median(o[:,2])
print("\nrun after run, the bank a month (middle of 15 starting days | worst), deepest fall of the bank")
for nm,sh in(("full edge",0),("half edge",mean/2)):
    for f in(.25,.5,.75,1.): m,w,n,d=bank(sh,f); print(f"  {nm}, {int(100*f)}% of the bank in each run: {m:.2f}x | {w:.2f}x, {n:.0f} runs, fall {100*d:.0f}%")
