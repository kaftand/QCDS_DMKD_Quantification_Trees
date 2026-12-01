#!/bin/bash
# Recreate the paper's Table 1/2 at the 60/40 split over paper + quapy, and re-check the document.
#
# Runs outside the session shell on purpose: the renderer streams ~28,000 chunk CSVs across four arms
# (paper@0.40, the two-arm paper@0.25 hybrid, quapy@0.40) and takes tens of minutes. Memory stays flat
# because cells are accumulated as running sums, but the wall time would otherwise be bounded by whatever
# timeout the calling shell applies — and a `python ... | tail` pipeline reports tail's status, so a
# timeout-killed renderer has previously looked like a success. Here rc is captured before any pipe.
#
#   sbatch -p cpu_short cluster/run_paper_tables_val40_pooled.slurm
#SBATCH --job-name=paper-tbl-40
#SBATCH --partition=cpu_short
#SBATCH --cpus-per-task=1
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=logs/paper_tbl_40_%A.out
#SBATCH --error=logs/paper_tbl_40_%A.err
set -uo pipefail

REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "$REPO"
mkdir -p logs
source cluster/env.sh

.venv/bin/python -u scripts/paper_tables_val40_pooled.py
rc=$?
echo "renderer rc=$rc"
[ "$rc" -ne 0 ] || .venv/bin/python scripts/md_table_check.py results/paper_tables_val40_pooled.md
echo "check rc=$? done $(date -Is)"
