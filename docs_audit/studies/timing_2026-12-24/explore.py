from eng import *
end=idx(2025,1,1); X=data(end); lo=idx(2023,1,20); o,h,l,c=X["o"],X["h"],X["l"],X["c"]
a,b=walls(h,l,c,X["v"],X["tb"],X["oi"],X["live"],lo); f1,f2,inh=breath(o,h,l,c,X["v"],X["live"],lo,np.array(SS))
EV={"1 regret wall, first touch: fade":uniq(a),"1 wall eaten: go with it":uniq(b),"2 breath line 1.5: fade":uniq(f1),"2 breath line 2.5: go with":uniq(f2),"3 inheritance: defended":uniq(inh),"4 overruled session: follow the later":overruled(X,lo),"5 the chosen one: follow":chosen(X,lo)}
z=np.load("/home/claude/inv/concepts_explore.npz"); E,D=z["E"],np.where(z["LV"],z["door"],np.nan); J=[];J2=[];J3=[]
for i,e in enumerate(E):
    for k in np.flatnonzero(D[i]>=2):
        J.append((e+1,k,1)); hi=0; w=h[e-48:e,k].max(); 
        for t in range(e,min(e+96,end-2)):
            m=np.nanmax(h[max(0,t-24):t+1,k]); 
            if l[t,k]<=m*.99: J2.append((t+1,k,1)); break
        for t in range(e,min(e+96,end-2)):
            if h[t,k]>w: J3.append((t+1,k,1)); break
EV["6 jam: at once"]=uniq(J); EV["6 jam: on a 1% dip"]=uniq(J2); EV["6 jam: on a new 4 h high"]=uniq(J3)
for k,ev in EV.items(): drift(k,ev,X); exits(k,ev,X)
np.savez("/home/claude/inv/timing_ev.npz",**{k.replace(" ","_").replace(":","").replace(",",""):np.stack(v) for k,v in EV.items()})
