#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${RAW:?Set RAW to the absolute directory containing E1-* folders}"
MODE=${MODE:-smoke}
case "$MODE" in
  smoke) steps=100; batch=4 ;;
  full) steps=20000; batch=16 ;;
  *) echo 'MODE must be smoke or full' >&2; exit 2 ;;
esac
export PATH="$HOME/.local/bin:$PATH"
nvidia-smi
command -v ffmpeg >/dev/null || { echo 'Install ffmpeg on the VM first.' >&2; exit 1; }
command -v uv >/dev/null || { echo 'Install uv on the VM first.' >&2; exit 1; }
if [[ ! -d lerobot/.git ]]; then
  git clone https://github.com/huggingface/lerobot.git lerobot
fi
git -C lerobot checkout --detach 3f797de5952432284a7c77ad2760218cb74e2f26
[[ -d .venv ]] || uv venv --python 3.12
uv pip install --python .venv/bin/python -e './lerobot[core_scripts,training,smolvla]' rosbags av
.venv/bin/python -c 'import torch; assert torch.cuda.is_available(), "CUDA unavailable"'
dataset="$PWD/data-$MODE"
if [[ ! -f "$dataset/runs.json" ]]; then
  .venv/bin/python build_dataset.py "$RAW" "$dataset"
fi
.venv/bin/python - "$dataset/train" <<'PY'
import sys
from lerobot.datasets.lerobot_dataset import LeRobotDataset
dataset = LeRobotDataset("local/aoe-train", root=sys.argv[1])
sample = dataset[0]
print("Training frames:", len(dataset), "camera:", sample["observation.images.camera1"].shape, "action:", sample["action"])
PY
output="$PWD/outputs/$MODE-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$PWD/outputs"
.venv/bin/lerobot-train \
  --dataset.repo_id=local/aoe-train --dataset.root="$dataset/train" \
  --policy.path=lerobot/smolvla_base --policy.device=cuda \
  --policy.push_to_hub=false --batch_size="${BATCH_SIZE:-$batch}" \
  --steps="${STEPS:-$steps}" --save_freq="${STEPS:-$steps}" \
  --job_name="aoe-$MODE" --output_dir="$output" 2>&1 | tee "$output.log"
find "$output/checkpoints" -name model.safetensors -print | tee "$output.checkpoints"
test -s "$output.checkpoints"
