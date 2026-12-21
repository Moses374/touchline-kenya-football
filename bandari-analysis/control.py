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

def classify_frame(t, frame, grass, objects, ball, how, player_context=False):
    result = {"t": t, "state": "no-ball", "tier": None}
    if ball is None or grass < .25:
        return result
    position = ball[:2]
    result.update(ball=position, ballScore=ball[4], ballSource=how, state="loose")
    players = []
    for obj in objects:
        if obj[0] not in (1, 2) or obj[4] < 25:
            continue
        foot = (obj[1] + obj[3] / 2, obj[2] + obj[4] * .94)
        team = kit.rule(kit.feats(frame, obj))
        players.append((math.dist(foot, position) / obj[4], team, foot, obj[4]))
    result["keepers"] = [{"foot": foot, "height": height} for _, team, foot, height in players if team == "K"]
    if player_context:
        result["nearby"] = [
            {"team": TEAM[team], "foot": foot, "height": height}
            for distance, team, foot, height in players if team in TEAM and distance <= 6
        ]
    if not players:
        return result
    ratio, team, foot, height = min(players, key=lambda player: player[0])
    opponent = min((other[0] for other in players if other[1] in "BGK" and other[1] != team), default=9)
    margin = opponent - ratio
    tier = "controlled" if ratio <= .5 and margin >= .25 else "likely" if ratio <= 1.0 and margin >= .4 else None
    if tier and team in TEAM:
        result.update(state=TEAM[team], tier=tier, ratio=round(ratio, 2), playerFoot=foot, playerHeight=height)
    elif tier and team == "K":
        result.update(state="keeper", tier=tier, ratio=round(ratio, 2))
    elif ratio <= 1.0:
        result.update(state="unknown-kit", ratio=round(ratio, 2))
    return result

def run(video,players,balls,out,tiles_every=0):
    P,B=load(players,balls);cap=cv2.VideoCapture(video);res=[];prev=None;tprev=-9
    for t,g,objs in P:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
        b,how=pick_ball(B.get(round(t,1),[]),prev,t,tprev)
        if b and ok and g>=.25:
            prev,tprev=b,t
        res.append(classify_frame(t, f, g, objs, b if ok else None, how))
    json.dump(res,open(out,"w"))
    print(Counter(r["state"] for r in res),Counter(r["tier"] for r in res),len(res))
    return res
if __name__=="__main__":run(*sys.argv[1:5])
