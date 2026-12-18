"""Run build_dataset.view() on test footage (blue vs red kits) at 360p geometry, then draw each classified sample for manual checking."""
import json,cv2,numpy as np,sys
import build_dataset as b
def team(o):
    white,green,blue,red,yellow,dark=o[6:12]
    if blue>=.31 and blue>1.18*red:return "ban"   # 'ban' slot = blue side (Chelsea in the test clip)
    if red>=.30 and red>1.18*blue:return "gor"    # 'gor' slot = red side (Liverpool)
    return None
import os
if not os.environ.get('BANDARI'): b.team=team  # BANDARI=1 keeps the blue/white kit rules
video,players,balls,out=sys.argv[1:5]
P=[json.loads(l) for l in open(players)];B={round(t,1):d for t,d in map(json.loads,open(balls))}
sc=lambda o:[o[0],*[x*.5 for x in o[1:5]],*o[5:]]
cap=cv2.VideoCapture(video);res=[];tiles=[]
for t,g,objs in P:
    if round(t,1) not in B:continue
    ball=[[0,*[x*.5 for x in d[:4]],d[4]] for d in B[round(t,1)]]  # ball.py format x,y are centre; view() expects top-left,w,h
    ball=[[0,d[1]-d[3]/2,d[2]-d[4]/2,d[3],d[4],d[5]] for d in ball]
    r=b.view(t,g,[sc(o) for o in objs],ball);res.append(r)
    if r["state"] in("ban","gor","contested"):
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
        if ok:
            bx,by=[v*2 for v in r["ball"]];cv2.circle(f,(int(bx),int(by)),22,(0,0,255),3)
            if "p" in r:px,py=[v*2 for v in r["p"]];cv2.circle(f,(int(px),int(py)),30,(255,255,0),3)
            f=cv2.resize(f,(480,270));cv2.putText(f,f"{t:.0f}s {r['state']}",(6,20),0,.6,(0,255,255),2);tiles.append(f)
from collections import Counter
print(Counter(r["state"] for r in res),len(res))
for i in range(0,len(tiles),12):
    c=tiles[i:i+12];c+=[np.zeros_like(tiles[0])]*(12-len(c))
    cv2.imwrite(f"{out}_{i//12}.jpg",np.vstack([np.hstack(c[j:j+3]) for j in range(0,12,3)]))
json.dump(res,open(out+".json","w"))
