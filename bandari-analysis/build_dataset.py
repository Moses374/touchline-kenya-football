"""Build reviewed-workflow inputs from player and ball detections, without filling gaps."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics
from turnover import candidate_flags

root = Path(__file__).resolve().parent
site = root.parent / "kenya-match-centre" / "dist"
FRAMES = [("half1","half1"),("half2","half2"),("passingA","passingA"),("passingB","passingB"),("goal1","goal1"),("goal2b","goal2")]
TEAM = ["ban","gor"]
FULL_KEYS = {"half1","half2"}
TURNOVER_FILE = root / "hires" / "turnover_candidates.json"
TURNOVER_REVIEWS = root / "hires" / "turnover_reviews.json"
REFERENCE_FILE = root / "hires" / "review_reference.json"
HOLDOUT_MANUAL = root / "hires" / "holdout_5500_manual.json"
HOLDOUT_RESULT = root / "hires" / "holdout_5500_result.json"
HOLDOUT_REVIEWS = root / "hires" / "holdout_5500_reviews.json"
MATCH_ANNOTATIONS = root / "hires" / "match_annotations.json"
PLAYER_PASS = root / "hires" / "player_pass_result.json"
PLAYER_PASS_REVIEWS = root / "hires" / "player_pass_reviews.json"

def read(name):
    path=root/(name+".jsonl")
    if not path.is_file():
        return []
    body=path.read_text(encoding="utf-8-sig")
    return [json.loads(line) for line in body.splitlines() if line.endswith("]")]

def position(o,foot=False):
    return o[1]+o[3]/2, o[2]+o[4]*(.94 if foot else .5)

def team(o):
    white, green, blue, red, yellow, dark = o[6:12]
    if blue>=.31 and blue>1.18*white:
        return "ban"
    if white>=.46 and white>1.45*blue:
        return "gor"
    return None

def view(t,grass,objects,ball_list):
    players = [(p,team(p)) for p in objects if p[0]==2 and 12<=p[4]<=70]
    known = [(p,k) for p,k in players if k]
    if grass<.40 or len(known)<5 or len({k for _,k in known})!=2:
        return {"t":t,"state":"unknown"}
    keepers=[p for p in objects if p[0]==1 and p[4]<73]
    options=[b for b in ball_list if b[5]>=.15]
    if not options:
        return {"t":t,"state":"unknown"}
    b=max(options,key=lambda a:a[5])
    if len(options)>1 and options[1][5]>=b[5]*.86 and math.dist(position(b),position(options[1]))>35:
        return {"t":t,"state":"unknown"}
    bx=position(b)
    candidates = sorted([(math.dist(position(p,True),bx)/max(p[4],12),p,k) for p,k in [*players,*[(p,None) for p in keepers]]],key=lambda pp:pp[0])
    ratio,p,k = candidates[0]
    result={"t":t,"state":"unknown","ball":bx,"ballScore":b[5],"keepers":keepers}
    if ratio>.53 or k is None:
        return result
    opponent=min((a for a,_,other in candidates if other and k!=other),default=10)
    if opponent-ratio<.27:
        return result|{"state":"contested"}
    return result|{"state":k,"p":position(p,True),"height":p[4],"ballDistance":round(ratio,3)}

def timeline(player, ball):
    balls={t:lst for t,lst in read("balls-"+ball)}
    return [view(t,g,objects,balls[t]) for t,g,objects in read(player) if t in balls]

def match_minute(t):
    first_half = t < 4200
    minute = max(1, math.ceil((t - (1022 if first_half else 2140)) / 60))
    limit = 45 if first_half else 90
    return str(minute) if minute <= limit else f"{limit}+{minute - limit}"


def turnover_suggestions():
    if not TURNOVER_FILE.is_file():
        return [], None
    windows = json.loads(TURNOVER_FILE.read_text(encoding="utf-8"))["windows"]
    events = []
    coverage = {"classified": 0, "total": 0, "samplingHz": 5, "windows": len(windows)}
    for name, window in windows.items():
        control_file = TURNOVER_FILE.with_name(f"{name}_control.json")
        samples = json.loads(control_file.read_text(encoding="utf-8")) if control_file.is_file() else []
        coverage["classified"] += window["summary"]["attributed"]
        coverage["total"] += window["summary"]["samples"]
        for candidate in window["candidates"]:
            start, end = candidate["window_of_possible_change"]
            events.append({
                "id": f"auto-turnover-720p-{name}-{round(start * 1000)}-{round(end * 1000)}",
                "type": "turnover", "team": candidate["from_side"], "toTeam": candidate["to_side"],
                "minute": match_minute(end), "clip": max(0, math.floor(start) - 3),
                "sourceWindow": [start, end], "evidence": "720p team-control model",
                "screeningFlags": candidate_flags(candidate, samples) if samples else ["Control samples unavailable"],
                "reviewHint": "Check for a live-ball loss. The 5 Hz scan can skip loose or unattributed frames between team assignments.",
                "reviewStatus": "pending"
            })
    return events, coverage


def reviewed_turnovers(suggestions):
    if not TURNOVER_REVIEWS.is_file():
        return [], {}
    reviews = json.loads(TURNOVER_REVIEWS.read_text(encoding="utf-8"))
    events = []
    candidates = {item["id"]: item for item in suggestions if item["type"] == "turnover"}
    for key, review in reviews.items():
        candidate = candidates[key]
        if review["status"] != "confirmed":
            continue
        start, end = review["observedWindow"]
        events.append({
            "id": key, "type": "turnover", "team": candidate["team"], "toTeam": candidate["toTeam"],
            "minute": match_minute(end), "clip": min(candidate["clip"], math.floor(start) - 3),
            "sourceWindow": candidate["sourceWindow"], "observedWindow": [start, end],
            "outcome": review["outcome"], "notes": review["notes"],
            **({"gainedBy": review["gainedBy"]} if review.get("gainedBy") else {}),
            "source": "reviewed suggestion", "evidence": "Manual 720p footage review"
        })
    return events, reviews


def reference_suggestions():
    if not REFERENCE_FILE.is_file():
        return []
    events = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))["events"]
    return [event | {"evidence": "Manual footage reference", "reviewStatus": "pending"} for event in events]


def holdout_tags():
    if not HOLDOUT_MANUAL.is_file():
        return []
    manual = json.loads(HOLDOUT_MANUAL.read_text(encoding="utf-8"))
    tagged = [
        {"id": f"manual-holdout-{event['id']}", "team": event["from"], "toTeam": event["to"],
         "type": "turnover", "outcome": "lostControl", "notes": event["notes"], "observedWindow": event["window"]}
        for event in manual["turnovers"]
    ]
    for index, event in enumerate(manual["eventExamples"], 1):
        tagged.append({key: value for key, value in event.items() if key not in ("window", "number")} | {
            "id": f"manual-holdout-example-{index}", "observedWindow": event["window"]
        })
    return [event | {"minute": match_minute(event["observedWindow"][0]),
                     "clip": math.floor(event["observedWindow"][0]) - 3,
                     "source": "manual", "evidence": "Manual 720p holdout review"} for event in tagged]


def holdout_suggestions(result):
    reviewed = json.loads(HOLDOUT_REVIEWS.read_text(encoding="utf-8")) if HOLDOUT_REVIEWS.is_file() else {}
    suggest = list(result.get("eventSuggestions", []))
    for candidate in result.get("turnoverCandidates", []):
        if candidate["screeningFlags"]:
            continue
        start, end = candidate["window_of_possible_change"]
        suggest.append({
            "id": f"holdout-turnover-{round(start * 1000)}-{round(end * 1000)}",
            "type": "turnover", "team": candidate["from_side"], "toTeam": candidate["to_side"],
            "minute": match_minute(end), "clip": math.floor(start) - 3, "sourceWindow": [start, end],
            "evidence": "720p holdout priority screen", "reviewStatus": "pending"
        })
    review = {item["id"]: reviewed[item["id"]] for item in suggest if item["id"] in reviewed}
    return suggest, review

def emit(events, kind, team_id, moment, outcome, notes, evidence, lead):
    events.append({
        "id":f"auto-{kind}-{int(moment)}","team":team_id,"type":kind,"outcome":outcome,
        "minute":match_minute(moment),"clip":max(0,int(moment)-lead),"at":round(moment,2),
        "notes":notes,"evidence":evidence,"reviewStatus":"pending"
    })

def suggestions(samples,dense):
    events=[]
    for i in range(1,len(samples)-1):
        prev,cur,nxt=samples[i-1:i+2]
        gap=cur["t"]-prev["t"]
        old,new=prev["state"],cur["state"]
        if not 0<gap<=(.8 if dense else 4.15) or old not in TEAM or new not in TEAM:
            continue
        if old!=new and nxt["state"]==new and nxt["t"]-cur["t"]<=(.8 if dense else 4.15):
            # Record as a candidate for the losing side. Sparse samples can span multiple changes.
            emit(events,"turnover",old,cur["t"],"dispossessed",
                 f"Team control appears to switch between {prev['t']:.1f}s and {cur['t']:.1f}s. Confirm loss, restart or camera cut.",
                 "team-control change",max(3,math.ceil(gap)+1))
        if not dense:
            continue
        height=(cur["height"]+prev["height"])/2
        speed=math.dist(prev["ball"],cur["ball"])/height
        if speed<1.05 or speed>6 or abs(prev["height"]-cur["height"])/height>.60:
            continue
        if old==new and nxt["state"]==new and math.dist(cur["p"],nxt["p"])/max(cur["height"],12)<.9:
            emit(events,"pass",old,cur["t"],"complete",
                 "Ball moves between separated same-kit control points. Check the carrier, receiver and whether this was a pass.",
                 "same-team ball transfer",3)
    if dense:
        for a,b in zip(samples,samples[1:]):
            if a["state"] not in TEAM or "ball" not in b or not b["keepers"] or b["t"]-a["t"]>.8:
                continue
            keeper=min(b["keepers"],key=lambda ob:math.dist(position(ob),b["ball"]))
            before=math.dist(a["ball"],position(keeper,True))
            after=math.dist(b["ball"],position(keeper,True))
            height=keeper[4]
            if before>2.2*height and after<.9*height and before-after>1.6*height and b["ballScore"]>=.20:
                emit(events,"shot",a["state"],b["t"],"on",
                     "Fast approach to a goalkeeper detected. Check that it was a shot and verify the outcome.",
                     "goalkeeper approach",4)
    return events

def compact(events):
    grouped=defaultdict(list)
    result=[]
    for event in sorted(events,key=lambda e:e["at"]):
        key=event["type"],event["team"]
        if grouped[key] and event["at"]-grouped[key][-1]< (7 if event["type"]=="turnover" else 4):
            continue
        result.append(event)
        grouped[key].append(event["at"])
    return result

def build():
    full=[]
    dense=[]
    proposed=[]
    coverage={}
    for player,ball in FRAMES:
        samples=timeline(player,ball)
        coverage[player]=len(samples)
        if player in FULL_KEYS:
            full.extend(samples)
        else:
            dense.extend(samples)
        proposed.extend(suggestions(samples,player not in FULL_KEYS))
    # Uniform samples alone determine possession, avoiding extra weight for densified highlight windows.
    counts=Counter(s["state"] for s in full)
    classified=sum(counts[k] for k in TEAM)
    possession=[round(100*counts[TEAM[0]]/classified),0] if classified else [0,0]
    if classified:
        possession[1]=100-possession[0]
    # Withhold the headline number unless enough of the uniform scan could be attributed to a team.
    reliable = classified>=300 and classified>=.25*max(len(full),1)
    if not reliable:
        possession=None
    turnovers, dense_coverage = turnover_suggestions()
    if dense_coverage is not None:
        # Use the 720p team-control windows in preference to the sparse turnover heuristic.
        proposed = [event for event in proposed if event["type"] != "turnover"]
    events = sorted([*compact(proposed), *turnovers, *reference_suggestions()], key=lambda event: event["clip"])
    earlier_turnover_count = sum(event["type"] == "turnover" for event in events)
    confirmed, reviews = reviewed_turnovers(events)
    confirmed_references = [event for event in events if event.get("confirmed")]
    for event in confirmed_references:
        reviews[event["id"]] = {"status":"confirmed", "notes":event["reviewHint"]}
        confirmed.append({key: value for key, value in event.items() if key not in ("reviewStatus", "confirmed", "reviewHint")} |
                         {"notes":event["reviewHint"], "source":"reviewed suggestion"})
    holdout = json.loads(HOLDOUT_RESULT.read_text(encoding="utf-8")) if HOLDOUT_RESULT.is_file() else {}
    holdout_clips, holdout_reviews = holdout_suggestions(holdout)
    events = sorted([*events, *holdout_clips], key=lambda event: event["clip"])
    reviews.update(holdout_reviews)
    annotations = json.loads(MATCH_ANNOTATIONS.read_text(encoding="utf-8"))
    player_events = [
        event | {"minute": match_minute(event["observedWindow"][0]),
                 "clip": math.floor(event["observedWindow"][0]) - 3, "source": "manual"}
        for event in annotations["events"]
    ]
    saved = [*confirmed, *holdout_tags(), *player_events]
    player_pass = json.loads(PLAYER_PASS.read_text(encoding="utf-8")) if PLAYER_PASS.is_file() else None
    if player_pass:
        # Keep exact reviewed events as the source for those moments.
        def duplicates_review(proposal):
            start, end = proposal["sourceWindow"]
            return any(saved_event["team"] == proposal["team"] and saved_event["type"] == proposal["type"]
                       and "observedWindow" in saved_event
                       and start <= saved_event["observedWindow"][1] and end >= saved_event["observedWindow"][0]
                       for saved_event in saved)

        player_suggestions = [candidate for candidate in player_pass["events"] if not duplicates_review(candidate)]
        if PLAYER_PASS_REVIEWS.is_file():
            checks = json.loads(PLAYER_PASS_REVIEWS.read_text(encoding="utf-8"))
            for candidate in player_suggestions:
                review = checks.get(candidate["id"])
                if review:
                    reviews[candidate["id"]] = review
                    if review["status"] == "confirmed":
                        saved.append(candidate | {key: value for key, value in review.items() if key != "status"}
                                     | {"source": "reviewed suggestion"})
        candidate_counts = Counter(candidate["type"] for candidate in player_suggestions)
        player_pass["coverage"]["candidateCounts"] = {kind: candidate_counts[kind] for kind in player_pass["coverage"]["candidateCounts"]}
        events = sorted([*events, *player_suggestions], key=lambda event: event["clip"])
    meta={
        "teams":{"ban":"Bandari FC","gor":"Gor Mahia"},"shortTeams":{"ban":"Bandari","gor":"Gor"},
        "name":"Bandari FC 0–2 Gor Mahia · 24 November 2019","video":"nX0OPcMymaA","duration":7848,
        "coverage":"Automatic sample","sourceLabel":"Kenyan Premier League full broadcast",
        "reference":"https://capitalfm.africa/oluoch-makes-instant-impact-as-gor-sink-bandari/",
        "events":saved,"suggestions":events,"reviews":reviews,
        "players":annotations["players"],
        "automatic":{"possession":possession,"classifiedShare":round(classified/max(len(full),1),3),"samplingSeconds":4,"classified":classified,"total":len(full),
          "turnovers":earlier_turnover_count,
          "supportedTurnovers":sum(not e["screeningFlags"] for e in turnovers),
          "states":dict(counts),"coverageByWindow":coverage,
          "method":"Team control among classifiable samples only. Both halves sampled every four seconds, with denser windows for event suggestions. Stoppages and camera cuts can still affect the estimate."},
    }
    if dense_coverage is not None:
        meta["automatic"]["denseControl"] = dense_coverage
    if holdout:
        meta["automatic"]["holdout"] = {key: holdout[key] for key in ("sourceWindow", "samplingHz", "sampleCount", "evaluation", "eventChecks", "attributedSamples")}
    if player_pass:
        meta["automatic"]["playerPass"] = player_pass["coverage"]
    if len(full)<1000:
        meta["automatic"]["method"]="Partial scan across the broadcast. Team control among classifiable samples only. Stoppages and camera cuts can affect the estimate."
    return meta

if __name__ == "__main__":
    result=build()
    output = site / "bandari.js"
    temporary = output.with_suffix(".tmp")
    temporary.write_text("window.bandariFixture = "+json.dumps(result,ensure_ascii=False,indent=2)+";\n",encoding="utf-8")
    temporary.replace(output)
    print(json.dumps(result["automatic"],indent=2))
    print(Counter(x["type"] for x in result["suggestions"]))
