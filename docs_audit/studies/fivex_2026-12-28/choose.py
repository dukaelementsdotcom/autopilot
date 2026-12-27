from run5 import *; a,b="2023-01-01","2025-01-01"; J=deep(); J=J[J.t<ts(b)].reset_index(drop=True); S=np.load("/home/claude/op/d24_ten.npy")[:len(J)]; RS=pick(J,S,"ten",.01,a,b,4); D=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl"); RD=pick(D,np.load("/home/claude/op/fac_DRAFT24.npy"),"ten",.005,a,b,8); del D
P,S0=tests(RS+RD,a,b); K=swing(P,a,b); print("trades",len(P[0]),"mean",round(100*P[3].mean(),2),"sd",round(100*P[3].std(),1),"| K",round(K,2),"| month's edge in swings",round(P[3].mean()*len(P[0])/24.3/K,2))
for cap in(.5,.7,.9):
    for mult in(.5,.75,1.,1.5): say(f"cap {cap} mult {mult}",many(P,S0,K,cap,mult))
for f in(.25,.5,1.,1.5,2.): say(f"fixed share {f} of the pot a trade",many(P,S0,K,.9,1,mode=1,fix=f))
say("no edge at all, cap .9 mult 1",many(P,S0,K,.9,1.,shift=P[3].mean()))
