# Camera and ROS alignment

The first run contains 5,270 camera timestamps. Of these, 5,185 passed the 50 ms alignment check and 85 were rejected.

Recreate the aligned telemetry with:

```bash
python3 audit_run.py /path/to/E1-1022-01 --output /tmp/aoe-aligned.csv
```

Compare the original frame indices with the exported indices to locate gaps. Plot target and previous steering against frame index, then plot target and measured speed separately. Steering is in radians and speed is in meters per second. The audit checks timestamps against the previous command, next command, and most recent odometry sample. Video frame correspondence requires a separate check.

![First-run steering and speed traces](alignment.svg)

Regenerate the plot with:

```bash
python3 plot_alignment.py /tmp/aoe-aligned.csv alignment.svg
```
