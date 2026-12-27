"""the learner of the live lane, taught on every draft up to the end of November 2026, five seeds, as plain numbers for rm/draft.py; checked against LightGBM itself"""
from factory import *; import gzip,json,gc; D=pd.read_pickle("/home/claude/op/fac_DRAFT26.pkl"); D=D[D.t<ts("2026-12-01")-3*86400].reset_index(drop=True); CT=[c for c in COLS if c not in("size","age","toll24","toll8")]; X=load(); cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); del X; i,j=D.i.values,D.j.values; D["surge"]=(cv[i,j]-cv[i-24,j])/np.maximum((cv[i-24,j]-cv[i-96,j])/3,1); del cv; gc.collect()
T=D[CT].astype("float64").values; day=D.t.values//86400; M=[]; ref=[]; pick_=np.random.default_rng(0).choice(len(D),300,replace=False)
def flat(n,out):
    k=len(out); out.append(None)
    if "leaf_value" in n: out[k]=[-1,round(n["leaf_value"],8)]; return k
    assert n["decision_type"]=="<="; a=flat(n["left_child"],out); b=flat(n["right_child"],out); out[k]=[n["split_feature"],n["threshold"],a,b,int(n["default_left"]),{"None":0,"NaN":1,"Zero":2}[n["missing_type"]]]; return k
for k in range(6):
    y=target(D,k,"ten"); q=np.isfinite(y); w=pd.Series(day[q]).map(pd.Series(day[q]).value_counts()).values**-.5; ds=lgb.Dataset(T[q],np.clip(y[q],-.12,.16),weight=w,free_raw_data=False); mm=[]; r=np.zeros(300)
    for z in range(5):
        m=lgb.train(dict(objective="huber",alpha=.10,learning_rate=.03,num_leaves=12,min_data_in_leaf=400,feature_fraction=.5,bagging_fraction=.6,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=z),ds,250); r+=m.predict(T[pick_])/5; ts_=[]
        for t in m.dump_model()["tree_info"]: o=[]; flat(t["tree_structure"],o); ts_.append(o)
        mm.append(ts_)
    M.append(mm); ref.append(r); print(k,flush=True)
R="/home/claude/autopilot/rm/"; json.dump({"made":"2026-12-27","taught_to":"2026-11-27","columns":CT,"actions":[[s,*EXS[e]] for s,e in ACTS],"trees":M},gzip.open(R+"draft_model.json.gz","wt"),separators=(",",":"))
json.dump({"x":[[None if not np.isfinite(v) else float(v) for v in row] for row in T[pick_[:40]]],"y":[[float(r[n]) for r in ref] for n in range(40)]},open(R+"draft_check.json","w"),separators=(",",":")); print("taught on",len(D),os.path.getsize(R+"draft_model.json.gz"))
