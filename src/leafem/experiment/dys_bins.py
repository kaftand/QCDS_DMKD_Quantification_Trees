"""Bin-count selection for QuaPy's DyS, by the same criterion the KDEy bandwidth arms use.

Why this exists
---------------
DyS (``quapy.method.aggregative.DyS``) histograms the positive-class posteriors of the frozen
pruned tree at a single resolution, ``n_bins``.  Nothing in this repo chooses that number: quapy's
constructor default is 8, every landed ``dys`` row was built without ever passing ``n_bins``
(verified cell by cell over the landed rows when the grid below was cut), and the
``LEAFEM_N_BINS=10`` exported by the QuaPy-0.2.3 submission script is read by no code in this
repo or in quapy.  So the published-adjacent DyS column has an unselected hyperparameter, while its sibling
KDEy column has a per-cell selected one.  This module gives DyS the selection KDEy has.

HDy is deliberately NOT here.  ``quapy`` HDy hardcodes ``bins = np.linspace(10,110,11)`` and
returns the MEDIAN of the eleven estimates -- that median IS the published aggregation rule, so
replacing it with a selected rung is a different estimator, not that estimator retuned.  DyS has
one rung and no aggregation, so tuning it is the parameter swap it looks like.

What "the same way" means, precisely
-----------------------------------
The criterion is ``kde_bandwidth.shifted_bag_errors``, imported and called -- not copied.  Bags
are drawn at prevalences independent of the calibration set (``rng.dirichlet(np.ones(n_classes))``),
rows are drawn per class WITH replacement, each bag is split per class into the part that fits the
estimator and the part that gets quantified, and a candidate is scored by MAE against the empirical
prevalence of the part quantified (Moreo, Gonzalez & del Coz 2024, s.5.3).  Every candidate is
fitted and scored through the same DyS call the final estimate uses, so the selection cannot drift
from the method being tuned.  Only the object under test changes: a bandwidth instead of a bin
count.

Because the bag machinery is shared by import, the two selections cannot diverge: the draw order,
the per-class split, the MAE, the per-candidate ``try/except -> continue``, the "empty dict means
the protocol is undefined for this unit" signal, and the ``min((error, grid index))`` tie-break
toward the coarser end are one implementation, not two that were checked against each other.

Fallbacks are returned, never raised.  The caller is the frozen runner's ``hdx`` branch, whose
``except Exception: continue`` would silently drop the cell's row -- the worst possible outcome of
a selection failure is a missing cell wearing no evidence that anything went wrong.  A fallback
therefore comes back with a status that says which kind it is, and every one of them is a
refusal-eligible provenance value (see ``FALLBACK_STATUSES``).

Test labels are never opened here: bags come from the calibration split, the quantifier's
``quantify`` takes no labels, and the choice is frozen before anything downstream sees the test set.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from leafem.experiment.kde_bandwidth import shifted_bag_errors

# --- the arm's fixed knobs -----------------------------------------------------------------
DEFAULT_N_BINS = 8          # quapy DyS's constructor default: the value every landed dys row has
MIN_PER_CLASS = 5           # a class with fewer calibration rows than this cannot be scored at all
N_BAGS = 5                  # bags per cell, as in the bwapp bandwidth arms (arm_params.json n_bags)
BAG_SIZE = 1000             # rows per bag, as in those arms (bag_pool_cap 1000)

# --- the grid ------------------------------------------------------------------------------
def _octave_grid(lo: int, hi: int) -> tuple:
    """Rungs at half-octaves (ratio sqrt(2)) from lo to hi, deduplicated after rounding.

    Geometric, not arithmetic, because the knob's meaningful unit is bins-per-atom: a support-pruned
    tree with L retained leaves exposes at most L distinct posteriors, so a rung ratio under sqrt(2)
    buys an almost-identical occupancy vector and wastes a candidate, while a wider ratio leaves a
    regime untested.  Every rung is an int >= 2, so quapy's n_bins gets a value numpy accepts.
    """
    out, b = [], float(lo)
    while b <= hi + 1e-9:
        v = int(round(b))
        if v >= 2 and (not out or v != out[-1]):
            out.append(v)
        b *= 2.0 ** 0.5
    return tuple(out)


# 2 .. 256, fifteen rungs (2,3,4,6,8,11,16,23,32,45,64,91,128,181,256).  `_octave_grid` steps by
# sqrt(2) and 256*sqrt(2) = 362.04 > 362, so the top rung is 256 and NOT 362 — stated because the
# rung list is what matters and a reader who computes 2*sqrt(2)^k will get 362 as the sixteenth step.
# The measurements behind these two numbers came from a DyS bin-selection arm run over this
# design, whose rows are not part of this deposit; short form:
#   * the lower end 2 is the DyS paper's own floor (Maletzke et al., AAAI 2019 sweeps n_bins 2..110);
#   * 72.6% of benchmark binary cells have <= 10 retained leaves, so a ladder starting at 10 (quapy's
#     HDy rungs, and the whole useful part of DyS's own published sweep) is inert on most of the design;
#   * 22.3% of paper-side cells have MORE leaves than the top of that sweep, so a ceiling of 110 puts
#     a fifth of the paper design outside the admissible range by construction;
#   * the ceiling 256 is above where the optimum ever sat when it was looked for directly: on a
#     399-point ladder (2..400) over 15 cells spanning both registries and both calibration extremes,
#     the AE-minimising count had its 90th percentile at 49 and never exceeded 256
#     (oracle_peak.json: argmin_above_top = 0, argmin_below_floor = 0). A 110 ceiling would have been
#     defensible on that sample too; 256 costs one extra candidate and buys the edge status instead.
#   * 8 is quapy's default and is on the grid, which makes "how often does selection leave the default
#     alone" a reportable number rather than an assertion (probe: 6.0% of selected cells).
BINS_GRID: tuple = _octave_grid(2, 362)

# A dense ladder used only by probes, to measure what any grid could have achieved (the ORACLE).
FINE_GRID: tuple = tuple(range(2, 401))

# --- statuses -------------------------------------------------------------------------------
STATUS_SELECTED = "selected"
STATUS_GRID_EDGE = "selected_at_grid_edge"
STATUS_FIXED = "fixed"                                # selection switched off for this arm
STATUS_TOO_SMALL = "fallback_class_too_small"          # < MIN_PER_CLASS calibration rows in a class
STATUS_ALL_FAILED = "fallback_all_candidates_failed"   # every candidate raised; protocol ran, found nothing
STATUS_NOT_BINARY = "fallback_not_binary"              # DyS is binary-only; defensive, the host branch guards
STATUS_SELECT_ERROR = "fallback_selection_error"       # the selection itself raised (never expected)

#: Rows a table builder may swap in.  `selected_at_grid_edge` is a real selection whose winner was
#: picked by the grid's end rather than by the data, so it is *selectable* but must be reportable:
#: `allow_grid_edge=False` is the stricter gate.
SELECTED_STATUSES: tuple = (STATUS_SELECTED, STATUS_GRID_EDGE)

#: Every other value `dys_bins_status` can take.  A row in this set does not carry a selection, and
#: a builder that swaps a tuned column in on a 1-to-1 key-set assert (which is all build_merged_
#: paper_tables.py checks today) would swap these in exactly as happily as a selected one.  That is
#: the hole `require_selected_rows` closes.
FALLBACK_STATUSES: tuple = (STATUS_TOO_SMALL, STATUS_ALL_FAILED, STATUS_NOT_BINARY,
                            STATUS_SELECT_ERROR, STATUS_FIXED)

COLUMNS = ("dys_n_bins", "dys_bins_status")   # additive provenance, never reusing kde_* names


@dataclass
class BinsChoice:
    n_bins: int
    status: str
    mean_error: float
    table: dict = field(default_factory=dict)     # candidate -> list of per-bag MAE
    n_bags: int = 0
    detail: str = ""                              # exception text for fallback_selection_error

    @property
    def n_bins_str(self) -> str:
        return str(self.n_bins)

    @property
    def selected(self) -> bool:
        return self.status in SELECTED_STATUSES


def parse_bins_grid(spec: str, default: Sequence[int] = BINS_GRID) -> tuple:
    """Parse "2,4,8" into (2,4,8); an empty spec means the module's own grid.

    Rejects anything a histogram cannot take: non-integers, counts below 2 (a single bin carries no
    information about the shape at all), and counts above 100000 (np.histogram would allocate a
    vector the size of the target for nothing).  Kept as ints, not floats: `n_bins` is an index
    count and quapy hands it straight to numpy.
    """
    if not str(spec).strip():
        return tuple(default)
    out = []
    for tok in str(spec).split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            v = int(tok)
        except ValueError:
            raise ValueError(f"bin count {tok!r} is not an integer") from None
        if v < 2:
            raise ValueError(f"bin count {v} < 2: one bin cannot represent a distribution")
        if v > 100000:
            raise ValueError(f"bin count {v} > 100000: histogram arrays that wide are a bug")
        out.append(v)
    if not out:
        raise ValueError(f"bin-count grid {spec!r} parses to nothing")
    return tuple(out)


def dys_at_bins(clf, X_fit, y_fit, X_target, n_bins: int):
    """DyS at one explicit bin count, fitted on (X_fit,y_fit) and quantifying X_target.

    The same constructor arguments the runner's hdx branch passes to HDy, so the candidate under
    selection and the final estimate are computed by identical code.  Used by the probe to prove
    that the count a selection reports is the count that produced the row.
    """
    from quapy.method.aggregative import DyS          # same import site as the runner

    model = DyS(classifier=clf, fit_classifier=False, val_split=(X_fit, y_fit), n_bins=int(n_bins))
    model.fit(X_fit, y_fit)
    return np.asarray(model.quantify(X_target), dtype=float).ravel()


class _DysCandidate:
    """The ``(candidate) -> .fit(X,y) / .quantify(X)`` shape ``shifted_bag_errors`` expects.

    ``shifted_bag_errors`` owns the bag loop and calls ``factory(b)`` then ``model.fit(X_bag, y_bag)``
    -- so the bag's own fit rows arrive at ``fit``, exactly as they do for KDEyML, whose val_split is
    likewise set from the bag.  Nothing is re-fitted on the outside and the classifier stays the
    already-fitted tree the experiment is about (``fit_classifier=False``); GridSearchQ is still not
    usable because it clones and refits the classifier.
    """

    def __init__(self, clf, n_bins: int, random_state: int):
        self.clf = clf
        self.n_bins = int(n_bins)
        self.random_state = random_state

    def fit(self, X, y):
        from quapy.method.aggregative import DyS

        self.model = DyS(classifier=self.clf, fit_classifier=False,
                         val_split=(np.asarray(X), np.asarray(y)), n_bins=self.n_bins)
        self.model.fit(X, y)
        return self

    def quantify(self, X):
        return np.asarray(self.model.quantify(X), dtype=float).ravel()


def select_dys_bins_bags(clf, X_val, y_val, classes=None, grid: Sequence[int] = BINS_GRID,
                         n_bags: int = N_BAGS, bag_size: int = BAG_SIZE,
                         random_state: int = 0, min_per_class: int = MIN_PER_CLASS,
                         fallback_bins: int = DEFAULT_N_BINS) -> BinsChoice:
    """Pick DyS's bin count by the KDEy paper's own model-selection procedure.

    Mirror of ``kde_bandwidth.select_kde_bandwidth_bags`` in every respect that is not a bin count:
    the same bags, the same scoring, the same ``min((error, grid index))`` tie-break toward the
    coarser rung, and the same rule that a winner at ``grid[0]`` or ``grid[-1]`` means the admissible
    range chose the value and not the data.  Differences, all of them deliberate:

    * the fallback value is ``DEFAULT_N_BINS`` (8), not a bandwidth;
    * a selection that raises comes back as ``fallback_selection_error`` with the text in ``detail``
      instead of propagating into a runner branch that would drop the row;
    * non-binary units are refused by name rather than silently scored.
    """
    grid = tuple(int(b) for b in grid)
    if len(grid) != len(set(grid)):
        raise ValueError(f"bin-count grid {grid} repeats a rung; the tie-break would be ambiguous")

    y = np.asarray(y_val)
    if classes is None:
        classes = getattr(clf, "classes_", None)
    classes = list(np.asarray(classes).ravel())
    if len(classes) != 2:
        # DyS is in quapy.method.BINARY_METHODS and the host branch guards this; reaching here means
        # the guard moved, which is a structural change and must be visible in the data, not crash.
        return BinsChoice(fallback_bins, STATUS_NOT_BINARY, float("nan"), {}, 0,
                          detail=f"{len(classes)} classes; DyS is binary-only")

    try:
        errors = shifted_bag_errors(
            clf, X_val, y, classes, grid=grid, n_bags=n_bags, bag_size=bag_size,
            random_state=random_state, min_per_class=min_per_class,
            kde_factory=lambda b: _DysCandidate(clf, b, random_state))
    except Exception as exc:                                       # noqa: BLE001 -- recorded, never raised
        return BinsChoice(fallback_bins, STATUS_SELECT_ERROR, float("nan"), {}, 0,
                          detail=f"{type(exc).__name__}: {exc}")

    if not errors:                       # empty dict, not a dict of empty lists: undefined here
        return BinsChoice(fallback_bins, STATUS_TOO_SMALL, float("nan"), {}, n_bags,
                          detail=f"a class holds fewer than {min_per_class} calibration rows")
    scored = {b: float(np.mean(v)) for b, v in errors.items() if v}
    if not scored:
        return BinsChoice(fallback_bins, STATUS_ALL_FAILED, float("nan"), errors, n_bags,
                          detail="every candidate raised")

    best = min(grid, key=lambda b: (scored[b], list(grid).index(b)) if b in scored else (np.inf, 0))
    status = STATUS_GRID_EDGE if best in (grid[0], grid[-1]) else STATUS_SELECTED
    return BinsChoice(best, status, scored[best], errors, n_bags)


# ---- the gate a table builder calls ---------------------------------------------------------
def require_selected_rows(df, arm: str = "", family: str = "", status_col: str = "dys_bins_status",
                          bins_col: str = "dys_n_bins", grid: Sequence[int] = BINS_GRID,
                          allow_grid_edge: bool = True):
    """Return only the rows whose bin count was actually selected; refuse the rest.

    ``build_merged_paper_tables.py`` swaps the tuned KDEy column in on the single assertion that the
    two arms' key-sets are equal, and ``grep -rn kde_bw_status scripts/ src/`` shows nothing in the
    builder reads the status at all -- a tuned arm whose cells fell back would be swapped in exactly
    as happily as one that selected.  This is the check that was missing, written against the DyS
    columns so it can be applied before any DyS table is built.

    It raises instead of filtering quietly: a column whose fallback share is a third of the design is
    not a tuned column, and the count of dropped rows belongs in the build log, not in the reader's
    inference.  Returns ``(rows, report_dict)``.
    """
    if status_col not in df.columns:
        raise KeyError(f"{arm or 'arm'}: no {status_col!r} column, so nothing proves these rows are "
                       "selected rather than defaulted; refusing to build a tuned column from them.")
    seen = set(df[status_col].astype(str))
    unknown = seen - set(SELECTED_STATUSES) - set(FALLBACK_STATUSES)
    if unknown:
        raise ValueError(f"{arm or 'arm'}: unexplained {status_col} values {sorted(unknown)}")

    allowed = set(SELECTED_STATUSES) if allow_grid_edge else {STATUS_SELECTED}
    st = df[status_col].astype(str)
    keep = st.isin(allowed)
    report = {
        "arm": arm, "family": family, "rows": int(len(df)),
        "kept": int(keep.sum()),
        "dropped_by_status": {str(s): int(n) for s, n in df.loc[~keep, status_col].value_counts().items()},
        "share_grid_edge": float(st.eq(STATUS_GRID_EDGE).mean()) if len(df) else 0.0,
        "statuses": {str(s): int(n) for s, n in df[status_col].value_counts().items()},
    }
    if bins_col in df.columns:
        gset = set(int(b) for b in grid)
        off = ~df[bins_col].astype(int).isin(gset)
        if off.any():
            raise ValueError(f"{arm or 'arm'}: {int(off.sum())} rows carry a bin count outside the grid "
                             f"{sorted(gset)} (found {sorted(set(df.loc[off, bins_col]))}) -- the grid the "
                             "arm was run with is not the grid being asserted.")
        report["n_bins_counts"] = {int(k): int(v) for k, v in df.loc[keep, bins_col].astype(int)
                                   .value_counts().sort_index().items()}
    if not keep.any():
        raise ValueError(f"{arm or 'arm'}: no selected rows at all "
                         f"({report['dropped_by_status']}); this arm did not tune anything.")
    return df.loc[keep].copy(), report
