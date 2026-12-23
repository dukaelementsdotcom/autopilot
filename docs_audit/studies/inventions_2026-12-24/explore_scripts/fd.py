exec(open('/home/claude/inv/more.py').read().split('print("FALSE DEATH')[0])
print("False death: alone or with the crowd; did spot stay calm?")
rows=[]
spot=np.full((N,len(names)),np.nan,"float32"); spot[1:]=np.log(o[1:]/o[:-1])-(P[0,1:]*0)
for t in range(max(lo,30),N-26):
    base=np.nan_to_num(P[0,t-25:t-1]).mean(0); act=(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]); nact=act.sum()
    for sd,w in((1,base-P[1,t-1]),(-1,P[2,t-1]-base)):
        hit=act&(w>=.02); n=hit.sum()
        if not n: continue
        share=n/nact
        for q in np.flatnonzero(hit):
            if q==b or not np.isfinite(o[t+4,q]) or not np.isfinite(o[t+24,q]): continue
            mv=o[t,q]/o[t-1,q]-1; back=(P[0,t-1,q]-base[q]); 
            rows.append((t//168,sd,w[q],share,mv,back,sd*(o[t+1,q]/o[t,q]-1),sd*(o[t+4,q]/o[t,q]-1),sd*(o[t+24,q]/o[t,q]-1),sd*(o[t+4,b]/o[t,b]-1),t))
E=np.array(rows,float); np.save('fd.npy',E); wk=E[:,0]
for sd in(1,-1):
    for nm,q in(("alone (<3% of coins)",E[:,3]<.03),("3-20%",(E[:,3]>=.03)&(E[:,3]<.2)),("whole market (>=20%)",E[:,3]>=.2)):
        for nm2,q2 in(("price barely moved over the hour",np.abs(E[:,4])<.02),("closed far our way against",E[:,4]*sd<=-.02),("bounced already",E[:,4]*sd>=.02)):
            z=(E[:,1]==sd)&q&q2; 
            if z.sum()>30: print("BUY " if sd>0 else "SHORT",nm,"|",nm2,"| 1h",T(E[z,6]-.0025,wk[z]),"| 4h",T(E[z,7]-.0025,wk[z]),"| 24h",T(E[z,8]-.0025,wk[z]))
