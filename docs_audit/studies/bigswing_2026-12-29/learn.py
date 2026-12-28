from big import *; a,b="2023-01-01","2025-01-01"; X=load(); m=(ts("2025-01-10")-T0)//H; X={k:X[k][:m] for k in("c","o","h","l","v")}|{"names":X["names"]}; gc.collect(); A=fund_panel(X)[:m]; D=make("/home/claude/op/fac_DRAFT24.pkl",X,A); del X,A; gc.collect(); D.to_pickle("/home/claude/op/big24.pkl"); q=(D.t>=ts(a)).values
for n in PLAYS: print(f"any coin, any time: {n}: long {100*np.nanmean(D[f'r|{n}|L'][q]):+.2f}%, short {100*np.nanmean(D[f'r|{n}|S'][q]):+.2f}%, forced {np.mean(D[f'x|{n}|L'][q]):.0%}/{np.mean(D[f'x|{n}|S'][q]):.0%}",flush=True)
for n in PLAYS:
    W=learn(D,n,a,b,2); np.save(f"/home/claude/op/big24_{list(PLAYS).index(n)}.npy",W); print()
    for p in(1,4):
        tell2(f"{n}, {'ONE' if p==1 else 'PACK of 4'}",play(D,W,n,a,b,p),n); c=[tell2("",play(D,W,n,a,b,p,np.random.default_rng(s)),n,False)[0] for s in range(6)]; print(f"      random coin, same draft and side: {100*np.mean(c):+.2f}% (from {100*min(c):+.2f} to {100*max(c):+.2f})",flush=True)
print("FINISHED")
