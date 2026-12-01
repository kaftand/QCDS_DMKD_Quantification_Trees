#!/bin/bash
# Cluster environment for the LeafEM reproduction repo.
#
#   source cluster/env.sh            # in a job script or an interactive shell
#
# The cluster login profile injects PYTHONPATH/LD_LIBRARY_PATH pointing at anaconda 3.6
# and CUDA 9; every modern package here breaks silently if they stay set (see README).
# The venv also carries a `.pth` hook (scripts/fix_venv_pythonpath.py) as a second line
# of defence, so forgetting to source this only costs start-up time, not correctness.
set -u

REPO="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[ -d "$REPO/src/leafem" ] || REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export LEAFEM_REPO="$REPO"

unset PYTHONPATH
unset PYTHONHOME

export MPLCONFIGDIR="${MPLCONFIGDIR:-$REPO/results/_scratch/mpl}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"       # rows must not depend on BLAS threading
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$REPO/results/_scratch/uv-cache}"

export LEAFEM_DATA_PATH="${LEAFEM_DATA_PATH:-$REPO/data}"
export LEAFEM_RESULTS_PATH="${LEAFEM_RESULTS_PATH:-$REPO/results}"
export LEAFEM_UPSTREAM="${LEAFEM_UPSTREAM:-$REPO/../quantification_paper}"
# Where runners write.  A real run overrides this with a per-run-id directory
# (results/raw/<run_id>); the default keeps interactive runs out of the ladder dirs.
export LEAFEM_RAW_OUT="${LEAFEM_RAW_OUT:-$REPO/results/raw/_interactive}"

mkdir -p "$MPLCONFIGDIR" "$LEAFEM_RAW_OUT" 2>/dev/null || true
export PATH="$REPO/.venv/bin:$PATH"
