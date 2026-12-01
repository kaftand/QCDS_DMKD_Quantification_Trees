"""R-STEP-0 — provenance audit: which upstream ``results/raw_*`` directory is canonical?

Facts recorded in the plan (§1.3, E-02): 22 ``results/raw_*`` directories exist and
nothing anywhere says which one fed the current ``pivot_*`` / ``presented_results``.
This script answers that by *replay*, the same test the plan prescribes
("a ``analysis.py --raw-path`` replay suffices"):

1. structural fingerprint of every candidate dir (files, rows, tree/estimator/min-cal
   sets, seeds, dt_ratios, ``ensemble_splits`` column, ``n_leaves_retained`` stats);
2. replay of the frozen aggregation (``leafem.aggregate.analysis`` filtering rules) for
   each candidate, restricted to the columns the outputs depend on;
3. comparison of the replay against the published artefacts
   (``results/summary{,_binary,_multiclass}.csv`` of 2026-07-14 and the
   ``results/presented_results/`` copies of 2026-06-10) by join key and by value;
4. a verdict: the candidate whose replay reproduces the artefact is canonical.

Run with the repo venv::

    .venv/bin/python scripts/audit_provenance.py --jobs 4

Writes ``docs/provenance_audit.json`` (and prints a table).  Nothing outside this repo
is written; the upstream tree is opened read-only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

UPSTREAM = Path(os.environ.get("LEAFEM_UPSTREAM", REPO_ROOT.parent / "quantification_paper"))
RAW_GLOB = "results/raw*"

# Columns the aggregation can possibly depend on (see write_outputs / _evaluate).
USECOLS = [
    "dataset",
    "seed",
    "n_classes",
    "dt_ratio",
    "train_distribution",
    "test_distribution",
    "tree",
    "estimator",
    "min_calibration_samples",
    "n_leaves_retained",
    "AE",
    "RAE",
    "NKLD",
]
KEY_COLS = ["dataset", "tree", "estimator", "min_calibration_samples"]
REFERENCE_SETS = {
    "summary_2026-07-14": "results/summary",          # newest regeneration in the repo
    "presented_2026-06-10": "results/presented_results/summary",
}


def _short(vals) -> str:
    if vals is None:
        return "-"
    if isinstance(vals, list):
        return ",".join(vals) if len(vals) <= 6 else f"{len(vals)} kinds"
    return str(vals)


def fingerprint(raw_dir: Path) -> dict:
    files = sorted(raw_dir.glob("*.csv"))
    fps: dict = {"path": str(raw_dir), "n_files": len(files)}
    if not files:
        fps["error"] = "no csv"
        return fps
    frames = []
    columns: list[str] = []
    for f in files:
        header = f.open().readline().strip().split(",")
        columns.append(",".join(header))
        use = [c for c in USECOLS if c in header]
        frames.append(pd.read_csv(f, usecols=use))
    df = pd.concat(frames, ignore_index=True)
    fps["columns_uniform"] = len(set(columns)) == 1
    fps["columns"] = columns[0]
    fps["has_ensemble_splits"] = "ensemble_splits" in columns[0].split(",")
    fps["n_rows"] = int(len(df))
    for col in ("tree", "estimator", "seed", "dt_ratio", "min_calibration_samples"):
        if col in df.columns:
            vals = sorted(map(str, df[col].unique()))
            fps[col] = vals if len(vals) <= 40 else {"n": len(vals), "sample": vals[:8]}
    fps["n_datasets"] = int(df["dataset"].nunique())
    if "n_leaves_retained" in df.columns:
        nlr = pd.to_numeric(df["n_leaves_retained"], errors="coerce")
        fps["n_leaves_retained"] = {
            "mean": float(nlr.mean()),
            "frac_eq_1": float((nlr == 1).mean()),
            "frac_nan": float(nlr.isna().mean()),
        }
    # order-insensitive content digest of the join key + AE, so two dirs holding the
    # same units in different file orders still compare equal.  Vectorised hashing:
    # a row-wise "|".join over 5.7M rows is minutes per directory.
    key_cols = [c for c in KEY_COLS + ["seed", "dt_ratio", "AE"] if c in df.columns]
    hashes = np.bitwise_xor.reduce(
        [pd.util.hash_pandas_object(df[c].astype("string"), index=False).to_numpy()
         for c in key_cols],
        axis=0,
    )
    fps["row_digest"] = hashlib.sha256(
        np.sort(hashes).astype("int64").tobytes()
    ).hexdigest()[:16]
    fps["_df"] = df  # dropped before json dump
    return fps


def replay_summary(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The frozen aggregation, per mode (mirrors analysis.main + write_outputs)."""
    if "min_calibration_samples" in df.columns:
        df = df[df["min_calibration_samples"] != 1].copy()
    out = {}
    for mode, sub in all_modes(df):
        summary = (
            sub.groupby(KEY_COLS).AE.mean().reset_index(drop=False).sort_values("AE")
        )
        out[mode] = summary
    return out


