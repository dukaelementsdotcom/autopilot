"""the Arbiter's brain rebuilt from the exported measurements (7 groups + similar moments), walk-forward: learn -> combine on the next year -> score the following half-year"""
from voters import *; import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.linear_model import LogisticRegression as LR
from sklearn.neighbors import NearestNeighbors as NN
FAM={"positioning":["p_glob","p_glob24","p_topPos","p_topPos24","p_topAcc","p_oi1","p_oi4","p_oi24","p_oiz","x_glob","x_topPos","x_oi24"],"flow":["p_timb1","p_timb4","p_timb24","p_tk1","p_tk4","p_vr","x_timb24"],
"trend":["p_r1","p_r4","p_r24","p_r72","p_r168","p_pos24","don20","p_tr50","emat","emax","rsi14","bbz","adx14","streak","x_r24","x_r168"],"volatility":["p_vol24","p_volr","x_vol24","p_adx14","p_bbz"],
"leverage":["p_basis","p_basis24","p_hlprem","p_hlprem24","p_hlfund24"],"realmoney":["p_sshare","p_sshare7","p_stimb24","p_basis"],"mood":["p_btc_r1","p_btc_r24","p_fg","p_fg7","p_cbp","p_cbp24","p_dvol","p_dvol24","p_dvole","p_stab7","hour","dow"]}
KF=["p_r4","p_r24","p_r72","p_vol24","p_oi24","p_glob","p_topPos","p_timb4","p_pos24","p_btc_r24","p_basis"]
z1=np.load("out1.npz"); lg=lambda p:np.log(np.clip(p,1e-3,1-1e-3)/(1-np.clip(p,1e-3,1-1e-3)))
def label2(side):
    O=z1["O"]; d=np.load("matrix.npz"); HL=[np.where(row>=0,d[q][np.maximum(row,0)],np.nan) for q in("H","L")]; stp=z1["stp"]; y=np.zeros((nc,nh),np.int8); op=np.isfinite(O)&np.isfinite(stp); val=op.copy(); val[:,nh-49:]=False
    for j in range(48):
        hi=np.full((nc,nh),np.nan,np.float32); lo=hi.copy(); hi[:,:nh-j]=HL[0][:,j:]; lo[:,:nh-j]=HL[1][:,j:]
        with np.errstate(invalid="ignore"): s=op&((lo<=O*(1-stp)) if side>0 else (hi>=O*(1+stp))); t=op&~s&((hi>=O*1.02) if side>0 else (lo<=O*.98))
        y[t]=1; op&=~(s|t)
    return y,val
if __name__=="__main__":
    out={}; tt=time.time(); F_=[(kof(f"{y}-{h}-01"),kof(e)) for y,h,e in [(2022,"07","2023-01-01"),(2023,"01","2023-07-01"),(2023,"07","2024-01-01"),(2024,"01","2024-07-01"),(2024,"07","2025-01-01"),(2025,"01","2025-07-01"),(2025,"07","2026-01-01"),(2026,"01","2026-07-01"),(2026,"07","2027-01-01")]]
    for side,nm in((1,"long"),(-1,"short")):
        y,val=label2(side); pr=np.full((nc,nh),np.nan,np.float32); sup=np.zeros((nc,nh),np.int8); ag=sup.copy(); unf=np.zeros((nc,nh),bool); fam=np.full((8,nc,nh),np.nan,np.float32); marg={}
        for a,b in F_:
            b=min(b,nh); v=a-365*24
            def rows_(lo,hi,ev): ks=np.arange(lo,hi); ks=ks[(t0//H+ks)%ev==0]; C_,K_=np.nonzero(val[:,ks]&(row[:,ks]>=0)); return C_,ks[K_]
            Dc,Dk=rows_(720,v-48,3); Vc,Vk=rows_(v,a-48,3); Tc,Tk=np.nonzero(row[:,a:b]>=0); Tk=Tk+a; Dy,Vy=y[Dc,Dk],y[Vc,Vk]; base=Dy.mean(); VP=[];TP=[]
            for f,cl in FAM.items():
                cl=[c for c in cl if len(np.unique(nan(X_coin(Dc[::50],Dk[::50],[c]))[np.isfinite(nan(X_coin(Dc[::50],Dk[::50],[c])))]))>3]
                if not cl: VP.append(np.full(len(Vc),base)); TP.append(np.full(len(Tc),base)); continue
                M=HGB(max_iter=150,learning_rate=.05,max_leaf_nodes=15,min_samples_leaf=300,l2_regularization=1.,early_stopping=False,random_state=0).fit(nan(X_coin(Dc,Dk,cl)),Dy); VP.append(M.predict_proba(nan(X_coin(Vc,Vk,cl)))[:,1]); TP.append(M.predict_proba(nan(X_coin(Tc,Tk,cl)))[:,1])
            q=np.random.default_rng(0).choice(len(Dc),min(60000,len(Dc)),replace=False); fx=lambda c,k:np.where((X:=X_coin(c,k,KF))==255,.5,X/254); nn=NN(n_neighbors=50,n_jobs=2).fit(fx(Dc[q],Dk[q])); 
            for c,k,L in((Vc,Vk,VP),(Tc,Tk,TP)): L.append(Dy[q][nn.kneighbors(fx(c,k))[1]].mean(1))
            cb=LR(C=.5,max_iter=500).fit(np.column_stack([lg(p) for p in VP]),Vy); pr[Tc,Tk]=cb.predict_proba(np.column_stack([lg(p) for p in TP]))[:,1]; S_=np.array(TP); sup[Tc,Tk]=(S_>=base+.03).sum(0); ag[Tc,Tk]=(S_<=base-.03).sum(0); fam[:,Tc,Tk]=S_-base
            print(nm,time.strftime("%F",time.gmtime(t0+a*3600)),round(base,3),dict(zip([*FAM,"similar"],cb.coef_[0].round(2))),round(time.time()-tt),flush=True)
        out.update({nm+"_p":pr,nm+"_sup":sup,nm+"_ag":ag,nm+"_fam":fam.astype(np.float16)})
        np.savez("arb.npz",**out)
