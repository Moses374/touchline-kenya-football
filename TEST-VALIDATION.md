# Pipeline test on non-Kenyan footage (Chelsea v Liverpool, 720p, 50 fps)

Source: `Replay Football Matches - 16969437809389.mp4` (Codex outputs). Used only to test the tooling, not for Bandari results.
Window: source 600-680 s, sampled every 2 s (40 samples). Scripts: `bandari-analysis/validate_ball.py`, `validate_possession.py`. Outputs: `test-footage/`.

## Ball model (letterboxed 1280 input, cubic resize)
| Input | Samples | Top candidate >= 0.095 | >= 0.15 |
|---|---|---|---|
| 720p native | 40 | 23 | 14 |
| same frames downscaled to 640x360 | 40 | 17 | 10 |

Hit counts only; correctness was checked by eye on the first 20 crops (`cheliv_ball_0.jpg`): roughly 7 clear balls, 6 probable, 7 false (boots, socks, a jacket badge). False positives mostly scored 0.07-0.12, so >= 0.15 was cleaner here. This is one clip and a by-eye check, not a measured precision.

## Possession logic (`build_dataset.view`, kit rules swapped to blue/red)
2 of 40 samples classified (604 s red: looks right; 670 s blue: ball sits between a red and a blue player, doubtful). The strict gates leave most samples "unknown", which is the intended failure mode.

## What this says about Bandari
Resolution alone cut hits only from 23 to 17 on close footage, so the Bandari 360p problem is mostly the ball being 3-5 px in wide shots. Higher-resolution Bandari footage is still needed. No possession number is supported.

## Bandari 720p goal-1 window (source 3706-3740 s, 2 Hz, 68 samples)
Source: full 720p download (`bandari-analysis/hires/full720.mp4`, local only, git-ignored).
- Ball model, letterboxed 1280: first 20 crops checked by eye (`hires/goal1_ball_0.jpg`): 18 correct, 2 false (on a boot/foot). Both false ones scored below 0.10; every correct one scored 0.13 or higher. So at 720p the ball is found in this window, unlike the 360p scan.
- Team control (`validate_possession.py`, `relaxed.py`): still only 2 of 68 samples attributed. Cause is the kit classifier, not the ball: the nearest player to the ball is often unclassified (keeper, heavily zoomed player, grass inside the shirt crop). The shirt crop and thresholds were tuned for 360p. No possession figure is supported.

## Chelsea v Liverpool reference (`test-footage/reference/chelsea_liverpool_20261205_reference.json`)
Gradient totals and the pasted player table. Passes reconcile exactly (488 / 420). Player shot sums (18 / 7 on target Chelsea) fall short of team totals (23 / 10), and Gradient's 0 red cards conflicts with a Barcola red in the table and a 60' red in a news report. No timestamps, so it cannot tune event timing.

## Kit classifier re-tune (720p), `bandari-analysis/kit.py`
Torso crop (20-80% width, 15-55% height), grass pixels masked out, then white / blue / red / dark shares. B = Bandari blue, G = Gor white, K = red goalkeeper, O = dark referee, ? = unknown.
- Hand-labelled 60 crops from the goal-1 window (3706-3740 s) to set the rules: 55 of 60 exact, no blue/white swaps (the misses were 2 white players and 3 referees left as unknown).
- Held-out check: 60 crops from the goal-2 window (4975-5000 s), labelled by eye. 6 crops (face close-ups, mixed kits) were excluded as ambiguous. On the other 54: new rule 52 correct, 0 wrong team, 2 unknown; the old 360p rule 49 correct, 0 wrong team, 5 unknown. Small samples, one person labelling, two windows from the same match.
- Not yet wired into `build_dataset.py`; `relaxed.py` uses it.

## Why team control is still sparse (goal-1 window, 68 samples)
Ball score >= 0.15 in 26 samples; the nearest player was within 0.5 player-heights of the ball in 8; attributable to a team in 6 (4 of those were the red goalkeeper). So the kit classifier was not the main limit. The ball is often in open space between players, which this nearest-player rule cannot attribute. No possession figure is supported from this scan.

