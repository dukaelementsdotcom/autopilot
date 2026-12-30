import sys,json,gzip,numpy as np; sys.path.insert(0,"/home/claude/autopilot"); import rm.ratchet as K
B=np.load("/home/claude/pm/blitz.npy"); rng=np.random.default_rng(1)
def play(r,t0=None,t1=None,rule=True):
    """r = result on margin of each signal in order; shadows are known only once closed"""
    S=K.new(1.0); v=[1.0]; pend=[]
    for i,x in enumerate(r):
        if t0 is not None:
            for y in [y for y in pend if t1[y]<=t0[i]]: K.shadow(S,r[y]); pend.remove(y)
        if rule: m,_=K.size(S)
        else: m=.3*S["pot"]
        if m>0:
            if rule: K.book(S,m,x)
            else: S["pot"]+=m*max(x,-1)
        if t0 is None: K.shadow(S,x)
        else: pend.append(i)
        v.append(K.total(S))
    v=np.array(v); top=np.maximum.accumulate(v); return v[-1],(1-v/top).max(),v.max(),S["over"]
def many(gen,name,n=2000):
    a=[];b=[]
    for _ in range(n): x=gen(); a.append(play(x,rule=False)[:2]); b.append(play(x)[:2])
    a,b=np.array(a),np.array(b); f=lambda q:f"end middle x{np.median(q[:,0]):.2f}, mean x{q[:,0].mean():.2f}, worst fall middle {np.median(q[:,1]):.0%}, fall over 77%: {(q[:,1]>.77).mean():.0%}, biggest fall {q[:,1].max():.0%}"; print(f"{name}\n   without: {f(a)}\n   ratchet: {f(b)}",flush=True)
r=B[:,1]; p=int(B[0,2]); up,dn=r[:p],r[p:]; pick=lambda x,n:rng.choice(x,n); mid=np.concatenate([up,dn])
def main():
    many(lambda:pick(up,150),"GOOD EDGE for 150 trades (Blitz's first 63 trades reshuffled)"); many(lambda:np.r_[pick(up,60),pick(dn,90)],"EDGE FLIPS after 60 trades"); many(lambda:pick(dn,150),"DEAD EDGE from the start"); many(lambda:pick(mid,150),"MIXED (all 153)")
    for rule in(False,True): e,f,m,o=play(r,rule=rule); print("BLITZ itself, one trade after the other,","ratchet" if rule else "without",f"$500 -> top ${500*m:,.0f} -> ${500*e:,.0f}, worst fall {f:.0%}",o or "")
def lab():
    T=[json.loads(x) for x in gzip.open("/home/claude/pm/it.gz","rt")]+json.load(open("/home/claude/pm/imp.json"))["closed"]; A={}
    for x in T: A.setdefault(x["arm"],{})[(x["coin"],x["t"])]=x
    q=[]
    for k,d in A.items():
        d=sorted(d.values(),key=lambda x:x["t"]); s=[]; free=0
        for x in d:
            if x["t"]>=free: s.append(x); free=x["exitT"]                                                   # one trade at a time
        if len(s)<40: continue
        x=np.array([max(20*z["r"],-1) for z in s]); t0=[z["t"] for z in s]; t1=[z["exitT"] for z in s]; a=play(x,t0,t1,False); b=play(x,t0,t1); q.append((k,len(s),a[0],a[1],b[0],b[1],len(x)))
    q=np.array([z[1:] for z in q]); print(f"LAB: {len(q)} paper records with 40+ trades one at a time ({q[:,0].mean():.0f} trades each)\n   without: middle end x{np.median(q[:,1]):.2f}, mean x{q[:,1].mean():.2f}, middle worst fall {np.median(q[:,2]):.0%}, fall over 77%: {(q[:,2]>.77).sum()}\n   ratchet: middle end x{np.median(q[:,3]):.2f}, mean x{q[:,3].mean():.2f}, middle worst fall {np.median(q[:,4]):.0%}, fall over 50%: {(q[:,4]>.5001).sum()}\n   ended higher with it: {(q[:,3]>q[:,1]).sum()} of {len(q)}")
    w=q[:,1]>1; print("   records that made money without it:",w.sum(),"middle end",np.median(q[w,1]).round(2),"->",np.median(q[w,3]).round(2)) if w.any() else print("   none of them made money without it")
if __name__=="__main__":
    main(); lab()
    print("NEIGHBOURS (good edge | flip): middle end, middle worst fall"); 
    for nm,kw in(("rule",{}),("sweep 1.5x",dict(SWEEP=1.5)),("sweep 3x",dict(SWEEP=3.)),("10 trades",dict(N=10)),("40 trades",dict(N=40)),("floor 40%",dict(FLOOR=.4)),("floor 60%",dict(FLOOR=.6))):
        old={k:getattr(K,k) for k in kw}; [setattr(K,k,v) for k,v in kw.items()]; o=[]
        for gen in(lambda:pick(up,150),lambda:np.r_[pick(up,60),pick(dn,90)]): z=np.array([play(gen())[:2] for _ in range(500)]); o.append(f"x{np.median(z[:,0]):.2f}, {np.median(z[:,1]):.0%}")
        print("  ",nm,"|".join(o)); [setattr(K,k,v) for k,v in old.items()]
