"""python ../liquid_2026-12-30/vault.py (inside fivex_2026-12-28): sprints one after the other, January 2025 - November 2026, real fills"""
import os,sys; sys.path.insert(0,os.getcwd()); sys.argv=["x","five"]; import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("../liquidity_2026-12-30/floors.py").read().split('print("\\nTHE 5X RUN, 333')[0])
keep=(T.vol>=25e6)&(T.spr<=.0015); d=T[(T.lane=="draft")&keep]; s=T[T.lane=="surest"]; A=pd.concat([d.assign(rr=d.n0,gg=d.gap0,hh=d.h0),s.assign(rr=s.n300,gg=s.gap300,hh=s.h300)]).sort_values(["i","sure"],ascending=[True,False]).reset_index(drop=True)
OLD=T.assign(rr=T.n300,gg=T.gap300,hh=T.h300); LV=[(1000,"cs1100",.6),(4000,"cs3000",.5),(1e12,"cs15000",.35)]
def build(D): return {c:pths(D,"rr","gg","hh",c) for _,c,_ in LV}
def sprint(P,t,start,shift): 
    c,cap=next((c,cap) for lim,c,cap in LV if start<lim); I,Le,M,r,J=P[c]; M2=P[(c,"half")] if shift else M; e=run(int(t),720,5.,1.24,cap,1.5,I,Le,M2,J,0,0.); return e[0],e[1]
def chain(P,t,vault,shift=0):
    v=0.;paid=500.;pot=500.;n=[0,0,0];big=500.;low=0.
    while t<S0[-1]:
        e,h=sprint(P,t,pot,shift); x=pot*e; t+=h+12
        if e>=4.99: n[0]+=1; (v:=v+2*pot) if vault else (v:=v+x); pot=3*pot if vault else 0.
        elif e<=.02: n[1]+=1; pot=x
        else: n[2]+=1; pot=x
        if not vault: v+=pot if e<4.99 else 0; pot=0.
        if pot<500: need=500-pot; w=min(v,need); v-=w; paid+=need-w; pot=500.
        big=max(big,pot); low=min(low,v+pot-paid)
    return v+pot-paid,v-paid+500,paid,*n,big
f=lambda Z:f"net result middle ${np.median(Z[:,0]):+,.0f} (worst ${Z[:,0].min():+,.0f}, best ${Z[:,0].max():+,.0f}), ahead in {np.mean(Z[:,0]>0):.0%} | money put in ${np.median(Z[:,2]):,.0f} | 5x reached {np.mean(Z[:,3]):.1f}, bust {np.mean(Z[:,4]):.1f}, time up {np.mean(Z[:,5]):.1f} | largest start ${np.median(Z[:,6]):,.0f}"
S1=S0[:60]
for nm,D in(("LIQUID: Draft with the floor at the hour + Surest First as seen",A),("ORIGINAL: both lanes as they are, 5.5 minutes late",OLD)):
    P=build(D); one=np.array([sprint(P,t,500,0)[0] for t in S0]); print(f"\n{nm}\n  one sprint: 5x {np.mean(one>=4.99):.0%}, under 0.2x {np.mean(one<.2):.0%}, middle {np.median(one):.2f}x")
    for c in("cs1100","cs3000","cs15000"): I,Le,M,r,J=P[c]; P[(c,"half")]=M-r.mean()/2*np.minimum(np.arange(1,51)[None]/Le[:,None],1)
    for sh in(0,1):
        for va in(True,False): print("  ",("full past edge" if not sh else "HALF the edge"),"| VAULT 2x / roll 3x:" if va else "| bank all, start $500 again:",f(np.array([chain(P,t,va,sh) for t in S1])))
