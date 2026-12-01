#!/usr/bin/env python
"""Why the ladder has per-estimator tolerances, measured rather than assumed.

Run one unit at several BLAS thread counts and compare each result against the same unit in
a directory of stored raw results:

    python scripts/thread_probe.py --unit bike,4711,0,0,0 --threads 1 2 4 \
        --raw-dir <a results dir: one of results/raw/<arm>, or the source study's own raw/>

The comparison needs rows to compare against.  With the deposit's own arms it measures this
reproduction against itself; the measurement that produced the shipped envelope compared against
the source study's ``results/raw`` (https://github.com/tobiasschumacher/quantification_paper),
which is not redistributed here — so that invocation runs only where that study has been cloned.

The paper's job script asks SLURM for ``--cpus-per-task=2`` and sets no thread variables, so
upstream's arithmetic ran with two threads per process.  This repo pins one thread
(``OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1``) because a single-threaded
BLAS is the only setting under which the same
unit is bit-identical in two processes on two nodes (R-STEP-4).  Those two facts together
predict exactly the residue the ladder measures: the estimators whose solve divides by
``p_k - q_k`` (``acc``, ``pacc``) and the one that fits a density (``kdey``) drift in the
last decimals, while ``leaf_em``, ``sld`` and ``sld_ts`` — whose matrices are K×K and whose
reduction order does not move — stay bit-exact.

Read the output as a statement about *arithmetic*, not about correctness: the drift changes
AE in the 7th decimal, and the tables print 6.  What it forbids is a tolerance of 0.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
SCRATCH = REPO / "results" / "work" / "thread_probe"
DEFAULT_ENVELOPE = REPO / "results" / "thread_envelope.json"
# pred_prevalence is a ';'-joined %.6f print; it is compared as a vector by the ladder, so it
# has to be measured as one (see _component_gap).  It cannot be inferred from AE: two
# prevalence vectors can have identical AE and differ by 0.5 in opposite components.
METRICS = ("AE", "RAE", "NKLD", "pred_prevalence")


def _component_gap(x: str, y: str) -> float:
    """max_k |x_k − y_k| for two ';'-joined prevalence prints; 0 if either is unparsable."""
    try:
        xs = [float(v) for v in str(x).split(";")]
        ys = [float(v) for v in str(y).split(";")]
    except ValueError:
        return 0.0
    if len(xs) != len(ys):
        return 0.0
    return max((abs(a - b) for a, b in zip(xs, ys)), default=0.0)
# /tmp is private per shell invocation on this cluster, so every artefact lives under
# results/work/ (gitignored) and is re-derivable from this script.

_CHILD = '''
import os, sys
sys.argv = ["thread_probe"]
sys.path.insert(0, {repo!r})
sys.path.insert(0, os.path.join({repo!r}, "scripts"))
import ladder
import pandas as pd
pd.DataFrame(ladder._run_unit_worker({unit!r})).to_csv({out!r}, index=False)
'''


def run_one(unit: str, threads: int) -> pd.DataFrame:
    """One unit, one BLAS thread count, in a fresh child process.

    The scratch filename carries the unit: build_envelope runs units in parallel, and a
    shared `t1.csv` makes every worker read back somebody else's unit — which is how the
    first envelope came out with spreads of ~1.0 (i.e. it was comparing bike against adult).
    """
    SCRATCH.mkdir(parents=True, exist_ok=True)
    out = SCRATCH / f"{unit.replace(',', '_')}_t{threads}.csv"
    env = dict(os.environ)
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[var] = str(threads)
    env.setdefault("MPLCONFIGDIR", str(REPO / "results" / "work" / "mpl"))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    code = _CHILD.format(repo=str(REPO), unit=unit, out=str(out))
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    if not out.is_file():
        raise SystemExit(f"unit {unit} at {threads} thread(s) wrote nothing")
        sys.stderr.write(r.stdout[-2000:] + r.stderr[-4000:])
        raise SystemExit(f"unit {unit} failed at {threads} thread(s)")
    df = pd.read_csv(out)
    out.unlink()  # keep the scratch dir to the in-flight units only
    return df


def _measure_unit(item):
    """One unit at each thread count, strictly serially within the unit."""
    unit, pair = item
    return unit, {t: run_one(unit, t) for t in pair}


def build_envelope(units, threads, out_path, raw_dir) -> int:
    """Measure, per estimator and metric, how far this code moves when BLAS threads move.

    Two thread counts are enough: 1 is what this repo pins, 2 is upstream's
    ``--cpus-per-task``.  The envelope is what the ladder then allows itself, so a green
    L1/L2 says "the difference is no larger than the arithmetic itself", which is a
    different claim from "we picked a tolerance that made it pass".
    """
    pair = threads[:2] if len(threads) >= 2 else [1, 2]
    env: dict[str, dict[str, float]] = {}
    # units run in parallel, thread counts within a unit strictly serially — the whole
    # point is that a unit is measured under exactly one BLAS configuration at a time.
    jobs = int(os.environ.get("LEAFEM_JOBS", "8"))
    with cf.ProcessPoolExecutor(max_workers=max(1, min(jobs, len(units)))) as pool:
        per_unit = list(pool.map(_measure_unit, [(u, pair) for u in units]))
    for unit, vals in per_unit:
        vals = {t: df.set_index(["estimator", "tree", "min_calibration_samples"])
                for t, df in vals.items()}
        a, b = vals[pair[0]], vals[pair[1]]
        for key in a.index:
            if key not in b.index:
                continue
            est = key[0]
            for metric in METRICS:
                try:
                    if metric == "pred_prevalence":
                        d = _component_gap(a.loc[key, metric], b.loc[key, metric])
                    else:
                        d = abs(float(a.loc[key, metric]) - float(b.loc[key, metric]))
                except (TypeError, ValueError):
                    continue
                if d != d:  # NaN
                    continue
                slot = env.setdefault(est, {m: 0.0 for m in METRICS})
                slot[metric] = max(slot[metric], d)
        print(f"  {unit}: " + "  ".join(
            f"{e}={env.get(e, {}).get('AE', 0):.1e}/{env.get(e, {}).get('pred_prevalence', 0):.0e}"
            for e in sorted(env)), flush=True)

    # Sanity gate.  These three paths reduce over K×K matrices (K ≤ 6 here), so reduction
    # order cannot move them; a nonzero spread means the units were not measured under one
    # configuration each — the scratch-file race of the first version, which wrote spreads of
    # ~1.0 by comparing different units against each other.
    for est in ("leaf_em", "sld", "sld_ts"):
        if est in env and env[est]["AE"] > 0.0:
            print(f"\nREFUSING to write: {est} measured a thread spread of {env[est]['AE']:.3e}, "
                  f"but its matrices are too small for reduction order to matter.\n"
                  f"Most likely the measurement is wrong, not the physics: check that each "
                  f"unit ran under exactly one BLAS configuration.", file=sys.stderr)
            return 3

    payload = {
        "measured_by": "scripts/thread_probe.py --envelope",
        "threads": pair,
        "why": "1 thread is pinned here (cross-process determinism, R-STEP-4); upstream ran "
               "with cpus-per-task=2, so its stored values are the 2-thread results",
        "units": list(units),
        "spread": env,
    }
    if raw_dir is not None:
        # Named, not pathed — the same convention scripts/ladder.py uses for the golden file's
        # header.  This JSON is shipped provenance: an absolute path here would record where the
        # probe happened to run and resolve for nobody who reads it elsewhere.
        resolved = raw_dir.resolve()
        if resolved.is_relative_to(REPO):
            payload["reference_dir"] = f"{resolved.relative_to(REPO)} (this repository)"
        else:
            payload["reference_dir"] = (
                f"{raw_dir.name} — a results directory of the source study, not redistributed "
                "here (see the arm_dir entries of configs/protocol.toml)")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"\nwrote {out_path}")
    for est in sorted(env):
        print(f"  {est:<10} " + "  ".join(f"{m}={env[est][m]:.2e}" for m in METRICS))
    print("\nthe ladder reads this file automatically (scripts/ladder.py:load_thread_envelope)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--unit", default="bike,4711,0,0,0",
                    help="dataset,seed,dt_idx,train_idx,test_idx")
    ap.add_argument("--threads", nargs="*", type=int, default=[1, 2, 4])
    ap.add_argument("--raw-dir", help="directory of stored raw results to compare against "
                                      "(a mounted arm under results/raw/, or — where the source "
                                      "study has been cloned — its own results/raw)")
    ap.add_argument("--atol", type=float, default=1e-10)
    ap.add_argument("--units", nargs="*",
                    help="several units, to build a tolerance envelope instead of a table")
    ap.add_argument("--units-file", help="one dataset,seed,dt_idx,train_idx,test_idx per line; "
                                        "use this rather than --units on sbatch, whose "
                                        "--export list splits on commas")
    ap.add_argument("--envelope", metavar="PATH",
                    help=f"write the measured thread-spread envelope here "
                         f"(default {DEFAULT_ENVELOPE.relative_to(REPO)})")
    args = ap.parse_args()

    raw_dir = Path(args.raw_dir) if args.raw_dir else None
    sys.path.insert(0, str(REPO / "scripts"))
    from ladder import JOIN_KEY, load_raw

    units = list(args.units or [])
    if args.units_file:
        units += [ln.strip() for ln in Path(args.units_file).read_text().splitlines()
                  if ln.strip() and not ln.startswith("#")]
    if units:
        return build_envelope(units, args.threads,
                              Path(args.envelope) if args.envelope else DEFAULT_ENVELOPE,
                              raw_dir)

    theirs = load_raw(raw_dir) if raw_dir else pd.DataFrame()

    rows = {}
    with cf.ProcessPoolExecutor(max_workers=min(len(args.threads), 4)) as pool:
        futs = {pool.submit(run_one, args.unit, t): t for t in args.threads}
        for f in futs:
            t = futs[f]
            rows[t] = f.result()

    # every thread count reproduces the *same* unit key set
    sample = rows[args.threads[0]]
    row_cols = ("tree", "estimator", "min_calibration_samples")
    keys = [c for c in JOIN_KEY if c in sample.columns]
    unit_cols = [c for c in keys if c not in row_cols]
    print(f"unit {args.unit}  →  {len(sample)} rows, key columns {keys}")
    print(f"reference: {raw_dir}\n")

    ref = theirs
    for k in unit_cols:
        ref = ref[ref[k].astype(str) == str(sample[k].iloc[0])]
    if ref.empty:
        print("this unit has no twin in the reference directory; showing self-consistency only")

    wide = []
    for t, df in rows.items():
        d = df.copy()
        d["threads"] = t
        wide.append(d)
    mine = pd.concat(wide, ignore_index=True)

    print(f"{'estimator':<10} {'tree':<5} {'mc':>3}  " +
          "  ".join(f"{'t=' + str(t):>11}" for t in args.threads) + "     vs reference")
    n_over = {}
    for (est, tree, mc), g in mine.groupby(["estimator", "tree", "min_calibration_samples"]):
        g = g.set_index("threads")
        line = f"{est:<10} {tree:<5} {mc:>3}  "
        vals = []
        for t in args.threads:
            v = float(g.loc[t, "AE"]) if t in g.index else float("nan")
            vals.append(v)
            line += f"{v:>11.7f}"
        note = ""
        if not ref.empty:
            r = ref
            for col, val in (("estimator", est), ("tree", tree),
                             ("min_calibration_samples", mc)):
                r = r[r[col].astype(str) == str(val)] if not r.empty else r
            if len(r) == 1:
                diff = abs(vals[0] - float(r["AE"].iloc[0]))
                note = f"  |d|={diff:.2e}" + ("" if diff <= args.atol else "  ✗")
                n_over[est] = max(n_over.get(est, 0.0), diff)
        # spread across thread counts, on our own side
        spread = max(vals) - min(vals)
        print(line + f"   spread={spread:.2e}" + note)

    print("\nReading: `spread` is what pinning BLAS buys; `|d|` is the distance to the "
          "reference run, whose thread count was 2 (upstream's cpus-per-task).")
    print(json.dumps({"unit": args.unit, "worst_abs_diff_by_estimator": n_over}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
