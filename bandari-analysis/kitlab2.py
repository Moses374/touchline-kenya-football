"""Collect player crops from 720p windows for hand-labelling the kit classifier."""
import json,cv2,numpy as np,random,sys
video,players=sys.argv[1:3]
P=[json.loads(l) for l in open(players)]
cap=cv2.VideoCapture(video);items=[]
for t,g,objs in P:
    for o in objs:
        if o[0] in(1,2) and o[4]>=45 and o[5]>=.6: items.append((t,o))
random.seed(11);random.shuffle(items);items=items[:60]
tiles=[];meta=[]
fr_cache={}
for i,(t,o) in enumerate(items):
    if t not in fr_cache:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read();fr_cache[t]=f
    f=fr_cache[t];x,y,w,h=[int(v) for v in o[1:5]]
    c=f[max(0,y):y+h,max(0,x):x+w]
    if c.size==0:c=np.zeros((10,10,3),np.uint8)
    c=cv2.resize(c,(120,180));cv2.putText(c,str(i),(3,18),0,.6,(0,255,255),2);tiles.append(c);meta.append({"i":i,"t":t,"obj":o})
for k in range(0,60,30):
    row=[np.hstack(tiles[k+j:k+j+10]) for j in range(0,30,10)]
    cv2.imwrite(f"hires/kit2_{k//30}.jpg",np.vstack(row))
json.dump(meta,open("hires/kit2_meta.json","w"))
