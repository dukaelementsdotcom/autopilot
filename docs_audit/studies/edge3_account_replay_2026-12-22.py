import sys, numpy as np, importlib.util
B="/home/claude/autopilot/docs_audit/studies/"; sp=importlib.util.spec_from_file_location("e3",B+"edge3_lib_2026-12-22.py"); E=importlib.util.module_from_spec(sp); sp.loader.exec_module(E); X=E.X
sys.path.insert(0,"/home/claude/autopilot"); from rm import config as C_
S,Z,FR,F8,rk=X.load(sys.argv[1],60); live=[c+"USDT" for c in C_.COINS if c not in C_.DEAD]; k=[S.index(s) for s in live if s in S]; print("live coins with data",len(k)); S=[S[i] for i in k]; O,Hh,L,C=(Z[q][k].astype(float) for q in("O","H","L","C")); FR,F8=FR[k],F8[k]; CF=np.cumsum(FR,1).astype(float); n=len(S); b=S.index("BTCUSDT")
Cp=X.sh(C); lc=np.log(Cp); dv=X.roll(lc-X.sh(lc),168,"std",120)*24**.5; btc=np.tile(Cp[b]>X.roll(Cp[b:b+1],1200,"mean",960)[0],(n,1)); edge=lambda c:c&~np.concatenate([np.zeros((n,1),bool),c[:,:-1]],1)
sg={1:edge(Cp>X.roll(X.sh(Hh,2),168,"max"))&btc&(dv<=.025),-1:edge(Cp<X.roll(X.sh(L,2),168,"min"))&~btc&(F8>=.9e-4)&(dv<=.025)}
T=[]
for sd,m in sg.items():
    for s in range(n):
        d=X.hr("2020-03-01")
        for e in np.flatnonzero(m[s]):
            if e<d: continue
            g,x=E.sim2(O[s],Hh[s],L[s],C[s],e,sd,.04,2.0,0.0,720)
            if x>=0 and g==g: T.append((e,x,sd,s,g-X.FEE-sd*(CF[s,x]-CF[s,e-1]),dv[s,e])); d=x+1
T.sort(); A=np.array(T); yr=1970+(X.T0+A[:,0]*3600)/86400/365.2425
print("ALL LIVE COINS 2020-03..2026-11 (includes explored data: not a test)")
for y in range(2020,2027):
    for sd in(1,-1):
        q=A[(yr.astype(int)==y)&(A[:,2]==sd)]
        if len(q): print(y,"long " if sd>0 else "short",len(q),f"{q[:,4].mean()*100:+.2f}% win {np.mean(q[:,4]>0)*100:.0f}%",end=" | ")
    print()
def acct(size,maxopen,who=(1,-1)):
    eq=1.0; op=[]; pk=1; dd=0; nn=0
    for e,x,sd,s,r,_ in A:
        if sd not in who: continue
        for o in [o for o in op if o[0]<=e]: eq*=1+o[1]*size; op.remove(o); pk=max(pk,eq); dd=max(dd,1-eq/pk)
        if len(op)<maxopen: op.append((x,r)); nn+=1
    for o in op: eq*=1+o[1]*size
    return f"x{eq:.2f} max fall {dd:.0%} trades {nn}"
for lab,size,mo in(("Arbiter record size: 2% of the account at the 4% stop, up to 5 at once",.5,5),("Blitz size 30% x 20, one at a time",6,1)):
    for w in((1,-1),(1,),(-1,)): print(lab,w,acct(size,mo,w))
