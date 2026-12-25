"""the same calls (2023-2024) taken by one account that holds at most a few at a time; strongest of an hour first"""
from sheriff import *
def book2(D,P,bar,a,b,places,acts=(0,1,2,3),perday=99):
    q=((D.t>=ts(a))&(D.t<ts(b)-3*86400)).values; d=D[q]; p=np.where(np.isfinite(P[q]),P[q],-9.); 
    for k in range(4):
        if k not in acts: p[:,k]=-9
    k=p.argmax(1); z=p[np.arange(len(p)),k]; o=np.lexsort((-z,d.t.values)); op=[]; R=[]; T_=d.t.values;J=d.j.values; Y=d[["y0","y1","y2","y3"]].values; cnt={}
    for n in o:
        t=T_[n]; op=[x for x in op if x[0]>t]
        if z[n]<bar or len(op)>=places or any(x[1]==J[n] for x in op) or cnt.get(t//86400,0)>=perday or not np.isfinite(Y[n,k[n]]): continue
        hz=24 if k[n]<2 else 48; op.append((t+hz*H,J[n])); cnt[t//86400]=cnt.get(t//86400,0)+1; R.append((t,Y[n,k[n]],hz,ACT[k[n]][0]))
    return R
if __name__=="__main__":
    D=table(); D=D[D.t<ts("2025-01-01")].reset_index(drop=True); a,b="2023-01-01","2025-01-01"
    for nm in("ALL","own"):
        P=np.load(f"/home/claude/op/m24_{nm}.npy")
        for places in(1,2,3,5):
            for bar in(.005,.01,.015,.02): tell(f"{nm} {places} at a time, bar {100*bar:g}%",book2(D,P,bar,a,b,places),a,b)
    P=np.load("/home/claude/op/m24_ALL.npy")
    for places in(1,3,5):
        for acts,n in(((0,2),"longs only"),((0,1),"24 h only"),((0,),"long 24 h")): 
            for bar in(.005,.01,.015): tell(f"{n}, {places} at a time, bar {100*bar:g}%",book2(D,P,bar,a,b,places,acts),a,b)
