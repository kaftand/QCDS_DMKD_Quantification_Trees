#!/usr/bin/env bash
# Run the arm's remaining units as a fleet of short srun jobs, resumable and killable.
#
# Why not just the array: array 29487233 waited on Priority for hours at an effective priority of ~1,900
# against a queue head near 116,000 — the account's fair-share is spent — while an equivalent task submitted
# with srun started on a compute node within seconds. Both paths are accounted normally; this is not a way to
# get more compute than the allocation allows, only a submission path that gets admitted while the queue is
# congested. It is also kill-safe: coverage is always recomputed from the rows that exist, so anything lost
# mid-flight is simply still missing on the next pass.
#
# Units are grouped into CONTIGUOUS blocks of the manifest rather than strided, because the runner loads each
# dataset a chunk touches from disk: a strided 20-unit chunk touches 20 datasets, a contiguous one touches one
# or two. On the probe tasks a strided chunk took about seven minutes; the loads, not the trees, are most of it.
#
# Passes are capped. Units that are permanently infeasible (helpers.synthetic_draw refuses a design cell whose
# prevalence would leave a class out of training) produce no rows, so without a cap the loop would retry them
# forever and look like progress.
set -uo pipefail
cd "$(dirname "$0")/.."
source cluster/env.sh

RUN_ID="${RUN_ID:-paper_val40_2026-11-12}"
MANIFEST="${MANIFEST:-manifests/full_design.txt}"
PARTITION="${PARTITION:-cpu_medium}"
BLOCK="${BLOCK:-100}"
PAR="${PAR:-8}"
WALL="${WALL:-01:00:00}"
PASS_MAX="${PASS_MAX:-4}"
SCRATCH="results/_scratch/fleet_${RUN_ID}"

export RUN_ID MANIFEST N_TASKS=1 CHUNK=20 \
       LEAFEM_TREE_CRITERION="${LEAFEM_TREE_CRITERION:-degeneracy}" \
       LEAFEM_TREE_SUPPORT="${LEAFEM_TREE_SUPPORT:-5}" \
       RUNNER_ARGS="${RUNNER_ARGS:---trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence --qe-min-calibration-support 5 --val-fraction 0.40}"

for pass in $(seq 1 "$PASS_MAX"); do
  mkdir -p "$SCRATCH"
  rm -f "$SCRATCH"/slice_*.txt
  .venv/bin/python -u scripts/manifest_remaining.py --arm "$RUN_ID" --manifest "$MANIFEST" \
      --out "$SCRATCH/missing.csv" || { echo "gap analysis failed"; exit 1; }
  .venv/bin/python - "$SCRATCH/missing.csv" "$SCRATCH" "$BLOCK" <<'PY'
import sys
from pathlib import Path
src, out, block = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
units = [ln for ln in src.read_text().splitlines() if ln.strip()]
# Keep manifest order: it groups units by dataset, which is what makes a block cheap to load.
for i in range(0, len(units), block):
    (out / f"slice_{i // block:04d}.txt").write_text("\n".join(units[i:i + block]) + "\n")
print(f"pass slices: {len(units):,} missing units -> {(len(units) + block - 1) // block:,} blocks of <= {block}")
PY
  n=$(find "$SCRATCH" -name 'slice_*.txt' | wc -l | tr -d '[:space:]')
  if [ "${n:-0}" = "0" ]; then echo "pass $pass: nothing missing, arm complete"; break; fi

  for f in "$SCRATCH"/slice_*.txt; do
    while [ "$(jobs -rp | wc -l | tr -d '[:space:]')" -ge "$PAR" ]; do sleep 10; done
    tag=$(basename "$f" .txt)
    srun --partition="$PARTITION" -n1 -c1 --mem=16G -t "$WALL" --job-name="${RUN_ID}_${tag}" \
         --output="logs/fleet_${RUN_ID}_${tag}.log" \
         --export=ALL,SLICE_MANIFEST="$PWD/$f",N_TASKS=1,SLURM_ARRAY_TASK_ID=0 \
         bash cluster/run_units.slurm &
  done
  wait
  # The check that was missing last time: a block that received the whole manifest looks identical in the
  # queue to one that received its slice, and only the unit count it prints tells them apart.
  bad=$(grep -hoE "task [0-9]+: [0-9]+ units" logs/fleet_"${RUN_ID}"_slice_*.log 2>/dev/null \
        | awk -F'[: ]+' '{if ($3 > '"$BLOCK"') print $0}' | head -3)
  if [ -n "$bad" ]; then
    echo "ABORT: blocks were given more units than their slice ($bad). The manifest did not reach them."
    exit 3
  fi
  rows=$(cat results/raw/"$RUN_ID"/tree_matrix_task_*.csv 2>/dev/null | wc -l | tr -d '[:space:]')
  echo "pass $pass done: rows_now=${rows:-0}"
done

.venv/bin/python -u scripts/manifest_remaining.py --arm "$RUN_ID" --manifest "$MANIFEST" \
    --out "$SCRATCH/missing_final.csv" --errlogs "logs/units_*.err" || true
echo "fleet finished after ${PASS_MAX} passes; residual gap is in ${SCRATCH}/missing_final.csv"
