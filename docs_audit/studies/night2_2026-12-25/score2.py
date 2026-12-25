"""usage: score2.py 24|26 : walk-forward on Bitget's data, three thirds a day"""
from customs_bg import *; from build_ways import basket2,rep_,smooth,demean,ic; import build_ways as BW
def ground():
    w=np.load(F+"/bg_rows.npz"); Y=np.load("/home/claude/inv/bg_Y.npy",mmap_mode="r"); G=bitget(); O={k:G[k] for k in "ohlc"}; return Y,[str(x) for x in w["nm"]],w["e"],w["j"],[str(x) for x in w["names"]],int(w["a0"]),O,np.nan_to_num(G["u"])
def labels(O,U,e,j,a0,end,vol):
    o=O["o"]; n=len(o); x=np.full(len(e),np.nan,"float32"); q=e+25<n; p0,p1=o[e[q]+1,j[q]],o[e[q]+25,j[q]]; x[q]=p1/p0-1; cu=np.cumsum(U,0); t=np.zeros(len(e),"float32"); t[q]=cu[e[q]+25,j[q]]-cu[e[q]+1,j[q]]; x[e+26>=end]=np.nan; f=demean(x,e); g=demean(x-t,e); return {"price":np.clip(f/vol,-3,3).astype("float32"),"net":np.clip(g/vol,-3,3).astype("float32")}
def thirds(p,e,j,a0,O,U,**k): B=[basket2(p,e,j,a0,O,U,h,**k) for h in(0,8,16)]; D=[pd.DataFrame(b,index=(b[:,0]//24).astype(int)) for b in B]; ix=D[0].index.intersection(D[1].index).intersection(D[2].index); return (sum(d.loc[ix].values for d in D)/3)
if __name__=="__main__":
    w=sys.argv[1]; Y,nm,e,j,names,a0,O,U=ground(); n=len(O["o"]); lo,hi=(("2023-01-01","2025-01-01") if w=="24" else ("2025-01-01","2026-12-24")); end=min(hr(hi,a0),n); qs=quarters((2023,1),(2024,10),a0) if w=="24" else quarters((2025,1),(2026,10),a0); m=int((e<end).sum()); e,j=e[:m],j[:m]; vol=np.maximum(np.array(Y[:m,nm.index("own_vol")])*24**.5,.015); LB=labels(O,U,e,j,a0,end,vol); Y=np.array(Y[:m,:len(nm)]); al=list(range(len(nm))); own=[i for i in al if nm[i].startswith("own_")]; J=len(names); P_={}; runs=(("net",al),("price",al),("net",own)) if w=="24" else tuple((a,al if b=="all" else own) for a,b in (x.split(":") for x in sys.argv[2:]))
    for lb,c in runs:
        k=lb+("_all" if len(c)==len(al) else "_own"); g=f"/home/claude/inv/bg{w}_{k}.npy"; p=np.load(g) if os.path.exists(g) else wf(Y,c,e,LB[lb],a0,qs,end,hz=24); np.save(g,p); s=smooth(p,e,j,J,0); print(f"== taught {lb}, readings {k.split('_')[1]}",flush=True)
        for tag,kw in(("fifth",dict(beta=True)),("tenth",dict(frac=.1,stay=.3,lin=True,beta=True))): rep_(f"{k} {tag}, three thirds",thirds(s,e,j,a0,O,U,**kw)); rep_(f"{k} {tag}, one hour late",thirds(s,e,j,a0,O,U,delay=1,**kw))
