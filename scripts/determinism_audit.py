"""R-STEP-4 — determinism audit (plan §2).

Three levels, from cheapest to most revealing:

* **A. same-process repeat** — run unit U twice in one interpreter: catches hidden RNG
  or global-state leakage *between* units (issue P1-03: one failure discards the whole
  task's rows, so state bleed would be invisible in the published data).
* **B. cross-process repeat** — U in a fresh interpreter, twice: catches ordering
  effects and any dependence on previously loaded datasets.
* **C. cross-node repeat** — U on two compute nodes: catches BLAS/thread/libm
  differences between the generation host and the rest of the cluster.

Output: ``results/determinism_audit.json`` + a printed table.  Anything not bit-exact is
listed with the offending estimator, which is what feeds the tolerance policy in
``docs/provenance.md``.

    .venv/bin/python scripts/determinism_audit.py --units bike,879,2,0,0 adult,4711,0,0,0
    .venv/bin/python scripts/determinism_audit.py --nodes 2 --slump  # C via SLURM
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

KEY = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
       "tree", "estimator", "min_calibration_samples"]
VALUE = ["n_leaves_retained", "AE", "RAE", "NKLD", "true_prevalence", "pred_prevalence"]

DEFAULT_UNITS = [
    "bike,879,2,0,0",            # multiclass, kdey-sensitive
    "adult,4711,0,0,0",          # binary, big
    "breast_cancer_int,1337,0,0,0",
]


def _run_unit_to_df(unit: str) -> pd.DataFrame:
    from ladder import _run_unit_worker

    return pd.DataFrame(_run_unit_worker(unit))


def compare(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    j = a.merge(b, on=KEY, suffixes=("_a", "_b"), how="inner")
    out: dict = {"n_joined": int(len(j)), "n_a": int(len(a)), "n_b": int(len(b)), "columns": {}}
    for col in VALUE:
        xa, xb = j[col + "_a"], j[col + "_b"]
        if pd.api.types.is_numeric_dtype(xa):
            xa = xa.to_numpy(float)
            xb = xb.to_numpy(float)
            with np.errstate(invalid="ignore"):
                diff = np.abs(xa - xb)
            out["columns"][col] = {
                "bit_exact": bool(len(xa) and (xa == xb).all()),
                "max_abs_diff": float(np.nanmax(diff)) if len(xa) and (~np.isnan(diff)).any() else 0.0,
            }
        else:
            same = (xa.astype(str) == xb.astype(str)).all()
            out["columns"][col] = {"bit_exact": bool(same)}
    out["all_exact"] = all(c["bit_exact"] for c in out["columns"].values())
    return out


def level_same_process(units: list[str]) -> dict:
    import ladder  # noqa: F401  (ensures the same interpreter/module state)

    res = {}
    for unit in units:
        a = _run_unit_to_df(unit)
        b = _run_unit_to_df(unit)
        res[unit] = compare(a, b)
    return res


def level_cross_process(units: list[str]) -> dict:
    res = {}
    for unit in units:
        digs = []
        for rep in range(2):
            script = f"""
import json, sys
sys.path.insert(0, {str(REPO_ROOT / 'src')!r}); sys.path.insert(0, {str(REPO_ROOT / 'scripts')!r})
from ladder import _run_unit_worker
import pandas as pd
df = pd.DataFrame(_run_unit_worker({unit!r}))
cols = {KEY!r} + {VALUE!r}
print(json.dumps(df[cols].astype(str).values.tolist()))
"""
            proc = subprocess.run(
                [sys.executable, "-c", script], cwd=REPO_ROOT,
                capture_output=True, text=True, env=os.environ.copy(), timeout=7200,
            )
            if proc.returncode != 0:
                res[unit] = {"error": proc.stderr[-400:]}
                break
            digs.append(pd.DataFrame(json.loads(proc.stdout.strip().splitlines()[-1]),
                                     columns=KEY + VALUE))
        if unit not in res:
            res[unit] = compare(digs[0].astype(object), digs[1].astype(object))
    return res


def level_cross_node(units: list[str], nodes: int = 2) -> dict:
    """Submit the unit to `nodes` compute nodes and diff the resulting CSVs."""
    out_dir = REPO_ROOT / "results" / "determinism"
    out_dir.mkdir(parents=True, exist_ok=True)
    job_ids = []
    for i in range(nodes):
        tag = f"det{os.getpid()}_{i}"
        env = os.environ.copy()
        env.update({"UNITS": " ".join(units), "TAG": tag, "OUTDIR": str(out_dir)})
        proc = subprocess.run(
            ["sbatch", "-p", "cpu_short", "--mem=16G", "--time=0:30:00", "-J", f"det-{i}",
             "--export=ALL," + ",".join(f"{k}={v}" for k, v in env.items() if k in ("UNITS", "TAG", "OUTDIR")),
             str(REPO_ROOT / "cluster" / "determinism_probe.slurm")],
            cwd=REPO_ROOT, capture_output=True, text=True, env=env,
        )
        print(proc.stdout.strip() or proc.stderr.strip())
        if "Submitted batch job" in proc.stdout:
            job_ids.append(int(proc.stdout.split()[-1]))
    if not job_ids:
        return {"error": "no jobs submitted (sbatch unavailable?)"}
    print(f"waiting for {job_ids}; then diff {out_dir}/det*.csv")
    return {"job_ids": job_ids, "out_dir": str(out_dir),
            "note": "re-run with --collect after the jobs finish"}


def collect_cross_node(out_dir: Path) -> dict:
    files = sorted(out_dir.glob("det*.csv"))
    if len(files) < 2:
        return {"error": f"need >=2 csv in {out_dir}, found {[f.name for f in files]}"}
    frames = [pd.read_csv(f) for f in files]
    return {f"{files[0].name} vs {files[i].name}": compare(frames[0], frames[i])
            for i in range(1, len(frames))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", nargs="*", default=DEFAULT_UNITS)
    ap.add_argument("--level", choices=["same", "cross", "node", "collect", "all"], default="all")
    ap.add_argument("--nodes", type=int, default=2)
    ap.add_argument("--out", default=str(REPO_ROOT / "results" / "determinism_audit.json"))
    args = ap.parse_args()

    report: dict = {"units": args.units}
    if args.level in ("same", "all"):
        print("\n[level A] same-process repeat")
        report["same_process"] = level_same_process(args.units)
    if args.level in ("cross", "all"):
        print("\n[level B] cross-process repeat")
        report["cross_process"] = level_cross_process(args.units)
    if args.level == "node":
        report["cross_node"] = level_cross_node(args.units, args.nodes)
    if args.level == "collect":
        report["cross_node"] = collect_cross_node(REPO_ROOT / "results" / "determinism")

    for level, res in report.items():
        if level == "units" or not isinstance(res, dict):
            continue
        for unit, rep in res.items():
            if "error" in rep:
                print(f"  {level:<14} {unit:<28} ERROR {rep['error'][:120]}")
                continue
            exact = rep["all_exact"]
            worst = max((c.get("max_abs_diff", 0.0) for c in rep["columns"].values()), default=0.0)
            inexact = [k for k, c in rep["columns"].items() if not c["bit_exact"]]
            print(f"  {level:<14} {unit:<28} exact={exact!s:<5} joined={rep['n_joined']:<4} "
                  f"worst_abs_diff={worst:.3e} inexact={inexact}")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
