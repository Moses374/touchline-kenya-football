import json,cv2,numpy as np
from collections import Counter
L={}
for i,c in enumerate("B G G B G G G G G G G G G B G B G B B B G G B G K G O B G G G G B O G G K G G G B G B O G B G G B B B G G B K K B B K K".split()):L[i]=c
assert len(L)==60
meta=json.load(open("hires/kit_meta.json"))
cap=cv2.VideoCapture("hires/full720.mp4")
def feats(f,o):
    x,y,w,h=[int(v) for v in o[1:5]]
    x1,x2=x+int(w*.2),x+int(w*.8);y1,y2=y+int(h*.15),y+int(h*.55)
    c=f[max(0,y1):y2,max(0,x1):x2]
    hsv=cv2.cvtColor(c,cv2.COLOR_BGR2HSV).reshape(-1,3);H,S,V=hsv.T.astype(int)
    grass=(H>=25)&(H<=95)&(S>=40)
    n=max(1,(~grass).sum());m=~grass
    white=(m&(S<70)&(V>120)).sum()/n
    blue=(m&(H>=95)&(H<=135)&(S>=60)).sum()/n
    red=(m&((H<12)|(H>165))&(S>=110)&(V>90)).sum()/n
    dark=(m&(V<70)).sum()/n
    return white,blue,red,dark,m.mean()
def rule(ft,t=(.30,.30,.30)):
    w,b,r,d,ng=ft
    if ng<.25:return "?"
    if r>=t[2] and r>max(w,b):return "K"
    if b>=t[1] and b>1.2*w:return "B"
    if w>=t[0] and w>1.2*b:return "G"
    if d>=.5:return "O"
    return "?"
rows=[];cache={}
for m in meta:
    t=m["t"]
    if t not in cache:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);cache[t]=cap.read()[1]
    rows.append((L[m["i"]],feats(cache[t],m["obj"])))
for name,t in(("default",(.30,.30,.30)),("looser",(.22,.22,.22))):
    cm=Counter((a,rule(f,t)) for a,f in rows);ok=sum(v for (a,p),v in cm.items() if a==p)
    print(name,"exact",ok,"/60");print(sorted(cm.items()))
for a,f in rows[:0]:print(a,[round(x,2) for x in f])
json.dump([(a,[float(x) for x in f]) for a,f in rows],open("hires/kit_feats.json","w"))
