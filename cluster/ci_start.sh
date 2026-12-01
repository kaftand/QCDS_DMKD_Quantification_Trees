#!/usr/bin/env bash
# Start (or restart) the nightly L0+L1 chain (plan §6 / Phase-1 exit criterion).
#
# There is no cron on the login nodes and no hosted runner that could hold this
# environment, so the chain is a self-resubmitting SLURM job: every run schedules the next
# one 24 h out, which keeps the whole history in `sacct` under one job name.
#
#   cluster/ci_start.sh              # start tomorrow at this time
#   cluster/ci_start.sh "now+5m"     # start soon (to watch it work)
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
BEGIN="${1:-now+24h}"
sbatch --begin="$BEGIN" cluster/ci.nightly.slurm
echo
echo "chain started (begin=$BEGIN).  watch:  squeue -u $USER -n leafem-ci"
echo "stop:  cluster/ci_stop.sh"
