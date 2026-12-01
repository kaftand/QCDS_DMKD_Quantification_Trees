"""Per-issue fix switches — the mechanism that lets Phase 2 land without losing Phase 1.

Phase 1 ended at tag ``paper-frozen``: a suite that asserts the *buggy* behaviour, because
that is what produced the paper's tables.  Phase 2 changes that behaviour, and the plan's rule
is one PR per issue ID with a regression test that fails before the fix.  Both requirements
coexist only if the fixes are addressable individually:

    LEAFEM_FIXES=none            default: byte-identical to paper-frozen  (what CI runs)
    LEAFEM_FIXES=all-implemented every fix this checkout implements
    LEAFEM_FIXES=A-01,D-02       one PR's worth, so its number-diff can be attributed to it

Three properties this module enforces, because the failure modes are quiet and expensive:

* **Unknown or unimplemented ids raise.**  ``LEAFEM_FIXES=A‐01`` or ``--fixes A-02`` before
  A-02 exists would otherwise run a *frozen* job while looking like a fixed one, and the diff
  would then be attributed to nothing.
* **The selection is recorded.**  :func:`label` goes into every run sidecar
  (``leafem.provenance.run_manifest``) and into ladder reports, so a table can always be
  traced to the switches that produced it.
* **Fixes default to off, and say so.**  :func:`describe` lists each issue with its status, so
  ``python -m leafem.fixes`` is the answer to "is this number frozen or fixed?".

Statuses: ``planned`` (registered, no code), ``implemented`` (code present, off by default),
``rejected`` (decided not to fix — the reasoning is in the entry's own title, and asking to
enable one is an error, not a no-op).
"""

from __future__ import annotations

import contextlib
import os
import sys
from typing import Iterable

ENV_VAR = "LEAFEM_FIXES"

