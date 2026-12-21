"""Resume both match halves and publish candidate clips to the local Touchline app."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
import sys
import time

from player_pass import WINDOWS, build, write
from scan_720p import scan


def publish(scans, directory):
    analysis = Path(__file__).resolve().parent
    result = build(scans, directory / "holdout-context.jsonl")
    write(result, analysis / "hires" / "player_pass_result.json")
    subprocess.run([sys.executable, str(analysis / "build_dataset.py")], check=True, stdout=subprocess.DEVNULL)
    return result["coverage"]["complete"]


def follow(scans, directory):
    previous_size = None
    unchanged_at = time.monotonic()
    inputs = [*scans, directory / "holdout-context.jsonl"]
    while True:
        size = tuple(path.stat().st_size if path.exists() else 0 for path in inputs)
        if size != previous_size:
            if publish(scans, directory):
                return
            previous_size, unchanged_at = size, time.monotonic()
        elif time.monotonic() - unchanged_at >= 900:
            raise RuntimeError("The scan has not added samples for 15 minutes. Restart the runner to resume.")
        time.sleep(60)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("scan_directory", type=Path)
    parser.add_argument("--provider", default="CPUExecutionProvider")
    parser.add_argument("--threads", type=int, default=4)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish-existing", action="store_true", help="Publish the recorded windows without starting inference.")
    mode.add_argument("--follow-existing", action="store_true", help="Refresh the local app from already running scans until complete.")
    args = parser.parse_args()
    directory = args.scan_directory
    directory.mkdir(parents=True, exist_ok=True)
    scans = [directory / "half-1.jsonl", directory / "half-2.jsonl"]
    if args.publish_existing:
        publish(scans, directory)
    elif args.follow_existing:
        follow(scans, directory)
    else:
        for path, (start, end) in zip(scans, WINDOWS):
            scan(args.video, start, end, path, args.threads, args.provider,
                 resume=path.exists(), player_context=True)
            publish(scans, directory)
