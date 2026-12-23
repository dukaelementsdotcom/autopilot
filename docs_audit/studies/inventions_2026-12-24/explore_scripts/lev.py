import sys; sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/inventions_2026-12-24')
from lib import *; from signals import *; import warnings; warnings.simplefilter("ignore")
Z='/home/claude/inv/z'; N=day(2026,12)*D; wd=lambda d:((T0//86400+d)+3)%7
EV={}  # name -> list of events: (t, [(side, entry, exit, worst adverse, fund)])
def leg(X,s,t,e,c,fund=0):
    o=X["o"][t,c]; x=X["o"][e,c]; adv=(1-np.nanmin(X["l"][t:e,c])/o) if s>0 else (np.nanmax(X["h"][t:e,c])/o-1); return (s*(x/o-1)-fund,adv)
X=load(Z,SHARE,N); X["btc"]=load(Z,["BTCUSDT"],N)["o"][:,0]; o=X["o"]; v=np.nan_to_num(X["v"]); ix=lambda s:[SHARE.index(k+"USDT") for k in s.split() if k+"USDT" in SHARE]
KR=ix("SAMSUNG SKHYNIX"); US=ix("MU SNDK SOXL WDC SMH DRAM MRVL AMD NVDA TSM AVGO INTC KORU EWY SKHY"); U2=US[:12]; CR=ix("MSTR COIN CRCL HOOD MARA IREN BMNR HUT CYPH MSTU"); bt=X["btc"]
for nm in("BATON","BACK","THERMO"): EV[nm]=[]
for d in range(day(2026,3,10),day(2026,12)-3):
    w=wd(d)
    if w<5 and d>=day(2026,6,3):
        a,m,e=d*D,d*D+3,d*D+15; g=np.nanmean(np.log(o[m,KR]/o[a,KR]))-np.nanmean(np.log(o[m,US]/o[a,US]))
        if abs(g)>=.005: EV["BATON"].append((m,[leg(X,np.sign(g),m,e,c) for c in US if np.isfinite(o[m,c]*o[e,c])]))
        if w<4:
            a,m,e=d*D+13,d*D+21,d*D+31; g=np.nanmean(np.log(o[m,U2]/o[a,U2]))-np.nanmean(np.log(o[m,KR]/o[a,KR]))
            if abs(g)>=.01: EV["BACK"].append((m,[leg(X,np.sign(g),m,e,c) for c in KR]))
    if w<4:
        a,m,e=d*D+21,d*D+32,d*D+39; R=np.diff(np.log(o[a-240:a+1,CR]),axis=0); B=np.diff(np.log(bt[a-240:a+1])); L=[]
        for q,c in enumerate(CR):
            r=R[:,q]
            if np.isfinite(r).sum()<200 or not np.isfinite(o[[a,m,e],c]).all() or v[a-120:a,c].sum()/5<2e6: continue
            r4=np.nan_to_num(r).reshape(-1,4).sum(1); b4=B.reshape(-1,4).sum(1); g=(r4*b4).mean()/(b4**2).mean()*np.log(bt[m]/bt[a])-np.log(o[m,c]/o[a,c])
            if abs(g)>=.01: L.append(leg(X,np.sign(g),m,e,c))
        if L: EV["THERMO"].append((m,L))
names=coins(); b=names.index("BTCUSDT"); X=load(Z,names,N); o=X["o"]; v=np.nan_to_num(X["v"]); cv=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0); cf=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),X["fund"]]),0)
P=np.full((2,N,len(names)),np.nan,"float32"); iv=np.full((N,len(names)),8,"int8")
for j,s in enumerate(names):
    a=np.load(f"p/{s}.npy")
    if len(a): i=((a[:,0]-T0)//H).astype(int); ok=(i>=0)&(i<N); P[0,i[ok],j]=a[ok,4]; P[1,i[ok],j]=a[ok,3]
    g=np.load(f"{Z}/{s}.npz")["f"]
    if len(g)>2:
        ti=np.round((g[:,0]-T0)/H).astype(int); gap=np.diff(ti,prepend=ti[0]-8)
        for q in range(1,len(ti)):
            a,e=max(ti[q],0),min(ti[q+1] if q+1<len(ti) else N,N)
            if e>a: iv[a:e,j]=np.clip(gap[q],1,8)
EV["TIDE8"]=[]; EV["FIRE"]=[]; last=np.full(len(names),-999)
for t in range(day(2021,1)*D,N-10):
    if t%8==4:
        m=np.nan_to_num(P[0,t-4:t]).mean(0); j=[c for c in np.flatnonzero((np.abs(m)>=.004)&(iv[t-1]==8)&(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t])&np.isfinite(o[t+4])) if c!=b]
        if j: EV["TIDE8"].append((t,[leg(X,1 if m[c]<0 else -1,t,t+4,c) for c in j]))
    base=np.nan_to_num(P[0,t-25:t-1]).mean(0); act=(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]); act[b]=False; hit=act&(base-P[1,t-1]>=.02)
    if act.sum()>=20 and hit.sum()>=.2*act.sum():
        L=[c for c in np.flatnonzero(hit) if t-last[c]>=24 and np.isfinite(o[t+4,c])]
        for c in L: last[c]=t
        if L: EV["FIRE"].append((t,[leg(X,1,t,t+4,c,cf[t+5,c]-cf[t+1,c]) for c in L]))
cost={"BATON":.0014,"BACK":.0014,"THERMO":.0016,"TIDE8":.0025,"FIRE":.0025}
J={"BATON":day(2026,9,15)*D,"BACK":day(2026,9,15)*D,"THERMO":day(2026,9,15)*D,"TIDE8":day(2024,1)*D,"FIRE":day(2024,1)*D}
for nm,E in EV.items():
    for per,sel in(("explore",[e for e in E if e[0]<J[nm]]),("unseen",[e for e in E if e[0]>=J[nm]])):
        if not sel: continue
        r=np.array([np.mean([x for x,_ in l]) for _,l in sel])-cost[nm]; out=f"{nm:7s}{per:8s} events {len(sel):4d} legs {np.mean([len(l) for _,l in sel]):5.1f} mean/event {100*r.mean():+.2f}% t {r.mean()/r.std(ddof=1)*len(r)**.5:+.2f} won {100*(r>0).mean():.0f}% |"
        for L in(20,15,10,5,2):
            cap=1/L-.005; g=np.array([np.mean([(-cap if a>=cap else x)-cost[nm]*(a<cap) for x,a in l]) for _,l in sel]); eq=np.cumprod(np.maximum(1+.3*L*g,1e-6)); pk=np.maximum.accumulate(np.r_[1,eq])[1:]; out+=f" {L}x: x{eq[-1]:.2f} fall {100*(1-eq/pk).max():.0f}% liq {100*np.mean([a>=cap for _,l in sel for _,a in l]):.0f}% |"
        print(out)
