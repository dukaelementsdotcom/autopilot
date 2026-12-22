"""walk-forward voters. Coin jury: each group learns WHICH coin does better than the others at the same hour, separately for longs and shorts, on Blitz's own outcome.
Market jury: each group learns whether longs / shorts pay on average in the next hours."""
import numpy as np, json, time, sys, datetime as dt
from sklearn.ensemble import HistGradientBoostingRegressor as HGR
from sklearn.linear_model import Ridge
H=3600; z=np.load("out.npz"); Z=np.load("matrix.npz"); m=json.loads(str(Z["meta"])); cols=m["cols"]; ci={c:i for i,c in enumerate(cols)}; Q=np.load("Q.npy",mmap_mode="r"); row=z["row"]; nc,nh=row.shape; t0=int(z["t0"]); liq=np.load("liq.npy")
P=lambda *a:[c for c in a if c in ci]; pre=lambda *a:[c for c in cols if c.startswith(a)]
COIN={"positioning":P("p_glob","p_glob24","p_topPos","p_topPos24","p_topAcc","p_oi1","p_oi4","p_oi24","p_oiz","x_glob","x_topPos","x_oi24","glob","topPos","topAcc","oi24"),
"flow":P("p_timb1","p_timb4","p_timb24","p_tk1","p_tk4","p_vr","x_timb24","timb1","timb4","timb24","vr"),
"trend":P("p_r24","p_r72","p_r168","p_tr50","emat","emax","adx14","x_r24","x_r168","r168","tr50","don20"),
"rebound":P("r1","r4","p_r1","p_r4","p_pos24","rsi14","bbz","streak","pos24","p_macdh"),
"volatility":P("p_vol24","p_volr","x_vol24","p_adx14","p_bbz","vol24","volr"),
"leverage":P("basis","basis24","p_basis","p_basis24","p_hlprem","p_hlprem24","p_hlfund24","hlfund24","hlprem"),
"realmoney":P("sshare","sshare7","p_sshare","p_sshare7","p_stimb24","stimb24"),
"spotflow":P("w_c_div24","w_c_div72","w_c_div168","w_c_dz","w_c_dchg","w_c_spot72","w_c_perp72","w_c_rel"),
"book":P("w_b_imb1","w_b_imb5","w_b_imb1w","w_b_late","w_b_dep","w_b_dep7","w_b_ofi","w_b_ofi3","w_b_front","w_b_rel"),
"liquidations":P("w_l_net1","w_l_size1","w_l_net7","w_l_size7","w_l_long1","w_l_short1","w_l_rel"),
"crosslev":P("w_x_oi1","w_x_oi7","w_x_oiz","w_x_bn7","w_x_fr","w_x_frz","w_x_fr7","w_x_frsp","w_x_frrel"),
"sectors":P("w_sec24","w_insec","w_sec168","w_secrank"),
"unlocks":P("ev_to_unlock","ev_unlock_size")}
MKT={"mood":P("p_fg","p_fg7","p_cbp","p_cbp24","p_dvol","p_dvol24","p_dvole","w_g_fng","w_g_dvol7","w_g_edvol7"),"btc":P("btc_r1","btc_r24","p_btc_r1","p_btc_r24","w_shock1","w_shock4","w_shockN","p_mtrend"),
"macro":P("w_ndx1","w_ndx5","w_spx5","w_vix5","w_y10_5","w_dxy5","w_vix"),"global":pre("w_g_spx","w_g_ndx","w_g_dax","w_g_nikkei","w_g_hsi","w_g_dxy","w_g_gold","w_g_oil","w_g_nvda","w_g_chips","w_g_coin","w_g_link"),
"moneyflow":P("w_f_stab7","w_f_stab30","w_f_usdt1","w_f_usdt7","w_f_usdc1","w_f_usdc7","w_f_sheth7","w_f_shtron7"),"onchain":P("w_btcnet","w_btcsup7","w_ethnet","w_ethsup7"),
"institutions":[c for c in pre("w_a_cftc")],"defi":[c for c in pre("w_a_defidaily") if c.endswith("_z")],"calendar":[c for c in pre("ev_") if "unlock" not in c],
"mktcrowd":P("w_l_mnet1","w_l_msize1","w_l_msize7","w_b_mkt","w_c_mkt","w_x_moi7","w_x_mfr"),"clock":P("hour","dow")}
LAG={"macro":24,"onchain":24,"global":24,"institutions":96,"defi":24,"moneyflow":24}                     # published later than their date: known only then
def cell(c,k): return row[c,k]
def X_coin(cs,ks,cl): r=row[cs,ks]; return np.column_stack([Q[ci[c]][r] for c in cl]).astype(np.float32)
nan=lambda X:np.where(X==255,np.nan,X)
btc=m["coins"].index("BTC")
def X_mkt(ks,cl,lag=0):
    kk=np.clip(ks-lag,0,None); r=row[btc,kk]; X=np.column_stack([np.where(r>=0,Q[ci[c]][np.maximum(r,0)],255) for c in cl]).astype(np.float32); return nan(X)
