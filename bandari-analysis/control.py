"""Team-control tiers from dense player + ball samples (720p).
 controlled: ball within .5 player-heights of the nearest kit-classified player, clear margin over nearest opponent
 likely:     within 1.0 heights, bigger margin
 else:       loose (ball seen, nobody near) / no-ball (nothing credible) / unknown-kit
Ball selection tracks: a weak candidate (>=.08) is accepted when it is near the previous ball position."""
import json,math,sys,cv2,numpy as np
from collections import Counter
import kit
TEAM={'B':'ban','G':'gor'}
def load(players,balls):
    P=[json.loads(l) for l in open(players)];B={round(t,1):d for t,d in map(json.loads,open(balls))}
    return P,B
def pick_ball(cands,prev,t,tprev):
    good=[c for c in cands if c[4]>=.15]
    if good:return max(good,key=lambda c:c[4]),"strong"
    if prev and t-tprev<=.6:
        near=[c for c in cands if c[4]>=.08 and math.dist(c[:2],prev[:2])<=90*(t-tprev+.2)/.4]
        if near:return max(near,key=lambda c:c[4]),"tracked"
    return None,None
def run(video,players,balls,out,tiles_every=0):
    P,B=load(players,balls);cap=cv2.VideoCapture(video);res=[];prev=None;tprev=-9
    for t,g,objs in P:
        r={"t":t,"state":"no-ball","tier":None}
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
        b,how=pick_ball(B.get(round(t,1),[]),prev,t,tprev)
        if b and ok and g>=.25:
            prev,tprev=b,t;r["ball"]=[b[0],b[1]];r["ballScore"]=b[4];r["ballSource"]=how;r["state"]="loose"
            c=sorted([(math.dist((o[1]+o[3]/2,o[2]+o[4]*.94),(b[0],b[1]))/o[4],kit.rule(kit.feats(f,o)),o) for o in objs if o[0] in(1,2) and o[4]>=25],key=lambda q:q[0])
            if c:
                ratio,k,o=c[0]
                opp=min((q[0] for q in c if q[1] in"BGK" and q[1]!=k),default=9)
                tier="controlled" if ratio<=.5 and opp-ratio>=.25 else "likely" if ratio<=1.0 and opp-ratio>=.4 else None
                if tier and k in TEAM:r|={"state":TEAM[k],"tier":tier,"ratio":round(ratio,2)}
                elif tier and k=="K":r|={"state":"keeper","tier":tier,"ratio":round(ratio,2)}
                elif ratio<=1.0:r|={"state":"unknown-kit","ratio":round(ratio,2)}
        res.append(r)
    json.dump(res,open(out,"w"))
    print(Counter(r["state"] for r in res),Counter(r["tier"] for r in res),len(res))
    return res
if __name__=="__main__":run(*sys.argv[1:5])
