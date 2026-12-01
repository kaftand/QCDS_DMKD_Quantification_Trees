"""Port the source study's modules into this repo, verbatim + declared rewrites.

Phase 1 freezes *semantics*, so the port must be reviewable as a diff: every file is
copied from the source study and only the rewrites listed in ``REWRITES`` below are applied
(line-level string replacements, each with a reason), and each rewrite is recorded with the
sha256 of its anchor in ``src/leafem/PORT_MANIFEST.json``.  Re-applying this table to the
source study's sources and asserting the result equals the ported file is the parity check
that catches an undocumented edit; it needs the study's own files
(https://github.com/tobiasschumacher/quantification_paper), so it runs in the working
repository and not from this deposit.

    python scripts/port_engine.py [--upstream PATH] [--check]

``--check`` verifies parity without writing.  Both modes need ``--upstream``: the source
study's checkout, which this deposit does not and cannot redistribute.  Where a rule below
matches upstream's own hard-coded checkout path, the rule quotes it as ``{upstream_root}``
and this script substitutes the root you passed — so the rules, and everything shipped from
them, carry no machine's filesystem layout.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_UPSTREAM = REPO_ROOT.parent / "quantification_paper"

#: The source study's public location.  Named where a rule needs to say which study it is about;
#: a checkout path would name a machine instead, and resolve for nobody who reads it elsewhere.
UPSTREAM_REPO = "https://github.com/tobiasschumacher/quantification_paper"

#: Upstream's own runners hard-code the absolute path of the checkout they were run from — the
#: machine-specific literals issue M-03 is about, and one of the reasons this port exists.  Those
#: literals are part of the text the rules below must match exactly, so a rule quotes the root as
#: this token instead of a path, and ``apply_rewrites`` expands it from ``--upstream`` before
#: matching or hashing an anchor.  Expanding is therefore the only place a location enters, and a
#: re-run against the same checkout reproduces the shipped files and their anchor hashes.
UPSTREAM_ROOT_TOKEN = "{upstream_root}"

HEADER = """\
# -- frozen port -------------------------------------------------------------------
# Ported from upstream `{src}` of `quantification_paper` (read-only source tree) for
# this reproduction's `paper-frozen` baseline.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: {origin}
# Upstream sha256: {sha_in}
# Ported   sha256: {sha_out}
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
"""

# --------------------------------------------------------------------------------------
# Source policy (R-STEP-0, revised after the ladder disagreed with the first version).
#
# Upstream exists in three states, and they are not interchangeable:
#
#   1. the WORKING TREE  -- what the authors last ran.  `impl/tree_variants.py` (mtime
#      2026-06-13 02:28) and `run_tree_matrix.py` (mtime 02:31) are both modified relative
#      to HEAD; `results/raw` was written at 06:45 the same morning.
#   2. HEAD at port time -- the source study's commit of 2026-06-13 00:50, titled
#      "found another bug with qtree".
#   3. the study's commit of 2026-05-29, titled "bump val percent" -- the commit in force when
#      `results/raw_2026-06-05` of the source study, the directory the published tables are
#      built from, ran.
#
# Port from **the working tree**: it is the only state with a closed loop, i.e. the only
# one whose own output is reproduced bit-exactly (552 rows of `results/raw`, every column
# exact except quapy's `kdey`, whose bandwidth search moved between quapy builds).  The committed blob of the
# QE-tree builder is ported next to it as `_frozen/tree_variants_committed.py`, because
# the two disagree *by design* and tests/unit/test_pruning_invariants.py pins the frontier
# of both -- a silent engine swap is the single most dangerous drift this repo can have.
#
# Why not from the 2026-05-29 revision, the one contemporaneous with the paper's data: that runner
# cannot emit the rows the paper contains.  It has zero occurrences of pacc/PACC, sld_ts
# and platt, while raw_2026-06-05 is full of them; those estimators first appear in the
# NEXT commit in the study's history, five days after the run.  The paper's per-unit rows therefore came
# from an uncommitted working-tree state that no longer exists (see the origin field
# 2, errata E-04).  `--rev <revision>` materialises such a state for comparison; nothing in the
# reproduction depends on it.
# --------------------------------------------------------------------------------------
HEAD_VARIANT: tuple[str, str] = (
    "new_experiment/impl/tree_variants.py",
    "_frozen/tree_variants_committed.py",
)


def git(upstream: Path, *argv: str) -> bytes | None:
    """Read-only git query.  --no-optional-locks: never write upstream's index."""
    import subprocess

    proc = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(upstream), *argv],
        capture_output=True,
    )
    return proc.stdout if proc.returncode == 0 else None


SOURCE_REV: str | None = None


def read_upstream(upstream: Path, rel_src: str, rev: str | None = None) -> tuple[str, str]:
    """Return (text, origin) honouring the source policy above.

    ``rev`` is the escape hatch: port every tracked file as of that revision instead
    (used to inspect state 3, never for the frozen baseline).
    """
    rev = rev or SOURCE_REV
    if rev:
        blob = git(upstream, "show", f"{rev}:{rel_src}")
        if blob is None:
            raise KeyError(f"{rel_src} not present at {rev}")
        return blob.decode("utf-8"), f"git:{rev} (explicit --rev)"
    path = upstream / rel_src
    if not path.is_file():
        blob = git(upstream, "show", f"HEAD:{rel_src}")
        if blob is None:
            raise KeyError(f"{rel_src}: absent from both the working tree and HEAD")
        return blob.decode("utf-8"), "git:HEAD (no working-tree copy)"
    text = path.read_text(encoding="utf-8")
    origin = "worktree (untracked" if not is_tracked(upstream, rel_src) else "worktree (modified vs HEAD"
    sha_wt = sha256_of(text)
    blob = git(upstream, "show", f"HEAD:{rel_src}") if is_tracked(upstream, rel_src) else None
    if blob is not None and sha256_of(blob.decode("utf-8")) == sha_wt:
        origin = "worktree (== HEAD"
    origin += f", mtime {mtime_of(path)})"
    return text, origin


def mtime_of(path: Path) -> str:
    import datetime

    try:
        return datetime.datetime.fromtimestamp(
            path.stat().st_mtime, datetime.timezone.utc
        ).isoformat(timespec="seconds")
    except OSError:
        return "unknown"


def is_tracked(upstream: Path, rel_src: str) -> bool:
    return git(upstream, "ls-files", "--error-unmatch", "--", rel_src) is not None


# --------------------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Structural drops (M-01 class of fix: dead code that cannot be reached)
# ---------------------------------------------------------------------------
# A string anchor is the right tool for a one-line edit.  Deleting a whole
# unreachable class with a string anchor means pasting ~30 lines of upstream
# into this table, which nobody reviews.  So drops are named, located by the
# parser, and *verified unused* after the cut — the verification is the point:
# a drop that left a reference behind is a crash, not a cleanup.
DROPS: dict[str, list[tuple[str, str]]] = {
    "new_experiment/run_tree_matrix.py": [
        ("_FittedACCEstimator",
         "M-01: never constructed, and would raise if it were — its quantify() calls "
         "pruned_tree.get_leaf_indices(), which the production pruner does not define (it "
         "exposes apply()).  Locked by tests/unit/test_runner_dead_weights.py"),
        ("_FittedHDXEstimator",
         "M-01: the matrix runner's 'hdx' row is quapy HDy; this class and the "
         "--hdx-bins/--hdx-grid-size plumbing feeding it have no caller here.  The ensemble "
         "runner has its own live copy (A-06), which is why drops are per-file, not global"),
        ("hdx_estimate",
         "M-01: its only caller was _FittedHDXEstimator; the live 'hdx' row is quapy HDy.  "
         "Dropping it also drops the claim that n_bins/grid_size could ever have mattered here"),
        ("build_score_histograms",
         "M-01: built the histogram model that only the dropped HDX estimator consumed"),
    ],
}


def _drop_toplevel(text: str, name: str, src_name: str) -> str:
    """Remove one top-level def/class by name, refusing if anything still mentions it."""
    tree = ast.parse(text)
    nodes = [n for n in tree.body
             if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
             and n.name == name]
    if len(nodes) != 1:
        raise SystemExit(f"{src_name}: expected exactly one top-level {name!r}, found {len(nodes)}")
    seg = ast.get_source_segment(text, nodes[0])
    if seg is None:
        raise SystemExit(f"{src_name}: could not locate the source of {name!r}")
    start = text.index(seg)
    out = text[:start] + text[start + len(seg):]
    out = re.sub(r"\n{4,}", "\n\n\n", out)
    left = re.findall(rf"\b{re.escape(name)}\b", out)
    if left:
        raise SystemExit(f"{src_name}: {name!r} dropped but {len(left)} reference(s) remain — "
                         f"this is a behaviour change, not a cleanup")
    return out


