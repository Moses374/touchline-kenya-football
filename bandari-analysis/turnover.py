"""Derive turnover candidates from control.py outputs.

Usage:
  python turnover.py hires/d2_control.json hires/pa_control.json hires/pb_control.json

Attributed states are 'ban' and 'gor'; all other states are skipped.
A candidate is a ban->gor or gor->ban change in the attributed sequence where
the new side holds for >=2 consecutive attributed samples. The gap between
from_t and to_t is never filled with an invented time.
Output: hires/turnover_candidates.json (next to the first input's folder).
"""
import json
import os
import sys
from collections import Counter

ATTRIBUTED = ("ban", "gor")


def runs_of_attributed(samples):
    """Compress attributed samples into consecutive same-state runs."""
    runs = []
    for s in samples:
        if s.get("state") not in ATTRIBUTED:
            continue
        if runs and runs[-1]["state"] == s["state"]:
            r = runs[-1]
            r["last_t"], r["last_tier"] = s["t"], s.get("tier")
            r["count"] += 1
        else:
            runs.append({"state": s["state"], "first_t": s["t"], "first_tier": s.get("tier"),
                         "last_t": s["t"], "last_tier": s.get("tier"), "count": 1})
    return runs


def candidates_for(samples):
    runs = runs_of_attributed(samples)
    out = []
    for prev, nxt in zip(runs, runs[1:]):
        if nxt["count"] < 2:
            continue
        if {prev["state"], nxt["state"]} != set(ATTRIBUTED):
            continue
        from_t, to_t = prev["last_t"], nxt["first_t"]
        out.append({
            "from_t": from_t,
            "to_t": to_t,
            "gap_s": round(to_t - from_t, 3),
            "from_side": prev["state"],
            "to_side": nxt["state"],
            "from_tier": prev["last_tier"],
            "to_tier": nxt["first_tier"],
            "new_side_run_length": nxt["count"],
            "window_of_possible_change": [from_t, to_t],
        })
    return out


def summarize(samples, candidates):
    states = Counter(s.get("state") for s in samples)
    attributed = sum(states[s] for s in ATTRIBUTED)
    return {
        "samples": len(samples),
        "attributed": attributed,
        "counts_by_state": dict(states),
        "candidates": len(candidates),
    }


def main(paths):
    result = {"windows": {}}
    for p in paths:
        name = os.path.basename(p)
        if name.endswith("_control.json"):
            name = name[: -len("_control.json")]
        with open(p, encoding="utf-8") as f:
            samples = json.load(f)
        samples.sort(key=lambda s: s["t"])
        cands = candidates_for(samples)
        result["windows"][name] = {
            "source": p,
            "summary": summarize(samples, cands),
            "candidates": cands,
        }
    out_dir = os.path.dirname(os.path.abspath(paths[0])) if paths else "."
    out_path = os.path.join(out_dir, "turnover_candidates.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    for name, w in result["windows"].items():
        print(name, json.dumps(w["summary"]))
    print("wrote", out_path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: turnover.py <name>_control.json ...")
    main(sys.argv[1:])
