"""Kit classifier for 720p Bandari footage: torso crop, grass masked. B=Bandari(blue) G=Gor(white) K=red keeper O=dark(referee) ?=unknown."""
import cv2,numpy as np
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
