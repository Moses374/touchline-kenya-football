"""Generate review candidates from 5 Hz 720p scans with anonymous player context."""
from argparse import ArgumentParser
from collections import Counter
import json
import math
from pathlib import Path

from build_dataset import match_minute
from turnover import ATTRIBUTED

RATE = 5
WINDOWS = ((1019, 3800), (4837, 7843))
HOLDOUT = (5500, 6100)
KINDS = ("touch", "pass", "tackle", "interception")


def owner(sample):
    if sample.get("ratio", 1) > .75 or sample.get("ballScore", 0) < .15:
        return None
    return next((p for p in sample.get("nearby", []) if p["team"] == sample["state"]
                 and p["foot"] == sample.get("playerFoot")), None)


def track_players(samples):
    """Associate nearby detections conservatively across adjacent sampled frames."""
    active = []
    next_track = 0
    last_time = -1
    for sample in samples:
        players = sample.get("nearby", [])
        current = []
        links = []
        if sample["t"] - last_time <= .21:
            for track, old in active:
                for index, new in enumerate(players):
                    if old["team"] != new["team"]:
                        continue
                    scale = min(old["height"], new["height"])
                    if max(old["height"], new["height"]) > scale * 1.4:
                        continue
                    distance = math.dist(old["foot"], new["foot"]) / scale
                    if distance <= .8:
                        links.append((distance, track, index))
        tracks = {}
        for distance, track, index in sorted(links):
            if any(other_distance < distance + .18 and (track == other_track or index == other_index)
                   for other_distance, other_track, other_index in links
                   if (track, index) != (other_track, other_index)):
                continue
            tracks[index] = track
        for index, player in enumerate(players):
            if index not in tracks:
                next_track += 1
                tracks[index] = next_track
            player["track"] = tracks[index]
            current.append((tracks[index], player))
        active, last_time = current, sample["t"]


def ball_path(samples):
    """Return a continuous, plausible ball path, including its measured displacement."""
    if not all("ball" in row for row in (samples[0], samples[-1])) or any(row["state"] == "keeper" for row in samples):
        return None
    seen = [row for row in samples if "ball" in row]
    if len(seen) < len(samples) - 1:
        return None
    pairs = list(zip(seen, seen[1:]))
    steps = [math.dist(a["ball"], b["ball"]) for a, b in pairs]
    if any(step > 800 * (b["t"] - a["t"]) + .01 for step, (a, b) in zip(steps, pairs)):
        return None
    positions = [row["ball"] for row in seen]
    distance = math.dist(positions[0], positions[-1])
    return distance, sum(steps)


def event(kind, team, start, end, note):
    return {
        "id": f"full-stats-{kind}-{round(start * 1000)}-{team}",
        "type": kind, "team": team, "minute": match_minute(start), "at": start,
        "clip": max(0, math.floor(start) - 4), "sourceWindow": [start, end],
        "evidence": "720p ball and nearby player detections", "reviewStatus": "pending",
        "reviewOnly": True, "reviewHint": note,
    }


