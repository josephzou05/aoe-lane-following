# GCP run record

**Status:** Cloud execution has not been verified. The first-run telemetry audit ran locally.

## Reproduce the first cloud run

Use a CUDA-enabled Linux VM with ffmpeg, uv, and the original E1 run available on disk. From the repository root:

```bash
nvidia-smi
RAW=/absolute/path/to/one-run-directory MODE=smoke bash run.sh
```

The runner checks that LeRobot can read an exported sample, runs 100 steps by default, and checks for checkpoint weights. Record the VM and GPU, commit SHA, input runs, elapsed time, final loss, and checkpoint path. Reload the checkpoint and record whether it produces finite steering and speed predictions before starting the full run.

| Milestone | Status |
|---|---|
| VM and CUDA verified | Pending |
| Video-backed dataset opened | Pending |
| Training checkpoint saved | Pending |
| Checkpoint reloaded for inference | Pending |
