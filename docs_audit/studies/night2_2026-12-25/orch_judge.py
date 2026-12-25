from build_ways import *; from scipy.stats import t as Tt
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); n=len(O["o"]); U=fundpanel(names,a0,n); qs=quarters((2025,1),(2026,10),a0); end=hr("2026-12-01",a0); vol=np.maximum(np.array(Y[:,nm.index("own_vol")])*24**.5,.015); f=fwd(O,e,j,24); f=np.where(e+26<end,f,np.nan); d=demean(f,e); y1=np.clip(d/vol,-3,3).astype("float32"); y2=np.clip(d,-.2,.2).astype("float32"); Y=np.array(Y[:,:len(nm)]); al=list(range(len(nm))); own=[i for i,x in enumerate(nm) if x.startswith("own_")]; J=len(names); Pp={}
    for k,(y,c) in {"A":(y1,al),"C":(y2,al),"B":(y1,own),"D":(y2,own)}.items():
        g=f"/home/claude/inv/orch26_{k}.npy"
        if os.path.exists(g): Pp[k]=np.load(g)
        else: Pp[k]=wf(Y,c,e,y,a0,qs,end,hz=24); np.save(g,Pp[k])
    s=lambda k:smooth(np.where(e>=qs[0],Pp[k],np.nan),e,j,J,0); F1=dict(frac=.1,stay=.3,lin=True,beta=True); F2=dict(beta=True); pv=[]
    for tag,p,kw in(("ORCHESTRA-27",s("A")+s("C"),F1),("ORCHESTRA-52",s("A"),F2)):
        x=basket2(p,e,j,a0,O,U,0,**kw); rep_(tag,x); r=x[:,1]+x[:,2]-.0007*x[:,3]; w=pd.Series(r).groupby(x[:,0]//168).sum(); q=float(Tt.sf(w.mean()/w.std(ddof=1)*len(w)**.5,len(w)-1)); pv.append(q); print("    p",round(q,5)); y=x[:,0]*H+T0; print("    half-years % a day",[(a[:7],round(100*r[(y>=ts(a))&(y<ts(b))].mean(),3)) for a,b in(("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2026-12-01"))]); rep_("   one hour late",basket2(p,e,j,a0,O,U,0,delay=1,**kw)); np.save(f"/home/claude/inv/{tag}.npy",x)
    pv2=sorted(pv); print("Holm",round(min(1,2*pv2[0]),5),round(max(min(1,2*pv2[0]),pv2[1]),5)); rep_("info: without borders, 27",basket2(s("B")+s("D"),e,j,a0,O,U,0,**F1)); rep_("info: without borders, 52",basket2(s("B"),e,j,a0,O,U,0,**F2)); c=ic(Pp["A"],f,e); print("rank correlation 2025-26",round(c.mean(),4))
