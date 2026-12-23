"""THE JUDGE: the five frozen rules, 2024-01 to 2026-11, opened once. usage: judge.py <z folder> <premium folder>"""
import sys; from lib import *; from signals import *; import warnings,json,math; warnings.simplefilter("ignore")
Z,PF=sys.argv[1:3]; N=day(2026,12)*D; lo=day(2024,1)*D; Y1=day(2025,12)*D; COST=.0025
def tp(x,w):
    u=np.unique(w); s=np.array([x[w==k].sum() for k in u]); t=s.mean()/s.std(ddof=1)*len(s)**.5
    from scipy.stats import t as Tt
    return float(t),float(Tt.sf(t,len(s)-1)),len(u)
OUT={}
def rep(nm,x,t,per="trade"):
    x=np.array(x); t=np.array(t); tt_,p,wk=tp(x,t//168); y={k:[int(((t>=a*D)&(t<b*D)).sum()),round(100*float(x[(t>=a*D)&(t<b*D)].mean()),2)] for k,a,b in(("2024",day(2024,1),day(2025,1)),("2025",day(2025,1),day(2026,1)),("2026",day(2026,1),day(2026,12))) if ((t>=a*D)&(t<b*D)).any()}
    l=x[t>=Y1]; OUT[nm]=dict(n=len(x),weeks=wk,mean=round(100*float(x.mean()),3),median=round(100*float(np.median(x)),3),won=round(100*float((x>0).mean()),1),t=round(tt_,2),p=p,last12=[len(l),round(100*float(l.mean()),3) if len(l) else None],years=y,per=per); print(nm,json.dumps(OUT[nm]),flush=True)
names=coins(); b=names.index("BTCUSDT"); X=load(Z,names,N); o=X["o"]; v=np.nan_to_num(X["v"]); cv=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0); cf=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),X["fund"]]),0)
P=np.full((3,N,len(names)),np.nan,"float32"); iv=np.full((N,len(names)),8,"int8")
for j,s in enumerate(names):
    a=np.load(f"{PF}/{s}.npy")
    if len(a): i=((a[:,0]-T0)//H).astype(int); ok=(i>=0)&(i<N); P[0,i[ok],j]=a[ok,4]; P[1,i[ok],j]=a[ok,3]
    g=np.load(f"{Z}/{s}.npz")["f"]
    if len(g)>2:
        ti=np.round((g[:,0]-T0)/H).astype(int); gap=np.diff(ti,prepend=ti[0]-8)
        for q in range(1,len(ti)):
            a,e=max(ti[q],0),min(ti[q+1] if q+1<len(ti) else N,N)
            if e>a: iv[a:e,j]=np.clip(gap[q],1,8)
# 1 toll tide
x=[];w=[];sd_=[];I_=[]
for t in range(lo,N-10):
    for I in(8,4):
        if t%I!=I//2: continue
        k=I//2; m=np.nan_to_num(P[0,t-k:t]).mean(0); j=np.flatnonzero((np.abs(m)>=.004)&(iv[t-1]==I)&(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t])&np.isfinite(o[t+k])); j=j[j!=b]; s=np.where(m[j]<0,1,-1); x+=list(s*(o[t+k,j]/o[t,j]-1)-COST); w+=[t]*len(j); sd_+=list(s); I_+=[I]*len(j)
rep("TOLL TIDE",x,w); x=np.array(x); w=np.array(w); sd_=np.array(sd_); I_=np.array(I_)
for nm,q in(("long side",sd_>0),("short side",sd_<0),("8h toll",I_==8),("4h toll",I_==4)): print("   ",nm,q.sum(),round(100*x[q].mean(),3) if q.any() else None)
# 2 fire sale
x=[];w=[];last=np.full(len(names),-999)
for t in range(lo,N-5):
    base=np.nan_to_num(P[0,t-25:t-1]).mean(0); act=(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]); act[b]=False; hit=act&(base-P[1,t-1]>=.02)
    if act.sum()<20 or hit.sum()<.2*act.sum(): continue
    for q in np.flatnonzero(hit):
        if t-last[q]>=24 and np.isfinite(o[t+4,q]): last[q]=t; x.append(o[t+4,q]/o[t,q]-1-(cf[t+5,q]-cf[t+1,q])-COST); w.append(t)
rep("FIRE SALE",x,w); dd=sorted({t//24 for t in w}); print("    days",len(dd),{time.strftime('%Y-%m-%d',time.gmtime(T0+d*86400)):[sum(1 for t in w if t//24==d),round(100*np.mean([a for a,t in zip(x,w) if t//24==d]),2)] for d in dd})
# 3, 4 daily books
live=ok_days(X); s0=day(2024,1)-40; sub={k:(X[k][s0*D:]) for k in X}; S=scores(sub,live[s0:],b)
for nm,k,q in(("PAYING TO LOSE","lose",.1),("TEFLON","teflon",.03)):
    R=run(hold(rank_book(S[k],live[s0:],q),3),sub); a=40; r=R["net"][a:-1]; rep(nm,r,(np.arange(len(r))+day(2024,1))*D,"day per dollar held"); print("    a year",stat(R,a,len(R["net"])-1))
# 5 baton
X=load(Z,SHARE,N); o=X["o"]; ix=lambda *a:[SHARE.index(k+"USDT") for k in a]; KR=ix("SAMSUNG","SKHYNIX"); US=ix(*"MU SNDK SOXL WDC SMH DRAM MRVL AMD NVDA TSM AVGO INTC KORU EWY SKHY".split()); x=[];w=[]
for d in range(day(2026,9,15),day(2026,12)-1):
    if ((T0//86400+d)+3)%7>=5: continue
    a,m,e=d*D,d*D+3,d*D+15; k=np.nanmean(np.log(o[m,KR]/o[a,KR])); g=k-np.nanmean(np.log(o[m,US]/o[a,US]))
    if np.isfinite(g) and abs(g)>=.005: x.append(np.sign(g)*np.nanmean(o[e,US]/o[m,US]-1)-COST); w.append(d*D)
rep("BATON",x,w,"day")
o_=sorted(OUT,key=lambda k:OUT[k]["p"]); run_=0
for i,k in enumerate(o_): run_=max(run_,min(1,OUT[k]["p"]*(len(o_)-i))); OUT[k]["holm"]=round(run_,4); OUT[k]["PASS"]=bool(run_<=.05 and (OUT[k]["last12"][1] or -1)>0)
print("\nVERDICT"); [print(k,OUT[k]["mean"],"t",OUT[k]["t"],"holm p",OUT[k]["holm"],"last 12 months",OUT[k]["last12"],"PASS" if OUT[k]["PASS"] else "fail") for k in o_]
json.dump(OUT,open("judge.json","w"),indent=1)
