#!/usr/bin/env python
"""Emit the full-design work-unit manifest for the matrix runner (issue P0-01's other half).

The published run asked for 400 array ids over a 125,400-unit design and the ensemble asked for
4,000 over 30,000 tasks, so nobody could state what fraction of the design actually ran.  Fixing
the launcher (``cluster/run_units.slurm``) is only half of it: a shard can only be proven to
cover a design that exists as a file.  This writes that file.

The enumeration is *the design*, not a sample — and it is written from the same objects the
runner reads (``leafem.config``) plus each dataset's own class count, because the number of
training/test distributions is keyed on class count:

    units(dataset) = len(GLOBAL_SEEDS) x len(TRAIN_TEST_RATIOS)
                   x len(TRAINING_DISTRIBUTIONS[K]) x len(TEST_DISTRIBUTIONS[K])

with K read from the dataset rather than assumed.  A dataset whose K has no distribution table,
or that has no ``dta.pkl`` at all, cannot contribute: it is listed in the report as a hole
instead of being silently absent from a table that then looks complete.

Usage:
    python scripts/make_manifest.py [--out manifests/full.txt] [--datasets a,b] [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from leafem.config import (  # noqa: E402
    DATASET_LIST, GLOBAL_SEEDS, TEST_DISTRIBUTIONS, TRAINING_DISTRIBUTIONS, TRAIN_TEST_RATIOS,
)


def class_count(dta_name: str, data_dir: Path):
    """Classes the *runner* would see, from the same call it makes.

    Not ``dta.iloc[:, -1].nunique()``: `DATASET_INDEX` carries a per-dataset target column and
    binning, and `get_xy` relabels classes to ``arange(n_classes)`` (errata D-01).  Reading the
    label column by hand gives 1409 "classes" for `energy`, where the run reports 3 — a manifest
    built that way would silently omit five datasets from a grid that is supposed to be complete.
    """
    from leafem.data import helpers

    try:
        *_rest, n_classes_unused = None,            # noqa: F841  (placeholder; real call below)
    except Exception:                                # pragma: no cover
        pass
    try:
        n_classes = helpers.get_xy(dta_name, load_from_disk=True, binned=False)[4]
        return int(n_classes), None
    except Exception as exc:                         # noqa: BLE001
        return None, f"get_xy failed ({type(exc).__name__}: {exc})"


def design_units(dta_name: str, k: int):
    """The unit lines for one dataset, in the order the runner would enumerate them."""
    n_tr, n_te = len(TRAINING_DISTRIBUTIONS[k]), len(TEST_DISTRIBUTIONS[k])
    for seed_i, seed in enumerate(GLOBAL_SEEDS):
        for dt_idx in range(len(TRAIN_TEST_RATIOS)):
            for tr_idx in range(n_tr):
                for te_idx in range(n_te):
                    yield f"{dta_name},{seed},{dt_idx},{tr_idx},{te_idx}"
    del seed_i


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="manifests/full_design.txt")
    ap.add_argument("--data-dir", default=str(REPO / "data"))
    ap.add_argument("--datasets", default=None, help="comma list; default: all of DATASET_LIST")
    ap.add_argument("--trees", default="gini,qcqb,qeb,lr")
    ap.add_argument("--estimators",
                    default="leaf_em,pacc,acc,kdey,sld_ts,sld,hdx,leaf_em_dynamic_pruning")
    ap.add_argument("--min-cal", default="0,1,5")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    names = DATASET_LIST if not args.datasets else args.datasets.split(",")
    data_dir = Path(args.data_dir)

    lines, holes = [], []
    for name in names:
        k, why = class_count(name, data_dir)
        if k is None:
            holes.append((name, why))
            continue
        if k not in TRAINING_DISTRIBUTIONS:
            holes.append((name, f"K={k} has no TRAINING_DISTRIBUTIONS entry"))
            continue
        lines.extend(design_units(name, k))

    trees = args.trees.split(",")
    ests = args.estimators.split(",")
    min_cal = args.min_cal.split(",")
    rows = len(lines) * len(trees) * len(ests) * len(min_cal)

    print(f"datasets usable : {len(names) - len(holes)} of {len(names)}")
    print(f"design units    : {len(lines)}")
    print(f"rows per unit   : {len(trees)} trees x {len(ests)} estimators x {len(min_cal)} min_cal "
          f"= {len(trees) * len(ests) * len(min_cal)}")
    print(f"result rows     : {rows:,}")
    for name, why in holes:
        print(f"  HOLE {name}: {why}")

    if args.dry_run:
        return 0
    out = REPO / args.out if not Path(args.out).is_absolute() else Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    side = out.with_suffix(".report.json")
    import json
    side.write_text(json.dumps({
        "n_units": len(lines), "datasets": len(names) - len(holes),
        "trees": trees, "estimators": ests, "min_calibration_samples": [int(m) for m in min_cal],
        "holes": [{"dataset": n, "reason": w} for n, w in holes],
        "seeds": list(GLOBAL_SEEDS), "train_test_ratios": [list(r) for r in TRAIN_TEST_RATIOS],
    }, indent=2) + "\n")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB) and {side}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
