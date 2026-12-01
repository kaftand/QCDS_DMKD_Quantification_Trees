"""Reproducibility artefacts: environment hash, data checksums, run manifests.

Phase-1 exit criteria (plan §2) require an archived lockfile + env hash + data
checksums, and plan §4 decision 3 requires every result row to be attributable.  Frozen
rows cannot carry new columns (that would change the schema the published pivots were
built from), so the attribution goes into a **sidecar** ``run_manifest.json`` written
next to the CSVs of every run started from this repo.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata as im
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]

#: The packages whose compiled behaviour can move a float (E-01 tolerance policy).
NUMERICS = [
    "numpy",
    "scipy",
    "scikit-learn",
    "pandas",
    "quapy",
    "abstention",
    "statsmodels",
    "joblib",
]


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def package_versions(names=NUMERICS) -> dict[str, str]:
    out = {}
    for name in names:
        try:
            out[name] = im.version(name)
        except im.PackageNotFoundError:
            out[name] = "absent"
    return out


def env_hash() -> str:
    """Stable digest of interpreter + numeric stack + the resolved lock file."""
    parts = [
        f"python={platform.python_version()}",
        f"implementation={platform.python_implementation()}",
        f"machine={platform.machine()}",
    ]
    for name, ver in sorted(package_versions().items()):
        parts.append(f"{name}=={ver}")
    lock = REPO_ROOT / "uv.lock"
    if lock.is_file():
        parts.append(f"uv.lock={sha256_file(lock)}")
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def env_report() -> dict:
    lock = REPO_ROOT / "uv.lock"
    return {
        "python": platform.python_version(),
        "executable": sys.executable,
        "platform": platform.platform(),
        "packages": package_versions(),
        "uv_lock_sha256": sha256_file(lock) if lock.is_file() else None,
        "env_hash": env_hash(),
    }


def git_sha(path: Path | None = None) -> str | None:
    cwd = str(path or REPO_ROOT)
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=20
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    sha = out.stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True, timeout=60
    )
    if dirty.returncode == 0 and dirty.stdout.strip():
        sha += "-dirty"
    return sha


def data_checksums(data_dir: str | Path | None = None) -> dict[str, str]:
    """sha256 of every ``dta.pkl`` (the data contract of plan R-STEP-3)."""
    data_dir = Path(data_dir) if data_dir else REPO_ROOT / "data"
    out: dict[str, str] = {}
    for pkl in sorted(data_dir.glob("*/dta.pkl")):
        out[pkl.parent.name] = sha256_file(pkl)
    index = data_dir / "data_index.csv"
    if index.is_file():
        out["__data_index__"] = sha256_file(index)
    return out


def write_data_checksums(out_path: Path | None = None, data_dir: Path | None = None) -> Path:
    out_path = out_path or REPO_ROOT / "results" / "data_checksums.sha256"
    sums = data_checksums(data_dir)
    lines = [f"# {len(sums)} entries, generated {datetime.now(timezone.utc).isoformat()}"]
    lines += [f"{v}  {k}" for k, v in sorted(sums.items())]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def check_data_checksums(manifest: Path | None = None, data_dir: Path | None = None) -> dict:
    manifest = manifest or REPO_ROOT / "results" / "data_checksums.sha256"
    recorded = {}
    for line in manifest.read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        digest, name = line.split(None, 1)
        recorded[name.strip()] = digest
    current = data_checksums(data_dir)
    missing = sorted(set(recorded) - set(current))
    extra = sorted(set(current) - set(recorded))
    mismatch = sorted(k for k in set(recorded) & set(current) if recorded[k] != current[k])
    return {
        "n_recorded": len(recorded),
        "n_present": len(current),
        "missing": missing,
        "extra": extra,
        "mismatch": mismatch,
        "ok": not (missing or mismatch),
    }


THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


def thread_state() -> dict:
    """E-05: how many BLAS/OpenMP threads this process was told to use.

    Not academic: the distance between our digits and the source study's *equals* the measured
    thread spread of our own code, per estimator, because its launcher asked for 2 cpus/task
    and set no thread variables while a reproduction run pins one (``OMP_NUM_THREADS=1
    OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1``).  A results directory that does not say which
    it was cannot be compared to anything.
    """
    state = {v.lower(): os.environ.get(v) for v in THREAD_VARS}
    state["slurm_cpus_per_task"] = os.environ.get("SLURM_CPUS_PER_TASK")
    state["pinned_vars"] = sorted(v for v in THREAD_VARS if os.environ.get(v) is not None)
    state["unpinned"] = not state["pinned_vars"]
    # `unpinned` alone is not enough: setting OMP_NUM_THREADS and leaving OPENBLAS to default is
    # the situation that produced E-05, and it reads as "pinned" to anyone checking one name.
    state["fully_pinned"] = all(os.environ.get(v) is not None for v in THREAD_VARS)
    return state


def array_state(argv: list[str] | None = None) -> dict:
    """E-06 / P0-01: was this task's slice of the array well-formed?

    The published grids were launched as `--array=0-399 --n-tasks 399` (units computed twice,
    one task short ⇒ 314 duplicated units) and `--array=0-3999 --n-tasks 30000` against a
    125,400-unit design (⇒ ~9.9% ever ran).  Neither is visible from the CSVs.  This records the
    shape, and says in words when the numbers disagree.
    """
    argv = list(argv or [])
    n_tasks = None
    if "--n-tasks" in argv:
        try:
            n_tasks = int(argv[argv.index("--n-tasks") + 1])
        except (ValueError, IndexError):
            n_tasks = None
    hi = os.environ.get("SLURM_ARRAY_TASK_MAX")
    out = {
        "array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
        "array_task_max": hi,
        "n_tasks_arg": n_tasks,
    }
    if hi is not None and n_tasks is not None:
        span = int(hi) + 1
        out["array_vs_n_tasks"] = ("match" if span == n_tasks
                                   else "overlap-or-gap" if span > n_tasks
                                   else "incomplete-array")
        out["coverage_of_design"] = round(min(span, n_tasks) / max(span, n_tasks), 4)
        if out["array_vs_n_tasks"] != "match":
            out["warning"] = ("array span and --n-tasks disagree: units are duplicated "
                              "(span larger) or never run (span smaller). See errata P0-01/E-06.")
    return out


def _fix_label() -> str:
    """The Phase-2 fix selection, imported lazily so provenance stays usable without it."""
    try:
        from leafem.fixes import label
        return label()
    except Exception:                                  # pragma: no cover - defensive
        return "unknown"


def run_manifest(
    raw_dir: str | Path,
    runner: str,
    argv: list[str],
    extra: dict | None = None,
) -> dict:
    """Sidecar describing a run; written next to the CSVs it produced."""
    raw_dir = Path(raw_dir)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "runner": runner,
        "runner_version": "paper-frozen",
        # Phase 2: which issue fixes were switched on.  "none" == byte-identical to the
        # paper-frozen baseline; anything else means the numbers in these CSVs are NOT the
        # paper's and must not be compared to them; `python -m leafem.fixes` says what each
        # switch would have changed.
        "fixes": _fix_label(),
        "threads": thread_state(),          # E-05
        "array": array_state(argv),         # E-06 / P0-01
        "git_sha": git_sha(),
        "env_hash": env_hash(),
        "argv": list(argv),
        "raw_dir": str(raw_dir),
        "n_csv": len(list(raw_dir.glob("*.csv"))),
        "data_dir": os.environ.get("LEAFEM_DATA_PATH", str(REPO_ROOT / "data")),
    }
    if extra:
        manifest.update(extra)
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def float_repr_policy() -> str:
    """How raw CSVs encode floats: ``repr()`` of the float64 (pandas default) for
    AE/RAE/NKLD, and ``%.6f`` for the prevalence vectors.  Documented so the L1/L2
    tolerance ladder knows exactly which columns can be compared exactly."""
    return "AE/RAE/NKLD: full float64 repr; true/pred_prevalence: '%.6f' joined by ';'"


def allclose_report(a: np.ndarray, b: np.ndarray, atol: float = 1e-12) -> dict:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    with np.errstate(invalid="ignore"):
        diff = np.abs(a - b)
    both_nan = np.isnan(a) & np.isnan(b)
    finite = ~np.isnan(diff)
    return {
        "n": int(a.size),
        "n_nan_pairwise_equal": int(both_nan.sum()),
        "n_nan_mismatch": int((np.isnan(a) ^ np.isnan(b)).sum()),
        "max_abs_diff": float(np.nanmax(diff)) if finite.any() else 0.0,
        "allclose": bool(np.allclose(a, b, atol=atol, rtol=0.0, equal_nan=True)),
    }
