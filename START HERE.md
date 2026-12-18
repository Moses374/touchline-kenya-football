# Touchline handoff

Open **CLAUDE PROMPT.txt** and paste it into Claude Code from this folder.

## What is here

- **kenya-match-centre/** contains the downloaded source of the existing private Touchline Site, with the in-progress Bandari fixture, review queue, and existing Nairobi fixture. The Site manifest keeps the original project ID. There is no Git history or access token in the copy.
- **bandari-analysis/match.webm** is the full linked YouTube broadcast, copied for local analysis. The downloaded video is 360p and about 2 hours 11 minutes. Use the original YouTube embed for clip playback.
- **bandari-analysis/detect.py** samples football-specific detections, player shirt colours and a turf score. **ball.py** runs a separate ball detector. **build_dataset.py** turns aligned samples into a fixture and pending suggestions. The ONNX weights needed to run the scripts are included locally.
- **bandari-analysis/*.jsonl** is the captured progress, which includes calibration and may include incomplete inference results. The three JPG contact sheets show the match, clocks and scoring windows.
- **Bandari site changes.patch** is the work-in-progress diff from the last deployed source. The source folder already contains those edits.

## Run the local prototype

From this folder in PowerShell:

    python -m http.server 8280 --bind 127.0.0.1 --directory .\kenya-match-centre\dist

Open http://127.0.0.1:8280/?match=bandari and choose **Tagging studio → Review suggestions**. The **Confirmed**, **Rejected**, and **Inconclusive** tabs show the 16 adjudicated turnover clips. Three earlier shot and pass references are still pending. Select `bandari-analysis/hires/full720.mp4` under **Use the local full broadcast**, then choose **View clip** and **Show evidence frames**. The browser decodes timestamped frames from the local file. Selecting a frame or a timeline entry seeks to that point. The existing Nairobi fixture is at http://127.0.0.1:8280/ .

Run `python bandari-analysis/build_dataset.py` from this folder after changing the candidate or reference data to regenerate `kenya-match-centre/dist/bandari.js`.

The evidence timeline uses Ant Design X Vue's `ThoughtChain` component. Run `npm ci` and `npm run build` from `kenya-match-centre` after editing `evidence-timeline.mjs`. The compiled bundle is already included for the local preview. The evidence frames follow the timestamped frame extraction pattern in `claude-video`'s Watch tool.

## State at handoff

- The deployed private Site serves Nairobi United vs Tusker, including the tested **Use current video time** button and manual tagging. The Bandari UI and dataset are local draft work.
- In the footage, Bandari wears blue and Gor Mahia wears white. The first-half clock aligns at about source second 1022 (17:02). The second half kicks off around source second 4840 (1:20:40), with its match clock offset around 2140 seconds. Kickoff and the exact period endpoints still need a final check.
- Media match report: Bandari 0–2 Gor Mahia on 24 November 2019 at Mbaraki Sports Club. The source video description has a conflicting date. The score and match identity are consistent with the broadcast graphics and the contemporary match reports.
- Player detection worked in calibration. The dedicated ball model returned zero candidates in the first 15-sample 360p test at the configured threshold. This does not support a match possession number. Check higher-resolution sections, preprocessing and ball confidence against visually confirmed frames before running a bigger scan or relaxing thresholds.
- Pending suggestions, once generated, appear under **Tagging studio → Review suggestions**. The shot map and player counts are based on saved tags. Draft heuristic event classifications and timestamps still need validation.
- The original Codex workspace is listed in the prompt. Some scans may have written newer results there after this snapshot. Check the timestamps before restarting them or copying those results.

## Local tools and sources

The Python scripts use NumPy, OpenCV and ONNX Runtime. FFmpeg and yt-dlp were already available on this Windows machine. No API keys are needed for the local analysis.

- Broadcast: https://www.youtube.com/watch?v=nX0OPcMymaA
- TikTok pipeline reference: https://www.tiktok.com/@whdan.vision/video/7716161495637298452
- Match record: https://capitalfm.africa/oluoch-makes-instant-impact-as-gor-sink-bandari/
- Event reference: https://www.statsperform.com/opta-event-definitions/
- Player weights (AGPL-3.0): https://huggingface.co/boxerab/gst-python-ml-football
- Ball weights (AGPL-3.0): https://huggingface.co/acatorcini/yolov9-soccer-ball
