from judge import *
# how the two voters' skill moved over time (diagnosis only)
V=votes_h(); r24=np.full_like(lo_,np.nan); r24[:,1:nh-25]=lo_[:,26:nh]-lo_[:,2:nh-24] if False else np.nan
fw=np.load("lab24.npz")["fw"]
for n in("trend","positioning"):
    out=[]
    for q in range(2022,2027):
        for h in(0,1):
            A=kof(f"{q}-{'01' if h==0 else '07'}-01"); B_=min(nh-30,A+4344); ic=[]
            for k in range(A-A%4+0,B_,24):
                g=liq[:,k]&np.isfinite(V[n][:,k])&np.isfinite(fw[:,k]); 
                if g.sum()>15 and np.nanstd(V[n][g,k])>0: ic.append(np.corrcoef(pd.Series(V[n][g,k]).rank(),pd.Series(fw[g,k]).rank())[0,1])
            out.append(round(float(np.nanmean(ic)) if ic else np.nan,3))
    print(n,"skill per half-year 2022H1..2026H2",out)
