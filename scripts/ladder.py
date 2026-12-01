"""Reproduction ladder (plan §2 R-STEP-5): L1 golden units, L2 mini-grid, L3 aggregation.

    .venv/bin/python scripts/ladder.py golden   --raw-dir <canonical> --n 20 --write

``golden`` resolves the arm behind --raw-dir through ``configs/protocol.toml`` and applies its
recipe (flags + environment); it refuses, exit 2, rather than computing on the runner's defaults
when the protocol is missing, the directory names no arm it knows, or a caller flag contradicts
the arm.  See ``scripts/protocol.py`` — that refusal is the recipe gate, and
``tests/unit/test_protocol_agrees_with_arms.py`` is its test.
    .venv/bin/python scripts/ladder.py mini     --raw-dir <canonical> ...
    .venv/bin/python scripts/ladder.py aggregate --raw-dir <canonical>

``--raw-dir`` is a directory of raw result CSVs to compare against.  In this deposit the only
such rows are the eight arms mounted under ``results/raw/``; the two directories
``configs/protocol.toml`` records as ``arm_dir`` (``raw``, ``raw_2026-06-05``) are directories of
the *source study*, identified by name because they are not redistributed here — pointing
``--raw-dir`` at one is possible only for someone who has cloned that study.

Every subcommand compares the *ported* pipeline against the canonical raw CSVs of a run
that already happened, joined on the plan's key

    (dataset, seed, dt_ratio, train_distribution, test_distribution,
     tree, estimator, min_calibration_samples)   [+ ensemble_splits]

and reports, per column, whether the match is bit-exact, within ``atol``, or off — the
tolerance ladder of §8 (try exact first; only fall back to "behaviour-frozen on current
env" if ``n_leaves_retained`` is what drifts).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import textwrap
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

JOIN_KEY = [
    "dataset",
    "seed",
    "dt_ratio",
    "train_distribution",
    "test_distribution",
    "tree",
    "estimator",
    "min_calibration_samples",
]
VALUE_COLS = ["n_leaves_retained", "AE", "RAE", "NKLD", "true_prevalence", "pred_prevalence"]

# Frozen runner defaults (must equal the runner CLI defaults; checked in
# tests/integration/test_ladder_contract.py)
RUNNER_DEFAULTS = dict(
    trees=["qeb", "qcqb"],
    estimators=["leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx"],
    min_calibration_samples_list=[1, 5],
    max_depth=None,
    min_samples_leaf=1,
    kde_bandwidth=0.05,
    qeb_max_features=None,
    qeb_max_thresholds=None,
    load_from_disk=True,
    em_alpha=1.0,
    hdx_bins=300,
    hdx_grid_size=1001,
    verbose=False,
)


# --------------------------------------------------------------------------------------
# unit helpers
# --------------------------------------------------------------------------------------
def manifest_lines_from_raw(raw_dir: Path, n: int, seed_filter=None) -> list[str]:
    """Pick ``n`` manifest units (dataset,seed,dt_idx,train_idx,test_idx) present in raw_dir.

    Raw rows store dt_ratio as "0.1/0.9" and the distributions as the repr of the numpy
    array, so we invert those strings back to manifest indices.
    """
    from leafem.config import (
        TEST_DISTRIBUTIONS,
        TRAINING_DISTRIBUTIONS,
        TRAIN_TEST_RATIOS,
    )

    dt_index = {f"{r[0]:.1f}/{r[1]:.1f}": i for i, r in enumerate(TRAIN_TEST_RATIOS)}

    units: dict[str, str] = {}
    distr_cache: dict[int, tuple[dict, dict]] = {}
    for f in sorted(raw_dir.glob("*.csv")):
        df = pd.read_csv(
            f,
            usecols=lambda c: c
            in {
                "dataset",
                "seed",
                "n_classes",
                "dt_ratio",
                "train_distribution",
                "test_distribution",
            },
        )
        for row in df.drop_duplicates().itertuples(index=False):
            if seed_filter is not None and row.seed not in seed_filter:
                continue
            k = int(row.n_classes)
            if k not in distr_cache:
                distr_cache[k] = (
                    {str(x): i for i, x in enumerate(TRAINING_DISTRIBUTIONS[k])},
                    {str(x): i for i, x in enumerate(TEST_DISTRIBUTIONS[k])},
                )
            tr, te = distr_cache[k]
            dt_i = dt_index.get(row.dt_ratio)
            tr_i = tr.get(row.train_distribution)
            te_i = te.get(row.test_distribution)
            if dt_i is None or tr_i is None or te_i is None:
                continue
            units[
                f"{row.dataset},{row.seed},{dt_i},{tr_i},{te_i}"
            ] = f"{row.dataset},{row.seed},{dt_i},{tr_i},{te_i}"
        if len(units) >= n * 40:
            break
    all_units = sorted(units)
    if len(all_units) <= n:
        return all_units
    # spread the sample over the whole (dataset-major) manifest order instead of
    # taking the alphabetically first datasets
    stride = len(all_units) / n
    return [all_units[int(i * stride)] for i in range(n)]


def _run_unit_worker(unit: str, trees=None, estimators=None, **extra):
    """Run one manifest unit through the ported single-model runner."""
    from leafem.config import (
        DATASET_INDEX,
        TEST_DISTRIBUTIONS,
        TRAINING_DISTRIBUTIONS,
        TRAIN_TEST_RATIOS,
    )
    from leafem.experiment.runner_matrix import run_single_unit

    dta_name, seed_s, dt_i, tr_i, te_i = unit.split(",")
    seed = int(seed_s)
    n_classes = int(DATASET_INDEX.loc[dta_name, "classes"])
    defaults = dict(RUNNER_DEFAULTS)
    if trees:
        defaults["trees"] = list(trees)
    if estimators:
        defaults["estimators"] = list(estimators)
    defaults.update(extra)
    return run_single_unit(
        dta_name=dta_name,
        seed=seed,
        dt_ratio=TRAIN_TEST_RATIOS[int(dt_i)],
        train_distr=TRAINING_DISTRIBUTIONS[n_classes][int(tr_i)],
        test_distr=TEST_DISTRIBUTIONS[n_classes][int(te_i)],
        **defaults,
    )


def load_raw(raw_dir: Path, units: list[str] | None = None) -> pd.DataFrame:
    frames = [pd.read_csv(f) for f in sorted(raw_dir.glob("*.csv"))]
    frames = [f for f in frames if "dataset" in f.columns]
    if not frames:
        raise SystemExit(f"no usable csv in {raw_dir}")
    df = pd.concat(frames, ignore_index=True)
    return df


# --------------------------------------------------------------------------------------
# comparison
# --------------------------------------------------------------------------------------
# Per-estimator absolute tolerances, measured against the directory the ported code itself
# produced — the only closed loop available, since the source study's own runs predate every
# revision that could emit them.  Everything not listed here is bit-exact over 552 rows,
# `n_leaves_retained` and the prevalence vectors included, so a row in this table is always
# an *attributable* exception rather than a loosened blanket:
#
#   kdey  1.9e-05   quapy 0.2.0's KDEyML bandwidth search walks a scipy/sklearn path that
#                   moved between the generation build and the locked one (plan §8 risk 1 —
#                   the only one that materialised).  Same seed, same leaf structure.
#   pacc  2.0e-10   the ACC/PACC adjustment divides by (p_k - q_k); on a few units that
#                   denominator is small enough for 1-ulp differences in the solver's
#                   reduction order to surface at the 10th decimal of AE.
#
# Needing a *new* row here means semantics moved — that is a Phase-2 PR, not a tolerance.
ESTIMATOR_ATOL = {"kdey": 1e-4, "pacc": 1e-8}

# Measured thread sensitivity of this code (scripts/thread_probe.py --envelope).  When the
# file exists it *replaces* the hand-picked numbers above for the estimator/metric pairs it
# measured, so the gate
# reads "the difference does not exceed the arithmetic's own thread sensitivity" instead of
# "we found a tolerance that passes".  ENVELOPE_MARGIN is headroom for a different unit mix.
THREAD_ENVELOPE_PATH = REPO_ROOT / "results" / "thread_envelope.json"
ENVELOPE_MARGIN = 2.0
_ENVELOPE_CACHE: dict | None = None


def load_thread_envelope(path: Path | None = None) -> dict:
    """{estimator: {"AE": spread, "RAE": …, "NKLD": …}} from the probe, or {}."""
    global _ENVELOPE_CACHE
    if path is None and _ENVELOPE_CACHE is not None:
        return _ENVELOPE_CACHE
    p = Path(path) if path else Path(os.environ.get("LEAFEM_THREAD_ENVELOPE",
                                                    THREAD_ENVELOPE_PATH))
    data: dict = {}
    if p.is_file():
        try:
            payload = json.loads(p.read_text())
            data = {str(k): {str(m): float(v) for m, v in d.items()}
                    for k, d in payload.get("spread", {}).items()}
        except (ValueError, OSError):
            data = {}
    if path is None:
        _ENVELOPE_CACHE = data
    return data


def _row_tol(joined: pd.DataFrame, col: str, atol: float) -> np.ndarray:
    """Per-row tolerance: default, then the estimator policy, then the measured envelope."""
    tol = np.full(len(joined), float(atol), dtype=float)
    ests = (joined["estimator"].to_numpy() if "estimator" in joined.columns
            else np.array([""] * len(joined)))
    for est, t in ESTIMATOR_ATOL.items():
        tol[ests == est] = np.maximum(tol[ests == est], t)
    # Precedence: measured envelope > hand-picked policy > --atol default (a floor).  The
    # envelope *replaces* the policy for the pairs it measured: keeping the larger of the two
    # would let an older, looser guess mute a newer measurement, which is how a gate rots.  If
    # the envelope understates the drift, the rung fails and says "re-measure" — that is the
    # behaviour we want.
    env = load_thread_envelope()
    for est, metrics in env.items():
        spread = metrics.get(col)
        if spread is None:
            continue
        m = ests == est
        tol[m] = max(float(atol), ENVELOPE_MARGIN * spread)
    return tol


def _tolerance_provenance(col: str) -> dict:
    env = load_thread_envelope()
    return {
        "default": None,  # filled in by compare(): the --atol the caller used
        "policy": dict(ESTIMATOR_ATOL),
        "envelope": {e: m.get(col) for e, m in env.items() if m.get(col) is not None},
        "envelope_margin": ENVELOPE_MARGIN,
    }


def _engine_state_probe():
    """The QE-tree module this checkout would actually run with."""
    from leafem._frozen import tree_variants as t

    return t


def _vectors_close(x: str, y: str, tol: float) -> bool:
    """True if two ';'-joined prevalence vectors agree to ``tol`` (6-decimal prints)."""
    try:
        xs = [float(v) for v in str(x).split(";")]
        ys = [float(v) for v in str(y).split(";")]
    except ValueError:
        return False
    return len(xs) == len(ys) and all(abs(u - v) <= tol for u, v in zip(xs, ys))


def compare(mine: pd.DataFrame, theirs: pd.DataFrame, atol: float = 1e-10) -> dict:
    key = JOIN_KEY if "ensemble_splits" not in mine.columns else JOIN_KEY
    if "ensemble_splits" in mine.columns and "ensemble_splits" in theirs.columns:
        key = JOIN_KEY + ["ensemble_splits"]
    common_cols = [c for c in VALUE_COLS if c in mine.columns and c in theirs.columns]
    joined = mine[key + common_cols].merge(
        theirs[key + common_cols], on=key, how="inner", suffixes=("_new", "_up")
    )
    report = {
        "n_new_rows": int(len(mine)),
        "n_upstream_rows": int(len(theirs)),
        "n_joined": int(len(joined)),
        "join_coverage_new": round(len(joined) / max(1, len(mine)), 6),
        "join_coverage_upstream": round(len(joined) / max(1, len(theirs)), 6),
        "columns": {},
    }
    for col in common_cols:
        a, b = joined[col + "_new"], joined[col + "_up"]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            a = a.to_numpy(dtype=float)
            b = b.to_numpy(dtype=float)
            with np.errstate(invalid="ignore"):
                diff = np.abs(a - b)
            finite = ~np.isnan(diff)
            # row-wise tolerance: a kdey row is judged by the kdey budget — the hand-picked
            # ESTIMATOR_ATOL where that is larger, otherwise twice the thread spread measured
            # for this code (scripts/thread_probe.py).  See _row_tol.
            tol = _row_tol(joined, col, atol)
            ok = (diff <= tol) | (np.isnan(a) & np.isnan(b))
            report["columns"][col] = {
                "bit_exact": bool(len(a) and (a == b).all()),
                "max_abs_diff": float(np.nanmax(diff)) if finite.any() else 0.0,
                "max_abs_diff_by_estimator": {
                    str(e): float(np.nanmax(diff[joined["estimator"].to_numpy() == e]))
                    for e in (sorted(pd.unique(joined["estimator"])) if "estimator" in joined.columns else [])
                    if (joined["estimator"].to_numpy() == e).any() and finite[joined["estimator"].to_numpy() == e].any()
                },
                "within_atol": bool(ok.all()),
                "n_over_tolerance": int((~ok).sum()),
                "n_nan_mismatch": int((np.isnan(a) ^ np.isnan(b)).sum()),
            }
        else:
            av = a.astype(str).to_numpy()
            bv = b.astype(str).to_numpy()
            same = av == bv
            ests = (joined["estimator"].to_numpy() if "estimator" in joined.columns
                    else np.array([""] * len(same)))
            tol_vec = _row_tol(joined, col, atol)
            tolerant = np.array([
                same[i] or _vectors_close(av[i], bv[i], float(tol_vec[i]))
                for i in range(len(same))
            ])
            report["columns"][col] = {
                "bit_exact": bool(same.all()),
                "n_mismatch": int((~same).sum()),
                "n_over_tolerance": int((~tolerant).sum()),
                "example_mismatch": None if tolerant.all() else [av[~tolerant][0], bv[~tolerant][0]],
            }
    report["tolerances"] = {c: _tolerance_provenance(c) for c in common_cols}
    for _t in report["tolerances"].values():
        _t["default"] = atol
    report["all_exact"] = all(
        c.get("bit_exact", False) for c in report["columns"].values()
    )
    report["all_within_atol"] = all(
        (c.get("within_atol") if "within_atol" in c else c.get("bit_exact", False))
        or c.get("n_over_tolerance", 1) == 0
        for c in report["columns"].values()
    )
    return report


def _print_report(label: str, rep: dict) -> None:
    print(f"\n== {label}")
    print(
        f"   rows new={rep['n_new_rows']} upstream={rep['n_upstream_rows']} "
        f"joined={rep['n_joined']} (coverage new={rep['join_coverage_new']:.3f})"
    )
    for col, c in rep["columns"].items():
        if "max_abs_diff" in c:
            print(
                f"   {col:<20} bit_exact={c['bit_exact']!s:<5} max_abs_diff={c['max_abs_diff']:.3e} "
                f"within_atol={c['within_atol']} over_tol={c.get('n_over_tolerance')} "
                f"nan_mismatch={c['n_nan_mismatch']}"
            )
            by_est = c.get("max_abs_diff_by_estimator") or {}
            for est, d in sorted(by_est.items(), key=lambda kv: -kv[1])[:3]:
                if d > 0:
                    print(f"       {'':<20} {est}: {d:.3e}")
        else:
            print(
                f"   {col:<20} bit_exact={c['bit_exact']!s:<5} mismatches={c['n_mismatch']} "
                f"over_tol={c.get('n_over_tolerance')} {c['example_mismatch'] or ''}"
            )
    tols = rep.get("tolerances") or {}
    ae = tols.get("AE", {})
    from_env = {e: v for e, v in (ae.get("envelope") or {}).items() if v}
    if from_env:
        print("   tolerance budgets for AE: " + ", ".join(
            f"{e}={v * ae.get('envelope_margin', 1):.1e} (measured thread spread x"
            f" {ae.get('envelope_margin')})" for e, v in sorted(from_env.items()))
            + "; others = policy/default")
    print(f"   ALL EXACT={rep['all_exact']}   ALL WITHIN ATOL={rep['all_within_atol']}")


# --------------------------------------------------------------------------------------
# subcommands
# --------------------------------------------------------------------------------------
def _flag_summary(args) -> str:
    """The --trees/--estimators a golden set was built with, for its own header line."""
    parts = []
    for name in ("trees", "estimators"):
        v = getattr(args, name, None)
        if v:
            parts.append(f" --{name} {' '.join(map(str, v))}")
    return "".join(parts)


def _refuse(msg: str) -> int:
    """Stop a rung that would compute numbers nobody can attribute to an arm.

    Exit 2, the same code scripts/protocol.py check uses, so a caller can tell "the pipeline
    disagreed with the data" (1) from "you asked for an experiment the arm does not describe" (2).
    """
    print("REFUSING TO COMPUTE:\n" + textwrap.indent(msg, "   "), file=sys.stderr)
    return 2


def _protocol_for_golden(raw_dir: Path, args) -> tuple[dict, dict, dict] | int:
    """Resolve the arm behind --raw-dir into runner kwargs + environment, or a refusal code.

    The point of doing this here rather than trusting RUNNER_DEFAULTS: for every arm under
    results/raw/ the runner's defaults are NOT the recipe the arm used.  configs/protocol.toml
    records what the arms recorded (arm_params.json, OWNER, the submit scripts), and this is the
    only place the ladder reads it.  A recipe that only emitted argv would still miss
    LEAFEM_TREE_CRITERION, which is read inside runner_matrix._build_tree (:561-573) and decides
    how the tree is grown — the workers inherit the parent's environment, so it has to be set
    here, before the pool starts.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    try:
        import protocol as P
    except ImportError as exc:                       # pragma: no cover
        return _refuse(f"cannot import scripts/protocol.py: {exc}")
    try:
        proto = P.load(args.protocol)
    except P.ProtocolError as exc:
        return _refuse(str(exc))

    if args.arm:
        arm_name = args.arm
    else:
        arm_name = P.arm_for_raw_dir(proto, raw_dir)
        if arm_name is None:
            return _refuse(
                f"{raw_dir.name!r} is not an arm configs/protocol.toml describes, so its recipe is\n"
                f"   unknown.  Run --trees/--estimators off a recipe, not off a guess:\n"
                f"     --arm <one of: {', '.join(P.arm_names(proto))}>\n"
                f"   or pass --allow-no-protocol to reproduce the runner's own defaults on purpose\n"
                f"   (that is the recipe of the source study's own results/raw — the L1 anchor named\n"
                f"   [arms.raw_upstream_2026_06_13] in configs/protocol.toml, a directory of the\n"
                f"   source study and not of this deposit.  The arms under results/raw/ did NOT use\n"
                f"   it — see the header of configs/protocol.toml)."
            )
    try:
        entry = P.arm(proto, arm_name)
    except P.ProtocolError as exc:
        return _refuse(str(exc))

    ok, why = P.replayability(proto, entry)
    if not ok:
        return _refuse(why)

    caller = {
        "trees": args.trees,
        "estimators": args.estimators,
        "val_fraction": args.val_fraction,
        "min_calibration_samples": args.min_calibration_samples,
        "qe_weighting": args.qe_weighting,
        "qe_min_calibration_support": args.qe_min_calibration_support,
        "em_alpha": args.em_alpha,
    }
    bad = P.conflicts(proto, entry, caller)
    # The ambient environment counts as a caller flag: LEAFEM_TREE_CRITERION exported by a shell
    # rc file changes the tree without appearing on any command line.
    ambient = {k: v for k, v in os.environ.items() if k.startswith("LEAFEM_TREE_")}
    bad += P.conflicts(proto, entry, {"env": ambient})
    if bad:
        return _refuse(
            f"caller flags disagree with arm {arm_name}'s recipe:\n"
            + "\n".join(f" - {b}" for b in bad)
            + "\n   See it in full: python scripts/protocol.py show --arm "
            + arm_name
        )

    if args.allow_no_protocol and entry.get("recipe", "recipe") != "runner_defaults":
        return _refuse(
            f"--allow-no-protocol at arm {arm_name}, whose recipe is [{entry.get('recipe')}].\n"
            f"   Dropping the recipe here is not a simplification: it runs the 60/25 split with "
            f"ordinary\n   gini trees and inverse-prevalence weighting off, which is the defect "
            f"configs/protocol.toml\n   was written to prevent (max |dAE| = 0.35 against this arm). "
            f"Name the arm you actually mean."
        )

    kwargs = P.runner_kwargs(proto, entry)
    if args.trees:
        kwargs["trees"] = list(args.trees)
    if args.estimators:
        kwargs["estimators"] = list(args.estimators)
    if args.min_calibration_samples:
        kwargs["min_calibration_samples_list"] = list(args.min_calibration_samples)
    if args.val_fraction is not None:
        kwargs["val_fraction"] = float(args.val_fraction)
    if args.qe_weighting:
        kwargs["qe_weighting_policy"] = args.qe_weighting
    if args.qe_min_calibration_support is not None:
        kwargs["qe_min_calibration_support"] = int(args.qe_min_calibration_support)
    if args.em_alpha is not None:
        kwargs["em_alpha"] = float(args.em_alpha)
    if args.allow_no_protocol and not args.arm:
        # Explicitly opted out, and the arm was not named: the defaults are the whole story.
        kwargs = {k: v for k, v in kwargs.items() if k in ("trees", "estimators",
                                                           "min_calibration_samples_list")}

    env = P.arm_env(proto, entry) if not args.allow_no_protocol else {}
    print(f"   arm {arm_name}  ({entry.get('registry', '?')} registry, quapy "
          f"{entry.get('quapy_version', '?')}, recipe [{entry.get('recipe', 'recipe')}])")
    if entry.get("recipe") == "runner_defaults" and not args.allow_no_protocol:
        # Frozen arms are legitimate, but saying so out loud once per run beats a reader
        # discovering later that a golden set was built on 60/25 splits.
        print("   this arm ran with NO recipe flags, so the ladder reproduces the runner's "
              "defaults\n   (60/25, trees qeb qcqb, min-cal 1 5, no QE weighting, ordinary gini).  "
              "Arms under\n   results/raw/ are recipe [val40] and are not reproducible this way.")
    shown = " ".join(
        f"--{k.replace('_', '-')} {kwargs[k]}"
        for k in ("trees", "min_calibration_samples_list", "val_fraction",
                  "qe_weighting_policy", "qe_min_calibration_support", "em_alpha")
        if kwargs.get(k) is not None) or "(runner defaults)"
    print(f"   recipe: {shown}")
    for k, v in env.items():
        if os.environ.get(k) != v:
            print(f"   setting {k}={v} for this run and every worker")
            os.environ[k] = v
    return entry, kwargs, env


