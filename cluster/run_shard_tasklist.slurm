#!/bin/bash
# Thin per-task shim in front of cluster/run_units.slurm, for the MS/DyS/EDy QuaPy-0.2.3 arms.
#
# WHAT IT ADDS, AND WHY IT IS NOT just an array over the manifest
# ---------------------------------------------------------------
# cluster/run_units.slurm slices whatever manifest it is given STRIDED across its array tasks
# (`all_units[task::n_tasks]`), so task t of a whole-design manifest touches ~2,400 different
# datasets and pays one dataset LOAD per unit -- ~7 min per 20-unit chunk, "the loads, not the
# trees, are most of it" (results/raw/paper_val40_2026-11-12/arm_params.json -> timing_note).
# The fix the repo already uses is contiguous single-dataset blocks (scripts/make_shards.py)
# submitted ONE JOB PER SHARD (scripts/submit_msdys_arm.sh).  That is right but it needs one
# sbatch per shard, and this arm is 2,675 shards: 2,675 submissions against an account whose
# next-highest job was already 116,000 records deep.
#
# So: the shards are grouped into tasklist files, one file per (track, side, wall tier), and
# each tasklist is submitted as ONE array.  This script resolves the array task id to its
# shard file and its chunk size, and then hands them to the UNMODIFIED launcher via
# SLICE_MANIFEST + N_TASKS=1 + CHUNK -- exactly the seam scripts/submit_msdys_arm.sh uses, so
# the slice dirs, chunk CSVs, failed_chunks.log and the run_manifest.json sidecar are still
# the launcher's own, and no existing script is edited.
#
# SLURM_ARRAY_TASK_ID is pinned to 0 for the child because the shard it is given IS this
# task's whole manifest: with N_TASKS=1 and the real array id, the launcher's own P0-01 check
# (`task >= N_TASKS`) would abort, which is the correct behaviour for a strided manifest and
# simply not applicable here.
#
# Required environment (set by scripts/submit_msdysedy_arms.sh):
#   TASKLIST          file, one "<absolute shard path> <chunk units>" line per array task
#   RUN_ID            arm directory name under results/raw/
#   RUNNER            python module run with -m (scripts.run_quapy023_arms)
#   RUNNER_ARGS       flags for that module
#   PYTHON_BIN        the QuaPy-0.2.3 interpreter (.venv-quapy023/bin/python)
#   PYTHONPATH_EXTRA  $REPO/src (that venv has no editable install of this repo)
#   SLICE_ROOT        scratch directory for the launcher's per-chunk slice files -- MUST NOT
#                     be the default results/raw/slices: results/raw/ is read-only provenance
#                     except for this arm's two directories.
#
# Resource defaults below are placeholders on purpose: scripts/submit_msdysedy_arms.sh passes
# --partition / --cpus-per-task / --mem / --time / --array / --job-name per tasklist, and the
# command line wins over these lines.
#SBATCH --job-name=msdysedy-shard
#SBATCH --array=0-0
#SBATCH --partition=cpu_short
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=03:00:00
#SBATCH --output=logs/msdysedy_%A_%a.out
#SBATCH --error=logs/msdysedy_%A_%a.err
set -euo pipefail

REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[ -d "$REPO/src/leafem" ] || REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

: "${TASKLIST:?tasklist file with one shard line per array task}"
[ -f "$TASKLIST" ] || { echo "no such tasklist: $TASKLIST" >&2; exit 2; }

TASK="${SLURM_ARRAY_TASK_ID:-0}"
LINE=$((TASK + 1))
RECORD=$(awk -v n="$LINE" 'NR==n' "$TASKLIST")
[ -n "$RECORD" ] || { echo "tasklist $TASKLIST has no line $LINE (task $TASK)" >&2; exit 2; }
read -r SHARD CHUNK <<<"$RECORD"
[ -f "$SHARD" ] || { echo "shard listed on line $LINE does not exist: $SHARD" >&2; exit 2; }

echo "tasklist=$TASKLIST line=$LINE shard=$(basename "$SHARD") units=$(wc -l < "$SHARD") chunk=$CHUNK"

export SLICE_MANIFEST="$SHARD" N_TASKS=1 CHUNK="$CHUNK" SLURM_ARRAY_TASK_ID=0
exec bash cluster/run_units.slurm