def propose(samples):
    track_players(samples)
    owners = [owner(sample) for sample in samples]
    previous = None
    last_touch = {}
    output = []
    for index, (arrival, receiver) in enumerate(zip(samples, owners)):
        if receiver is None:
            continue
        now = arrival["t"]
        same_track = previous is not None and owners[previous]["track"] == receiver["track"]
        if same_track and now - samples[previous]["t"] <= .41:
            previous = index
            continue
        following = next((p for p in owners[index+1:index+3] if p and p["track"] == receiver["track"]), None)
        if following and index > 0 and samples[index-1].get("ball") and ball_path(samples[index-1:index+1]) is not None:
            if now - last_touch.get(receiver["track"], -10) >= .8:
                output.append(event("touch", receiver["team"], now, round(now + .2, 3),
                                    "The ball reaches a new nearby player. Check for actual contact and identify the shirt if visible."))
                last_touch[receiver["track"]] = now
        if previous is not None and not same_track and now - samples[previous]["t"] <= 1.61:
            release, passer = samples[previous], owners[previous]
            flight = samples[previous:index+1]
            path = ball_path(flight)
            if path is not None:
                distance, travelled = path
                scale = min(passer["height"], receiver["height"])
                start = release["t"]
                gap = now - start
                free_ball = any(sample["state"] == "loose" or sample.get("ratio", 0) >= .75 for sample in flight[1:-1])
                nearer = math.dist(passer["foot"], receiver["foot"]) <= scale * 1.4
                separate_players = any(
                    math.dist(left["foot"], right["foot"]) > scale * 1.5
                    for sample in flight
                    for left in sample.get("nearby", []) if left["track"] == passer["track"]
                    for right in sample["nearby"] if right["track"] == receiver["track"]
                )
                same_team = passer["team"] == receiver["team"]
                transfer = (gap >= .39 and free_ball and distance >= scale * 1.8 and distance >= travelled * .60
                            and (following or arrival["tier"] == "controlled"))
                if transfer and (separate_players or not same_team):
                    hint = ("Check whether the ball went directly to a teammate, and identify the passer and receiver."
                            if same_team else "The ball travels toward an opponent. Check for an attempted pass, a clearance, or a different action.")
                    output.append(event("pass", passer["team"], start, now, hint))
                if not same_team and transfer:
                    output.append(event("interception", receiver["team"], start, now,
                                        "Control changes after apparent ball travel. Check whether the defender moved into the path of an intended pass."))
                elif not same_team and nearer and gap <= .61 and any(
                        p["team"] == receiver["team"] and math.dist(p["foot"], passer["foot"]) <= scale * 1.4
                        for p in release.get("nearby", [])):
                    output.append(event("tackle", receiver["team"], start, now,
                                        "Control changes with an opponent already close. Check for a legal challenge against a player in control."))
        previous = index
    return output


def build(scans, holdout=None):
    output, coverage = [], []
    samples_total = attributed = 0
    windows = list(zip(scans, WINDOWS))
    if holdout is not None:
        windows.append((holdout, HOLDOUT))
    for path, (start, end) in windows:
        if not path.is_file():
            continue
        raw = path.read_bytes()
        # The live scanner may be writing the final record while we read it.
        samples = [json.loads(line) for line in raw[:raw.rfind(b"\n") + 1].splitlines() if line.strip()]
        if not samples:
            continue
        if len(samples) > (end - start) * RATE or any(
                row["t"] != round(start + index / RATE, 3) for index, row in enumerate(samples)):
            raise ValueError(f"Unexpected timestamps in {path}")
        if not any("nearby" in row for row in samples):
            raise ValueError(f"No player context in {path}. Run scan_720p.py with --player-context.")
        if coverage:
            previous_end = coverage[-1][1]
            samples = [row for row in samples if row["t"] >= previous_end]
        if not samples:
            continue
        samples_total += len(samples)
        attributed += sum(row["state"] in ATTRIBUTED for row in samples)
        window = [samples[0]["t"], round(samples[-1]["t"] + 1 / RATE, 3)]
        if coverage and coverage[-1][1] == window[0]:
            coverage[-1][1] = window[1]
        else:
            coverage.append(window)
        output.extend(row for row in propose(samples) if not (start == WINDOWS[0][0] and row["at"] >= 3768))
    if not coverage:
        raise ValueError("No completed scan samples found")
    counts = Counter(row["type"] for row in output)
    return {
        "coverage": {
            "windows": coverage, "rate": RATE, "sampleCount": samples_total, "attributedSamples": attributed,
            "targetSamples": sum((end - start) * RATE for start, end in WINDOWS),
            "complete": coverage == [list(window) for window in WINDOWS],
            "candidateCounts": {kind: counts[kind] for kind in KINDS},
            "identityMethod": "Nearby tracks are anonymous. Identify each player by shirt or replay before attributing a stat.",
        },
        "events": sorted(output, key=lambda row: (row["at"], row["type"])),
    }


def write(result, output):
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(json.dumps(result["coverage"], indent=2), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("first_half", type=Path)
    parser.add_argument("second_half", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--holdout", type=Path, help="Optional reprocessed 56–66 minute scan to review while the main pass runs.")
    args = parser.parse_args()
    write(build((args.first_half, args.second_half), args.holdout), args.output)
