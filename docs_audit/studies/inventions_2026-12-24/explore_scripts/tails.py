import sys; sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/inventions_2026-12-24')
from lib import *; from signals import *; import warnings; warnings.simplefilter("ignore")
end=day(2024,1); names=coins(); X=load('/home/claude/inv/z',names,end*D+D); live=ok_days(X)[:end]; S=dict(np.load('/home/claude/inv/explore_scores.npz')); a=day(2021,1)
def show(nm,sc,q,n):
    P=run(hold(rank_book(sc,live,q),n),X); s=stat(P,a,end-1); y=[stat(P,day(k,1),min(day(k+1,1),end-1))["yr"] for k in(2021,2022,2023)]; print(nm.ljust(26),q,n,"d",{k:s[k] for k in("t","yr","sh","gross","fund","turn","fall")},y,flush=True)
F={"listen FADED":-S["listen"],"pushers win (hand rev)":-S["hand"],"small feet win":-S["feet"],"air wins":-S["stone"],"lose":S["lose"],"bleed":S["bleed"],"teflon":S["teflon"]}
for k,x in F.items():
    for q,n in((.03,1),(.03,3),(.1,3) ,(.2,7)): show(k,x,q,n)
z=lambda k:np.nan_to_num(zc(F[k],live))
B=z("listen FADED")+z("pushers win (hand rev)")+z("small feet win")+z("air wins"); B=np.where(live,B,np.nan)
for q,n in((.03,1),(.1,1),(.1,3),(.1,7)): show("REVERSED DETECTIVE",B,q,n)
B=np.where(live,z("lose")+z("bleed")+z("teflon"),np.nan)
for q,n in((.03,3),(.1,3),(.1,7),(.2,7)): show("lose+bleed+teflon",B,q,n)
print(np.round(np.corrcoef([np.where(live,z(k),0).ravel() for k in F]),2))
