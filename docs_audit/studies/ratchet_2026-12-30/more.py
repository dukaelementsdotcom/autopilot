import json,numpy as np,test as Q; from test import *; R=json.load(open("/home/claude/pm/mem.json"))["referee"]; q=[]
for k,c in R["chal"].items():
    A=(c or {}).get("acct") or {}; C=[x for x in A.get("closed") or [] if x.get("margin") and x.get("usd") is not None and x.get("exitT") and x.get("t")]
    if k=="blitz" or len(C)<40: continue
    C=sorted(C,key=lambda x:x["t"]); s=[];free=0
    for x in C:
        if x["t"]>=free: s.append(x); free=x["exitT"]
    if len(s)<40: continue
    r=np.array([max(x["usd"]/x["margin"]*20/(x.get("lev") or 20),-1) for x in s]); t0=[x["t"]+3600 for x in s]; t1=[x["exitT"] for x in s]; a=play(r,t0,t1,False); b=play(r,t0,t1); q.append((len(s),a[0],a[1],b[0],b[1])); print(f"  {k}: {len(s)} trades at 20x: x{a[0]:.2f} (fall {a[1]:.0%}) -> ratchet x{b[0]:.2f} (fall {b[1]:.0%})")
q=np.array(q)
if len(q): print(f"REAL PAPER RECORDS of the Arbiter's other contestants: {len(q)} | higher with the ratchet {(q[:,3]>q[:,1]).sum()} | middle end x{np.median(q[:,1]):.2f} -> x{np.median(q[:,3]):.2f} | middle worst fall {np.median(q[:,2]):.0%} -> {np.median(q[:,4]):.0%} | fall over 77%: {(q[:,2]>.77).sum()} -> {(q[:,4]>.77).sum()}")
def goal(r,rule,g=5.):
    S=K.new(1.,g); p=1.
    for x in r:
        if rule:
            m,_=K.size(S)
            if m>0: K.book(S,m,x)
            K.shadow(S,x)
            if S["over"]: return K.total(S)
        else:
            p*=1+.3*max(x,-1)
            if p>=g: return p
    return K.total(S) if rule else p
print("REACHING 5x within 150 trades, everything banked at 5x:")
for nm,gen in(("good edge",lambda:pick(up,150)),("edge flips after 60",lambda:np.r_[pick(up,60),pick(dn,90)]),("edge flips after 30",lambda:np.r_[pick(up,30),pick(dn,120)]),("dead edge",lambda:pick(dn,150))):
    a=np.array([[goal(x,False),goal(x,True)] for x in (gen() for _ in range(2000))]); print(f"  {nm}: 5x reached {(a[:,0]>=5).mean():.0%} without, {(a[:,1]>=5).mean():.0%} with | left with under 0.3x {(a[:,0]<.3).mean():.0%} without, {(a[:,1]<.3).mean():.0%} with | mean x{a[:,0].mean():.2f} / x{a[:,1].mean():.2f}")
