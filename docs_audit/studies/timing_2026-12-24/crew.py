from remedy import *
end=idx(2026,12,24); X=data(end); Y,nm,e,j=table(X,idx(2023,1,20)); q0=np.load("/home/claude/inv/cond_judge.npz"); assert (q0["e"]==e).all(); p1=q0["p"]; o,h,l,c=X["o"],X["h"],X["l"],X["c"]; one=np.ones(len(e),np.int64); fr=np.nan_to_num(Y[:,nm.index("busy")])>1.; calm=Y[:,nm.index("mvolup")]<=1.
def bar_n(p,e,pc,days):
    d=e//288; u=np.unique(d); B=np.full(u.max()+1,np.nan); st=np.searchsorted(d,np.arange(u.max()+2)); ab=np.abs(p)
    for x in u:
        v=ab[st[max(x-days,0)]:st[x]]; v=v[np.isfinite(v)]
        if len(v)>3000: B[x]=np.percentile(v,100-pc)
    return B[d]
L=S=None
if len(sys.argv)<2:
    L=play(e,j,one,o,h,l,c,.01,.02,96)[0]; S=play(e,j,-one,o,h,l,c,.01,.02,96)[0]; p3=wf(Y,e,np.where(calm,L-S,np.nan),qstart((2024,10),(2026,10)),end,seeds=(1,)); p3=np.where(calm,p3,np.nan); np.savez("/home/claude/inv/crew.npz",p3=p3,fr=fr,calm=calm)
else: p3=np.load("/home/claude/inv/crew.npz")["p3"]
chk=e>=idx(2025,1,1); m=lambda p:np.where(chk,p,np.nan)
t0=walk(m(p1),bar(p1,e,1),e,j,X); t1=walk(m(p1),bar(p1,e,1),e,j,X,strike=96,skip=fr); t2=walk(m(p1),bar_n(p1,e,.3,5),e,j,X,strike=96,skip=fr); t3=walk(m(p3),bar_n(p3,e,.3,14),e,j,X,strike=96,T=.01,S=.02); YR=(2025,2026)
rep("Conductor as it was",t0,YR); print("     ",worst(t0),"|",acc(t0)); rep("seat 1 with remedies",t1,YR); print("     ",worst(t1),"|",acc(t1)); rep("seat 2",t2,YR); rep("seat 3",t3,YR)
D1=set(t1[:,0]//288); rep("   seat 2 on days without seat 1",t2[[x//288 not in D1 for x in t2[:,0]]],YR); D2=D1|set(t2[:,0]//288); rep("   seat 3 on days without 1 and 2",t3[[x//288 not in D2 for x in t3[:,0]]],YR)
A=np.vstack([np.c_[t,np.full(len(t),k)] for k,t in((1,t1),(2,t2),(3,t3))]); A=A[np.lexsort((A[:,5],A[:,0]))]; op=[]; crew=[]
for r in A:
    op=[x for x in op if x[0]>r[0]]
    if len(op)>=3 or any(x[1]==r[1] for x in op): continue
    op.append((r[0]+r[4],r[1])); crew.append(r)
crew=np.array(crew); rep("THE CREW",crew[:,:5],YR); print("     ",worst(crew[:,:5]),"|",acc(crew[:,:5]),"| 5x",acc(crew[:,:5],5)); print("      trades per seat",[int((crew[:,5]==k).sum()) for k in(1,2,3)])
s=np.array([crew[crew[:,0]//2016==u,3].sum() for u in np.unique(crew[:,0]//2016)]); from scipy.stats import t as Tt; print("      p",round(float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1)),4))
sys.path.insert(0,"../concepts_2026-12-24"); from jam import trades as jt; J=jt("/home/claude/inv/concepts_judge.npz"); JD={int(x[0]//288) for x in J if x[1]>0}; C=set(crew[:,0]//288); n=(end-idx(2025,1,1))//288; print("days with a trade: seat 1",len(D1),"crew",len(C),"crew + Jammed Door",len(C|JD),"of",n)

if len(sys.argv)>1:
    late=[]
    for t,k,sd,r,hh,seat in crew:
        T,S=(.01,.02) if seat==3 else (.03,.03); v=play(np.array([int(t)+1]),np.array([int(k)]),np.array([int(sd)]),o,h,l,c,T,S,96); late.append((t,k,sd,v[0][0],v[1][0] if len(v)>1 else hh))
    late=np.array(late); late=late[np.isfinite(late[:,3])]; rep("crew entered 5 min late",late,YR); print("     ",acc(late))
    M=np.array([(t//288-idx(2025,1,1)//288)//30.44 for t in crew[:,0]]); print("sum % per month",[round(100*crew[M==m,3].sum()) for m in range(24)])
    top=np.sort([crew[crew[:,0]//288==d,3].sum() for d in np.unique(crew[:,0]//288)])[::-1]; print("best 10 days carry",round(100*top[:10].sum()),"of",round(100*top.sum()))
