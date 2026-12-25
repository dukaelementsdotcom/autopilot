"""attempts to break it (2025-26), and the toll-aware version (chosen on 2023-24)"""
from build_ways import *
def setup(): Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); n=len(O["o"]); return Y,nm,e,j,names,a0,O,fundpanel(names,a0,n)
def scores(which,e,j,J,a0):
    lo,hi=(("2023-01-01","2025-01-01") if which==24 else ("2025-01-01","2026-12-01")); m=(e>=hr(lo,a0))&(e<hr(hi,a0)); out=[]
    for a,b in(("orch24_h24","orch26_A"),("seesaw24_24_BORDERS","orch26_C")):
        x=np.load(f"/home/claude/inv/{a if which==24 else b}.npy"); p=np.full(len(e),np.nan); p[:len(x)]=x; out.append(smooth(np.where(m,p,np.nan),e,j,J,0))
    return out
F1=dict(frac=.1,stay=.3,lin=True,beta=True); F2=dict(beta=True)
if __name__=="__main__":
    Y,nm,e,j,names,a0,O,U=setup(); J=len(names); A,C=scores(26,e,j,J,a0); f=lambda k:np.array(Y[:,nm.index(k)]); ku,kb,kc=f("up_share24"),f("bi_share24"),f("us_share24")
    print("1. random rankings (should lose the fees):"); rng=np.random.default_rng(0)
    G=[]
    for k in range(20): x=basket2(np.where(np.isfinite(A),rng.random(len(A)),np.nan),e,j,a0,O,U,0,**F2); G.append(100*(x[:,1]+x[:,2]-.0007*x[:,3]).mean())
    print("   a day %",np.round(G,3),"best",round(max(G),3))
    listed=np.isfinite(ku)|np.isfinite(kb)|np.isfinite(kc); kor=np.isfinite(ku)|np.isfinite(kb)
    print("2. only coins already trading on one of the three outside exchanges at that hour:",round(listed[np.isfinite(A)].mean(),3)); 
    for tag,q in(("listed then",listed),("listed in Korea then",kor)): rep_("   27, "+tag,basket2(np.where(q,A+C,np.nan),e,j,a0,O,U,0,**F1)); rep_("   52, "+tag,basket2(np.where(q,A,np.nan),e,j,a0,O,U,0,**F2))
    print("3. other clock hours, 52 coins:"); [rep_(f"   decided {h}:00",basket2(A,e,j,a0,O,U,h,**F2)) for h in(6,12,18)]
    print("4. the 5 best days and coins removed"); x,W=basket2(A,e,j,a0,O,U,0,want=True,**F2); r=x[:,1]+x[:,2]-.0007*x[:,3]; print("   a day %",round(100*r.mean(),3),"without the 5 best days",round(100*np.sort(r)[:-5].mean(),3),"without the 10 best",round(100*np.sort(r)[:-10].mean(),3)); s=pd.Series(r); print("   five day-in-a-row sign: worst 5 days",(100*np.sort(r)[:5]).round(1),"best",(100*np.sort(r)[-5:]).round(1))
    mk=np.nanmean(np.where(np.isfinite(np.log(O["c"])),np.diff(np.log(O["c"]),axis=0,prepend=np.nan),np.nan),1); t=(x[:,0]-a0).astype(int); m24=np.array([np.nansum(mk[a+1:a+25]) for a in t]); b=np.polyfit(m24,r,1); print("   sensitivity to the market",round(b[0],3),"left over a day %",round(100*b[1],3),"| up-market days",round(100*r[m24>0].mean(),3),"down-market days",round(100*r[m24<=0].mean(),3))
