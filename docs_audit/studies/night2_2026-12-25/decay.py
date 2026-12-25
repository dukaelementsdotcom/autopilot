from orch2 import *
Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); end=hr("2025-01-01",a0); m=int((e<end).sum()); e,j=e[:m],j[:m]; p=np.load("/home/claude/inv/orch24_h24.npy"); o=np.log(O["o"]); n,J=o.shape; U=fundpanel(names,a0,n)
def seg(a,b): x=np.full(len(e),np.nan,"float32"); q=e+1+b<n; x[q]=o[e[q]+1+b,j[q]]-o[e[q]+1+a,j[q]]; return x
print("rank correlation with each stretch after the decision (every 8 h):"); q=(e%8==0)&np.isfinite(p)
for a,b in((0,1),(1,2),(2,4),(4,8),(8,12),(12,24),(24,48),(48,72)): c=ic(p[q],seg(a,b)[q],e[q]); print(f"  {a:2d}-{b:2d} h {c.mean():+.4f} t {c.mean()/c.std()*len(c)**.5:+.1f}",flush=True)
# late entry of the whole basket
import types
def late(k): O2={x:np.vstack([v[k:],np.full((k,J),np.nan,v.dtype)]) if x=="o" else v for x,v in O.items()}; return O2
for k in(0,1,2,4): rep_(f"daily basket 0:00, traded {k} h later",basket(p,e,j,a0,late(k),U,0))
# which readings carry it: the borders' most important ones
Yr=np.array(Y[:m]); tr=(e<hr("2024-07-01",a0)-30); f24=fwd(O,e,j,24); vol=np.maximum(Yr[:,nm.index("own_vol")]*24**.5,.015); y=np.clip(demean(f24,e)/vol,-3,3); tr&=np.isfinite(y); M=lgb.train({**P,"seed":1},lgb.Dataset(Yr[tr][:,:len(nm)],y[tr]),250); g=M.feature_importance("gain"); g=g/g.sum(); print("what it listens to:",[(nm[i],round(100*g[i],1)) for i in np.argsort(-g)[:22]]); print("own",round(100*sum(g[i] for i in range(len(nm)) if nm[i].startswith("own_"))),"Upbit",round(100*sum(g[i] for i in range(len(nm)) if nm[i].startswith("up_"))),"Bithumb",round(100*sum(g[i] for i in range(len(nm)) if nm[i].startswith("bi_"))),"Coinbase",round(100*sum(g[i] for i in range(len(nm)) if nm[i].startswith("us_"))))
