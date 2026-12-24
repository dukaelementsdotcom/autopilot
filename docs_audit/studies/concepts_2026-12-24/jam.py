import sys; from judge import *; F="/home/claude/inv"; names=coins(F); b=names.index("BTCUSDT")
def trades(path,on=2.,off=1.,mx=9):
    z=np.load(path); E,s,LV,r=z["E"],np.where(z["LV"],z["door"],np.nan),z["LV"],np.nan_to_num(z["R8"]); out=[]; pos={}
    for a in range(len(E)-1):
        for j in range(len(names)):
            x=s[a,j]
            if j in pos:
                p=pos[j]
                if not np.isfinite(x) or abs(x)<off or np.sign(x)!=p[1] or a-p[0]>=mx:
                    q=np.prod(1+r[p[0]:a,j])-1; h=np.prod(1+r[p[0]:a,b])-1; w=np.cumprod(1+r[p[0]:a,j])-1; out.append((E[p[0]],p[1],j,p[1]*q,p[1]*h,a-p[0],p[2],(p[1]*w).min())); del pos[j]
            if j not in pos and j!=b and np.isfinite(x) and abs(x)>=on: pos[j]=(a,np.sign(x),x)
    return np.array(out)
def line(nm,x,w):
    if len(x)<10: print(nm,len(x)); return
    u=np.unique(w); s=np.array([x[w==k].sum() for k in u]); print(f"{nm:34s} n {len(x):5d} mean {100*x.mean():+.2f}% median {100*np.median(x):+.2f}% won {100*(x>0).mean():.0f}% weekly t {s.mean()/s.std(ddof=1)*len(s)**.5:+.2f}",flush=True)
if __name__=="__main__":
    A=[]
    for nm,p in(("2023-2024",F+"/concepts_explore.npz"),("2025-2026",F+"/concepts_judge.npz")):
        t=trades(p); A.append(t); wk=t[:,0]//2016; print(nm,"trades",len(t),"mean hold h",round(8*t[:,5].mean()),"a day",round(len(t)/((t[-1,0]-t[0,0])/288),1))
        for lab,q in(("all",t[:,1]!=0),("longs",t[:,1]>0),("shorts",t[:,1]<0)): line("  "+lab+" plain, after 0.14%",t[q,3]-.0014,wk[q]); line("  "+lab+" hedged with Bitcoin, 0.24%",t[q,3]-t[q,4]-.0024,wk[q])
    t=np.vstack(A); print("by year, hedged longs / plain shorts"); 
    for y in(2023,2024,2025,2026): q=(t[:,0]>=idx(y,1))&(t[:,0]<idx(y+1,1)); l=q&(t[:,1]>0); s=q&(t[:,1]<0); print("  ",y,"longs hedged",round(100*(t[l,3]-t[l,4]-.0024).mean(),2),"plain",round(100*(t[l,3]-.0014).mean(),2),"n",l.sum(),"| shorts plain",round(100*(t[s,3]-.0014).mean(),2),"hedged",round(100*(t[s,3]-t[s,4]-.0024).mean(),2),"n",s.sum())
    print("coins",sorted({names[int(j)] for j in t[:,2]}).__len__(),"dips against us worse than 4.5% at 8 h marks",round(100*(t[:,7]<-.045).mean()),"%")
