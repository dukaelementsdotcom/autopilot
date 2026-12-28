from duel import *; import json
D=pd.read_pickle("/home/claude/op/fac_DRAFT26.pkl")[["i","j","t"]]; DR=drafts(D,np.load("/home/claude/op/fac_DRAFTlive.npy"),"2026-09-25","2026-12-04"); O=[]
for h,(j,l,s) in sorted(DR.items()):
    if len(j)<20: continue
    a=int(np.argmax(l)); b=[x for x in np.argsort(-s) if x!=a][0]; O.append([int((h+1)*H+T0),round(float(l[a]+s[b]),5)])
json.dump(O,open("/home/claude/autopilot/rm/pots_seed.json","w"),separators=(",",":")); print(len(O),O[0],O[-1],np.quantile([x[1] for x in O],[.25,.5,.75,.9]))
