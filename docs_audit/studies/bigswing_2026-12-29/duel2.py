from duel import *; a,b="2023-01-01","2025-01-01"; X=load(); m=(ts("2025-01-10")-T0)//H; X={k:X[k][:m] for k in("c","o","h","l","v")}|{"names":X["names"]}; A=fund_panel(X)[:m]; G=shields(X,A); w=World(X,A,G); del X; gc.collect(); D=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl")[["i","j","t"]]; DR=drafts(D,np.load("/home/claude/op/fac_DRAFT24.npy"),a,b)
for k in(1,2,4):
    for tp in(.05,.10,None): report(f"OWN POT {k}v{k} target {tp or 'none'}",simulate(w,DR,"DUEL",k,tp,.75,die=.045))
for k in(6,8):
    for tp in(.025,.05,None): report(f"WIDER {k}v{k} target {tp or 'none'}",simulate(w,DR,"DUEL",k,tp,.75))
