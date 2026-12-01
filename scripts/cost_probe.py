#!/usr/bin/env python
"""Measure what one work unit costs, per dataset, so the grid's price can be stated in advance.

Issue P0-01 was not only a sharding bug: nobody could say how big the experiment was, so nobody
could say whether a run had finished.  This samples the manifest (a couple of units per dataset,
at different train/test ratios rather than the same ratio twice), runs them with the *published*
grid parameters — 4 trees x 8 estimators x 3 min_cal, which is what `raw_2026-06-05` contains —
and extrapolates by the design's unit counts.

    python scripts/cost_probe.py --per-dataset 2 --workers 16 --json results/cost_probe.json

The estimate is per-dataset mean x that dataset's unit count, summed: units within a dataset
share N and K, which dominate the cost, while the ratio axis only changes the draw size.  It is
an estimate and it says so; the published run's own runtime is the number to compare it against,
and that is not recorded anywhere (errata E-06's sidecar would have recorded it).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

PUBLISHED = dict(
    trees=["gini", "qcqb", "qeb", "lr"],
    estimators=["leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx",
                "leaf_em_dynamic_pruning"],
    min_calibration_samples_list=[0, 1, 5],
)


def _run_one(unit):
    import importlib

    from leafem.config import TEST_DISTRIBUTIONS, TRAINING_DISTRIBUTIONS, TRAIN_TEST_RATIOS
    from leafem.data import helpers

    runner_name, n_splits = unit[-2], unit[-1]        # appended by main() below
    rm = importlib.import_module(f"leafem.experiment.runner_{runner_name}")

    dta, seed, dt_idx, tr_idx, te_idx = unit[:5]
    n_classes = helpers.get_xy(dta, load_from_disk=True, binned=False)[4]
    args = dict(trees=list(PUBLISHED["trees"]), estimators=list(PUBLISHED["estimators"]),
                min_calibration_samples_list=list(PUBLISHED["min_calibration_samples_list"]),
                max_depth=None, min_samples_leaf=1, kde_bandwidth=0.05,
                qeb_max_features=None, qeb_max_thresholds=None, load_from_disk=True,
                em_alpha=1.0, hdx_bins=300, hdx_grid_size=1001, verbose=False)
    if runner_name == "ensemble":
        # 10 resplits at val_fraction 0.25 are the runner's own defaults, i.e. what the published
        # ensemble table was built from (raw_ensemble_*), not a choice made here.
        args.update(n_ensemble_splits=int(n_splits), ensemble_val_fraction=0.25)
    t0 = time.time()
    try:
        rows = rm.run_single_unit(
            dta, int(seed), TRAIN_TEST_RATIOS[int(dt_idx)],
            TRAINING_DISTRIBUTIONS[n_classes][int(tr_idx)],
            TEST_DISTRIBUTIONS[n_classes][int(te_idx)], **args)
        return dta, int(dt_idx), time.time() - t0, len(rows), None
    except Exception as exc:                                         # noqa: BLE001
        return dta, int(dt_idx), time.time() - t0, 0, f"{type(exc).__name__}: {exc}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifests/full_design.txt")
    ap.add_argument("--per-dataset", type=int, default=2)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--json", default="results/cost_probe.json")
    ap.add_argument("--datasets", default=None)
    ap.add_argument("--runner", default="matrix", choices=["matrix", "ensemble"])
    ap.add_argument("--n-ensemble-splits", type=int, default=10)
    args = ap.parse_args(argv)

    import multiprocessing as mp
    from collections import defaultdict

    mpath = REPO / args.manifest
    if not mpath.is_file():
        print(f"no manifest at {mpath}; run scripts/make_manifest.py first", file=sys.stderr)
        return 2
    units = [ln.split(",") for ln in mpath.read_text().splitlines() if ln.strip()]
    per_dataset = defaultdict(list)
    for u in units:
        per_dataset[u[0]].append(u)

    wanted = args.datasets.split(",") if args.datasets else sorted(per_dataset)
    sample = []
    for d in wanted:
        rows = per_dataset[d]
        # spread the sample over the ratio axis instead of taking the first N of one ratio
        step = max(1, len(rows) // args.per_dataset)
        sample.extend(rows[::step][:args.per_dataset])
    sample = [u + [args.runner, str(args.n_ensemble_splits)] for u in sample]

    print(f"probing {len(sample)} units across {len(wanted)} datasets on {args.workers} workers "
          f"(runner={args.runner}) "
          f"({PUBLISHED['trees']} x {len(PUBLISHED['estimators'])} estimators x "
          f"{PUBLISHED['min_calibration_samples_list']})")
    t_start = time.time()
    with mp.Pool(args.workers) as pool:
        results = pool.map(_run_one, sample, chunksize=1)
    wall = time.time() - t_start

    costs = defaultdict(list)
    failures = defaultdict(list)
    for dta, dt_idx, secs, n_rows, err in results:
        (failures if err else costs[dta]).append((dt_idx, secs, n_rows, err))

    per_unit = {d: sum(s for _, s, _, _ in v) / len(v) for d, v in costs.items()}
    units_per_dataset = {d: len(v) for d, v in per_dataset.items()}
    design = {d: units_per_dataset.get(d, 0) * per_unit.get(d, 0.0) for d in per_unit}
    total_cpu = sum(design.values())
    probe_rows = sum(n for v in costs.values() for _, _, n, _ in v)

    out = {
        "probed_units": len(results), "probe_wall_s": round(wall, 1),
        "grid": PUBLISHED,
        "per_dataset_seconds_per_unit": {d: round(v, 2) for d, v in sorted(per_unit.items())},
        "units_per_dataset": {d: units_per_dataset[d] for d in sorted(per_unit)},
        "estimated_design_cpu_hours": round(total_cpu / 3600.0, 1),
        "estimated_wall_hours_at": {str(w): round(total_cpu / 3600.0 / w, 1)
                                    for w in (16, 64, 128, 256)},
        "rows_per_probed_unit": round(probe_rows / max(1, len(costs)), 1),
        "estimated_result_rows": round(sum(
            units_per_dataset[d] * (probe_rows / max(1, len(costs))) for d in per_unit)),
        "failures": [{"dataset": d, "error": v[-1][3]} for d, v in sorted(failures.items())],
    }
    out_path = REPO / args.json
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n")

    print(f"probe wall clock          : {wall:.0f}s")
    print(f"slowest datasets (s/unit) : " + ", ".join(
        f"{d}={v:.0f}" for d, v in sorted(per_unit.items(), key=lambda kv: -kv[1])[:5]))
    print(f"fastest                   : " + ", ".join(
        f"{d}={v:.1f}" for d, v in sorted(per_unit.items(), key=lambda kv: kv[1])[:3]))
    print(f"rows per unit             : {out['rows_per_probed_unit']}")
    print(f"ESTIMATED DESIGN TOTAL    : {out['estimated_design_cpu_hours']:,.0f} CPU-hours")
    for w, h in out["estimated_wall_hours_at"].items():
        print(f"   at {w} parallel workers: {h:,.1f} wall-hours")
    if failures:
        n_bad = sum(len(v) for v in failures.values())
        print(f"units that RAISE ({n_bad} in {len(failures)} datasets): "
              + ", ".join(sorted(failures)))
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
