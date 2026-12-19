# Touchline

**Clip-linked match analysis for Kenyan football.**

Review a broadcast, tag what happened, and open the footage behind a player's stats. Touchline uses public Opta event definitions as a reference for its own counting rules.

[Run locally](#run-locally) · [Review workflow](#review-workflow) · [Data coverage](#data-coverage)

![Touchline Players view for Bandari vs Gor Mahia, showing William Wadri's reviewed stats and linked clips](docs/touchline-players.png)

## Run locally

From the repository root, start the static preview with Python 3.

```sh
python -m http.server 8280 --bind 127.0.0.1 --directory kenya-match-centre/dist
```

- [Bandari vs Gor Mahia match centre](http://127.0.0.1:8280/?match=bandari) · [Open Players](http://127.0.0.1:8280/?match=bandari&view=players)
- [Nairobi United vs Tusker highlights](http://127.0.0.1:8280/)

The repository includes the built frontend and demo data. The preview needs Python and a browser. Clip playback uses YouTube, or you can select a matching video file under **Use local video** in the Bandari fixture.

## Review workflow

1. Open **Review clips**, then select a pending suggestion or choose **Tag an event**.
2. Watch the clip and confirm the event, outcome, and player when visible. **Use current video time** fills the clip timestamp while you tag.
3. Save the tag or reject the suggestion. Open **Players** to find a profile by name or shirt number, or use **Overview** to replay shots from the shot map.

Edits and review decisions are stored in the current browser. Use **Saved tags → Export JSON** to take the event data with you.

## Data coverage

| Fixture | What you can explore |
| --- | --- |
| Bandari FC 0–2 Gor Mahia | 28 verified appearances, 21 players with linked clips, and 14 with tagged actions beyond substitutions. The review queue includes detector suggestions and manually reviewed evidence. |
| Nairobi United vs Tusker | A highlights fixture for exploring the shot map and manual tagging. |

Player totals come from saved, attributed clips. Pending suggestions stay separate from those totals. Touchline currently reports partial match coverage, and the detector still needs human review for player identity. [Stat definitions](STAT-DEFINITIONS.md) · [Detector validation](TEST-VALIDATION.md)

## Development

| Path | Contents |
| --- | --- |
| [`kenya-match-centre/dist/`](kenya-match-centre/dist/) | Match centre, tagging interface, player profiles, and generated fixture data |
| [`bandari-analysis/`](bandari-analysis/) | Python detection and validation scripts, scan outputs, and footage annotations |

Rebuild the Bandari fixture after changing its source data.

```sh
python bandari-analysis/build_dataset.py
```

For local inference, install NumPy, OpenCV, and ONNX Runtime and run `git lfs pull` for the committed ONNX weights and 360p broadcast. The 720p source used in validation, `bandari-analysis/hires/full720.mp4`, is local-only. The weights retain their upstream AGPL-3.0 licenses. [Player model](https://huggingface.co/boxerab/gst-python-ml-football) · [Ball model](https://huggingface.co/acatorcini/yolov9-soccer-ball)

To change the evidence timeline, edit `kenya-match-centre/evidence-timeline.mjs`, then run `npm ci` and `npm run build` from `kenya-match-centre`.

[Bandari match broadcast](https://www.youtube.com/watch?v=nX0OPcMymaA) · [Opta event definitions](https://www.statsperform.com/opta-event-definitions/) · [Project handoff](START%20HERE.md)
