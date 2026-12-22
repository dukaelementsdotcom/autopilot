import numpy as np, os, json, sys; ED=sys.argv[1]; m=json.loads(str(np.load("matrix.npz")["meta"])); z=np.load("out1.npz"); t0=int(z["t0"]); nh=int(z["nh"]); FU=np.zeros((len(m["coins"]),nh),np.float32); miss=[]
for i,c in enumerate(m["coins"]):
    f=[p for p in(f"{ED}/raw/{c}USDT_f.npy",f"{ED}/raw/{c}USDT_fund.npy") if os.path.exists(p)]
    if not f: miss.append(c); continue
    a=np.load(f[0]); k=np.round((a[:,0]-t0)/3600).astype(int); g=(k>=0)&(k<nh); np.add.at(FU[i],k[g],a[g,1]); print(c,g.sum(),round(a[:,1].mean()*1e4,2),end=" ")
print("\nmissing",miss); np.save("FU.npy",FU)