# id → what it is, which wave owns it, whether published numbers move, and the test that
# freezes the old behaviour (and, once implemented, pins both sides).  A `test` naming a file
# that is not in this tree is a test still to be written, not a reference to a lost one.
REGISTRY: dict[str, dict] = {
    # ---- W1 infra-only: no number may move -------------------------------------------------
    "M-01": dict(title="dead weights in the matrix runner: _FittedHDXEstimator, _FittedACCEstimator, the second (dynamic) prune per unit, and the inert --hdx-bins/--hdx-grid-size flags",
                 wave="W1", numbers_change=False, status="implemented",
test="tests/unit/test_runner_dead_weights.py"),
    "M-02": dict(title="print(self.n_leaves_) inside QEB/QCQB fit (fixed: both prints; the "
                       "duplicate upstream imports are left alone — they cost nothing and "
                       "removing them would widen the port diff)",
                 wave="W1", numbers_change=False, status="implemented",
                 test="tests/unit/test_engine_hygiene.py"),
    "M-03": dict(title="CWD-relative artefact paths (manifest.txt, quantifier_index.csv, plotting side effects) - REJECTED: the call sites are in files the port does not carry, and the shipped tree is enforced by tests/unit/test_paths_are_explicit.py instead",
                 wave="W1", numbers_change=False, status="rejected",
test="tests/unit/test_paths_are_explicit.py"),
    "P1-02": dict(title="results written only at task end (fixed: an incremental .partial sink + a SIGTERM flush, so a cancel loses at most flush_every units)",
                 wave="W1", numbers_change=False, status="implemented",
test="tests/unit/test_resilience.py"),
    "P1-03": dict(title="one exception in a unit aborts the whole task loop (fixed: the unit is skipped and recorded in a .failures.json sidecar)",
                 wave="W1", numbers_change=False, status="implemented",
test="tests/unit/test_resilience.py"),
    "E-05": dict(title="thread count now recorded in run_manifest.json (thread_state), written by the runner itself through the write_provenance seam",
                 wave="W1", numbers_change=False, status="implemented",
test="tests/unit/test_provenance_sidecar.py"),
    "E-06": dict(title="array shape vs --n-tasks recorded per run (array_state), with an explicit overlap-or-incomplete verdict",
                 wave="W1", numbers_change=False, status="implemented",
test="tests/unit/test_provenance_sidecar.py::TestE05E06RecordTheRunShape.test_array_state_catches_both_published_misuses"),
    # ---- Experimental tree constructions (off by default; explicitly labelled in every row) ---
    "W-01": dict(title="inverse observed-training-prevalence weighting of QEB/CQB split-objective FP/FN mass; raw structural support, calibration pruning, transfer matrices and quantifiers remain unweighted",
                      wave="experiment", numbers_change=True, status="implemented",
                      opt_in_frozen_rewrite=True,
                      test="tests/unit/test_qe_prevalence_weighting.py"),
    "W-02": dict(title="fit-time calibration-admissible QEB/CQB splits (leafem.trees.qe_criterion): a candidate whose child would hold fewer than the floor's calibration rows is credited zero gain, so the search retargets instead of building a tree the pruner collapses. Clean module, not a frozen rewrite: min_calibration_support=0 reproduces the frozen builder bit-exactly",
                      wave="experiment", numbers_change=True, status="implemented",
                      test="tests/unit/test_qe_calibration_admissible_splits.py"),
    # ---- W2 metric & harness correctness: aggregation inputs change -----------------------
    "A-01": dict(title="NKLD mixes bits and nats (exp of a log2 divergence); not comparable "
                       "with quapy/literature NKLD",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_metrics_contract.py::test_tm1_nkld_is_bits_over_exp"),
    "A-08": dict(title="ae() sums over classes instead of averaging: the AE column is K times "
                       "quapy's, and RAE in the same table normalises differently",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_metrics_contract.py"),
    "A-02": dict(title="--impute-degen recomputes AE but leaves RAE/NKLD stale, producing mixed "
                       "pivot cells",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_aggregate_impute_degen.py"),
    "A-03": dict(title="rankdata row goes all-NaN on one hole; NaN Friedman p prints 'fail to "
                       "reject'; k=2 raises",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_stats_contract.py"),
    "A-04": dict(title="literal nan cells into LaTeX tables; label normalisation uniqueness "
                       "unchecked",
                 wave="W2", numbers_change=False, status="planned",
                 test="tests/unit/test_latex_cells_are_rendered.py"),
    "A-05": dict(title="cat_results.csv re-ingested by the *.csv glob; dead exclusion mask; "
                      "wrong-column 'qeb' filter",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_aggregate_inputs.py"),
    "P1-04": dict(title="per-estimator exceptions are swallowed inside the unit loop: a column "
                 "can lose 8.2% of its cells (hdx, 10,285 units of the full re-run) with exit 0",
                 wave="W2", numbers_change=False, status="planned",
                 test="tests/unit/test_infeasible_unit_isolation.py"),
    "E-07": dict(title="the launcher overwrites the runner's provenance sidecar: one file per "
                "directory for 1,000 tasks, with the launcher's argv, so n_tasks_arg is null",
                wave="W2", numbers_change=False, status="planned",
                test="tests/unit/test_provenance_sidecar.py::TestE05E06RecordTheRunShape"),
    "P0-01": dict(title="sharding: array range vs --n-tasks mismatch duplicated units in the "
                        "single runner and covered ~13% in the ensemble one",
                  wave="W2", numbers_change=True, status="planned",
                  test="tests/unit/test_sharding.py"),
    "D-02": dict(title="synthetic_draw truncates the test side silently while raising on the "
                      "train side",
                 wave="W2", numbers_change=True, status="planned",
                 test="tests/unit/test_data_contracts.py::test_test_side_silently_drops_the_rare_class"),
    # ---- W3 solver / pruner semantics: per-unit rows change -------------------------------
    "S-01": dict(title="EM solver reports converged=True after break, so the warning always "
                      "prints",
                 wave="W3", numbers_change=False, status="planned",
                 test="tests/unit/test_solver_contract.py"),
    "S-02": dict(title="test instances in val-unseen leaves are silently dropped from N",
                 wave="W3", numbers_change=True, status="planned",
                 test="tests/unit/test_solver_contract.py::test_ts4_unseen_leaves"),
    "S-03": dict(title="out-of-range labels silently dropped -> uniform transfer matrix, "
                      "classes_=[None] without y_train",
                 wave="W3", numbers_change=True, status="planned",
                 test="tests/unit/test_pruning_invariants.py::test_tp3"),
    "D-01": dict(title="get_xy assumes labels are exactly 0..K-1",
                 wave="W3", numbers_change=True, status="planned",
                 test="tests/unit/test_pruning_invariants.py"),
    "C-01": dict(title="ConditionNumberTree: parent condition number computed and never "
                       "compared; transfer matrix falls back to round-robin on a real val split",
                 wave="W3", numbers_change=False, status="planned",
                 test="tests/unit/test_tree_contracts.py::TestTT2ConditionNumberTreeIsFrozen"),
    "C-02": dict(title="two QE-tree builders; the paper-named global one is never called",
                 wave="W3", numbers_change=True, status="planned",
                 test="tests/unit/test_pruning_invariants.py"),
}

_selection: set[str] | None = None    # explicit override (tests); otherwise ENV_VAR


def _parse(value: str) -> set[str]:
    value = value.strip()
    if value in ("", "none", "off", "0", "frozen"):
        return set()
    if value in ("all", "all-implemented"):
        return {k for k, v in REGISTRY.items() if v["status"] == "implemented"}
    ids = {t.strip() for t in value.replace(";", ",").split(",") if t.strip()}
    for fid in sorted(ids):
        if fid not in REGISTRY:
            raise SystemExit(
                f"{ENV_VAR}: unknown issue id {fid!r}.  Known ids: "
                f"{', '.join(sorted(REGISTRY))}."
            )
        if REGISTRY[fid]["status"] == "planned":
            raise SystemExit(
                f"{ENV_VAR}: {fid} ({REGISTRY[fid]['title'][:60]}…) is registered but not "
                f"implemented in this checkout.  Enabling it would run the frozen code under a "
                f"fixed label — implement it first."
            )
        if REGISTRY[fid]["status"] == "rejected":
            raise SystemExit(
                f"{ENV_VAR}: {fid} was deliberately not fixed; the reason is in its title: "
                f"{REGISTRY[fid]['title'][:120]}"
            )
    return ids


def selection() -> set[str]:
    """The ids currently switched on."""
    global _selection
    if _selection is None:
        _selection = _parse(os.environ.get(ENV_VAR, "none"))
    return _selection


def enabled(fid: str) -> bool:
    """True if issue ``fid``'s fix is active.  Call this at the fix site."""
    if fid not in REGISTRY:
        raise KeyError(f"{fid} is not a registered issue id (fixes.REGISTRY)")
    return REGISTRY[fid]["status"] == "implemented" and fid in selection()


def label() -> str:
    """String for run sidecars and ladder reports.  'none' means paper-frozen behaviour."""
    sel = sorted(selection())
    return "none" if not sel else ",".join(sel)


@contextlib.contextmanager
def active(ids: Iterable[str] | None):
    """Temporarily force a selection (for the two-sided regression tests)."""
    global _selection
    prev_env = os.environ.get(ENV_VAR)
    prev = _selection
    id_list = [] if ids is None else list(ids)
    os.environ[ENV_VAR] = ",".join(id_list) if id_list else "none"
    _selection = None
    try:
        if id_list:
            _parse(os.environ[ENV_VAR])      # fail before running anything wrong
        yield
    finally:
        _selection = prev
        if prev_env is None:
            os.environ.pop(ENV_VAR, None)
        else:
            os.environ[ENV_VAR] = prev_env


def numbers_changing(selection_ids: Iterable[str] | None = None) -> list[str]:
    return sorted(i for i in (selection_ids if selection_ids is not None else selection())
                  if REGISTRY[i]["numbers_change"])


def describe() -> str:
    lines = [f"{ENV_VAR}={label()}",
             f"{'id':<7} {'wave':<5} {'status':<12} {'numbers':<8} title"]
    for fid in sorted(REGISTRY, key=lambda k: (REGISTRY[k]["wave"], k)):
        v = REGISTRY[fid]
        flag = "on" if fid in selection() else "-"
        lines.append(f"{fid:<7} {v['wave']:<5} {v['status']:<12} "
                     f"{('yes' if v['numbers_change'] else 'no'):<8} {flag} {v['title'][:78]}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(describe())
    sys.exit(0)