# Rewrite table.  Each entry: upstream path -> (destination under src/leafem, [rewrites]).
# A rewrite is (old_literal, new_literal, reason); `old_literal` must occur exactly once.
# --------------------------------------------------------------------------------------
PORT_MAP: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    # ---------------- data layer ----------------
    "helpers.py": (
        "data/helpers.py",
        [
            (
                "from config import *",
                "from leafem.config import *  # port rewrite: packaged config",
                "config.py becomes the packaged, config-as-data leafem.config",
            )
        ],
    ),
    # ---------------- frozen engine (LeafEM core) ----------------
    "new_experiment/impl/tree.py": ("_frozen/tree.py", []),
    "new_experiment/impl/tree_variants.py": ("_frozen/tree_variants.py", [
        # M-02 (W1, no number changes): both QE builders printed the leaf count on every fit.
        # A grid run prints 125,400 integers, which buries real warnings; `n_leaves_` itself is
        # untouched, and the count feeds the tables either way.  Pinned by
        # tests/unit/test_engine_hygiene.py, which asserts fit() is silent AND that n_leaves_ is
        # still computed — deleting the print is only safe if the computation stays.
        ("""            max_thresholds=self.max_thresholds,
            rng=rng,
        )
        self.n_leaves_ = _count_leaves(self.tree_)
        print(self.n_leaves_)
""",
         """            max_thresholds=self.max_thresholds,
            rng=rng,
        )
        self.n_leaves_ = _count_leaves(self.tree_)
""",
         "M-02: QEB.fit printed n_leaves_ (125,400 lines per full grid)"),
        ("""            rng=rng,
        )

        self.n_leaves_ = _count_leaves(self.tree_)
        print(self.n_leaves_)
""",
         """            rng=rng,
        )

        self.n_leaves_ = _count_leaves(self.tree_)
""",
         "M-02: QCQB.fit printed n_leaves_ (same noise, second builder)"),
        # W-01: opt-in inverse observed-training-prevalence weighting for the QE objective.
        # It changes only weighted FP/FN split scoring and weighted leaf prediction. Raw cardinality
        # remains the structural min_samples_leaf rule; calibration pruning and P(leaf|class) stay raw.
        ("""def _build_qe_tree_optimized(X, y, max_depth, min_samples_leaf, squared=False,
                              max_features=None, max_thresholds=None, rng=None):
    \"\"\"QE tree building, faithful to Milli et al. [3]:
""",
         """def _build_qe_tree_optimized(X, y, max_depth, min_samples_leaf, squared=False,
                              max_features=None, max_thresholds=None, rng=None, sample_weight=None):
    \"\"\"QE tree building, faithful to Milli et al. [3]:
""",
         "W-01: add optional fit-side sample weights to the optimized QE builder"),
        ("""    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y)
    classes = np.unique(y)
    n_classes = len(classes)
    n_samples, n_features = X.shape

    class_to_index = {label: i for i, label in enumerate(classes)}
    y_encoded = np.array([class_to_index[v] for v in y], dtype=np.int32)

    # Pre-sort each feature column (unchanged)
""",
         """    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y)
    classes = np.unique(y)
    n_classes = len(classes)
    n_samples, n_features = X.shape
    if sample_weight is None:
        sample_weight = np.ones(n_samples, dtype=np.float64)
    else:
        sample_weight = np.asarray(sample_weight, dtype=np.float64)
        if sample_weight.ndim != 1 or len(sample_weight) != n_samples:
            raise ValueError("sample_weight must be one-dimensional with one value per fitting row")
        if not np.isfinite(sample_weight).all() or np.any(sample_weight <= 0):
            raise ValueError("sample_weight must be finite and strictly positive")

    class_to_index = {label: i for i, label in enumerate(classes)}
    y_encoded = np.array([class_to_index[v] for v in y], dtype=np.int32)

    # Pre-sort each feature column (unchanged)
""",
         "W-01: validate finite positive fitting weights in the optimized QE builder"),
        ("""        bcc = np.asarray(branch_class_counts, dtype=np.int64)
        n_branches = bcc.shape[0]
        branch_pred = np.argmax(bcc, axis=1)  # majority class per branch

        FP = np.zeros(n_classes, dtype=np.int64)
        FN = np.zeros(n_classes, dtype=np.int64)""",
         """        bcc = np.asarray(branch_class_counts, dtype=np.float64)
        n_branches = bcc.shape[0]
        branch_pred = np.argmax(bcc, axis=1)  # majority class per branch

        FP = np.zeros(n_classes, dtype=np.float64)
        FN = np.zeros(n_classes, dtype=np.float64)""",
         "W-01: weighted FP/FN accumulators in optimized QE objective"),
        ("""    def build(indices, depth):
        n_node = len(indices)
        y_node = y_encoded[indices]
        class_counts = np.bincount(y_node, minlength=n_classes)
        maj_idx = int(np.argmax(class_counts))
        prediction = classes[maj_idx]

        node = {
""",
         """    def build(indices, depth):
        n_node = len(indices)
        y_node = y_encoded[indices]
        raw_class_counts = np.bincount(y_node, minlength=n_classes)
        class_counts = np.bincount(y_node, weights=sample_weight[indices], minlength=n_classes)
        maj_idx = int(np.argmax(class_counts))
        prediction = classes[maj_idx]

        node = {
""",
         "W-01: weighted class mass drives optimized objective/prediction; raw row count remains structural"),
        ("""            y_local = y_encoded[local_sorted_indices]
            cum_counts = np.zeros((n_local, n_classes), dtype=np.int64)
            cum_counts[0, y_local[0]] = 1
            for i in range(1, n_local):
                cum_counts[i] = cum_counts[i - 1]
                cum_counts[i, y_local[i]] += 1

            # Decide which split positions to evaluate
""",
         """            y_local = y_encoded[local_sorted_indices]
            weight_local = sample_weight[local_sorted_indices]
            cum_counts = np.zeros((n_local, n_classes), dtype=np.float64)
            cum_counts[0, y_local[0]] = weight_local[0]
            for i in range(1, n_local):
                cum_counts[i] = cum_counts[i - 1]
                cum_counts[i, y_local[i]] += weight_local[i]

            # Decide which split positions to evaluate
""",
         "W-01: candidate branch counts are weighted, while left_n/right_n stay raw"),
        ("""    def fit(self, X, y):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=False,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
        )
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self
""",
         """    def fit(self, X, y, sample_weight=None):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=False,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
            sample_weight=sample_weight,
        )
        self.weighting_ = "inverse_train_prevalence" if sample_weight is not None else "none"
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self
""",
         "W-01: QEB.fit exposes objective-only sample weights and provenance"),
        ("""    def fit(self, X, y):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=True,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
        )

        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self
""",
         """    def fit(self, X, y, sample_weight=None):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=True,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
            sample_weight=sample_weight,
        )

        self.weighting_ = "inverse_train_prevalence" if sample_weight is not None else "none"
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self
""",
         "W-01: CQB.fit exposes objective-only sample weights and provenance"),
    ]),
    "new_experiment/impl/solvers.py": ("_frozen/solvers.py", []),
    "new_experiment/impl/quantifier.py": ("_frozen/quantifier.py", []),
    "new_experiment/impl/estimators.py": ("_frozen/estimators.py", []),
    "new_experiment/impl/weka_tree.py": ("_frozen/weka_tree.py", []),
    "new_experiment/impl/test_trees.py": ("_frozen/test_trees.py", []),
    # ---------------- experiment runners ----------------
    "new_experiment/run_tree_matrix.py": (
        "experiment/runner_matrix.py",
        [
            (
                """ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import helpers
from config import (""",
                """from leafem.data import helpers
from leafem.config import (""",
                "drop sys.path bootstrapping (M-03: no CWD/sys.path dependence); import packaged modules",
            ),
            (
                "        my_units = all_units[args.task_id::args.n_tasks]",
                "        my_units = select_units(all_units, args.task_id, args.n_tasks)",
                "sharding extracted to leafem.experiment.sharding so T-X1 can test it (behaviour identical)",
            ),
            (
                "from leafem.data import helpers\nfrom leafem.config import (",
                "from leafem.data import helpers\nfrom leafem.experiment.sharding import select_units\nfrom leafem.config import (",
                "import for the extracted sharding function",
            ),
            # ---- look-ahead Gini construction (LEAFEM_TREE_LOOK_AHEAD), off by default ----
            (
                """def _build_tree(tree_name, max_depth, min_samples_leaf, random_state,
                qeb_max_features=None, qeb_max_thresholds=None):
    if tree_name == "gini":
        return ClassificationTree(""",
                """def _build_tree(tree_name, max_depth, min_samples_leaf, random_state,
                qeb_max_features=None, qeb_max_thresholds=None,
                look_ahead=None, look_ahead_min_support=5):
    if tree_name == "gini":
        # LEAFEM_TREE_LOOK_AHEAD=1 selects the admissible-split path (leafem.trees.lookahead):
        # sklearn still does the fit, but splits that the calibration-support pruner would destroy
        # are retargeted or collapsed at build time, so far fewer trees arrive at n_leaves==1.
        # Default off, exactly like LEAFEM_INCLUDE_QUAPY: the paper's numbers are the frozen path.
        if look_ahead is None:
            look_ahead = os.environ.get("LEAFEM_TREE_LOOK_AHEAD", "0") == "1"
        if look_ahead:
            from leafem.trees.lookahead import LookAheadClassificationTree
            return LookAheadClassificationTree(
                max_depth=max_depth, min_samples_leaf=min_samples_leaf,
                random_state=random_state, look_ahead=True,
                look_ahead_min_support=int(look_ahead_min_support))
        return ClassificationTree(""",
                "look-ahead path for the gini builder; opt-in via env, frozen path unchanged when off",
            ),
            # ---- fit-time degeneracy construction (LEAFEM_TREE_CRITERION), off by default ----
            (
                """        if look_ahead:
            from leafem.trees.lookahead import LookAheadClassificationTree""",
                """        if os.environ.get("LEAFEM_TREE_CRITERION", "") == "degeneracy":
            # Variant of the construction: instead of fitting an ordinary gini tree and pruning away
            # the leaves its calibration support cannot sustain, build the tree so those leaves never
            # appear -- a split whose child would hold fewer than LEAFEM_TREE_SUPPORT calibration rows
            # is credited zero information gain (leafem.trees.criterion / trees.cart).  Emits the
            # dict-tree format, so pruning, leaf EM and scoring downstream are untouched.  Takes
            # precedence over the repair path above, since the two are alternative constructions.
            from leafem.trees.criterion import DegeneracyGiniTree
            return DegeneracyGiniTree(
                max_depth=max_depth, min_samples_leaf=min_samples_leaf,
                random_state=random_state,
                min_calibration_support=int(os.environ.get("LEAFEM_TREE_SUPPORT", "1")))
        if look_ahead:
            from leafem.trees.lookahead import LookAheadClassificationTree""",
                "fit-time degeneracy construction for the gini builder; opt-in via env, frozen path unchanged when off",
            ),
            (
                """    parser.add_argument("--qeb-max-thresholds", type=int, default=None)
""",
                """    parser.add_argument("--qeb-max-thresholds", type=int, default=None)
    parser.add_argument("--qe-weighting", choices=["none", "inverse_train_prevalence"], default="none",
                        help="opt-in QEB/CQB split-objective weighting; fitting labels only")
""",
                "W-01: explicit opt-in policy for the QEB/CQB objective-weighting experiment",
            ),
            (
                """                    "n_leaves_retained": int(pruned_tree.n_leaves_retained_),
                    "AE": metrics["AE"],
                    "RAE": metrics["RAE"],
                    "NKLD": metrics["NKLD"],
                    "true_prevalence": ";".join(f"{v:.6f}" for v in pi_true),
                    "pred_prevalence": ";".join(f"{v:.6f}" for v in pi_hat)
""",
                """                    "n_leaves_retained": int(pruned_tree.n_leaves_retained_),
                    "AE": metrics["AE"],
                    "RAE": metrics["RAE"],
                    "NKLD": metrics["NKLD"],
                    "true_prevalence": ";".join(f"{v:.6f}" for v in pi_true),
                    "pred_prevalence": ";".join(f"{v:.6f}" for v in pi_hat),
                    # Which construction produced this tree.  Provenance belongs in the artefact and not
                    # in the environment the job happened to run under: an arm differing from the frozen
                    # one only by an env var is unauditable once that env var is gone, which is exactly
                    # the position the look-ahead probe left behind.  The frozen builder is named by its
                    # class; the fit-time criterion records the support it was built with.
                    "tree_source": ("qe_inverse_train_prevalence_" + type(raw_tree).__name__
                                    if qe_weighting == "inverse_train_prevalence"
                                    else ("degeneracy_s%d" % raw_tree.min_calibration_support
                                          if hasattr(raw_tree, "min_calibration_support")
                                          else type(raw_tree).__name__))
""",
                "W-01: record the objective-weighting construction in every results row", 
            ),
            (
                """            qeb_max_features=qeb_max_features,
            qeb_max_thresholds=qeb_max_thresholds,
        )

        # Fit tree ONCE on training data
        raw_tree.fit(X_tr, y_tr)""",
                """            qeb_max_features=qeb_max_features,
            qeb_max_thresholds=qeb_max_thresholds,
            look_ahead_min_support=0,  # fit-time empty-leaf rule; the min_cal sweep stays post-hoc
        )
        # The look-ahead path needs the calibration split before it fits; the frozen
        # ClassificationTree has no such method, so this is a no-op on the paper's path.
        if hasattr(raw_tree, "set_calibration"):
            raw_tree.set_calibration(X_val, y_val)

        # Fit tree ONCE on training data
        qe_weighting = "none"
        if qe_weighting_policy == "inverse_train_prevalence" and tree_name in ("qeb", "qcqb"):
            from leafem.trees.qe_weights import inverse_train_prevalence_weights
            raw_tree.fit(X_tr, y_tr,
                         sample_weight=inverse_train_prevalence_weights(y_tr, n_classes))
            qe_weighting = qe_weighting_policy
        else:
            raw_tree.fit(X_tr, y_tr)""",
                "W-01: wire inverse observed-training-prevalence weights only into QEB/CQB fitting, REPLACING the upstream fit (an earlier "
                "version of this rewrite left the unweighted call in place, so the second fit silently undid the first and the whole arm ran "
                "unweighted while its provenance said otherwise); calibration pruning, response matrices and quantifiers stay raw-count based",
            ),
            (
                """from new_experiment.impl import (
    ClassificationTree,
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
    CalibrationSupportPrunedTree
)""",
                """from leafem.trees import (
    ClassificationTree,
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
)
from leafem.pruning import CalibrationSupportPrunedTree""",
                "clean repo layout: trees and pruning are separate concepts (plan §4)",
            ),
            (
                """def run_single_unit(
    dta_name, seed, dt_ratio, train_distr, test_distr,
    trees, estimators, min_calibration_samples_list,
    max_depth, min_samples_leaf, kde_bandwidth,
    qeb_max_features, qeb_max_thresholds,
    load_from_disk, em_alpha, hdx_bins, hdx_grid_size, verbose,
):""",
                """def run_single_unit(
    dta_name, seed, dt_ratio, train_distr, test_distr,
    trees, estimators, min_calibration_samples_list,
    max_depth, min_samples_leaf, kde_bandwidth,
    qeb_max_features, qeb_max_thresholds,
    load_from_disk, em_alpha, hdx_bins, hdx_grid_size, verbose,
    qe_weighting_policy="none",
):""",
                "W-01: pass explicit weighting policy into a work unit instead of reading main-scope args",
            ),
            (
                """                hdx_bins=args.hdx_bins, hdx_grid_size=args.hdx_grid_size,
                verbose=args.verbose,
            )
            all_rows.extend(rows)""",
                """                hdx_bins=args.hdx_bins, hdx_grid_size=args.hdx_grid_size,
                verbose=args.verbose,
                qe_weighting_policy=args.qe_weighting,
            )
            all_rows.extend(rows)""",
                "W-01: propagate CLI objective-weighting policy to manifest work units",
            ),
            (
                """def main():""",  
                '''# ---- Phase 2 W1 seams: P1-02 / P1-03 (see leafem.fixes) -----------------------------
# Upstream's task loop accumulates every unit's rows and writes one CSV after the loop, so a
# raise in the last unit discards all completed work (P1-03) and a SLURM cancel discards
# whatever had not been written yet (P1-02).  Both are switches: with LEAFEM_FIXES unset,
# guard_unit() returns the function it is handed and begin_task() returns None, so the frozen
# loop — including its failure mode — is exactly what runs.
from leafem.experiment import resilience as _resilience   # noqa: E402

run_single_unit = _resilience.guard_unit(run_single_unit)


def main():''',
                "P1-03: isolate a raising unit instead of losing the task (identity when off)",
            ),
            (
                """        all_rows = []
        for i, unit in enumerate(my_units):""",
                """        all_rows = []
        _resilience.begin_task(args.task_id, RAW_RESULT_FILES_PATH)
        for i, unit in enumerate(my_units):""",
                "P1-02: open the task's incremental sink before the loop (no-op when off)",
            ),
            (
                """        pd.DataFrame(all_rows).to_csv(out_path, index=False)
        print(f"Saved {len(all_rows)} result rows to {out_path}")
        return""",
                """        pd.DataFrame(all_rows).to_csv(out_path, index=False)
        print(f"Saved {len(all_rows)} result rows to {out_path}")
        _resilience.finish_task()
        _resilience.write_provenance(out_path, sys.argv)
        return""",
                "P1-02: retire the partial file once the canonical CSV exists; E-05/E-06: record the thread count and array shape in a sidecar (no-op when off)",
            ),
            (
                """            pruned_tree_dynamic = CalibrationSupportPrunedTree(
                tree=deepcopy(raw_tree),
                X_cal=X_val,
                y_cal=y_val,
                min_samples_per_leaf=int(round(min_cal * n_classes * 0.5)),
                n_classes=n_classes,
                X_train=X_tr,
                y_train=y_tr
            )
""",
                """            pruned_tree_dynamic = None
            if "leaf_em_dynamic_pruning" in estimators:
                pruned_tree_dynamic = CalibrationSupportPrunedTree(
                    tree=deepcopy(raw_tree),
                    X_cal=X_val,
                    y_cal=y_val,
                    min_samples_per_leaf=int(round(min_cal * n_classes * 0.5)),
                    n_classes=n_classes,
                    X_train=X_tr,
                    y_train=y_tr
                )
""",
                "M-01 (corrected): build the second prune only when it is asked for.  It was "
                "first deleted on the argument that no row could come from the branch; that was "
                "wrong — raw_2026-06-05 has 8 estimators including leaf_em_dynamic_pruning, so "
                "the published grid DID run it (uncommitted state, errata E-04).  Deleting the "
                "code would make that cell unproducible; an if keeps the 40% (nothing requests "
                "it by default) and keeps the cell reachable.",
            ),
            (
                """            leaf_ids_val_dynamic = pruned_tree_dynamic.apply(X_val)
""",
                """            leaf_ids_val_dynamic = (
                pruned_tree_dynamic.apply(X_val) if pruned_tree_dynamic is not None else None
            )
""",
                "M-01: follows the lazy prune",
            ),
            (
                """            P_dynamic, leaf_to_row_dynamic, classes_dynamic = build_transfer_matrix_from_pruned_tree(
                pruned_tree_dynamic, alpha=em_alpha
            )
""",
                """            if pruned_tree_dynamic is not None:
                P_dynamic, leaf_to_row_dynamic, classes_dynamic = (
                    build_transfer_matrix_from_pruned_tree(pruned_tree_dynamic, alpha=em_alpha))
            else:
                P_dynamic, leaf_to_row_dynamic, classes_dynamic = None, None, None
""",
                "M-01: follows the lazy prune",
            ),
            (
                """            ### Platt calibrator for HDX [1][4]
            raw_scores_val = np.zeros((len(X_val), n_classes), dtype=float)
            for i, lid in enumerate(leaf_ids_val):
                post = leaf_posteriors.get(int(lid), None)
                if post is not None:
                    raw_scores_val[i] = post
                else:
                    raw_scores_val[i] = pi_train
##
            platt = PlattCalibrator(random_state=seed)
            platt.fit(raw_scores_val, y_val, classes=class_list)
            cal_scores_val = platt.transform(raw_scores_val)

""",
                "",
                "M-01: a LogisticRegression fit per (tree × min_cal) per unit whose output, "
                "cal_scores_val, had exactly one consumer — the dropped _FittedHDXEstimator.  "
                "Verified dead before the cut, not after",
            ),
            (
                """    args = parse_args()""",
                """    args = parse_args()
    _resilience.reject_inert_args(args)   # M-01: --hdx-bins/--hdx-grid-size do nothing here""",
                "M-01: the two HDX controls are passed down and never read (the 'hdx' row is quapy "
                "HDy); with the switch on they are rejected instead of silently ignored",
            ),
            (
                """TREE_CHOICES = [ "qeb", "qcqb"] #"lr","gini",""",
                """TREE_CHOICES = ["qeb", "qcqb"]                 # the frozen default: what a plain run produces
# 'gini' is buildable by _build_tree and holds 1,985,934 cells of raw_2026-06-05, but the commented
# menu above made it unrequestable from a launcher.  'lr' stays out: 501,600 published cells have
# no builder anywhere in the ported tree module (R-STEP-1 exclusion), so asking for it must fail at
# the argument parser rather than silently producing a partial grid.
REQUESTABLE_TREES = TREE_CHOICES + ["gini"]""",
                "M-01 (same defect as --estimators): published output that the CLI cannot ask for",
            ),
            (
                """    parser.add_argument("--trees", nargs="+", choices=TREE_CHOICES, default=TREE_CHOICES)""",
                """    parser.add_argument("--trees", nargs="+", choices=REQUESTABLE_TREES, default=TREE_CHOICES)""",
                "M-01: widen choices, leave the default exactly as frozen",
            ),
            (
                """    parser.add_argument("--estimators", nargs="+", choices=ESTIMATOR_CHOICES, default=ESTIMATOR_CHOICES)""",
                """    # The default stays the frozen seven; the published table has eight.  raw_2026-06-05
    # carries leaf_em_dynamic_pruning rows, which this choices list made unrequestable — widening
    # `choices` (not `default`) is what makes that cell reproducible again (errata M-01/E-04).
    parser.add_argument("--estimators", nargs="+",
                        choices=ESTIMATOR_CHOICES + ["leaf_em_dynamic_pruning"],
                        default=ESTIMATOR_CHOICES)""",
                "M-01 correction: make the eighth published estimator reachable from the CLI",
            ),
            # ---- W-02: fit-time calibration-admissible QE splits (cause 1) --------------
            (
                """    parser.add_argument("--qe-weighting", choices=["none", "inverse_train_prevalence"], default="none",
                        help="opt-in QEB/CQB split-objective weighting; fitting labels only")""",
                """    parser.add_argument("--qe-weighting", choices=["none", "inverse_train_prevalence"], default="none",
                        help="opt-in QEB/CQB split-objective weighting; fitting labels only")
    parser.add_argument("--qe-min-calibration-support", type=int, default=0,
                        help="opt-in QEB/CQB fit-time calibration-support floor (0 = frozen make-then-prune)")""",
                "W-02: opt-in calibration-support floor for the QE search, separate from the W-01 weighting flag",
            ),
            (
                """def _build_tree(tree_name, max_depth, min_samples_leaf, random_state,
                qeb_max_features=None, qeb_max_thresholds=None,
                look_ahead=None, look_ahead_min_support=5):""",
                """def _build_tree(tree_name, max_depth, min_samples_leaf, random_state,
                qeb_max_features=None, qeb_max_thresholds=None,
                look_ahead=None, look_ahead_min_support=5,
                qe_min_calibration_support=0):""",
                "W-02: the QE builders take their own fit-time support floor, off by default",
            ),
            (
                """    if tree_name == "qeb":
        return QuantificationErrorBalancingTree(""",
                """    if tree_name in ("qeb", "qcqb") and int(qe_min_calibration_support) > 0:
        # Cause 1 for QE trees, the same rule leafem.trees.criterion applies to gini: a candidate
        # whose child would hold fewer than this many CALIBRATION rows is credited zero gain, so the
        # search retargets to a split calibration can support instead of building a tree the pruner
        # will merge back into a stump.  Cause 2 (no split creating two predictions) is untouched
        # here -- qe_weights.py addresses that, and the two compose.  Default 0 keeps the frozen path.
        from leafem.trees.qe_criterion import (
            CalibrationAdmissibleCQBTree,
            CalibrationAdmissibleQEBTree,
        )
        cls = (CalibrationAdmissibleQEBTree if tree_name == "qeb"
               else CalibrationAdmissibleCQBTree)
        return cls(
            max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            max_features=qeb_max_features, max_thresholds=qeb_max_thresholds,
            random_state=random_state,
            min_calibration_support=int(qe_min_calibration_support),
        )
    if tree_name == "qeb":
        return QuantificationErrorBalancingTree(""",
                "W-02: dispatch qeb/qcqb to the calibration-admissible builder when the floor is set",
            ),
            (
                """            look_ahead_min_support=0,  # fit-time empty-leaf rule; the min_cal sweep stays post-hoc
        )""",
                """            look_ahead_min_support=0,  # fit-time empty-leaf rule; the min_cal sweep stays post-hoc
            qe_min_calibration_support=qe_min_calibration_support,
        )""",
                "W-02: hand the QE support floor to the builder; the post-hoc min_cal sweep stays as designed",
            ),
            (
                """    load_from_disk, em_alpha, hdx_bins, hdx_grid_size, verbose,
    qe_weighting_policy="none",
):""",
                """    load_from_disk, em_alpha, hdx_bins, hdx_grid_size, verbose,
    qe_weighting_policy="none",
    qe_min_calibration_support=0,
):""",
                "W-02: pass the support floor through the work-unit signature, like the weighting policy",
            ),
            (
                """                verbose=args.verbose,
                qe_weighting_policy=args.qe_weighting,
            )""",
                """                verbose=args.verbose,
                qe_weighting_policy=args.qe_weighting,
                qe_min_calibration_support=args.qe_min_calibration_support,
            )""",
                "W-02: propagate the floor to manifest work units",
            ),
            (
                """                            hdx_bins=args.hdx_bins,
                            hdx_grid_size=args.hdx_grid_size,
                            verbose=args.verbose,
                        )""",
                """                            hdx_bins=args.hdx_bins,
                            hdx_grid_size=args.hdx_grid_size,
                            verbose=args.verbose,
                            qe_weighting_policy=args.qe_weighting,
                            qe_min_calibration_support=args.qe_min_calibration_support,
                        )""",
                "W-02: the single-run path propagates both QE flags too (the W-01 rewrite covered only the manifest path)",
            ),
            (
                """                    "tree_source": ("qe_inverse_train_prevalence_" + type(raw_tree).__name__
                                    if qe_weighting == "inverse_train_prevalence"
                                    else ("degeneracy_s%d" % raw_tree.min_calibration_support
                                          if hasattr(raw_tree, "min_calibration_support")
                                          else type(raw_tree).__name__))""",
                """                    "tree_source": (getattr(raw_tree, "construction_", None)
                                    or ("qe_inverse_train_prevalence_" + type(raw_tree).__name__
                                        if getattr(raw_tree, "weighting_", "none") == "inverse_train_prevalence"
                                        else ("degeneracy_s%d" % raw_tree.min_calibration_support
                                              if hasattr(raw_tree, "min_calibration_support")
                                              else type(raw_tree).__name__)))""",
                "W-02: a construction that names itself wins over inference from attributes, so a QE tree with a support floor is not labelled as the gini criterion; the weighting branch now reads raw_tree.weighting_, because provenance derived from a loop-local variable survived a later unweighted fit and mislabelled every row of the first W-01 arm",
            ),

            # ---- calibration-share parameter (--val-fraction), default reproduces the hardcoded value ----
            (
                """    parser.add_argument("--min-calibration-samples", nargs="+", type=int, default=[1, 5])
    parser.add_argument("--max-depth", type=int, default=None)""",
                """    parser.add_argument("--min-calibration-samples", nargs="+", type=int, default=[1, 5])
    parser.add_argument("--val-fraction", type=float, default=0.25,
                        help="Share of the TRAINING portion held out as the calibration split, so the "
                             "fitting/calibration split is (1-val_fraction)/val_fraction and the calibration "
                             "set holds val_fraction x train_fraction x n_rows rows. Default 0.25 is the "
                             "value the runner hardcoded at the call site; 0.40 gives 60/40. Passed through "
                             "RUNNER_ARGS it does not appear in run_manifest.json argv, which records "
                             "positional arguments only, so record it in the arm's arm_params.json.")
    parser.add_argument("--max-depth", type=int, default=None)""",
                "make the calibration share a parameter: degeneracy turned out to be a function of the "
                "calibration budget (0.0021 collapse share at >=100 calibration rows against 0.2549 at "
                "10-25), and the fraction was not adjustable without editing the port",
            ),
            (
                """    return parser.parse_args()""",
                """    args = parser.parse_args()
    if not 0.0 < args.val_fraction < 1.0:
        # _split_train_val answers an out-of-range fraction by handing the SAME rows to fitting and
        # calibration instead of failing. That would not crash -- it would calibrate every tree on its own
        # fitting data and still write a full, plausible-looking CSV, the same silent-substitution shape as
        # LEAFEM_TREE_SUPPORT without LEAFEM_TREE_CRITERION. Refuse at the door.
        parser.error("--val-fraction must be strictly between 0 and 1 "
                     f"(got {args.val_fraction}); 0 does not mean 'no calibration split', it means "
                     "'fit and calibrate on identical data'")
    return args""",
                "reject val_fraction <= 0 or >= 1, because _split_train_val's guard for those values silently "
                "substitutes the fitting split for the calibration split",
            ),
            (
                """    qe_weighting_policy="none",
    qe_min_calibration_support=0,
):""",
                """    qe_weighting_policy="none",
    qe_min_calibration_support=0,
    val_fraction=0.25,
):""",
                "pass the calibration share through the work-unit signature, like the W-01/W-02 QE parameters",
            ),
            (
                """    # Split: 75% train, 25% calibration
    X_tr, y_tr, X_val, y_val = _split_train_val(
        X_train_full, y_train_full, val_fraction=0.25, seed=seed
    )""",
                """    # Split: (1 - val_fraction) for fitting, val_fraction for calibration. val_fraction used to be the
    # literal 0.25 here, which is why no arm built before this parameter exists cannot be re-run at another
    # fraction: the value is in neither the row schema nor run_manifest.json argv, only in the code.
    X_tr, y_tr, X_val, y_val = _split_train_val(
        X_train_full, y_train_full, val_fraction=val_fraction, seed=seed
    )""",
                "the call site takes the fraction instead of hardcoding it; identical behaviour at the default",
            ),
            (
                """                qe_weighting_policy=args.qe_weighting,
                qe_min_calibration_support=args.qe_min_calibration_support,
            )""",
                """                qe_weighting_policy=args.qe_weighting,
                qe_min_calibration_support=args.qe_min_calibration_support,
                val_fraction=args.val_fraction,
            )""",
                "propagate the calibration share to manifest work units",
            ),
            (
                """                            qe_weighting_policy=args.qe_weighting,
                            qe_min_calibration_support=args.qe_min_calibration_support,
                        )""",
                """                            qe_weighting_policy=args.qe_weighting,
                            qe_min_calibration_support=args.qe_min_calibration_support,
                            val_fraction=args.val_fraction,
                        )""",
                "the single-run path propagates the calibration share too",
            ),

            # --- KDEy bandwidth selection (added for the tuned-kdey experiment) ---------------------------
            # All opt-in: with --kde-bandwidth-selection left at "fixed" the runner takes the same code path and
            # the same numeric result it did before, which tests/golden pins independently of these declarations.
            (
                """    qe_min_calibration_support=0,
    val_fraction=0.25,
""",
                """    qe_min_calibration_support=0,
    val_fraction=0.25,
    kde_bandwidth_selection="fixed",
    kde_bw_grid=None,
    kde_bw_folds=5,
    kde_bw_pool=2000,
    kde_bw_merge_train=False,
""",
                "bandwidth selection parameters, default off so the frozen path is untouched",
            ),
            (
                '''    parser.add_argument("--kde-bandwidth", type=float, default=0.05)
''',
                '''    parser.add_argument("--kde-bandwidth", type=float, default=0.05)
    # Off by default: an arm that silently re-tuned a hyperparameter would not be the same experiment as the
    # frozen one, so the fixed-width path has to stay reachable and stay the default.
    parser.add_argument("--kde-bandwidth-selection", choices=("fixed", "cv_mae", "bag_mae"), default="fixed",
                        help="cv_mae: folds over the calibration set. bag_mae: the model selection of Moreo et al. "
                             "2024 section 5.3 -- bags drawn at prevalences independent of the calibration set.")
    parser.add_argument("--kde-bw-grid", type=str, default="",
                        help="comma list of widths; empty means the KDEy paper's own grid 0.01..0.20. Wide widths "
                             "are not innocent: measured past about 0.2 the estimate collapses onto a vertex of "
                             "the simplex, and scott/silverman land there by construction.")
    parser.add_argument("--kde-bw-folds", type=int, default=5)
    parser.add_argument("--kde-bw-pool", type=int, default=2000)
    parser.add_argument("--kde-bw-merge-train", action="store_true",
                        help="also fit the class-conditional KDE mixture on training scores; the held-out "
                             "folds are calibration rows either way")
''',
                "CLI for per-unit CV bandwidth selection (cv_mae) and its grid/folds/pool/merge knobs",
            ),
            (
                """from quapy.method.aggregative import ACC, EMQ, KDEyML, PACC, HDy
""",
                """from quapy.method.aggregative import ACC, EMQ, KDEyML, PACC, HDy
from leafem.experiment.kde_bandwidth import THEIR_GRID, parse_bandwidth_grid, select_kde_bandwidth
from leafem.experiment.kde_bandwidth import select_kde_bandwidth_bags
""",
                "import of the new (repo-added, not ported) bandwidth selector",
            ),
            (
                """
                kde_bandwidth=args.kde_bandwidth,
""",
                """
                kde_bandwidth=args.kde_bandwidth,
                kde_bandwidth_selection=args.kde_bandwidth_selection,
                kde_bw_grid=parse_bandwidth_grid(args.kde_bw_grid),
                kde_bw_folds=args.kde_bw_folds, kde_bw_pool=args.kde_bw_pool,
                kde_bw_merge_train=args.kde_bw_merge_train,
""",
                "thread the knobs through the shallower call site (newline-anchored: without it this literal is "
                "a substring of the deeper call site and would match both)",
            ),
            (
                """
                            kde_bandwidth=args.kde_bandwidth,
""",
                """
                            kde_bandwidth=args.kde_bandwidth,
                            kde_bandwidth_selection=args.kde_bandwidth_selection,
                            kde_bw_grid=parse_bandwidth_grid(args.kde_bw_grid),
                            kde_bw_folds=args.kde_bw_folds, kde_bw_pool=args.kde_bw_pool,
                            kde_bw_merge_train=args.kde_bw_merge_train,
""",
                "thread the knobs through the deeper call site",
            ),
            (
                """            for est_name in estimators:
                if verbose:
""",
                """            for est_name in estimators:
                # Every row carries the kernel width it was quantified with; the kdey branch below overwrites
                # it when the width was chosen by cross-validation instead of taken from --kde-bandwidth.
                kde_bw_value, kde_bw_status = str(kde_bandwidth), "fixed"
                if verbose:
""",
                "row-level provenance defaults, so the columns exist on rows produced without tuning",
            ),
            (
                '''                    elif est_name == "kdey":
                        # QuaPy KDEyML
                        kdey_model = _fit_quapy_kdey(
                            pruned_tree, X_val, y_val, class_list,
                            bandwidth=kde_bandwidth, random_state=seed,
                        )
                        pi_hat = kdey_model.quantify(X_test)
''',
                '''                    elif est_name == "kdey":
                        # QuaPy KDEyML.  With --kde-bandwidth-selection the width is chosen per unit instead of
                        # taken from --kde-bandwidth.  Either way the classifier arrives already fitted and is
                        # never re-fitted, so the selection cannot substitute a different tree for the one under
                        # study -- the reason this is not QuaPy GridSearchQ, which clones and refits.
                        bw_used = kde_bandwidth
                        if kde_bandwidth_selection != "fixed":
                            # Both criteria share the KDEy authors' admissible range by default. The first probe
                            # of this feature allowed widths up to 0.75 and scott/silverman, and most of the
                            # damage it measured came from that regime rather than from selecting at all.
                            grid_used = kde_bw_grid or THEIR_GRID
                            if kde_bandwidth_selection == "bag_mae":
                                choice = select_kde_bandwidth_bags(
                                    pruned_tree, X_val, y_val, class_list, grid=grid_used,
                                    n_bags=kde_bw_folds, bag_size=kde_bw_pool, random_state=seed)
                            else:
                                choice = select_kde_bandwidth(
                                    pruned_tree, X_tr, y_tr, X_val, y_val, class_list, grid=grid_used,
                                    n_splits=kde_bw_folds, pool_cap=kde_bw_pool, random_state=seed,
                                    merge_train=kde_bw_merge_train)
                            bw_used, kde_bw_status = choice.bandwidth, choice.status
                        kdey_model = _fit_quapy_kdey(
                            pruned_tree, X_val, y_val, class_list,
                            bandwidth=bw_used, random_state=seed,
                        )
                        pi_hat = kdey_model.quantify(X_test)
                        kde_bw_value = str(bw_used)
''',
                "per-unit CV bandwidth for kdey; the fitted classifier is passed through, never re-fitted",
            ),
            (
                """                    "min_calibration_samples": int(min_cal),
                    "n_leaves_retained": int(pruned_tree.n_leaves_retained_),
""",
                """                    "min_calibration_samples": int(min_cal),
                    # A tuned column that does not record that it is tuned cannot be audited against the untuned
                    # one it is being compared with, so the width and its provenance travel with every row.
                    "kde_bandwidth": kde_bw_value,
                    "kde_bw_status": kde_bw_status,
                    "n_leaves_retained": int(pruned_tree.n_leaves_retained_),
""",
                "record kde_bandwidth/kde_bw_status per row (must come after the rewrite that introduces "
                "n_leaves_retained, since that adjacency is created by it)",
            ),
            (
                """
def run_single_unit(
""",
                """
_INFEASIBLE_UNITS = []


def run_single_unit(
""",
                "module-level log for design cells the sampler refuses; see the rewrite of the "
                "helpers.synthetic_draw call below for why the refusal has to be per unit",
            ),
            (
                """
    train_index, test_index, stats_vec = helpers.synthetic_draw(
        N, n_classes, y_cts, y_idx, dt_ratio, train_distr, test_distr, seed
    )
""",
                """
    try:
        train_index, test_index, stats_vec = helpers.synthetic_draw(
            N, n_classes, y_cts, y_idx, dt_ratio, train_distr, test_distr, seed
        )
    except ValueError as exc:
        # Absorb ONLY the design-cell infeasibility guard; any other ValueError must still crash,
        # because a broad `except ValueError` here would silently eat real defects as "infeasible".
        if "would miss in training" not in str(exc):
            raise
        _INFEASIBLE_UNITS.append({
            "dataset": dta_name, "seed": seed, "dt_ratio": str(dt_ratio),
            "train_distribution": str(train_distr), "test_distribution": str(test_distr),
            "trees": ",".join(trees), "estimators": ",".join(estimators),
            "min_calibration_samples": str(min_calibration_samples_list),
            "reason": "infeasible_draw", "error": str(exc),
        })
        return []
""",
                "an infeasible design cell is one unit's problem, not its chunk's. Upstream let helpers."
                "synthetic_draw's ValueError escape run_single_unit, so the process died and every unit "
                "that shared the chunk produced no rows either: measured on qp_val40_bwapp_2026-11-13, "
                "1,213 failed chunks of <=20 contiguous units cost 24,236 units of which only 1,740 were "
                "the infeasible ones -- 22,496 feasible cells were collateral. Replaying one poisoned chunk "
                "(qp_new_paired_t0/chunk_0002: 20 units, 3 infeasible) gave exit 1 and 0 rows as upstream; "
                "the same 20 minus those 3 gave exit 0 and 17 rows across all 8 datasets. Behaviour for the "
                "infeasible cell itself is unchanged (no rows), it just no longer takes its neighbours down, "
                "and the skip is recorded rather than inferred from an exit code. `return []` is the idiom "
                "this function already uses for an empty draw, two lines below.",
            ),
            (
                """
        if not all_rows:
""",
                """
        if _INFEASIBLE_UNITS:
            pd.DataFrame(_INFEASIBLE_UNITS).to_csv(
                os.path.join(RAW_RESULT_FILES_PATH,
                             f"infeasible_units_task_{args.task_id}.csv"), index=False)
            print(f"Recorded {len(_INFEASIBLE_UNITS)} infeasible units for task {args.task_id} "
                  f"(no rows, by design; see infeasible_units_task_{args.task_id}.csv)")
        if not all_rows:
""",
                "write the refusals to the task's raw-output directory so coverage can be measured from "
                "rows plus recorded refusals instead of from an exit code (manifest mode only, which is the "
                "mode the fleet wrapper uses; mode 2 keeps its current behaviour)",
            ),
        ],
    ),
    "new_experiment/run_tree_matrix_ensemble.py": (
        "experiment/runner_ensemble.py",
        [
            (
                """ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

RAW_RESULT_FILES_PATH = "{upstream_root}/results/raw_ensemble"
import helpers
from config import (""",
                """from leafem.data import helpers
from leafem.config import (""",
                "drop sys.path bootstrapping (M-03) and the hardcoded output dir; output dir now comes from leafem.config (LEAFEM_RAW_OUT)",
            ),
            (
                "        my_units = all_units[args.task_id::args.n_tasks]",
                "        my_units = select_units(all_units, args.task_id, args.n_tasks)",
                "sharding extracted to leafem.experiment.sharding so T-X1 can test it (behaviour identical)",
            ),
            (
                "from leafem.data import helpers\nfrom leafem.config import (",
                "from leafem.data import helpers\nfrom leafem.experiment.sharding import select_units\nfrom leafem.config import (",
                "import for the extracted sharding function",
            ),
            (
                "import (\n    DATASET_INDEX,\n    DATASET_LIST,\n    BINARY_MODE_KEY,",
                "import (\n    DATASET_INDEX,\n    DATASET_LIST,\n    RAW_RESULT_FILES_PATH,\n    BINARY_MODE_KEY,",
                "the ensemble runner hard-coded its output dir; it now comes from leafem.config / LEAFEM_RAW_OUT",
            ),
            (
                """from new_experiment.impl import (
    ClassificationTree,
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
)""",
                """from leafem.trees import (
    ClassificationTree,
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
)""",
                "clean repo layout",
            ),
            (
                "if __name__ == \"__main__\":\n    main()",
                "if __name__ == \"__main__\":\n    main()  # noqa: E305  (port: entry point unchanged)",
                "cosmetic marker only",
            ),
        ],
    ),
    # ---------------- aggregation ----------------
    "analysis.py": (
        "aggregate/analysis.py",
        [
            (
                "import argparse\nimport pandas as pd\nimport numpy as np\nfrom pathlib import Path\n"
                "import matplotlib.pyplot as plt\nimport scienceplots\n\nplt.style.use('science')",
                "import argparse\nimport warnings\nfrom pathlib import Path\n\n"
                "import numpy as np\nimport pandas as pd\nimport matplotlib.pyplot as plt\nimport scienceplots\n\n"
                "from leafem.config import DATA_PATH, RAW_RESULT_FILES_PATH, RESULTS_PATH\n\n"
                "try:  # port rewrite: an unavailable style must not break aggregation (headless CI)\n"
                "    plt.style.use('science')\n"
                "except (OSError, ValueError) as _exc:  # pragma: no cover\n"
                '    warnings.warn(f"science style unavailable ({_exc}); using matplotlib defaults")',
                "packaged imports + headless-safe style load (a style can never change a table)",
            ),
            (
                "    plt.style.use('science')\n",
                "    plt.style.use('science')\n"
                "    # port rewrite: scienceplots turns on text.usetex, so every savefig()\n"
                "    # shells out to `latex` — absent on compute nodes, where the L3 replay\n"
                "    # runs.  Figures are a rendering concern, never a number.\n"
                "    plt.rcParams['text.usetex'] = False\n",
                "headless-safe: no TeX on the cluster (plots only, no numeric effect)",
            ),
            (
                'DEFAULT_RAW_PATH = "{upstream_root}/results/raw"',
                "DEFAULT_RAW_PATH = str(RAW_RESULT_FILES_PATH)",
                "no hardcoded cluster paths (M-03)",
            ),
            (
                'RESULTS_DIR = Path("{upstream_root}/results")',
                "# Module global on purpose: the provenance audit and the L3 ladder point the whole\n"
                "# aggregation at another directory by rebinding this, never by editing the code.\n"
                "RESULTS_DIR = RESULTS_PATH",
                "aggregation output dir configurable",
            ),
            (
                'DATA_INDEX_PATH = Path("{upstream_root}/data/data_index.csv")',
                "DATA_INDEX_PATH = DATA_PATH / 'data_index.csv'",
                "no hardcoded cluster paths",
            ),
            (
                '    summary.to_csv(\n        f"{upstream_root}/results/summary{suffix}.csv",\n        index=False,\n    )',
                "    summary.to_csv(RESULTS_DIR / f'summary{suffix}.csv', index=False)",
                "same file name, one global output dir",
            ),
            (
                '        .to_csv(\n            f"{upstream_root}/results/average_rank{suffix}.csv",\n            index=False,\n        )',
                "        .to_csv(RESULTS_DIR / f'average_rank{suffix}.csv', index=False)",
                "same file name, one global output dir",
            ),
            (
                '    win_matrix.to_csv(f"{upstream_root}/results/win_matrix{suffix}.csv")',
                "    win_matrix.to_csv(RESULTS_DIR / f'win_matrix{suffix}.csv')",
                "same file name, one global output dir",
            ),
        ],
    ),
    "schumacher_stats.py": ("aggregate/stats.py", []),
    "create_latex.py": (
        "aggregate/latex.py",
        [
            (
                "import argparse\nimport pandas as pd\nimport numpy as np",
                "import argparse\nimport os\n\nimport pandas as pd\nimport numpy as np\n\n"
                "from leafem.config import DATA_PATH, RESULTS_PATH",
                "no hardcoded absolute paths (M-03); the table input/output now follow the repo config",
            ),
            (
                "df = pd.read_csv('{upstream_root}/results/pivot_AE_binary.csv', index_col=0)",
                "df = pd.read_csv(\n"
                "    os.environ.get('LEAFEM_PIVOT_AE_BINARY', str(RESULTS_PATH / 'pivot_AE_binary.csv')),\n"
                "    index_col=0,\n"
                ")",
                "input = the pivot produced by `leafem aggregate` (or a --raw-path replay)",
            ),
            (
                "datasets = pd.read_csv('{upstream_root}/data/datasets.csv', sep=';')",
                "datasets = pd.read_csv(DATA_PATH / 'datasets.csv', sep=';')",
                "no hardcoded absolute paths",
            ),
            (
                "with open('table_output.tex', 'w') as f:",
                "with open(RESULTS_PATH / 'tables' / 'table_output.tex', 'w') as f:",
                "CWD-relative output (M-03) -> results/tables/",
            ),
        ],
    ),
    "create_latex_rank.py": (
        "aggregate/latex_rank.py",
        [
            (
                "import argparse\nimport pandas as pd\nimport numpy as np",
                "import argparse\nimport os\n\nimport pandas as pd\nimport numpy as np\n\n"
                "from leafem.config import DATA_PATH, RESULTS_PATH",
                "no hardcoded absolute paths (M-03)",
            ),
            (
                "df = pd.read_csv('{upstream_root}/results/pivot_AE_binary.csv', index_col=0)",
                "df = pd.read_csv(\n"
                "    os.environ.get('LEAFEM_PIVOT_AE_BINARY', str(RESULTS_PATH / 'pivot_AE_binary.csv')),\n"
                "    index_col=0,\n"
                ")",
                "input = the pivot produced by `leafem aggregate`",
            ),
            (
                "datasets = pd.read_csv('{upstream_root}/data/datasets.csv', sep=';')",
                "datasets = pd.read_csv(DATA_PATH / 'datasets.csv', sep=';')",
                "no hardcoded absolute paths",
            ),
            (
                "with open('table_output_adj.tex', 'w') as f:",
                "with open(RESULTS_PATH / 'tables' / 'table_output_adj.tex', 'w') as f:",
                "CWD-relative output (M-03) -> results/tables/",
            ),
        ],
    ),
}

