#!/usr/bin/env bash
# Regenerate every absolute-error table under paper/tables/ and deploy it.  One command, four builders.
#
#   bash scripts/make_paper_tables.sh
#
# WHY THIS FILE EXISTS.  The builders all write to results/_scratch/ and paper/tables/ holds copies of
# them.  Until now the copy was a step a person did by hand at the end, so a run that stopped after
# builder 1 left the paper holding yesterday's tables and nothing said so: on 2026-11-29 the merged
# builder had been rebuilt with Median Sweep and EDy while paper/tables/ae_binary_paper.tex still
# carried the old seven columns per tree, and the two files agreed with each other right up until
# nobody was looking.  Deploying here, in the same shell invocation as the build, makes a stale
# paper/tables/ impossible without also being a failed build.
#
# THE ORDER IS A DEPENDENCY, NOT A PREFERENCE:
#   1  build_merged_paper_tables.py    reads ~10,400 raw arm CSVs; writes ae_<view>_merged.tex,
#                                      ae_<view>_merged_cells.csv and cd_diagrams/cd_values.csv.
#                                      EVERYTHING BELOW READS ITS OUTPUT; IT IS THE ONLY PLACE THE
#                                      RAW ARMS ARE FILTERED (min_calibration_samples == 5, the
#                                      own-tree n_leaves_retained rule, the degeneracy tree_source
#                                      restriction, EXCLUDED_DATASETS).
#   2  build_percsource_paper_tables.py  ae_<view>_{paper,quapy}.tex.  It re-runs build_cells and
#                                      refuses to leave its output in place unless three checks pass,
#                                      including that every printed cell equals builder 1's.
#   3  make_split_paper_tables.py       ae_<view>_summary{,_paper,_quapy}.tex and the bytree/simple
#                                      appendix grids, from builder 1's cells CSV.
#   4  build_shift_split_tables.py      ae_<view>_summary_byshift.tex; it re-derives the same recipe
#                                      one level down (per experiment, binned by prevalence shift)
#                                      and asserts max |delta| against builder 1's own cells.
#
# WHAT IT DELIBERATELY DOES NOT TOUCH:
#   paper/figures/                     owned by another agent (scripts/make_panels_paper_style.py).
#   paper/tables/source_ae_*.tex,
#   paper/tables/ae_*.csv              the transcription of the PUBLISHED tables, keyed to the
#                                      paper's own seven/six algorithms.  Median Sweep and EDy are
#                                      not in the published tables and must never appear here.
#   paper/tables/datasets_summary.tex  no algorithm axis; scripts/build_dataset_table.py.
#   results/raw/                       read-only to every one of these builders.
#   scripts/{merged_binary_table,quapy_binary_table}.py   superseded predecessors of builders 1 and 2
#                                      that write to the same scratch paths.  Running them would
#                                      silently put a 7-column table back into the deploy set.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

PY="${PYTHON:-.venv/bin/python}"
[ -x "$PY" ] || { echo "no $PY (set PYTHON=...)"; exit 1; }
# The cluster profile injects an anaconda-3.6 PYTHONPATH that breaks every modern wheel, and the
# default matplotlib config dir is not writable on the login nodes.
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV 2>/dev/null || true
export MPLCONFIGDIR="${MPLCONFIGDIR:-$REPO/results/_scratch/mpl}"
mkdir -p "$MPLCONFIGDIR"

# Every file builders 1-4 own, in paper/tables/.  Anything else in that directory is not this
# script's business (see WHAT IT DELIBERATELY DOES NOT TOUCH above), and ae_binary_merged.tex is
# intentionally absent: only the multiclass merged table was ever deployed there.
DEPLOY=(
  ae_binary_paper.tex
  ae_binary_quapy.tex
  ae_binary_summary.tex
  ae_binary_summary_paper.tex
  ae_binary_summary_quapy.tex
  ae_binary_summary_byshift.tex
  ae_multiclass_merged.tex
  ae_multiclass_paper.tex
  ae_multiclass_quapy.tex
  ae_multiclass_summary.tex
  ae_multiclass_summary_paper.tex
  ae_multiclass_summary_quapy.tex
  ae_multiclass_summary_byshift.tex
)

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

step "1/4  merged tables + cells + critical-difference manifest"
"$PY" scripts/build_merged_paper_tables.py

step "2/4  per-source full grids (3 assertion gates, output deleted on any failure)"
"$PY" scripts/build_percsource_paper_tables.py

step "3/4  summary and appendix grids"
"$PY" scripts/make_split_paper_tables.py

step "4/4  shift-split tables (proves its filter equals the merged recipe before writing)"
"$PY" scripts/build_shift_split_tables.py

step "deploy  results/_scratch -> paper/tables"
missing=0
for f in "${DEPLOY[@]}"; do
  if [ ! -f "results/_scratch/$f" ]; then echo "  MISSING results/_scratch/$f"; missing=1; fi
done
[ "$missing" = 0 ] || { echo "a builder did not produce its table; nothing deployed"; exit 4; }
for f in "${DEPLOY[@]}"; do
  cp "results/_scratch/$f" "paper/tables/$f"
  cmp -s "results/_scratch/$f" "paper/tables/$f" || { echo "deploy of $f failed"; exit 5; }
  # grep -o emits one line per match even under -m1, so head it or the report line wraps.
  span=$(grep -o -m1 'multicolumn{[0-9]*}' "paper/tables/$f" | grep -o '[0-9]*' | head -1 || true)
  printf '  %-36s %s tex lines, first span %s cols\n' "$f" \
    "$(grep -c '\\\\$' "paper/tables/$f" || true)" "${span:--}"
done

step "what is now in paper/tables"
for f in "${DEPLOY[@]}"; do
  dys=$(grep -c 'DyS' "paper/tables/$f" || true)
  printf '  %-36s DyS=%s\n' "$f" "$dys"
  [ "$dys" = 0 ] || { echo "DyS is out of the paper and reached $f"; exit 6; }
done
echo
echo "done: ${#DEPLOY[@]} tables, 9 algorithms per tree binary / 7 multiclass, DyS nowhere."
