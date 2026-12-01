#!/usr/bin/env bash
# Submit the Median Sweep / DyS arm through the repo's existing launcher, one job per shard.
#
# Why one job per SHARD and not one array over the whole manifest:
# cluster/run_units.slurm slices a manifest STRIDED across its array tasks, so task t's
# chunk touches 100 different datasets and pays 100 dataset loads — the paper arm measured
# that at ~7 min per 20-unit chunk and moved to contiguous blocks
# (results/raw/paper_val40_2026-11-12/arm_params.json, "timing_note").  A strided manifest
# cannot be indexed per array task from sbatch (--export values are static, there is no %a
# expansion), so the shard files made by scripts/make_shards.py are submitted individually:
# every job receives exactly one contiguous, single-dataset block through SLICE_MANIFEST,
# which the launcher already knows how to honour.
#
# Everything else is the launcher's own machinery — slice dir, chunk CSVs (CHUNK units per
# CSV, so a cancel loses at most one chunk), failed_chunks.log, run_manifest.json sidecar —
# and RUNNER points the same loop at the runtime-registered estimators.
#
# DRY=1 (the default) prints the sbatch lines without submitting.
#
#   DRY=0 PARTITION=cpu_short WALL=03:30:00 bash scripts/submit_msdys_arm.sh
#
# Re-running after a truncation is safe: run_units.slurm appends new chunk CSVs, and the
# table builders dedup on the runner's JOIN key (dataset,seed,dt_ratio,train,test,tree,
# estimator) before averaging, so a re-run of an already-covered unit is inert.
set -uo pipefail
cd "$(dirname "$0")/.."
REPO=$PWD

ARM="${ARM:-msdys_val40_2026-11-29}"
SHARD_DIR="${SHARD_DIR:-results/raw/$ARM/shards}"
PARTITION="${PARTITION:-cpu_short}"
WALL="${WALL:-03:30:00}"
CHUNK="${CHUNK:-100}"
MEM="${MEM:-16G}"
CPUS="${CPUS:-1}"
DRY="${DRY:-1}"
ONLY="${ONLY:-}"                                  # substring filter on shard names
IDS="${IDS:-results/_scratch/quapy_ms_dys_probe_2026-11-29/submission_jobids.txt}"

RUNNER=scripts.run_quapy_ms_dys
RUNNER_ARGS="--estimators ms dys --trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence --qe-min-calibration-support 5 --val-fraction 0.40"

n=0
: > "$IDS.submitters"
for f in "$SHARD_DIR"/*.txt; do
    stem=$(basename "$f" .txt)
    [ -n "$ONLY" ] && case "$stem" in *"$ONLY"*) ;; *) continue ;; esac
    export_vars="ALL,SLICE_MANIFEST=$REPO/$f,N_TASKS=1,CHUNK=$CHUNK,RUN_ID=$ARM,RUNNER=$RUNNER,RUNNER_ARGS=$RUNNER_ARGS,LEAFEM_TREE_CRITERION=degeneracy,LEAFEM_TREE_SUPPORT=5"
    case "$stem" in *__qp_*) export_vars="$export_vars,LEAFEM_INCLUDE_QUAPY=1" ;; esac
    if [ "$DRY" = "1" ]; then
        echo "DRY: sbatch -p $PARTITION -c $CPUS --mem=$MEM -t $WALL -o logs/msdys_%A_%a.out --export=\"$export_vars\" cluster/run_units.slurm"
        n=$((n + 1)); continue
    fi
    out=$(sbatch -p "$PARTITION" -c "$CPUS" --mem="$MEM" -t "$WALL" \
               -o "logs/msdys_%A_%a.out" -e "logs/msdys_%A_%a.err" \
               --job-name="msdys_${stem:0:24}" \
               --export="$export_vars" cluster/run_units.slurm) || { echo "SUBMIT FAILED for $stem"; exit 1; }
    id=$(echo "$out" | grep -oE '[0-9]+$')
    echo "$id $stem" >> "$IDS.submitters"
    echo "submitted $id  $stem  (log: logs/msdys_${id}_0.out)"
    n=$((n + 1))
done
echo "$n shard job(s) ($([ "$DRY" = 1 ] && echo 'DRY RUN — nothing submitted' || echo "submitted; ids in $IDS.submitters"))"