FACADES = {
    # package layout of plan §4 re-exporting the frozen engine, so that no runner
    # reaches into `_frozen` directly.
    "trees/__init__.py": (
        '"""Tree builders (plan §4 `trees/`).  Re-exports of the frozen engine."""\n'
        "from leafem._frozen.tree import ClassificationTree\n"
        "from leafem._frozen.tree_variants import (\n"
        "    ClassificationQuantificationBalancingTree,\n"
        "    ConditionNumberTree,\n"
        "    QuantificationErrorBalancingTree,\n"
        "    RandomForestTree,\n"
        ")\n\n"
        '__all__ = [\n'
        '    "ClassificationTree",\n'
        '    "QuantificationErrorBalancingTree",\n'
        '    "ClassificationQuantificationBalancingTree",\n'
        '    "ConditionNumberTree",\n'
        '    "RandomForestTree",\n'
        "]\n"
    ),
    "pruning/__init__.py": (
        '"""Calibration-support pruning (plan §4 `pruning/`).  Re-export of the frozen engine.\n\n'
        "The *single* pruning implementation used by the production runner is\n"
        "`CalibrationSupportPrunedTree`; the ensemble runner still carries its own\n"
        "older redirect-style pruner (issue A-06) — it is frozen, not shared.\n"
        '"""\n'
        "from leafem._frozen.tree import (\n"
        "    CalibrationSupportPrunedTree,\n"
        "    DictTreeAdapter,\n"
        "    PrunableTreeAdapter,\n"
        "    SklearnTreeAdapter,\n"
        ")\n\n"
        '__all__ = [\n'
        '    "CalibrationSupportPrunedTree",\n'
        '    "PrunableTreeAdapter",\n'
        '    "SklearnTreeAdapter",\n'
        '    "DictTreeAdapter",\n'
        "]\n"
    ),
}


