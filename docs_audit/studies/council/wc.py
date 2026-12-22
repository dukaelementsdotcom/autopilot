from arbeval import *
w=np.load("wx/labtest.npz"); wm=json.loads(str(w["meta"])); cm=np.array([m["coins"].index(c) if c in m["coins"] else -1 for c in wm["coins"]]); r=w["row"]; c=cm[w["all_c"][r]]; k=((w["all_t"][r]-t0)//H).astype(int); g=(c>=0)&(k>=0)&(k<nh); c,k=c[g],k[g]
PR=np.full((2,nc,nh),np.nan,np.float32); SUP=np.zeros((2,nc,nh),np.int8); AG=SUP.copy(); UNF=np.zeros((2,nc,nh),bool); MARG=np.full((2,nh),np.nan); FAMS=wm["fams"]; FAMV=np.full((2,len(FAMS),nc,nh),np.nan,np.float16); fo=w["fold"][g]
for s,n in((0,"long"),(1,"short")):
    PR[s][c,k]=w[n+"_prob"][g]; UNF[s][c,k]=w[n+"_unf"][g]; f=w[n+"_f"][g].astype(np.float32); b=np.array([wm["folds"][i]["sides"][n]["base"] for i in range(len(wm["folds"]))])[fo]; SUP[s][c,k]=(f>=b[:,None]+.03).sum(1); AG[s][c,k]=(f<=b[:,None]-.03).sum(1); FAMV[s][:,c,k]=(f-b[:,None]).T
    for i,q in enumerate(wm["folds"]): a=int((q["from"]-t0)//H); e=int((q["to"]-t0)//H); MARG[s][max(a,0):e]=q["sides"][n]["margin"]
BE=(stp+.0025)/(.02+stp); EV=PR*.02-(1-PR)*stp[None]-.0025; OKC=liq[None]&~UNF&(SUP>=2)&(AG<=1)
if __name__=="__main__":
    for q in wm["folds"]: print(time.strftime("%F",time.gmtime(q["from"])),time.strftime("%F",time.gmtime(q["to"])),{n:(v["margin"],v["live"],v["exam"].get("trades"),v["exam"].get("win"),v["exam"].get("monthly")) for n,v in q["sides"].items()})
