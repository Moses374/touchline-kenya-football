"""Run the two 720p detectors in a single sequential decode at 5 Hz."""
import argparse
import json
from pathlib import Path
import time

import cv2
import numpy as np
import onnxruntime as ort

from control import classify_frame, pick_ball
from detect import detections


def session(path, threads, provider="CPUExecutionProvider"):
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    if provider not in ort.get_available_providers():
        raise RuntimeError(f"{provider} is not installed")
    if provider == "DmlExecutionProvider":
        options.enable_mem_pattern = False
    providers = [provider, "CPUExecutionProvider"] if provider != "CPUExecutionProvider" else [provider]
    model = ort.InferenceSession(str(path), sess_options=options, providers=providers)
    if provider not in model.get_providers():
        raise RuntimeError(f"{provider} could not be initialized")
    return model, model.get_inputs()[0].name


def letterboxed_balls(frame, model):
    height, width = frame.shape[:2]
    size = 1280
    scale = min(size / width, size / height)
    shape = (round(width * scale), round(height * scale))
    xpad, ypad = ((size - dim) // 2 for dim in shape)
    picture = np.full((size, size, 3), 114, np.uint8)
    picture[ypad:ypad + shape[1], xpad:xpad + shape[0]] = cv2.resize(frame, shape, interpolation=cv2.INTER_CUBIC)
    tensor = np.ascontiguousarray(picture[:, :, ::-1].transpose(2, 0, 1)[None], dtype=np.float32) / 255
    rows = model[0].run(None, {model[1]: tensor})[0][0].T
    balls = []
    for index in np.argsort(rows[:, 4])[::-1][:30]:
        x, y, w, h, score = rows[index]
        if score < .05:
            break
        x, y = (x - xpad) / scale, (y - ypad) / scale
        if any(abs(x - ball[0]) < 8 and abs(y - ball[1]) < 8 for ball in balls):
            continue
        balls.append([round(float(value), digits) for value, digits in zip((x, y, w / scale, h / scale, score), (1, 1, 1, 1, 3))])
        if len(balls) == 3:
            break
    return balls


def scan(video, start, end, output, threads, provider="CPUExecutionProvider", resume=False, player_context=False, cached_ball=None):
    weights = Path(__file__).resolve().parent
    cv2.setNumThreads(1)
    previous, previous_time = None, -9
    count = 0
    if resume:
        prior = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
        if any(row["t"] != round(start + index / 5, 3) for index, row in enumerate(prior)):
            raise ValueError("Existing sample times do not match the requested scan.")
        count = len(prior)
        tracked = next((row for row in reversed(prior[-3:]) if "ball" in row), None)
        if tracked:
            previous, previous_time = tracked["ball"], tracked["t"]
    player_model = session(weights / "football.onnx", threads, provider)
    if cached_ball:
        ball_samples = [json.loads(line) for line in cached_ball.read_text(encoding="utf-8").splitlines()]
        if [row["t"] for row in ball_samples] != [round(start + i / 5, 3) for i in range(round((end - start) * 5))]:
            raise ValueError("The cached ball positions must cover exactly the requested 5 Hz window.")
    else:
        ball_model = session(weights / "ball.onnx", threads, provider)
    source = cv2.VideoCapture(str(video))
    if not source.isOpened():
        raise RuntimeError(f"Unable to decode {video}")
    fps = source.get(cv2.CAP_PROP_FPS)
    frame_index = round((start + count / 5) * fps)
    source.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    begin = time.monotonic()
    try:
        with output.open("a" if resume else "x", encoding="utf-8", buffering=1) as dest:
            for index in range(count, round((end - start) * 5)):
                moment = round(start + index / 5, 3)
                target = round(moment * fps)
                while frame_index < target:
                    if not source.grab():
                        raise EOFError(f"Video ended before {moment}")
                    frame_index += 1
                ok, frame = source.read()
                if not ok:
                    raise EOFError(f"Could not decode {moment}")
                frame_index += 1
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                turf = (hsv[:,:,0] >= 22) & (hsv[:,:,0] <= 98) & (hsv[:,:,1] >= 34) & (hsv[:,:,2] >= 31)
                grass = float(turf.mean())
                if cached_ball:
                    sample = ball_samples[index]
                    ball = [*sample["ball"], 0, 0, sample["ballScore"]] if "ball" in sample else None
                    how = sample.get("ballSource")
                else:
                    ball, how = pick_ball(letterboxed_balls(frame, ball_model), previous, moment, previous_time) if grass >= .25 else (None, None)
                objects = []
                if ball is not None:
                    _, objects = detections(frame, player_model)
                    previous, previous_time = ball, moment
                result = classify_frame(moment, frame, grass, objects, ball, how, player_context)
                dest.write(json.dumps(result, separators=(",", ":")) + "\n")
                if index % 50 == 49:
                    print(f"{index + 1} samples through {moment:.1f}s, {time.monotonic() - begin:.0f}s elapsed", flush=True)
    finally:
        source.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("start", type=float)
    parser.add_argument("end", type=float)
    parser.add_argument("output", type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--provider", default="CPUExecutionProvider")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--player-context", action="store_true", help="Keep nearby anonymous player positions for event proposals.")
    parser.add_argument("--cached-ball", type=Path, help="Reuse recorded ball positions from this exact 5 Hz window.")
    args = parser.parse_args()
    scan(args.video, args.start, args.end, args.output, args.threads, args.provider, args.resume, args.player_context, args.cached_ball)