kof=lambda s:int((dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()-t0)//H)
FOLDS=[(kof(a),kof(b)) for a,b in zip([f"{y}-{q}-01" for y in range(2022,2027) for q in("01","07")],[f"{y}-{q}-01" for y in range(2022,2027) for q in("07",)+("01",)][:0] or [f"{y}-07-01" if h==0 else f"{y+1}-01-01" for y in range(2022,2027) for h in(0,1)])]
if __name__=="__main__":
    R={"long":z["long_r"],"short":z["short_r"]}; tt=time.time()
    cv={s:np.full((len(COIN),nc,nh),np.nan,np.float32) for s in R}; mv={s:np.full((len(MKT),nh),np.nan,np.float32) for s in R}
    for fi,(a,b) in enumerate(FOLDS):
        b=min(b,nh); ok=np.arange(24*60,a-72)
        for s,r in R.items():
            rl=np.where(liq,r,np.nan); hm=np.nanmean(rl,0); rel=rl-hm[None]
            ks=ok[ok%3==fi%3]; C_,K_=np.nonzero(np.isfinite(rel[:,ks])&(row[:,ks]>=0)); K_=ks[K_]; y=rel[C_,K_]
            Ct,Kt=np.nonzero(row[:,a:b]>=0); Kt=Kt+a
            for gi,(g,cl) in enumerate(COIN.items()):
                X=nan(X_coin(C_,K_,cl)); has=np.isfinite(X).mean(1)>=.5
                if has.sum()<20000: continue
                M=HGR(max_iter=80,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=1500,l2_regularization=20,max_bins=127,early_stopping=False,random_state=0).fit(X[has],y[has]); XT=nan(X_coin(Ct,Kt,cl)); h=np.isfinite(XT).mean(1)>=.5; p=np.zeros(len(Ct),np.float32); p[h]=M.predict(XT[h]); cv[s][gi,Ct,Kt]=p
            kk=ok[ok%4==0]; yy=hm[kk]; g_=np.isfinite(yy)
            for gi,(g,cl) in enumerate(MKT.items()):
                f=lambda k:(lambda X:np.column_stack([np.nan_to_num((X-126)/73,nan=0.),np.nan_to_num(np.maximum(np.abs(X-126)/73-1,0),nan=0.)]))(X_mkt(k,cl,LAG.get(g,0)))
                M=Ridge(alpha=len(kk)*1.0).fit(f(kk[g_]),yy[g_]); mv[s][gi,a:b]=M.predict(f(np.arange(a,b)))-yy[g_].mean()
        print(fi,dt.datetime.fromtimestamp(t0+a*H,dt.timezone.utc).date(),len(y),round(time.time()-tt),"s",flush=True)
        np.savez("votes.npz",clong=cv["long"],cshort=cv["short"],mlong=mv["long"],mshort=mv["short"])