def all_modes(df: pd.DataFrame):
    yield "", df
    di = pd.read_csv(UPSTREAM / "data" / "data_index.csv", sep=";", usecols=["dataset", "classes"])
    di = di.drop_duplicates("dataset")
    di["mode"] = np.where(di["classes"] == 2, "binary", "multiclass")
    merged = df.merge(di[["dataset", "mode"]], on="dataset", how="left")
    for mode in ("binary", "multiclass"):
        yield mode, merged[merged["mode"] == mode]


def compare(replay: pd.DataFrame, reference: pd.DataFrame) -> dict:
    res: dict = {}
    res["n_replay"], res["n_reference"] = len(replay), len(reference)
    rk = replay.set_index(KEY_COLS)["AE"]
    kk = reference.set_index(KEY_COLS)["AE"]
    common = rk.index.intersection(kk.index)
    res["keys_replay"] = int(len(rk.index))
    res["keys_reference"] = int(len(kk.index))
    res["keys_common"] = int(len(common))
    res["jaccard"] = float(len(common) / max(1, len(rk.index.union(kk.index))))
    if len(common):
        a, b = rk.loc[common].astype(float), kk.loc[common].astype(float)
        diff = (a.values - b.reindex(a.index).values)
        res["max_abs_diff"] = float(np.nanmax(np.abs(diff)))
        res["frac_within_1e-9"] = float(np.nanmean(np.abs(diff) <= 1e-9))
    else:
        res["max_abs_diff"] = None
        res["frac_within_1e-9"] = 0.0
    res["exact_match"] = bool(
        res["keys_common"] == res["keys_reference"] == res["keys_replay"]
        and (res["max_abs_diff"] is not None and res["max_abs_diff"] < 1e-12)
    )
    return res


def load_references() -> dict[tuple[str, str], pd.DataFrame]:
    """Published artefacts to reproduce, keyed by (reference-set label, mode suffix)."""
    refs: dict[tuple[str, str], pd.DataFrame] = {}
    for label, stem in REFERENCE_SETS.items():
        for mode in ("", "_binary", "_multiclass"):
            path = UPSTREAM / f"{stem}{mode}.csv"
            if path.is_file():
                refs[(label, mode)] = pd.read_csv(path)
    return refs


def audit_dir(job) -> dict:
    raw_dir, upstream = job
    global UPSTREAM
    UPSTREAM = Path(upstream)
    raw_dir = Path(raw_dir)
    fp = fingerprint(raw_dir)
    df = fp.pop("_df", None)
    result: dict = {"fingerprint": fp}
    if df is None:
        return result
    try:
        replay = replay_summary(df)
    except Exception as exc:  # a candidate dir that cannot even be aggregated
        result["replay_error"] = f"{type(exc).__name__}: {exc}"
        return result
    refs = load_references()
    comparisons: dict[str, dict] = {}
    for mode, summary in replay.items():
        for label, ref_mode in refs:
            if ref_mode != mode:
                continue
            try:
                comparisons[f"{label}{mode}"] = compare(summary, refs[(label, ref_mode)])
            except Exception as exc:  # pragma: no cover
                comparisons[f"{label}{mode}"] = {"error": f"{type(exc).__name__}: {exc}"}
    result["comparison"] = comparisons
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", type=Path, default=UPSTREAM)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "docs" / "provenance_audit.json")
    ap.add_argument("--only", nargs="*", default=None, help="restrict to these dir names")
    args = ap.parse_args()

    dirs = sorted(p for p in UPSTREAM.glob(RAW_GLOB) if p.is_dir())
    if args.only:
        dirs = [d for d in dirs if d.name in args.only]
    print(f"candidates: {len(dirs)}")

    results = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        jobs = [(str(d), str(args.upstream.resolve())) for d in dirs]
        for path, res in zip(dirs, pool.map(audit_dir, jobs)):
            results[path.name] = res
            comp = res.get("comparison", {})
            exact = [k for k, v in comp.items() if v.get("exact_match")]
            best = max(
                (v.get("jaccard", 0.0) for v in comp.values()), default=0.0
            )
            print(
                f"{path.name:<28} rows={res['fingerprint'].get('n_rows'):>9} "
                f"trees={_short(res['fingerprint'].get('tree'))} "
                f"ens={int(res['fingerprint'].get('has_ensemble_splits', False))} "
                f"jaccard(max)={best:.3f} exact={exact}"
            )

    out = {
        "upstream_root": str(UPSTREAM),
        "reference_sets": {k: str(UPSTREAM / v) for k, v in REFERENCE_SETS.items()},
        "candidates": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
