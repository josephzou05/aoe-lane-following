# AoE 2026 lane following on GCP

This pipeline builds a LeRobot dataset from the lab’s original E1 recordings and fine-tunes upstream SmolVLA. The inputs are the original lab recordings and upstream LeRobot.

## What has been produced and verified

1. Assembled the original E1-1022-01 run and checked SQLite integrity.
2. Read 8,795 steering/speed commands, 8,646 odometry messages, and 5,270 camera timestamp rows. Aligned and decoded telemetry for 5,185 rows. The aligned table is retained in the Columbia workspace.
3. Built an independent converter that pairs camera frames with prior state and recorded actions, and writes a train/evaluation split grouped by source run. Synthetic tests covered frame gaps and alignment.
4. Packaged the GCP runner below. Its shell syntax and the converter's Python syntax were checked. Video export, training, and checkpoint validation have yet to execute on GCP.

## Run on GCP

1. Open Google Cloud Console with your Columbia account. Select the designated project and billing account. Check Compute Engine GPU quota, then create a Linux GPU VM with NVIDIA drivers, outbound access to the package index and Hugging Face, and enough disk for raw data, exports, and checkpoints. A Deep Learning VM image can provide the NVIDIA stack.
2. SSH into the VM. Install ffmpeg and uv. Verify the GPU with `nvidia-smi`.
3. Upload this code archive and the raw recordings to the lab VM. Extract the archive. The raw directory must contain the original `E1-*` folders directly. Each run needs its video, frame CSV, and complete ROS bag directory.
4. Start with a raw directory containing only E1-1022-01:

   ```bash
   RAW=/absolute/path/to/one-run-directory MODE=smoke bash run.sh
   ```

5. Inspect the decoded camera orientation and frame correspondence. The converter currently assumes decoded frame order matches CSV row indices and uses the documented inverted odometry sign. Inspect the saved checkpoint and training log. A one-run smoke test has no held-out runs.
6. Repeat with the full corpus:

   ```bash
   RAW=/absolute/path/to/all-runs MODE=full bash run.sh
   ```

7. Reload the checkpoint and compare predictions against the held-out steering and speed commands in `data-full/eval`. Record errors separately in radians and m/s. The runner saves the checkpoint and log. Offline evaluation and the subsequent closed-loop Jetson test still require execution.

Use a fresh dataset directory if raw inputs change. Training output directories are timestamped. The runner disables Hub publishing and keeps training output on the VM.

## Reproduce the telemetry audit

Run this before installing GPU dependencies. It uses Python 3.10+ and the standard library.

```bash
python3 audit_run.py /path/to/E1-1022-01 --output /tmp/aoe-aligned.csv
```

Expected output for the original first run is `5185/5270 aligned frames`.
See [RESULTS.md](RESULTS.md) for the recorded validation and remaining checks.
Keep recordings, derived telemetry and checkpoints outside version control.
