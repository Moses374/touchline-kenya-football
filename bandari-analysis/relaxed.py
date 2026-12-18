"""Near-ball control for close/medium shots: nearest kit-classified player to a confident ball (no wide-view requirement). Heights are NOT clipped; distance is normalised by player height."""
import json,math,sys,cv2,numpy as np
import kit
players,balls,video,out=sys.argv[1:5];TH=float(sys.argv[5]) if len(sys.argv)>5 else .15
P=[json.loads(l) for l in open(players)];B={round(t,1):d for t,d in map(json.loads,open(balls))}
cap=cv2.VideoCapture(video);res=[];tiles=[]
TEAMS={'B':'ban','G':'gor'}
for t,g,objs in P:
    d=[x for x in B.get(round(t,1),[]) if x[4]>=TH]
    r={"t":t,"state":"unknown"}
    cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=cap.read()
    if d and g>=.25 and ok:
        x,y,w,h,sc=d[0];bx=(x,y+h/2*0)
        cand=[]
        for o in objs:
            if o[0]!=2 or o[4]<25:continue
            k=kit.rule(kit.feats(frame,o))
            px,py=o[1]+o[3]/2,o[2]+o[4]*.94
            cand.append((math.dist((px,py),bx)/o[4],k,o))
        cand.sort(key=lambda c:c[0])
        if cand and cand[0][0]<=.5 and cand[0][1]!='?':
            opp=min((c[0] for c in cand if c[1] in 'BGK' and c[1]!=cand[0][1]),default=9)
            r|={"state":TEAMS.get(cand[0][1],'other') if opp-cand[0][0]>=.25 else "contested","ratio":round(cand[0][0],2),"ball":bx}
    res.append(r)
    if r["state"]!="unknown":
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
        if ok:
            cv2.circle(f,(int(r["ball"][0]),int(r["ball"][1])),25,(0,0,255),3);f=cv2.resize(f,(480,270));cv2.putText(f,f"{t:.0f}s {r['state']} {r['ratio']}",(6,20),0,.6,(0,255,255),2);tiles.append(f)
from collections import Counter
print(Counter(r["state"] for r in res),len(res))
for i in range(0,len(tiles),12):
    c=tiles[i:i+12];c+=[np.zeros_like(tiles[0])]*(12-len(c));cv2.imwrite(f"{out}_{i//12}.jpg",np.vstack([np.hstack(c[j:j+3]) for j in range(0,12,3)]))
json.dump(res,open(out+".json","w"))
