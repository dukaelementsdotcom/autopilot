# information only: on how many of the last 90 study days would at least one paper idea have had a trade (crew, Jammed Door, and the weekday relays, which exist only since June 2026)
import sys; sys.argv=["crew.py","again"]; exec(open("crew.py").read())
wk=lambda x:(int(x)+3)%7      # 2022-12-01 was a Thursday; Monday = 0
a=idx(2026,9,15)//288; z=end//288; al=range(a,z); C2=C|JD
print("COVER last",len(al),"days: crew",sum(x in C for x in al),"| crew + door",sum(x in C2 for x in al),"| empty days",len([x for x in al if x not in C2]),"of them weekdays",len([x for x in al if x not in C2 and wk(x)<5]))
for y in(2025,2026):
    r=range(idx(y,1,1)//288,min(idx(y+1,1,1),end)//288 if y<2026 else z); print("COVER",y,"crew",sum(x in C for x in r),"crew+door",sum(x in C2 for x in r),"of",len(r))
