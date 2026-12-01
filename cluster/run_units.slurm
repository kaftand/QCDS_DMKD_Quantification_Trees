#!/bin/bash
# Phase-1/2 unit runner over the full manifest — SHARDING FIXED (issue P0-01).
#
# Upstream headers asked for `--array=0-399` with `--n-tasks 399` (400 array ids
# covering a 399-stride ⇒ 314 units duplicated) and for the ensemble
# `--array=0-3999 --n-tasks 30000` (⇒ only ~15.9% of the 125,400 units ever ran).
# Here the array size is DERIVED from N_TASKS, so the two can never disagree again:
#
#   N_TASKS=1254 sbatch --array=0-$((N_TASKS-1)) cluster/run_units.slurm
#
# Each task additionally flushes its CSV every CHUNK units (default 20) so a cancel
# loses at most one chunk instead of the whole task (issue P1-02), and drops a
# run_manifest.json sidecar (git sha + env hash) next to its rows.
#
#   RUN_ID=$(date +%Y-%m-%d_%H%M%S) N_TASKS=1254 sbatch --array=0-1253 cluster/run_units.slurm
#SBATCH --job-name=leafem-units
#SBATCH --array=0-399
#SBATCH --cpus-per-task=2
#SBATCH --partition=cpu_short
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=logs/units_%A_%a.out
#SBATCH --error=logs/units_%A_%a.err
set -euo pipefail

# Under sbatch, BASH_SOURCE is the spooled script, not this file: trust SLURM_SUBMIT_DIR
# (set by sbatch to the submission directory) and fall back to the script location.
REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[ -d "$REPO/src/leafem" ] || REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
mkdir -p logs

# shellcheck disable=SC1091
source cluster/env.sh

# 2026-11-29 (MS / DyS / EDy arms).  This launcher hardcoded `python`, i.e. whatever cluster/env.sh
# puts first on PATH — the pinned .venv (quapy 0.2.0).  The QuaPy-0.2.3 arms have to run under a
# SECOND interpreter in the same tree (.venv-quapy023), and that interpreter carries no editable
# install of this repo, so it needs src/ on PYTHONPATH — which env.sh deliberately clears above, for
# reasons that still hold.  Three opt-in variables, all defaulting to the previous behaviour: unset,
# every line below is exactly what every existing arm ran.
#   PYTHON_BIN       interpreter for the runner, the slicer and the provenance sidecar
#   PYTHONPATH_EXTRA value re-exported as PYTHONPATH after env.sh cleared it
#   SLICE_ROOT       where per-task chunk files go (default results/raw/slices, unchanged)
PYTHON_BIN="${PYTHON_BIN:-python}"
if [ -n "${PYTHONPATH_EXTRA:-}" ]; then export PYTHONPATH="$PYTHONPATH_EXTRA"; fi
SLICE_ROOT="${SLICE_ROOT:-results/raw/slices}"

# SLICE_MANIFEST exists because srun --export=ALL,VAR=x does NOT override VAR when the submitting shell
# already exports it: the propagated value wins, silently. A fleet job that meant to pass a 25-unit slice
# therefore received the full 125,400-unit manifest and ran without complaint.
MANIFEST="${SLICE_MANIFEST:-${MANIFEST:-$REPO/manifest.txt}}"
N_TASKS="${N_TASKS:-400}"                       # MUST equal the array size
CHUNK="${CHUNK:-20}"
RUNNER="${RUNNER:-leafem.experiment.runner_matrix}"
RUN_ID="${RUN_ID:-manual_${SLURM_JOB_ID:-local}}"
export LEAFEM_RAW_OUT="$REPO/results/raw/$RUN_ID"
mkdir -p "$LEAFEM_RAW_OUT"

TASK="${SLURM_ARRAY_TASK_ID:-0}"
if [ "$TASK" -ge "$N_TASKS" ]; then
    echo "task id $TASK >= N_TASKS $N_TASKS: array and --n-tasks disagree (P0-01). aborting." >&2
    exit 2
fi
echo "run_id=$RUN_ID task=$TASK/$N_TASKS runner=$RUNNER raw_out=$LEAFEM_RAW_OUT host=$(hostname)"

# This task's slice of the manifest, then chunked so each chunk is a separate CSV.
"$PYTHON_BIN" - "$MANIFEST" "$TASK" "$N_TASKS" "$CHUNK" <<'PY'
import os
import sys
from pathlib import Path
from leafem.experiment.sharding import select_units, read_manifest

manifest, task, n_tasks, chunk = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
mine = select_units(read_manifest(manifest), task, n_tasks)
out = Path(os.environ.get("SLICE_ROOT", "results/raw/slices")) / f"{Path(manifest).stem}_t{task}"
out.mkdir(parents=True, exist_ok=True)
n = 0
for i in range(0, len(mine), chunk):
    block = mine[i:i + chunk]
    p = out / f"chunk_{i // chunk:04d}.txt"
    p.write_text("\n".join(",".join(u) for u in block) + "\n")
    n += 1
print(f"task {task}: {len(mine)} units in {n} chunks of <= {chunk}")
PY

SLICE_DIR="${SLICE_ROOT}/$(basename "$MANIFEST" .txt)_t${TASK}"
FAILED_CHUNKS=0
for SLICE in "$SLICE_DIR"/chunk_*.txt; do
    # A unit can be legitimately infeasible: helpers.synthetic_draw raises when a prevalence grid
    # would leave a class out of training, which a small collection with few members per class
    # cannot satisfy.  That is one unit's problem, not the task's.  Under `set -e` the first such
    # unit killed the task AND every chunk after it — on qp_new_2026-11-03, 725 aborts cost 1,819
    # of 4,158 chunks, which reads as a crash and is not one.  Record and continue: coverage is
    # measured from the rows that exist, never from an exit code.
    rc=0
    "$PYTHON_BIN" -m "$RUNNER" \
        --manifest "$SLICE" \
        --task-id 0 --n-tasks 1 \
        --em-alpha "${EM_ALPHA:-1}" \
        --load-from-disk \
        ${RUNNER_ARGS:-} || rc=$?
    if [ "$rc" -ne 0 ]; then
        FAILED_CHUNKS=$((FAILED_CHUNKS + 1))
        echo "task=$TASK chunk=$SLICE rc=$rc" >> "$LEAFEM_RAW_OUT/failed_chunks.log"
    fi
done
echo "task=$TASK chunks=$(ls "$SLICE_DIR"/chunk_*.txt | wc -l) failed_chunks=$FAILED_CHUNKS" \
    >> "$LEAFEM_RAW_OUT/failed_chunks.log"

# Reproducibility sidecar for this task's rows (plan §4 decision 3).
"$PYTHON_BIN" - "$LEAFEM_RAW_OUT" "$RUNNER" "$MANIFEST" "$TASK" "$N_TASKS" "$RUN_ID" <<'PY'
import sys
from leafem.provenance import run_manifest
raw_dir, runner, manifest, task, n_tasks, run_id = sys.argv[1:7]
m = run_manifest(raw_dir, runner=runner, argv=sys.argv[1:], extra={
    "run_id": run_id, "manifest": manifest, "task_id": int(task), "n_tasks": int(n_tasks),
    "slurm_job_id": __import__("os").environ.get("SLURM_JOB_ID"),
})
print("run_manifest:", m["git_sha"], m["env_hash"])
PY

echo "done task=$TASK"
