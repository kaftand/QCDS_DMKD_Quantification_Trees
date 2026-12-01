#!/bin/bash
# Run a rung of the tolerance ladder on the cluster (plan §5).
#
#   sbatch --export=ALL,ARGS="golden --raw-dir $LEAFEM_UPSTREAM/results/raw_2026-06-05 \
#          --trees gini lr qeb qcqb --n 20 --jobs 16 --write" cluster/ladder.slurm
#   sbatch --export=ALL,ARGS="mini --raw-dir ... --dataset bike --jobs 16 --write" cluster/ladder.slurm
#   sbatch --export=ALL,ARGS="mini-ensemble --raw-dir ... --jobs 8 --write" cluster/ladder.slurm
#SBATCH --job-name=leafem-ladder
#SBATCH --cpus-per-task=16
#SBATCH --partition=cpu_short
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=logs/ladder_%x_%j.out
#SBATCH --error=logs/ladder_%x_%j.err
set -euo pipefail

REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[ -d "$REPO/src/leafem" ] || REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
mkdir -p logs

# shellcheck disable=SC1091
source cluster/env.sh

ARGS="${ARGS:?set ARGS to a ladder subcommand, e.g. ARGS=\"golden --raw-dir ... --write\"}"
echo "host  : $(hostname)"
echo "args  : $ARGS"
python scripts/which_engine.py

# shellcheck disable=SC2086
python scripts/ladder.py $ARGS