## Dense control tiers (`bandari-analysis/control.py`), goal-1 window 3706-3730 s, 5 Hz, 720p
Per sample: ball picked from the ball model (score >= 0.15, or a weak >= 0.08 candidate close to the previous ball position), nearest kit-classified player by distance / player height. `controlled` = within 0.5 heights with a 0.25 margin over the nearest opponent; `likely` = within 1.0 with a 0.4 margin; otherwise loose / no ball.
- 120 samples: 21 Bandari, 5 Gor Mahia, 13 goalkeeper (orange, believed Bandari's: sponsor text visible in a close-up), 7 unknown kit, 13 loose, 61 no usable ball (close-ups, replays). Attributed to a side or keeper: 39 of 120 (33%). The 21:5 split only describes this 24 s window, not the match.
- Manual check: 36 samples (every 3rd), labelled by eye by me, from the same window. 20 had no clear owner and were left unlabelled. Of 16 labelled, 11 were attributed correctly, 0 wrongly, 5 missed (4 close-up keeper frames with no ball detected, 1 loose frame). Very small and labelled by the same person who tuned the rules; treat as a smoke test, not accuracy.
- Match clock: the on-screen clock reads 44:44 at source 3709 s and 45:05 at about 3730 s, so the first-half offset is about 1025 s, consistent with the 1022 s in the handoff. The clock continues past 45:00 into added time.
- Not done: other windows, turnover/shot/pass candidates, review-queue wiring.

## Turnover candidates, three more 720p windows (5 Hz) — not validated
`bandari-analysis/turnover.py` -> `bandari-analysis/hires/turnover_candidates.json`. A candidate is a Bandari<->Gor Mahia change in attributed control where the new side holds for 2+ samples; it is stored as a window of possible change (`from_t`..`to_t`), never a single invented time.
| Window | Samples | Attributed to a side | Candidates |
|---|---|---|---|
| d2 4975-5000 s | 125 | 21 | 4 |
| pa 1350-1400 s | 250 | 31 | 1 |
| pb 5350-5400 s | 250 | 51 | 11 |
Attribution is 12-20% of samples in these windows (rest: no usable ball, loose ball, unknown kit, keeper). These candidates have NOT been checked against video; many may be camera cuts, replays or sparse-sample artefacts. They are review-queue inputs, not turnovers. The first run of pa/pb by a subagent was cut off and was re-run in full.

## Bandari review queue and reference clips

- The three 5 Hz windows attributed 103 of 625 samples to a team. The separate uniform scan attributed 6 of 1,180 samples. Touchline displays both counts and withholds match possession.
- The 16 turnover candidates retain their before/after source times and the direction of the proposed change. Several windows contain unclassified frames. The queue requires an outcome before a turnover can be saved. This pass leaves all 16 pending and has no adjudicated turnover precision or timing error.
- The manual reference file `bandari-analysis/hires/review_reference.json` records two visible Bandari passes around 3719.5 and 3722 s and Gor Mahia's second goal around 4986.4–4987.8 s. The score graphic updates to 0–2 around 4995 s. The current automatic pass and shot heuristics produced zero suggestions, so all three reference events were missed. These three chosen examples are a smoke test and have no matched predictions for timing-error measurement.
- The old `goal1` window label refers to a scan name. The footage around 3728–3738 s shows a Bandari delivery, a collision and the Gor Mahia goalkeeper wearing orange, with the score still 0–0. Earlier frames show the Bandari goalkeeper also wearing orange. Treat the `keeper` control state as team-neutral until goalkeeper identity is resolved independently of shirt colour.
- Verified in Edge with the local 720p file. Opening a suggestion sought to the clip lead-in. Capturing the current video time, requiring a turnover outcome, persisting acceptance and rejection, and adding a reviewed shot to the map worked. The Nairobi tagging studio still loaded with its original fixture.

## Review of all 16 turnover candidates

Reviewed the 720p source in sequences of frames, generally every 0.2 s with tighter steps for close calls. The manual rule required a live-ball change from an established possession to controlled play by the other team. Defender proximity, fleeting touches and aerial scrambles alone did not qualify. The decision and clip-specific reasoning are in `bandari-analysis/hires/turnover_reviews.json` and in Touchline.

| Review result | Count | Detail |
|---|---:|---|
| Confirmed | 2 | Bandari to Gor Mahia, around source 4980.8–4981.4 s and 5393.9–5394.5 s |
| Rejected | 12 | Included a restart, brief contacts, a nearby defender assigned as owner, and ball detections jumping to other objects |
| Inconclusive | 2 | Far-touchline play around 5358 s and unclear prior Bandari control near 5372–5373 s |

The 5 Hz screen now records long control gaps, missing detections, ball-position jumps, intervening keepers, isolated flips and weak support for the receiving side. It gives first priority to one of these 16 clips, which was confirmed. It downranks the other confirmed loss, where the model lost the ball during a long pass. All 16 stay visible. These clips informed the rules, so this comparison describes their effect on the reviewed sample. Validating precision and recall requires fresh footage and logging turnovers that the model never proposed. Possession is still unavailable.

## Ten-minute holdout · 56:00–66:00, source 5500–6100 s

The manual list was recorded before inference. One frame per second was inspected across the whole stretch, with half-second sequences at selected moments. Five turnovers had sufficiently visible control on both sides of the change. Six other sequences were marked uncertain. Both local copies of the broadcast are video-only, so fouls and restarts were judged from the visible play and referee behavior. The labels include the broadcast's stoppages and camera cuts in the ten-minute denominator, with replay copies excluded as events. The sample can miss turnovers between examined frames or during occlusion.

The comparison matches by change of team and the model's first receiving-team timestamp within 1.5 seconds of the manual range. Each manual turnover can match once. Extra predictions are reported as unmatched and need footage adjudication before they count as false positives. Ball and player weights are unchanged. The runner skips player inference on frames without a usable ball and can resume from its last written sample.

The full scan processed 3,000 frames at 5 Hz. An outfield team was assigned on 336 frames (11.2%). The run started on the CPU and resumed on DirectML with the same weights. The saved output also matched the independently run CPU tail byte-for-byte after the join at 5975.6 s.

| Turnover pass | Candidates | Matched manual tags | Unmatched candidates |
|---|---:|---:|---:|
| All | 58 | 4 of 5 | 54 |
| Higher priority | 8 | 2 of 5 | 6 |

The two priority matches were Gor recovering after the Bandari shot at 61:42–61:43 and Gor intercepting near the touchline at 63:29–63:30. The full list also matched tags around 60:48–60:49 and 61:46–61:48. It missed the Gor recovery around 58:30, where the scan had no reliable preceding Bandari control. The four raw matches were 0, 0, 0.3 and 0.6 s outside the annotated time bounds by the receiving timestamp. Reviewing all eight priority clips yielded two confirmed, four rejected and two inconclusive. The detailed reviews are recorded in `holdout_5500_reviews.json`. The other raw predictions have no complete adjudication.

The first pass heuristic produced four proposals. None matched the three independent pass examples, and visual review rejected all four. Three followed the same carrier across frames and one also lost track of the ball. The first shot heuristic produced zero proposals and missed the known Bandari shot. Around the save the ball was missing for two consecutive samples, and the remaining detections did not support the required approach to the keeper. The next change needs to track the ball and players across pan, occlusion and cuts, then separate a dribble from a transfer to a different player.

Player figures count clip tags with a known role. For example, the broadcast names Francis Afriyie (Gor Mahia No. 19) at his goal and booking, and his shirt is visible on the prior recovery. Wadri (Bandari No. 24) is identified in the replay of his 62′ shot. Unassigned actions still count at team level. The holdout examples include three passes and a shot to check the initial ball-trajectory proposals. They are examples, so they cannot measure whole-window shot or pass recall.

## Match-wide player action scan

Run from the repository root with the local 720p broadcast and ONNX weights. Set the second path to a writable directory for raw scan files. Running the same command again resumes from the last saved sample.

```sh
python bandari-analysis/run_player_pass.py bandari-analysis/hires/full720.mp4 bandari-scan
```

The runner scans both halves (source 1019–3800 and 4837–7843) at 5 Hz, including broadcast stoppages. It drops proposals after the first-half goal sequence ends at source 3768. Add `--publish-existing` to rebuild the local review queue from a partial run. Use **Review clips → Player scan** and **Overview → Detector results** for the pending candidates and the exact sampled windows.

Nearby player tracks are short and anonymous. A touch candidate indicates a possible arrival at a player, while pass, tackle and interception candidates use ball movement and changes of control. Film cuts, missed detections and overlapping players can create false candidates or hide actions. A reviewer confirms the event and, when visible, the shirt identity. This scan has no validated match-wide accuracy or automatic identity coverage.

Initial footage check of five candidate labels: one confirmed completed pass by Bandari No. 24 William Wadri at source 1070 s, one inconclusive tackle, and three rejected labels from the same throw-in setup. The receiver remains unidentified. [Clip decisions](bandari-analysis/hires/player_pass_reviews.json)
