#!/usr/bin/env bash
# Everything a reviewer can check without the source study's tree.  The working repository's own
# ci.sh additionally diffs the port against upstream and re-runs the golden ladder against the
# original raw results; those two steps need a tree this release does not and must not contain.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-.venv/bin/python}"; [ -x "$PY" ] || PY="$(command -v python3)"

# Probe before running anything.  Without `uv sync` there is no ./.venv here, and the fallback above
# picks up whatever python3 is on PATH -- measured on one such machine: python 3.6 with a different
# numpy, a different number of tests collected, 34 errors, and posterior mismatches that read like
# bugs in the method rather than as the wrong interpreter.  A red suite that means "you ran the
# wrong python" is worse than a message that says so.
if ! "$PY" -c 'import sys, numpy, pandas, sklearn; assert sys.version_info[:2] >= (3, 11), sys.version' 2>/dev/null; then
    echo "refusing to run: $PY has no numpy/pandas/sklearn or is older than 3.11."
    echo "    run  uv sync   (see README) and rerun, or point it at one:  PYTHON=/path/to/.venv/bin/python bash ci.sh"
    "$PY" -c 'import sys; print("    saw python " + sys.version.split()[0] + " at " + sys.executable)' 2>/dev/null || echo "    saw no usable python at $PY"
    exit 1
fi
export MPLCONFIGDIR="${MPLCONFIGDIR:-$PWD/results/_scratch/mpl}"; mkdir -p "$MPLCONFIGDIR"
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV 2>/dev/null || true
# Deliberate, not defensive: if the interpreter you are using has leafem installed as an editable
# package pointing at some other checkout, the tests would silently grade that checkout instead of
# this one.  Putting this tree's src first makes the release the thing under test, and the first line
# of the log prints which file leafem resolved to so the claim is visible.
export PYTHONPATH="$PWD/src"
step() { printf '
[1m== %s[0m
' "$*"; }

step "L0 unit + golden-contract suite"
"$PY" -c "import leafem; print('leafem under test:', leafem.__file__)"
# Captured rather than piped: the ported code prints numbers to stdout and pushes the summary out
# of a naive tail, so a green run looks like digits and a red one hides its traceback.
mkdir -p logs
if "$PY" -m unittest discover -s tests -t . > logs/ci_l0.log 2>&1; then
    grep -aE "^(Ran [0-9]+ tests|^OK)" logs/ci_l0.log | tail -2
else
    echo "L0 FAILED — failures and summary:"
    grep -aE "^(FAIL|ERROR):|^Ran |^FAILED|^(OK|FAILED)" logs/ci_l0.log | head -40
    echo "--- last 40 lines ---"; tail -40 logs/ci_l0.log; exit 1
fi

step "data files match the checksum registry"
if ls data/*/dta.pkl >/dev/null 2>&1; then
    "$PY" scripts/checksums.py check
else
    echo "SKIP: data/<dataset>/dta.pkl not present.  They are the Git LFS objects of this clone:"
    echo "      git lfs install && git lfs pull      (see README for an offline restore)"
    echo "      or regenerate them with  python data/<dataset>/prep.py   per collection."
    echo "      Without them the dataset-backed tests skip and the checksum step has nothing to do."
fi

step "the markdown tables that ship are well-formed"
# A pipe table whose delimiter row has the wrong cell count is not a table to GitHub, pandoc or
# cmark-gfm -- it is a paragraph, and no numeric test can see it.  The arm-to-column table in
# README.md is the one a reader follows to find out where a number came from.
"$PY" scripts/md_table_check.py README.md paper/README.md data/README.md tests/golden/README.md

step "git-lfs objects are intact"
# Only meaningful in a clone.  A tarball recipient has the real files and no .git at all, so the
# check is skipped rather than reported as a failure -- but a clone whose LFS store is truncated
# would otherwise pass everything below and then fail every dataset-backed test for the wrong
# reason.
if command -v git-lfs >/dev/null 2>&1 && git rev-parse --git-dir >/dev/null 2>&1; then
    # --pointers arrived after git-lfs 2.16; on older clients the plain fsck (which hashes every
    # object, the stronger check) is the only form that parses at all.
    mkdir -p logs
    if ! git lfs fsck --pointers >logs/ci_lfs.log 2>&1; then
        if grep -qi "unknown flag" logs/ci_lfs.log; then
            git lfs fsck 2>&1 | tail -1
        else
            tail -2 logs/ci_lfs.log; exit 1
        fi
    else
        tail -2 logs/ci_lfs.log
    fi
elif [ -d "$(git rev-parse --git-dir 2>/dev/null)" ]; then
    echo "SKIP: git-lfs client not installed, so the 107 matrices cannot be verified here"
fi

step "the paper's artefacts still hash to paper/HASHES.txt"
"$PY" reproduce.py --verify-only

step "done"
