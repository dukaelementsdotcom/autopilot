from times import *
print("candidates in the data:",[s for s in allz if s in("SOXL","SOXS","SOXX","SMH","TQQQ","SQQQ","QQQ","MUU","MU","INTW","INTC","SNXX","SNDK","MVLL","MRVL","MSTU","MSTR","CSOPSKHYNIX2L","SKHYNIX","KORU","EWY","UVXY")]); print("split day",pd.to_datetime(mid*86400,unit="s").date())
for G in(.01,.02):
    d=R[(R.G==G)&(R.t//86400<mid)]; show(f"EXPLORE gap {100*G:.0f}%",d)
    for p,e in d.groupby("pair"): show("   "+p,e)
