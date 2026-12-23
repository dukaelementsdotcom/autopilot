import sys; from lib import *; from signals import *
Z=sys.argv[1]; end=day(2024,1); names=coins(); btc=names.index("BTCUSDT"); X=load(Z,names,end*D+D); live=ok_days(X)[:end]
# hard stop: nothing after Dec 31 2023 (one extra day only closes the last book)
a=day(2021,1); print("coins",len(names),"tradable per day",[int(live[day(y,m)].sum()) for y,m in((2021,1),(2022,1),(2023,1),(2023,12))],flush=True)
S=scores(X,live,btc); np.savez("/home/claude/inv/explore_scores.npz",**S)
for k in S:
    for n in(1,3,7):
        W=hold(rank_book(S[k],live),n); print(k.ljust(8),n,"d",stat(run(W,X),a,end-1),[stat(run(W,X),day(y,1),min(day(y+1,1),end-1))["yr"] for y in(2021,2022,2023)],flush=True)
