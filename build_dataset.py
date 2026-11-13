"""Convert AoE recordings into local LeRobot train and evaluation datasets."""
import argparse
import csv
import hashlib
import json
import tempfile
from decimal import Decimal
from pathlib import Path


def bag_samples(run):
    from rosbags.highlevel import AnyReader

    commands, odometry = [], []
    with AnyReader([run / "bag"]) as reader:
        topics = {"/ackermann_cmd": commands, "/odom": odometry}
        for connection, timestamp, raw in reader.messages(
            connections=[c for c in reader.connections if c.topic in topics]
        ):
            message = reader.deserialize(raw, connection.msgtype)
            if connection.topic == "/ackermann_cmd":
                drive = message.drive if hasattr(message, "drive") else message
                commands.append((timestamp, drive.steering_angle, drive.speed))
            else:
                odometry.append((timestamp, message.twist.twist.linear.x))
    return commands, odometry


def write_run(run, dataset, fps, odom_sign):
    from bisect import bisect_left, bisect_right

    import av
    import numpy as np

    if not (run / "bag").is_dir() or not (run / "frames.csv").is_file():
        return 0
    commands, odometry = bag_samples(run)
    if len(commands) < 2 or not odometry:
        return 0
    command_times = [row[0] for row in commands]
    odom_times = [row[0] for row in odometry]
    with (run / "frames.csv").open(newline="") as stream:
        timestamps = {
            int(row["frame"]): int(Decimal(row["wall_time"]) * 10**9)
            for row in csv.DictReader(stream)
        }
    video = next((run / name for name in ("video.mpg", "video.ts")
                  if (run / name).is_file()), None)
    if video is None or not timestamps:
        return 0

    count = 0
    pending = []
    written = 0

    def finish_segment():
        nonlocal count, written
        if written:
            dataset.save_episode()
            count += written
        pending.clear()
        written = 0

    with av.open(str(video)) as container:
        for index, frame in enumerate(container.decode(video=0), start=min(timestamps)):
            timestamp = timestamps.get(index)
            if timestamp is None:
                finish_segment()
                continue
            target = bisect_left(command_times, timestamp)
            prior = target - 1
            measured = bisect_right(odom_times, timestamp) - 1
            if (target >= len(commands) or prior < 0 or measured < 0
                or command_times[target] - timestamp > 50_000_000
                or timestamp - command_times[prior] > 50_000_000
                or timestamp - odom_times[measured] > 50_000_000):
                finish_segment()
                continue

            image = frame.reformat(width=640, height=480, format="rgb24").to_ndarray()
            sample = {
                "observation.images.camera1": np.ascontiguousarray(image[::-1, ::-1]),
                "observation.state": np.array(
                    [odom_sign * odometry[measured][1], commands[prior][1]], dtype=np.float32
                ),
                "action": np.array(commands[target][1:], dtype=np.float32),
                "task": "follow the lane",
            }
            if written:
                dataset.add_frame(sample)
                written += 1
            else:
                pending.append(sample)
                if len(pending) == fps * 2:
                    for buffered in pending:
                        dataset.add_frame(buffered)
                    written = len(pending)
                    pending.clear()
    finish_segment()
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Directory containing E1-* run folders")
    parser.add_argument("output", type=Path)
    parser.add_argument("--odom-sign", type=int, choices=(-1, 1), default=-1)
    args = parser.parse_args()
    runs = sorted(path for path in args.raw.glob("E1-*") if path.is_dir())
    if not runs:
        parser.error("No E1-* run folders found")
    if args.output.exists():
        parser.error("Output already exists")
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    ranked = sorted(runs, key=lambda run: hashlib.sha256(run.name.encode()).digest())
    evaluation = set(ranked[:max(1, len(ranked) // 5)]) if len(ranked) > 1 else set()
    features = {
        "observation.images.camera1": {
            "dtype": "video", "shape": (480, 640, 3), "names": ["height", "width", "channels"]
        },
        "observation.state": {
            "dtype": "float32", "shape": (2,), "names": ["speed_mps", "previous_steering_rad"]
        },
        "action": {
            "dtype": "float32", "shape": (2,), "names": ["steering_rad", "speed_mps"]
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        staging = Path(temporary) / "dataset"
        staging.mkdir()
        manifest = []
        for split in ("train", "eval"):
            group = [run for run in runs if (run in evaluation) == (split == "eval")]
            if not group:
                continue
            dataset = LeRobotDataset.create(
                repo_id=f"local/aoe-{split}", fps=30, robot_type="e1",
                features=features, root=staging / split,
            )
            for run in group:
                frames = write_run(run, dataset, 30, args.odom_sign)
                print(f"{split} {run.name}: {frames} frames", flush=True)
                manifest.append({"run": run.name, "split": split, "frames": frames})
            if not sum(row["frames"] for row in manifest if row["split"] == split):
                raise ValueError(f"No aligned clips in {split}. Check clocks and topic names.")
            dataset.finalize()
        (staging / "runs.json").write_text(json.dumps(manifest, indent=2) + "\n")
        staging.rename(args.output)


if __name__ == "__main__":
    main()
