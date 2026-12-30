import json,gzip,sys,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/autopilot"); from rm import impulse as I, impulse_auto as AU, impulse_fast as FR, config as C
pd.set_option("display.width",230); pd.set_option("display.max_rows",300); pd.set_option("display.max_columns",40)
S=json.load(gzip.open("/tmp/imp/state.json.gz","rt")); T=pd.DataFrame(S["closed"]); T[["trig","var","shape"]]=T.arm.str.split("|",expand=True); T["fam"]=T.trig.map(lambda x:FR.family(x) or "Chair"); T["pct"]=100*T.r; T["g"]=100*T.gross; T["hr"]=pd.to_datetime(T.t,unit="s"); T["mins"]=(T.exitT-T.t)/60
