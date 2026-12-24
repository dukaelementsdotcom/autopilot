"""the Wide Conductor exam, opened once"""
import sys; sys.argv=["x","none"]; from wide_cond import *; import glob
z=np.load(F+"/cond_judge.npz"); X=data(STOP); e,j,p=z["e"],z["j"],z["p"]; B=bar(p,e,1); dB={int(d):b for d,b in zip(e//288,B)}; q=e>=G0; e,j,p=e[q],j[q],p[q]; c3=np.full(len(e),.03); L,hl=playT(e+1,j,1.,X["o"],X["h"],X["l"],X["c"],c3,c3,96); S,hs=playT(e+1,j,-1.,X["o"],X["h"],X["l"],X["c"],c3,c3,96); n0=len(e)
E_,J_,P_,L_,S_,HL,HS=[e],[j.astype(int)],[p],[L],[S],[hl],[hs]; nms=list(X["names"])
for f in sorted(glob.glob(F+"/wsc_*.npz")):
    w=np.load(f); u,i=np.unique(w["j"],return_inverse=True); E_.append(w["e"]); J_.append(i+len(nms)); nms+=list(u); P_.append(w["p"]); L_.append(w["L"]-.001); S_.append(w["S"]-.001); HL.append(w["hl"]); HS.append(w["hs"])
e,j,p,L,S,hl,hs=[np.concatenate(v) for v in(E_,J_,P_,L_,S_,HL,HS)]; q=(e<END)&np.isfinite(p); old=(np.arange(len(e))<n0)[q]; e,j,p,L,S,hl,hs=[v[q] for v in(e,j,p,L,S,hl,hs)]; o=np.argsort(e,kind="stable"); e,j,p,L,S,hl,hs,old=[v[o] for v in(e,j,p,L,S,hl,hs,old)]; BB=np.array([dB.get(int(d),np.nan) for d in range(e.max()//288+1)])[e//288]; YR=(2025,2026)
def pv(t): w=t[:,0].astype(int)//2016; s=np.array([t[w==u,3].sum() for u in np.unique(w)]); return float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1))
print("coins",len(nms),"rows",len(e),"of them new",int((~old).sum()),"| calls above the bar: old",int(((abs(p)>=BB)&old).sum()),"new",int(((abs(p)>=BB)&~old).sum()),"| days",(END-G0)//288)
W1=trade(p,BB,e,j,L,S,(hl,hs),3); ix=deadline(p,e,j,G0,END); 
if len(ix)<600: ix=deadline(p,e,j,G0+0,END)
rep("W1 all coins, 3 open",W1,YR); print("     p",round(pv(W1),4),acct(W1,10,3)); W2=show("W2 one a day, all coins",ix,p,e,j,L,S,hl,hs,YR); print("     p",round(pv(W2),4),acct(W2)); a=sorted([pv(W1),pv(W2)]); print("Holm",round(min(1,2*a[0]),4),round(max(2*a[0],a[1]),4))
q=~old; C=trade(np.where(q,p,np.nan),BB,e,j,L,S,(hl,hs),3); rep("unseen coins alone, 3 open",C,YR); print("     p",round(pv(C),4)); C9=trade(np.where(q,p,np.nan),BB,e,j,L,S,(hl,hs),50); rep("unseen coins alone, 50 open",C9,YR); print("     p",round(pv(C9),4)); rep("old coins alone, 5 min late",trade(np.where(old,p,np.nan),BB,e,j,L,S,(hl,hs),3),YR)
for nm_,t in(("longs",C9[C9[:,2]>0]),("shorts",C9[C9[:,2]<0])): rep("   unseen, 50 open, "+nm_,t,YR)
m=((W1[:,0]-G0)/288//30.44).astype(int); print("W1 sum % per month",[int(round(100*W1[m==k,3].sum())) for k in range(23)]); np.savez(F+"/WCJ.npz",W1=W1,W2=W2,C9=C9,names=np.array(nms))
