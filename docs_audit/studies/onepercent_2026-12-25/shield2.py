from shield import *
a,b="2023-01-01","2025-01-01"; D=deep(); D=D[D.t<ts("2025-01-01")].reset_index(drop=True); P=np.load("/home/claude/op/d24_ten.npy"); PB=np.load("/home/claude/op/d24_btc.npy")
for pl in(3,5,8,12,20):
    for bar in(.0075,.01,.0125): show(f"ten, {pl} places, bar {100*bar:g}%",pick(D,P,"ten",bar,a,b,pl),"ten",a,b,(5,10),pl)
for pl,sd in((8,5),(8,4),(12,6),(12,8)): show(f"ten, {pl} places, max {sd} a side",pick(D,P,"ten",.01,a,b,pl,range(6),sd),"ten",a,b,(5,10),pl)
for pl in(5,8,12): show(f"both learners' mean, {pl} places",pick(D,(P+PB)/2,"ten",.01,a,b,pl),"ten",a,b,(5,10),pl)
rng=np.random.default_rng(0)
for z in range(3): Q=P.copy(); m=np.isfinite(Q[:,0]); Q[m]=Q[m][rng.permutation(m.sum())]; show(f"PLACEBO: predictions shuffled {z}",pick(D,Q,"ten",.01,a,b,5),"ten",a,b,(5,10),5)