def _source_of_truth(raw_dir: Path) -> tuple[str, str]:
    """How to name the directory the golden rows were cut from, in a committed file.

    Returns (description, regenerate-argument).  The header of tests/golden/L1_golden_units.csv is
    read by people who do not have this machine's filesystem: a directory inside this checkout is
    therefore named from the root of the checkout, and anything else — the source study's own
    results/raw, which is what the published L1 anchor is — by its name plus what it is.  A real
    path here would carry one reader's layout and resolve for nobody, which is the whole reason the
    anchor is identified by name in configs/protocol.toml as well.
    """
    try:
        rel = str(raw_dir.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return (f"{raw_dir.name} — a results directory of the source study, not redistributed "
                "here (see the arm_dir entries of configs/protocol.toml)",
                f"<path to the source study's {raw_dir.name}/>")
    return f"{rel} (this repository)", rel


def cmd_golden(args) -> int:
    from leafem.provenance import env_hash, git_sha

    raw_dir = Path(args.raw_dir)
    print(f"canonical raw dir: {raw_dir}")
    resolved = _protocol_for_golden(raw_dir, args)
    if isinstance(resolved, int):
        return resolved
    entry, kwargs, env = resolved
    units = manifest_lines_from_raw(raw_dir, args.n, seed_filter=args.seeds)
    if args.units:
        units = list(args.units)
    print(f"selected {len(units)} units: {units[:3]} ...")

    # functools.partial, not a closure: pool.map must be able to pickle the callable
    from functools import partial

    work = partial(_run_unit_worker, **kwargs)
    if args.jobs > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            row_blocks = list(pool.map(work, units))
    else:
        row_blocks = [work(u) for u in units]

    rows = [r for block in row_blocks for r in block]
    mine = pd.DataFrame(rows)
    theirs = load_raw(raw_dir)

    key = JOIN_KEY
    gold = mine.merge(theirs[key + VALUE_COLS], on=key, how="left", suffixes=("", "_up"))
    missing = int(gold[f"AE_up"].isna().sum()) if "AE_up" in gold else -1
    rep = compare(mine, theirs)
    _print_report("L1 golden units", rep)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    source_note, source_arg = _source_of_truth(raw_dir)
    header = (
        f"# L1 golden rows.  DO NOT HAND-EDIT -- regenerate with scripts/ladder.py golden --write.\n"
        f"# source of truth: {source_note}\n"
        f"# units: {len(units)}   rows: {len(mine)}   joined: {rep['n_joined']}   "
        f"rows without an upstream twin: {missing}\n"
        f"# tolerance policy: exact on n_leaves_retained/prevalence strings, "
        f"atol={args.atol} on AE/RAE/NKLD, per-estimator overrides "
        f"{ESTIMATOR_ATOL} (measured against the ported code's own output)\n"
        f"# protocol: arm={entry['name']} recipe=[{entry.get('recipe')}] "
        f"quapy={entry.get('quapy_version','?')} "
        + " ".join(f"{k}={v}" for k, v in sorted(kwargs.items())
                   if k in ("val_fraction", "min_calibration_samples_list", "qe_weighting_policy",
                            "qe_min_calibration_support", "em_alpha"))
        + f" env={{{', '.join(f'{k}={v}' for k, v in sorted(env.items()))}}}\n"
        f"#   (configs/protocol.toml; print it: python scripts/protocol.py show --arm {entry['name']})\n"
        f"# engine: {'working tree (last run)' if hasattr(_engine_state_probe(), '_build_qe_tree_global') else 'committed blob'}\n"
        f"# git_sha={git_sha()}  env_hash={env_hash()}\n"
        f"# regenerate: python scripts/ladder.py golden --raw-dir {source_arg} "
        f"--n {args.n} --arm {entry['name']}{_flag_summary(args)} --write\n"
    )
    if args.write:
        text = header + mine.to_csv(index=False)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out} ({len(mine)} rows)")
    report_path = out.with_suffix(".report.json")
    report_path.write_text(
        json.dumps({"units": units, "report": rep}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {report_path}")
    return _verdict(rep, args)


def cmd_mini(args) -> int:
    """L2: one dataset × seeds × ratios × restricted distributions, one or both runners."""
    from leafem.config import (
        DATASET_INDEX,
        TEST_DISTRIBUTIONS,
        TRAINING_DISTRIBUTIONS,
        TRAIN_TEST_RATIOS,
    )

    raw_dir = Path(args.raw_dir)
    n_classes = int(DATASET_INDEX.loc[args.dataset, "classes"])
    units = []
    for seed in args.seeds:
        for dt_i in args.ratios:
            for tr_i in args.train_idx:
                for te_i in args.test_idx:
                    units.append(f"{args.dataset},{seed},{dt_i},{tr_i},{te_i}")
    print(f"L2 mini-grid: {len(units)} units on {args.dataset} "
          f"(n_classes={n_classes}) vs {raw_dir.name}")

    # functools.partial, not a closure: pool.map has to be able to pickle the callable
    from functools import partial

    work = partial(
        _run_unit_worker,
        trees=getattr(args, "trees", None),
        estimators=getattr(args, "estimators", None),
    )
    if args.jobs > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            blocks = list(pool.map(work, units))
    else:
        blocks = [work(u) for u in units]
    mine = pd.DataFrame([r for b in blocks for r in b])
    theirs = load_raw(raw_dir)
    rep = compare(mine, theirs)
    _print_report(f"L2 mini-grid ({args.dataset})", rep)

    if args.write:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        mine.to_csv(out / "mini_single.csv", index=False)
        (out / "mini_single.report.json").write_text(
            json.dumps({"units": units, "report": rep}, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {out}/mini_single.csv")
    return _verdict(rep, args)


def cmd_mini_ensemble(args) -> int:
    """L2 for the ensemble runner: few units × the full 10-resplit ensemble."""
    from leafem.config import (
        DATASET_INDEX,
        TEST_DISTRIBUTIONS,
        TRAINING_DISTRIBUTIONS,
        TRAIN_TEST_RATIOS,
    )
    from leafem.experiment.runner_ensemble import run_single_unit as run_ens

    raw_dir = Path(args.raw_dir)
    n_classes = int(DATASET_INDEX.loc[args.dataset, "classes"])
    units = [
        f"{args.dataset},{seed},{dt_i},{tr_i},{te_i}"
        for seed in args.seeds
        for dt_i in args.ratios
        for tr_i in args.train_idx
        for te_i in args.test_idx
    ]
    print(f"L2 ensemble mini-grid: {len(units)} units on {args.dataset} vs {raw_dir.name}")
    rows = []
    for unit in units:
        dta_name, seed_s, dt_i, tr_i, te_i = unit.split(",")
        seed = int(seed_s)
        rows.extend(
            run_ens(
                dta_name=dta_name,
                seed=seed,
                dt_ratio=TRAIN_TEST_RATIOS[int(dt_i)],
                train_distr=TRAINING_DISTRIBUTIONS[n_classes][int(tr_i)],
                test_distr=TEST_DISTRIBUTIONS[n_classes][int(te_i)],
                trees=args.trees,
                estimators=args.estimators,
                min_calibration_samples_list=args.min_calibration_samples,
                max_depth=None,
                min_samples_leaf=1,
                kde_bandwidth=0.05,
                qeb_max_features=None,
                qeb_max_thresholds=None,
                load_from_disk=True,
                em_alpha=args.em_alpha,
                hdx_bins=300,
                hdx_grid_size=1001,
                verbose=False,
                n_ensemble_splits=args.n_ensemble_splits,
                ensemble_val_fraction=0.25,
            )
        )
    mine = pd.DataFrame(rows)
    theirs = load_raw(raw_dir)
    rep = compare(mine, theirs)
    _print_report(f"L2 ensemble mini-grid ({args.dataset})", rep)
    if args.write:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        mine.to_csv(out / "mini_ensemble.csv", index=False)
        (out / "mini_ensemble.report.json").write_text(
            json.dumps({"units": units, "report": rep}, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {out}/mini_ensemble.csv")
    return _verdict(rep, args, "Additionally, raw_ensemble covers only ~9.9% of the design "
                              "(E-06), so its units are a subset chosen by which SLURM tasks "
                              "happened to succeed.")


def _verdict(rep: dict, args, why_informational: str = "") -> int:
    """0 if the rung passes, 1 if it fails — unless the rung is informational.

    A rung is informational when its *anchor* cannot be regenerated by any code state that
    has ever existed in the repository, so a mismatch carries no signal about this port.
    That is the case for the ensemble branch: `new_experiment/run_tree_matrix_ensemble.py` is
    untracked (`??` in upstream's `git status`) and has no history at all, so there is no
    revision whose behaviour `raw_ensemble` could be the output of — and the directory itself
    covers ~9.9% of the design (errata **E-04**, **E-06**).  Reporting the number and refusing
    to gate on it is the honest position; silently passing is not.
    """
    if rep["all_within_atol"]:
        return 0
    if getattr(args, "informational", False):
        print("\n== INFORMATIONAL (exit 0): recorded, not gated.")
        print("   The anchor of this rung has no reproducible code state: the ensemble runner")
        print("   has never been committed, so no revision is a candidate parent of it.")
        if why_informational:
            print("  ", why_informational)
        print("   Why: the issue register in src/leafem/fixes.py, entries E-04 and E-06.")
        return 0
    return 1


def cmd_aggregate(args) -> int:
    """L3: replay the frozen aggregation over a raw dir into a scratch output dir."""
    from leafem.aggregate import analysis as A

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    A.RESULTS_DIR = out_dir  # the documented module-global seam
    argv = ["analysis", "--raw-path", str(args.raw_dir)]
    if args.drop_lr:
        argv.append("--drop-lr")
    if args.drop_degen:
        argv.append("--drop-degen")
    if args.impute_degen:
        argv.append("--impute-degen")
    sys.argv = argv
    try:
        A.main()
    finally:
        sys.argv = sys.argv[:1]
    print(f"\naggregation replayed into {out_dir}: "
          f"{sorted(p.name for p in out_dir.glob('*.csv'))}")
    if args.reference_dir:
        return compare_aggregates(out_dir, Path(args.reference_dir))
    return 0


def compare_aggregates(replay_dir: Path, reference_dir: Path) -> int:
    """Diff replayed pivots/summaries against a published artefact set."""
    ok = True
    for name in sorted(p.name for p in replay_dir.glob("*.csv")):
        ref = reference_dir / name
        if not ref.is_file():
            print(f"{name:<28} MISSING in reference {reference_dir}")
            ok = False
            continue
        a = pd.read_csv(replay_dir / name)
        b = pd.read_csv(ref)
        if a.shape != b.shape:
            print(f"{name:<28} shape {a.shape} != reference {b.shape}")
            ok = False
            continue
        if a.columns.tolist() != b.columns.tolist():
            print(f"{name:<28} columns differ")
            ok = False
            continue
        num = a.select_dtypes(include=[np.number])
        if num.shape[1]:
            d = (num.to_numpy(float) - b[num.columns].to_numpy(float))
            with np.errstate(invalid="ignore"):
                mad = float(np.nanmax(np.abs(d)))
            nan_ok = bool((np.isnan(num.to_numpy(float)) == np.isnan(b[num.columns].to_numpy(float))).all())
        else:
            mad, nan_ok = 0.0, True
        text_cols = [c for c in a.columns if c not in num.columns]
        text_ok = all((a[c].astype(str) == b[c].astype(str)).all() for c in text_cols)
        same = mad == 0.0 and nan_ok and text_ok
        ok &= same
        print(f"{name:<28} {'EXACT' if same else 'DIFFERS'}  max_abs_diff={mad:.3e} "
              f"nan_pattern_ok={nan_ok} text_ok={text_ok}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixes", default=None,
                    help="Phase-2 fix ids to enable for this run (comma list, or "
                         "'all-implemented'); default = the frozen baseline.  Refuses ids that "
                         "are registered but not implemented, so a typo cannot masquerade as a "
                         "fixed run.  Goes to LEAFEM_FIXES for every worker.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("golden", help="L1: golden units from the canonical raw dir")
    g.add_argument("--raw-dir", required=True)
    g.add_argument("--n", type=int, default=20)
    g.add_argument("--units", nargs="*", default=None)
    g.add_argument("--seeds", nargs="*", type=int, default=None)
    g.add_argument("--jobs", type=int, default=int(os.environ.get("LEAFEM_JOBS", "4")))
    g.add_argument("--atol", type=float, default=1e-10)
    g.add_argument("--out", default=str(REPO_ROOT / "tests" / "golden" / "L1_golden_units.csv"))
    g.add_argument("--trees", nargs="*", default=None,
                   help="narrow the replay to these trees (a subset of the arm's protocol "
                        "trees; anything else is a refusal).  Default: the arm's whole set. "
                        "'lr' is never replayable — the ported tree module has no lr builder "
                        "(runner_matrix.py:461-466).")
    g.add_argument("--estimators", nargs="*", default=None)
    g.add_argument("--protocol", default=str(REPO_ROOT / "configs" / "protocol.toml"),
                   help="the estimator recipe (flags + environment) the arm ran with.  Required: "
                        "there is no default recipe, because the runner's own defaults are not "
                        "what the arms in results/raw/ used.  Missing file = refusal, exit 2.")
    g.add_argument("--arm", default=None,
                   help="which protocol arm --raw-dir is.  Default: inferred from the directory "
                        "name; if the protocol does not know that name, this run refuses.")
    g.add_argument("--allow-no-protocol", action="store_true",
                   help="deliberately reproduce the runner's defaults instead of an arm's recipe. "
                        "Valid only for arms whose recipe IS the defaults (the frozen upstream "
                        "dirs); for anything under results/raw/ it reproduces a different "
                        "experiment — see configs/protocol.toml's header for the measured damage.")
    # Recipe flags.  Every one of them is checked against the arm's protocol and a disagreement
    # is a refusal, not an override: their purpose is to run the arm's recipe explicitly, or to
    # let a probe say so, not to substitute a different one.
    g.add_argument("--val-fraction", type=float, default=None)
    g.add_argument("--min-calibration-samples", nargs="*", type=int, default=None)
    g.add_argument("--qe-weighting", default=None)
    g.add_argument("--qe-min-calibration-support", type=int, default=None)
    g.add_argument("--em-alpha", type=float, default=None)
    g.add_argument("--write", action="store_true")
    g.set_defaults(func=cmd_golden)

    for name, fn, ens in (("mini", cmd_mini, False), ("mini-ensemble", cmd_mini_ensemble, True)):
        m = sub.add_parser(name, help=f"L2 {name} grid vs canonical raw dir")
        m.add_argument("--raw-dir", required=True)
        m.add_argument("--dataset", default="breast_cancer_int")
        m.add_argument("--seeds", nargs="*", type=int, default=[4711, 1337, 42])
        m.add_argument("--ratios", nargs="*", type=int, default=[0, 2])
        m.add_argument("--train-idx", nargs="*", type=int, default=[0, 1])
        m.add_argument("--test-idx", nargs="*", type=int, default=[0, 1, 2])
        m.add_argument("--jobs", type=int, default=1)
        # None means "whatever this runner's frozen defaults are" (RUNNER_DEFAULTS); the
        # ensemble parser pins them explicitly because that runner's CLI differs.
        if not ens:
            m.add_argument("--trees", nargs="*", default=None)
            m.add_argument("--estimators", nargs="*", default=None)
        m.add_argument("--out-dir", default=str(REPO_ROOT / "results" / "ladder" / "L2"))
        m.add_argument("--write", action="store_true")
        m.add_argument("--informational", action="store_true",
                       help="report the comparison without gating on it (for anchors whose "
                            "code state cannot be reproduced at all — see _verdict)")
        if ens:
            m.add_argument("--trees", nargs="*", default=["gini", "qeb", "qcqb", "lr"])
            m.add_argument(
                "--estimators",
                nargs="*",
                default=["leaf_em", "pacc", "acc", "sld", "hdx", "kdey", "platt_sld", "lr_platt_sld"],
            )
            m.add_argument("--min-calibration-samples", nargs="*", type=int, default=[1, 5])
            m.add_argument("--em-alpha", type=float, default=0.0)
            m.add_argument("--n-ensemble-splits", type=int, default=10)
        m.set_defaults(func=fn)

    a = sub.add_parser("aggregate", help="L3: replay the frozen aggregation")
    a.add_argument("--raw-dir", required=True)
    a.add_argument("--out-dir", default=str(REPO_ROOT / "results" / "ladder" / "L3"))
    a.add_argument("--reference-dir", default=None)
    a.add_argument("--drop-lr", action="store_true")
    a.add_argument("--drop-degen", action="store_true")
    a.add_argument("--impute-degen", action="store_true")
    a.set_defaults(func=cmd_aggregate)

    args = ap.parse_args()

    if args.fixes is not None:
        # Set in the parent so forked/spawned workers inherit it, and validate here rather
        # than 40 units later inside a SLURM job.
        os.environ["LEAFEM_FIXES"] = args.fixes
        sys.path.insert(0, str(REPO_ROOT / "src"))
        from leafem import fixes as _fx
        _fx.selection()
        print(f"fixes: {_fx.label()}  (numbers-changing: "
              f"{', '.join(_fx.numbers_changing()) or 'none'})")

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