def sha256_of(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def apply_rewrites(src_name: str, text: str, rewrites,
                   upstream_root: Path | None = None) -> tuple[str, list[dict]]:
    """Apply the declared rewrites for one file, in order, each anchored exactly once.

    ``upstream_root`` expands UPSTREAM_ROOT_TOKEN in an anchor, so the table can quote upstream's
    hard-coded checkout path without this repository storing one.  The anchor hash recorded in
    PORT_MANIFEST.json is taken AFTER expansion, which is what makes a re-run on another machine
    comparable with the shipped manifest.
    """
    applied = []
    for old, new, reason in rewrites:
        if UPSTREAM_ROOT_TOKEN in old or UPSTREAM_ROOT_TOKEN in new:
            if upstream_root is None:
                raise SystemExit(
                    f"{src_name}: a rewrite quotes {UPSTREAM_ROOT_TOKEN}, so this run needs "
                    f"--upstream <the source study's checkout> (publicly: {UPSTREAM_REPO})")
            old = old.replace(UPSTREAM_ROOT_TOKEN, str(upstream_root))
            new = new.replace(UPSTREAM_ROOT_TOKEN, str(upstream_root))
        n = text.count(old)
        if n != 1:
            raise SystemExit(
                f"{src_name}: rewrite anchor found {n} times (need exactly 1):\n{old[:200]!r}"
            )
        text = text.replace(old, new)
        applied.append({"anchor_sha256": sha256_of(old), "reason": reason})
    for name, reason in DROPS.get(src_name, []):
        text = _drop_toplevel(text, name, src_name)
        applied.append({"anchor_sha256": sha256_of(name), "reason": reason})

    ast.parse(text)  # a rewrite that breaks syntax must fail here, not in CI
    return text, applied


def port_file(upstream: Path, rel_src: str) -> tuple[str, str, list, str]:
    if rel_src not in PORT_MAP:
        raise KeyError(rel_src)
    rel_dest, rewrites = PORT_MAP[rel_src]
    text, origin = read_upstream(upstream, rel_src)
    ported, applied = apply_rewrites(rel_src, text, rewrites, upstream)
    body = HEADER.format(
        src=rel_src, origin=origin, sha_in=sha256_of(text), sha_out=sha256_of(ported)
    ) + ported
    return rel_dest, body, applied, origin


def port_head_variant(upstream: Path) -> tuple[str, str, list, str]:
    """The committed QE-tree builder, verbatim, under a name that says what it is.

    The working tree and HEAD disagree about how a quantification-error tree is grown
    (the study's HEAD commit of 2026-06-13 00:50 is titled "found another bug with qtree. gotta
    fix before rerunning"), so
    both frontiers are pinned in tests/unit/test_pruning_invariants.py and neither file
    may change shape without a golden diff.
    """
    rel_src, rel_dest = HEAD_VARIANT
    blob = git(upstream, "show", f"HEAD:{rel_src}")
    if blob is None:
        raise KeyError(f"{rel_src} not in HEAD")
    text = blob.decode("utf-8")
    ast.parse(text)
    # Named by role, not by revision: the sha of the source study's commit is its filesystem-free
    # identifier in the study's own history, and nothing in this deposit can resolve it.  What the
    # file IS — the committed builder, against the working-tree one beside it — is the fact.
    origin = "git:HEAD of the source study (committed blob; the working tree differs — divergent variant)"
    body = HEADER.format(
        src=f"{rel_src}  [COMMITTED BLOB, not the last-run state]",
        origin=origin,
        sha_in=sha256_of(text),
        sha_out=sha256_of(text),
    ) + text
    return rel_dest, body, [], origin


def sha_in_of(upstream: Path, rel_src: str, ported_body: str) -> str:
    """The sha of the upstream text this port was cut from, recovered from its header."""
    import re as _re

    m = _re.search(r"^# Upstream sha256: ([0-9a-f]{64})$", ported_body, _re.M)
    return m.group(1) if m else "unknown"


def ensure_init(pkg_dir: Path) -> None:
    init = pkg_dir / "__init__.py"
    if not init.exists():
        init.write_text("", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", type=Path, default=DEFAULT_UPSTREAM)
    ap.add_argument("--check", action="store_true", help="verify parity, do not write")
    ap.add_argument("--rev", default=None,
                    help="port tracked files as of this git revision instead of the working "
                         "tree (inspection only: the frozen baseline is the working tree)")
    args = ap.parse_args()

    upstream: Path = args.upstream.resolve()
    if not upstream.is_dir():
        raise SystemExit(f"upstream not found: {upstream}")

    pkg = REPO_ROOT / "src" / "leafem"
    # No checkout path and no revision sha: both would describe the machine that ran the port and
    # resolve for nobody else.  What survives is what a reader can verify -- the public location of
    # the study, and per file the sha256 of the exact upstream bytes the port was cut from.
    manifest: dict = {
        "upstream_repository": UPSTREAM_REPO,
        "upstream_revision": ("committed HEAD of the source study as of the port (2026-06-13); its "
                              "sha is deliberately not restated here -- the per-file sha_in values "
                              "below identify the exact bytes"),
        "upstream_checkout": ("the --upstream directory of whoever ran the port; not recorded, "
                              "because a path of that kind is a fact about one machine"),
        "files": [],
    }
    bad = 0

    global SOURCE_REV
    SOURCE_REV = args.rev
    jobs = [(rel, port_file(upstream, rel)) for rel in PORT_MAP]
    jobs.append((HEAD_VARIANT[0], port_head_variant(upstream)))
    for rel_src, (rel_dest, body, applied, origin) in jobs:
        dest = pkg / rel_dest
        if args.check:
            if not dest.is_file():
                print(f"MISSING  {rel_dest}")
                bad += 1
                continue
            current = dest.read_text(encoding="utf-8")
            if current != body:
                print(f"DRIFTED  {rel_dest} (differs from upstream + declared rewrites)")
                bad += 1
                continue
            print(f"ok       {rel_dest}")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            ensure_init(dest.parent)
            dest.write_text(body, encoding="utf-8")
            print(f"ported   {rel_src} -> src/leafem/{rel_dest} ({len(body)} B)")
        manifest["files"].append(
            {
                "upstream": rel_src,
                "ported": f"src/leafem/{rel_dest}",
                "origin": origin,
                "sha_in": sha_in_of(upstream, rel_src, body),
                "sha_out": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                "rewrites": applied,
            }
        )

    if not args.check:
        for rel_dest, content in FACADES.items():
            dest = pkg / rel_dest
            dest.parent.mkdir(parents=True, exist_ok=True)
            ensure_init(dest.parent)
            dest.write_text(content, encoding="utf-8")
            print(f"wrote    src/leafem/{rel_dest}")
        (pkg / "PORT_MANIFEST.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        print("wrote    src/leafem/PORT_MANIFEST.json")

    if args.check and bad:
        print(f"\n{bad} ported file(s) drifted from upstream")
        return 1
    return 0


def git_head(upstream: Path) -> str | None:
    head = upstream / ".git" / "HEAD"
    try:
        ref = head.read_text().strip()
        if ref.startswith("ref: "):
            return (upstream / ".git" / ref[5:].strip()).read_text().strip()
        return ref
    except OSError:
        return None


if __name__ == "__main__":
    sys.exit(main())
