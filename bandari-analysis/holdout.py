"""Compare a completed 5 Hz scan against frozen manual labels and propose clip reviews."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path
from statistics import median

from build_dataset import match_minute
from turnover import ATTRIBUTED, candidate_flags, candidates_for


def match_turnovers(candidates, labels):
    possible = []
    for index, candidate in enumerate(candidates):
        for event in labels:
            if (candidate["from_side"], candidate["to_side"]) != (event["from"], event["to"]):
                continue
            start, end = event["window"]
            error = max(start - candidate["to_t"], candidate["to_t"] - end, 0)
            if error <= 1.5:
                possible.append((round(error, 3), index, event["id"]))
    used_candidates, used_labels, matches = set(), set(), []
    for error, index, key in sorted(possible):
        if index in used_candidates or key in used_labels:
            continue
        c = candidates[index]
        used_candidates.add(index)
        used_labels.add(key)
        matches.append({"manualId": key, "modelWindow": c["window_of_possible_change"], "outsideManualWindowSeconds": error})
    return {"candidates": len(candidates), "matched": len(matches), "matches": matches,
            "missedManualIds": [event["id"] for event in labels if event["id"] not in used_labels],
            "unmatchedCandidates": len(candidates) - len(matches),
            "medianOutsideManualWindowSeconds": median(m["outsideManualWindowSeconds"] for m in matches) if matches else None}


def stable_track(samples):
    seen = [sample for sample in samples if "ball" in sample]
    return len(seen) >= 3 and all(
        0 < later["t"] - earlier["t"] <= .61 and math.dist(earlier["ball"], later["ball"]) <= 900 * (later["t"] - earlier["t"])
        for earlier, later in zip(seen, seen[1:])
    )


def direct_transfer(samples):
    points = [row["ball"] for row in samples if "ball" in row]
    travelled = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    return math.dist(points[0], points[-1]) >= .55 * travelled


def suggestion(kind, team, start, end, note):
    return {"id": f"holdout-auto-{kind}-{round(start * 1000)}", "team": team, "type": kind,
            "minute": match_minute(start), "clip": math.floor(start) - 3, "sourceWindow": [start, end],
            "evidence": "720p ball trajectory", "reviewHint": note, "reviewStatus": "pending"}


def propose_events(samples):
    proposed = []
    last_time = {}
    for i, release in enumerate(samples[:-3]):
        team = release["state"]
        if team not in ATTRIBUTED or "playerFoot" not in release or release.get("ballScore", 0) < .12:
            continue
        if release.get("tier") != "controlled" and not (i and samples[i - 1]["state"] == team):
            continue
        origin = release["ball"]
        height = release["playerHeight"]
        start = release["t"]
        window = samples[i + 2:i + 12]
        for j, arrival in enumerate(window, i + 2):
            end = arrival["t"]
            sequence = samples[i:j+1]
            if arrival.get("ballScore", 0) < .15 or not stable_track(sequence) or not direct_transfer(sequence):
                continue
            distance = math.dist(origin, arrival["ball"]) / height
            kind = None
            free_ball = any(row["state"] in ("loose", "unknown-kit", "no-ball") or row.get("ratio", 0) > .65 for row in sequence[1:-1])
            opponent_control = any(row["state"] in ATTRIBUTED and row["state"] != team and row.get("tier") == "controlled" for row in sequence[1:-1])
            if arrival["state"] == team and "playerFoot" in arrival and distance >= 2.3 and free_ball and not opponent_control:
                receiver = arrival["playerFoot"]
                confirmed_next = j + 1 < len(samples) and samples[j + 1]["state"] == team
                if confirmed_next and math.dist(receiver, release["playerFoot"]) / height >= 2.2:
                    kind = "pass"
            elif end - start <= 1.41 and distance >= 2.5 and not opponent_control:
                if any(math.dist(keeper["foot"], arrival["ball"]) <= 1.1 * keeper["height"]
                       and math.dist(keeper["foot"], origin) > 2.5 * keeper["height"] for keeper in arrival.get("keepers", [])):
                    kind = "shot"
            if kind:
                if start - last_time.get((kind, team), -99) >= .4:
                    note = ("The tracked ball travels between two control points for the same team. Check that two different players made contact."
                            if kind == "pass" else "The tracked ball moves quickly toward a goalkeeper. Check whether it was a shot, cross or backpass.")
                    proposed.append(suggestion(kind, team, start, end, note))
                    last_time[kind, team] = end
                break
            if arrival["state"] in ATTRIBUTED and arrival["state"] != team and arrival.get("tier") == "controlled":
                break
    return proposed


def check_examples(proposals, examples):
    checks = {}
    for kind in ("pass", "shot"):
        observed = [event for event in examples if event["type"] == kind]
        predicted = [event for event in proposals if event["type"] == kind]
        matches = []
        for event in observed:
            start, end = event["window"]
            match = next((candidate for candidate in predicted if candidate["team"] == event["team"]
                          and start - .75 <= candidate["sourceWindow"][0] <= end + .75
                          and candidate["id"] not in matches), None)
            if match:
                matches.append(match["id"])
        checks[kind] = {"examples": len(observed), "matchedExamples": len(matches), "suggestions": len(predicted)}
    return checks


def evaluate(manual_path, scan_path, output):
    manual = json.loads(manual_path.read_text(encoding="utf-8"))
    start, end = manual["sourceWindow"]
    samples = [json.loads(line) for line in scan_path.read_text(encoding="utf-8").splitlines() if line]
    expected = [round(start + i / 5, 3) for i in range(round((end - start) * 5))]
    if [sample["t"] for sample in samples] != expected:
        raise ValueError("The holdout requires the complete 5 Hz scan with no duplicate or missing timestamps.")
    candidates = candidates_for(samples)
    for candidate in candidates:
        candidate["screeningFlags"] = candidate_flags(candidate, samples)
    prioritized = [c for c in candidates if not c["screeningFlags"]]
    event_suggestions = propose_events(samples)
    result = {"sourceWindow": [start, end], "samplingHz": 5, "sampleCount": len(samples),
              "attributedSamples": sum(sample["state"] in ATTRIBUTED for sample in samples),
              "evaluation": {"manualCount": len(manual["turnovers"]), "receptionToleranceSeconds": 1.5,
                             "all": match_turnovers(candidates, manual["turnovers"]),
                             "prioritized": match_turnovers(prioritized, manual["turnovers"])},
              "turnoverCandidates": candidates, "eventSuggestions": event_suggestions,
              "eventChecks": check_examples(event_suggestions, manual["eventExamples"])}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["evaluation"], indent=2))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for field in ("manual", "scan", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    evaluate(args.manual, args.scan, args.output)
