from more import *
print("\nWITH A 5x GOAL: which sweep? (brake and floor always on)")
for nm,sw,fl in(("half banked at 2x",2.,.5),("half banked at 3x",3.,.5),("no early sweep, floor 50%",1e9,.5),("no early sweep, floor 60%",1e9,.6)):
    K.SWEEP=sw; K.FLOOR=fl; o=[]
    for gen in(lambda:pick(up,150),lambda:np.r_[pick(up,60),pick(dn,90)],lambda:np.r_[pick(up,30),pick(dn,120)],lambda:pick(dn,150),lambda:pick(mid,150)): a=np.array([goal(gen(),True) for _ in range(1000)]); o.append(f"{(a>=5).mean():.0%} / x{a.mean():.2f}")
    print(f"  {nm}: 5x reached / mean end | good {o[0]} | flips at 60 {o[1]} | flips at 30 {o[2]} | dead {o[3]} | mixed {o[4]}")
a=np.array([goal(pick(mid,150),False) for _ in range(1000)]); print(f"  no rule at all, mixed: {(a>=5).mean():.0%} / x{a.mean():.2f}, under 0.3x {(a<.3).mean():.0%}")
K.SWEEP=1e9; K.FLOOR=.5
for g in(None,5.): S=K.new(500.,500*g if g else None); T=[500.]; [ (lambda m: (K.book(S,m,x) if m>0 else None, K.shadow(S,x), T.append(K.total(S))))(K.size(S)[0]) for x in r]; T=np.array(T); print("  BLITZ itself, brake + floor"+(", all banked at 5x" if g else ", no goal"),f"$500 -> top ${T.max():,.0f} -> ${T[-1]:,.0f}, worst fall {(1-T/np.maximum.accumulate(T)).max():.0%}",S["over"] or "")
