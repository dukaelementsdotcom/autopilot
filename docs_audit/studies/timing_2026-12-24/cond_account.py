from cond_wf import *
z=np.load("/home/claude/inv/cond_judge.npz"); w4=np.load("/home/claude/inv/cond_wf24.npz"); ex=np.load("/home/claude/inv/cond_ex.npz")
A=trade(np.where(ex["e"]>=idx(2024,1,1),w4["p"],np.nan),bar(w4["p"],ex["e"],1),ex["e"],ex["j"],w4["Lo"],w4["Sh"],(w4["hl"],w4["hs"]),3); B=np.load("/home/claude/inv/CONDUCTOR.npy")
def acct(t,L,mx):
    """30% margin per trade, at most mx open; a 3% stop is inside the liquidation distance at 10x to 20x"""
    eq=500.;pk=500.;dd=0;op=[];n=0;curve=[]
    ev=[]; 
    for e,j,s,r,h in t:
        op=[x for x in op if x>e]
        if len(op)>=mx: continue
        op.append(e+h); ev.append((e+h,r)); n+=1
    for _,r in sorted(ev): eq=max(eq*(1+.3*L*r),0.01); pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return n,eq,dd
for nm,t in(("2024 (explore)",A),("2025-2026 (sealed exam)",B)):
    for mx in(1,3): print(nm,"at most",mx,"open:",*[f"| {L}x: {acct(t,L,mx)[0]} trades $500 -> ${acct(t,L,mx)[1]:.0f}, fell {100*acct(t,L,mx)[2]:.0f}%" for L in(10,15,20)])
t=B; m=np.unique(np.array([time.gmtime(T0+int(x)*300)[:2] for x in t[:,0]]),axis=0); 
R={}; 
for x in np.vstack([A,B]): k=time.strftime("%Y-%m",time.gmtime(T0+int(x[0])*300)); R.setdefault(k,[]).append(x[3])
print("by month: trades, mean %",{k:(len(v),round(100*np.mean(v),2)) for k,v in sorted(R.items())}); d=np.unique(B[:,0].astype(int)//288); print("days with a trade in 2025-26:",len(d),"of 721; wins hit +3%:",round(100*(B[:,3]>.028).mean()),"% stops:",round(100*(B[:,3]<-.03).mean()),"%")
