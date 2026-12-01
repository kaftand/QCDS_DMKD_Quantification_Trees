#!/bin/bash
# L3 (plan §5.3): replay the frozen aggregation over the canonical raw directory and
# diff the result against a published artefact set.
#
#   sbatch cluster/aggregate.slurm
#SBATCH --job-name=leafem-L3
#SBATCH --cpus-per-task=4
#SBATCH --partition=cpu_short
#SBATCH --mem=48G
#SBATCH --time=2:00:00
#SBATCH --output=logs/L3_%j.out
#SBATCH --error=logs/L3_%j.err
set -euo pipefail

REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[ -d "$REPO/src/leafem" ] || REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
mkdir -p logs results/ladder

# shellcheck disable=SC1091
source cluster/env.sh

RAW="${RAW:-$LEAFEM_UPSTREAM/results/raw_2026-06-05}"
REF="${REFERENCE_DIR:-$LEAFEM_UPSTREAM/results/presented_results}"
OUT="${OUT_DIR:-$REPO/results/ladder/L3_raw_2026-06-05}"

echo "raw       = $RAW"
echo "reference = $REF"
echo "out       = $OUT"
echo "host      = $(hostname)"

python scripts/ladder.py aggregate \
    --raw-dir "$RAW" \
    --out-dir "$OUT" \
    --reference-dir "$REF" \
    --drop-lr
