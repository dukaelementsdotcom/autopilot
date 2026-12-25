import sys; sys.path.insert(0,"../night2_2026-12-25"); from birth import *
B=[b for b in born() if b[0]>=CUT and not b[4]]; print("newborns 2025 - Nov 2026",len(B),"on",len({int(b[0]//86400) for b in B}),"days")
for tag,ex in (("FROZEN: hour 24, 15/5/72",(.15,.05,72)),):
    R=[(b[0]+24*H,*x) for b in B for x in [short(b[2],b[3],24,*ex)] if x]; show(tag,R)
