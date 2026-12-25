from captain import *
import sys
def grid(Z,R,p,a,b,cfg):
    base=np.where(Z.strat=="sheriff",Z.conf,np.where(Z.strat.isin(["birth","door"]),.02,0.))
    for pl in cfg: tell2(f"no captain, {pl} places",Z,play(Z,base,.01,a,b,pl,max(2,int(np.ceil(.75*pl)))),a,b)
    for pl in cfg:
        for bar in cfg[pl]: tell2(f"CAPTAIN {100*bar:g}%, {pl} places",Z,play(Z,p,bar,a,b,pl,max(2,int(np.ceil(.75*pl)))),a,b)
if __name__=="__main__":
    Z=build(); play.X=XG()
    if sys.argv[1]=="2024":
        Z=Z[Z.t<ts("2025-01-01")].reset_index(drop=True); p=np.load("/home/claude/op/cap24_0.npy"); grid(Z,None,np.where(np.isfinite(p),p,-9),"2024-01-01","2025-01-01",{3:(.0025,.005,.0075,.01),4:(.0025,.005,.0075,.01),6:(.0025,.005,.0075)})
    else:
        R=records(Z); a,b="2025-01-01","2026-12-01"; c="/home/claude/op/cap26.npy"; p=np.load(c) if os.path.exists(c) else cap_walk(Z,R,BASE+COIN+HOLD+MK+["own10","own40","pool100","sid","same","crowdhour"],a,"2027-01-01"); np.save(c,p); p=np.where(np.isfinite(p),p,-9); base=np.where(Z.strat=="sheriff",Z.conf,np.where(Z.strat.isin(["birth","door"]),.02,0.))
        for aa,bb in((a,b),("2025-01-01","2026-01-01"),("2026-01-01","2026-12-01")):
            tell2(f"SUREST FIRST, 4 places {aa[:4]}",Z,play(Z,base,.01,aa,bb,4,3),aa,bb); tell2(f"  eight places",Z,play(Z,base,.01,aa,bb,8,4),aa,bb); tell2(f"  learned captain 0.75%, 4 places",Z,play(Z,p,.0075,aa,bb,4,3),aa,bb); tell2(f"  learned captain 0.5%, 4 places",Z,play(Z,p,.005,aa,bb,4,3),aa,bb)
