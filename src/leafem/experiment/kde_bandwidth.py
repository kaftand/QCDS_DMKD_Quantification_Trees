"""Cross-validated bandwidth selection for QuaPy's KDEy (the "kdey" estimator in the tables).

Why this exists
---------------
The runner passes one hard-coded bandwidth (--kde-bandwidth, default 0.05) to every dataset in the registry, from
adult's 45k rows to wine's 6.5k, and KDEy's bandwidth is a real length scale on the classifier's score
distribution: it is the width of the kernel placed on each class's score samples, in score units. A single value
cannot be right for trees whose score histograms differ, which is a plausible reason for kdey's rank rather than
evidence against it.

Protocol
--------
Selection sees only the classifier's training and calibration data, never the test set. The classifier arrives
already fitted and is never re-fitted (fit_classifier=False): the tree IS the object of study, so a selection
procedure that could change it would be measuring something else. Every candidate bandwidth is fitted and scored
through the same KDEyML call the final estimate uses, so the CV cannot drift from the method being tuned.

Two variants, because the obvious version has a trap
----------------------------------------------------
"Merging train and calibration before cross-validating" is the natural way to get enough data to resolve a length
scale, and it is what the analysis was sketched as. The trap: if the folds partition the merged pool, a held-out
fold can contain training rows, whose scores are in-sample for this classifier. An overfit tree pushes in-sample
scores toward 0 and 1, so the held-out density looks artificially spiky and CV prefers a narrow bandwidth — it
would select the overfitting signature instead of the score scale, hardest on exactly the small datasets where
bandwidths matter most.

So folds here always partition the CALIBRATION set, which is out-of-sample for the classifier, and merge_train
controls only whether training scores join the mixture FIT. merge_train=False is plain CV on the calibration set;
merge_train=True is the merged variant with the evaluation leak removed. The two are compared on real units rather
than argued about, and the chosen value is recorded on every row.

Calibration alone is usually plenty of data here: at --val-fraction 0.40 even wine leaves ~2,600 rows, and the
kernel is fitted on 1-D scores, not on the 279 raw features.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
from sklearn.model_selection import StratifiedKFold

DEFAULT_BANDWIDTH = 0.05           # the runner's fixed default, and the fallback when selection cannot run
DEFAULT_GRID: tuple = (0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, "scott", "silverman")
# 'scott' and 'silverman' are quapy's own accepted strings (KDEBase.BANDWIDTH_METHOD), passed straight through to
# sklearn's KernelDensity, so they are free data-driven baselines next to the fixed floats.


@dataclass
class BandwidthChoice:
    bandwidth: object
    status: str                                  # selected | selected_at_grid_edge | fallback_default
    mean_error: float
    table: dict = field(default_factory=dict)    # candidate -> list of per-fold mean |Δprevalence|
    n_folds: int = 0

    @property
    def bandwidth_str(self) -> str:
        return str(self.bandwidth)


def _prior_of(y, classes) -> np.ndarray:
    y = np.asarray(y)
    return np.array([(y == c).mean() for c in classes], dtype=float)


def _subsample(n: int, cap: int, rng: np.random.Generator) -> np.ndarray:
    idx = np.arange(n)
    if cap and n > cap:
        idx = rng.choice(idx, size=cap, replace=False)
    return np.sort(idx)


def _gammas() -> tuple:
    """Prevalence warps a held-out fold is scored under, from LEAFEM_KDE_BW_GAMMAS (default "1.0").

    1.0 means "score the fold at its own prevalence", i.e. plain cross-validation.  Raising gamma sharpens a fold
    toward its majority class, lowering it flattens the fold, so "0.5,1.0,2.0" scores a bandwidth for test sets
    whose prevalence differs from the calibration set's — the condition the paper's table actually scores under,
    since dt_ratio and the distribution cells shift prevalence by design.  A bandwidth that best matches a
    same-prevalence holdout need not be the one that transfers to a shifted one, and that is the candidate
    explanation for why plain CV picked worse-than-default widths.

    Read from the environment, in the LEAFEM_TREE_SUPPORT mould, so a probe can ablate it without a second edit
    to the ported engine. Empty or garbage falls back to (1.0,), never to an empty warp list.
    """
    out = []
    for tok in os.environ.get("LEAFEM_KDE_BW_GAMMAS", "1.0").split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            g = float(tok)
        except ValueError:
            continue
        if g > 0:
            out.append(g)
    return tuple(out) or (1.0,)


def _warp_prior(prior, gamma: float) -> np.ndarray:
    p = np.asarray(prior, dtype=float)
    if gamma == 1.0:
        return p
    w = p ** gamma
    s = float(w.sum())
    return w / s if np.isfinite(s) and s > 0 else p


def _resample_to_prior(X, y, classes, target, rng):
    """Draw a set whose class mix matches `target`, with replacement per class: a minority class in a small fold
    may not have enough rows to reach the requested share otherwise, and dropping the class entirely would change
    the problem being scored rather than its prevalence."""
    X, y = np.asarray(X), np.asarray(y)
    xs, ys = [], []
    n = max(len(y), len(classes))
    for j, c in enumerate(classes):
        rows = np.flatnonzero(y == c)
        want = int(round(n * float(target[j])))
        if rows.size == 0 or want <= 0:
            continue
        xs.append(X[rng.choice(rows, size=want, replace=True)])
        ys.append(np.full(want, c))
    if not ys:
        return X, y
    return np.vstack(xs), np.concatenate(ys)


def select_kde_bandwidth(clf, X_train, y_train, X_val, y_val, classes,
                         grid: Sequence = DEFAULT_GRID, n_splits: int = 5, pool_cap: int = 2000,
                         random_state: int = 0, merge_train: bool = False,
                         kde_factory: Callable | None = None) -> BandwidthChoice:
    """Pick KDEy's bandwidth by cross-validated quantification error on the calibration set.

    Returns a BandwidthChoice whose status is honest about what happened: a winner sitting on the first or last
    grid entry is flagged, because that means the grid, not the data, picked the value; and if every candidate
    raised (tiny folds, a class missing from a fold, a quantifier returning NaNs) the caller gets the default back
    labelled as a fallback instead of a silent 0.05.

    kde_factory(bandwidth) -> fitted-able object with .fit(X, y) and .quantify(X) is injectable so this can be
    tested without quapy or a real classifier.
    """
    # No factory is built here on purpose. KDEyML takes a val_split for its own second stage, and a factory closed
    # over the whole calibration set would hand every fold its own held-out rows back — the exact leak this design
    # exists to avoid, entering through a side door. It is built per fold, over that fold's fit data only.

    X_val = np.asarray(X_val)
    y_val = np.asarray(y_val)
    rng = np.random.default_rng(random_state)
    val_idx = _subsample(len(y_val), pool_cap, rng)
    Xv, yv = X_val[val_idx], y_val[val_idx]

    Xtr = None
    if merge_train:
        # The training side gets its own budget instead of whatever the calibration side left over. With
        # pool_cap=2000 and a full calibration pool the leftover was exactly ONE row: merge_train was a no-op
        # that still looked like it had run, which is how two supposedly different variants came back with
        # byte-identical results.
        tr_idx = _subsample(len(np.asarray(y_train)), pool_cap, rng)
        Xtr, ytr = np.asarray(X_train)[tr_idx], np.asarray(y_train)[tr_idx]

    counts = np.bincount(np.searchsorted(np.asarray(classes), yv), minlength=len(classes))
    k = int(max(2, min(n_splits, counts.min() if counts.min() > 0 else 2)))

    errors: dict = {b: [] for b in grid}
    skf = StratifiedKFold(n_splits=k, shuffle=True, random_state=random_state)
    for tr_i, te_i in skf.split(Xv, yv):
        X_fit, y_fit = Xv[tr_i], yv[tr_i]
        if merge_train:
            X_fit = np.vstack([Xtr, X_fit])
            y_fit = np.concatenate([ytr, y_fit])
        X_h, y_h = Xv[te_i], yv[te_i]
        true_prev = _prior_of(y_h, classes)

        factory = kde_factory
        if factory is None:
            from quapy.method.aggregative import KDEyML                   # same import site as the runner

            def factory(bandwidth, _X=X_fit, _y=y_fit):                   # noqa: F811
                return KDEyML(classifier=clf, fit_classifier=False, val_split=(_X, _y),
                              bandwidth=bandwidth, random_state=random_state)

        gammas = _gammas()
        for b in grid:
            errs = []
            for gamma in gammas:
                # gamma 1.0 leaves the fold exactly as it is, so the default behaviour stays bit-identical to
                # plain cross-validation and the existing tests still describe what the code does.
                X_s, y_s = (X_h, y_h) if gamma == 1.0 else _resample_to_prior(
                    X_h, y_h, classes, _warp_prior(true_prev, gamma), rng)
                target = _prior_of(y_s, classes)
                try:
                    model = factory(b)          # rebuilt per warp: fit() mutates the model
                    model.fit(X_fit, y_fit)
                    p = np.asarray(model.quantify(X_s), dtype=float).ravel()
                    if p.size != target.size or not np.all(np.isfinite(p)):
                        raise ValueError(f"quantifier returned {p.size} values")
                    errs.append(float(np.abs(p - target).mean()))
                except Exception:                                          # noqa: BLE001 — per-candidate, recorded
                    break                                                  # a candidate broken at one warp is discarded
            if errs:
                errors[b].extend(errs)

    scored = {b: float(np.mean(v)) for b, v in errors.items() if v}
    if not scored:
        return BandwidthChoice(DEFAULT_BANDWIDTH, "fallback_default", float("nan"), errors, k)

    best = min(grid, key=lambda b: (scored[b], list(grid).index(b)) if b in scored else (np.inf, 0))
    status = "selected_at_grid_edge" if best in (grid[0], grid[-1]) else "selected"
    return BandwidthChoice(best, status, scored[best], errors, k)


def parse_bandwidth_grid(spec: str) -> tuple:
    """Parse "0.005,0.05,scott" into (0.005, 0.05, "scott").

    Names are kept as strings on purpose: quapy accepts 'scott' and 'silverman' and hands them to sklearn, so a
    data-driven rule is a candidate next to the fixed widths rather than a separate code path.
    """
    out = []
    for tok in str(spec).split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            v = float(tok)
        except ValueError:
            if tok not in ("scott", "silverman"):
                raise ValueError("bandwidth %r is neither a float nor one of scott/silverman" % tok) from None
            v = tok
        if isinstance(v, float) and not (0 < v < 1):
            raise ValueError("bandwidth %s outside the open interval (0,1) that KDEy requires" % v)
        out.append(v)
    if not out:
        # Empty is meaningful, not an error: the CLI default is the empty string precisely so that the selector
        # picks its own grid (THEIR_GRID), instead of the caller having to repeat those twenty numbers.
        return ()
    return tuple(out)


THEIR_GRID: tuple = tuple(round(0.01 * k, 3) for k in range(1, 21))
# The bandwidth grid of Moreo, Gonzalez & del Coz (2024), section 5.3: h in {0.01, 0.02, ..., 0.20}, twenty points,
# chosen so KDEy spends the same model-selection budget the histogram baselines spend on their bin count. Nothing
# in it exceeds 0.2, and that boundary is load-bearing: measured here on the paper registry, widths from 0.35 up
# collapse KDEy's estimate onto a vertex of the simplex on many datasets (pred = 1,0,0,0 against a true
# 0.65,0.25,0.05,0.05, an AE of exactly 0.700), and scott/silverman fall in that regime by construction. The
# authors report having tried those two heuristics "with no success" (section 5.5), which this reproduces.


def shifted_bag_errors(clf, X_val, y_val, classes, grid: Sequence = THEIR_GRID, n_bags: int = 5,
                       bag_size: int = 1000, random_state: int = 0, kde_factory=None,
                       min_per_class: int = 5) -> dict:
    """Quantification-oriented model selection in the sense of the KDEy paper (section 5.3), over bags whose
    prevalence is drawn independently of the calibration prevalence.

    Per candidate width: draw a bag with a Dirichlet(1,...,1) prior -- so its prevalence is almost never the
    calibration one -- split it per class into a labelled part, on which the quantifier including its KDE mixture
    is fitted, and a part to quantify, and record the mean absolute error against the empirical prevalence of the
    part that was quantified. The shifted prevalence is the entire point, and the reason plain cross-validation
    was the wrong test: a width chosen on a holdout at the calibration prevalence is optimal for a condition that
    quantification deliberately never presents.

    The classifier arrives fitted and stays fitted (fit_classifier=False with a tuple val_split), so the selection
    scores the tree the experiment is about. GridSearchQ is not used because it clones and refits, which would
    substitute a different classifier for the one under study.

    Returns candidate -> list of per-bag MAE, mirroring BandwidthChoice.table. A class with fewer than
    min_per_class calibration rows yields an empty table rather than a selection over a reduced class set: that
    would be answering a different question and calling it the same one.
    """
    X, y = np.asarray(X_val), np.asarray(y_val)
    classes = list(classes)
    rng = np.random.default_rng(random_state)
    errors: dict = {b: [] for b in grid}
    by_class = {c: np.flatnonzero(y == c) for c in classes}
    if any(len(v) < min_per_class for v in by_class.values()):
        # Empty dict, not a dict of empty lists: the caller has to tell this apart from a selection in which every
        # candidate raised. One means the protocol is undefined for this unit, the other means it ran and failed,
        # and a probe cannot interpret its own numbers without that difference. A class that never appears in the
        # calibration split is common here, because the design draws cells with a class at zero prevalence.
        return {}

    for _ in range(n_bags):
        prior = rng.dirichlet(np.ones(len(classes)))
        fit_idx, quant_idx = [], []
        for c in classes:
            want = max(2 * min_per_class, int(round(bag_size * float(prior[classes.index(c)]))))
            # Always with replacement, as APP draws: skipping it when the pool is big enough would make each bag a
            # sample without replacement, which under-weights nothing here but changes the KDE — a row drawn twice
            # contributes two reference points to the mixture, and that is what the protocol the bags stand for
            # actually feeds the estimator.
            take = rng.choice(by_class[c], size=want, replace=True)
            rng.shuffle(take)
            fit_idx.append(take[:want // 2])
            quant_idx.append(take[want // 2:])
        Xf, yf = X[np.concatenate(fit_idx)], y[np.concatenate(fit_idx)]
        Xq, yq = X[np.concatenate(quant_idx)], y[np.concatenate(quant_idx)]
        true_prev = _prior_of(yq, classes)

        factory = kde_factory
        if factory is None:
            from quapy.method.aggregative import KDEyML                   # same import site as the runner

            def factory(bandwidth, _X=Xf, _y=yf):                         # noqa: F811
                return KDEyML(classifier=clf, fit_classifier=False, val_split=(_X, _y),
                              bandwidth=bandwidth, random_state=random_state)

        for b in grid:
            try:
                model = factory(b)
                model.fit(Xf, yf)
                p = np.asarray(model.quantify(Xq), dtype=float).ravel()
                if p.size != true_prev.size or not np.all(np.isfinite(p)):
                    raise ValueError(f"quantifier returned {p.size} values")
                errors[b].append(float(np.abs(p - true_prev).mean()))
            except Exception:                                             # noqa: BLE001 -- per-candidate, recorded
                # continue, not break. An early width that fails (a too-narrow KDE on a small bag) says nothing
                # about the rest: break silently truncated the grid and showed up in a probe as eight units with no
                # scores at all, reported by the selector as an honest fallback_default but caused by this line.
                continue
    return errors


def select_kde_bandwidth_bags(clf, X_val, y_val, classes, grid: Sequence = THEIR_GRID, n_bags: int = 5,
                              bag_size: int = 1000, random_state: int = 0,
                              kde_factory=None) -> BandwidthChoice:
    """Pick the bandwidth by the KDEy paper's own model-selection procedure. Statuses match the fold-based
    selector's, with the grid edge now carrying a specific meaning: 0.01 and 0.20 are the boundaries the authors
    hit by hand (they extended to 0.3 for one competition dataset), so a winner there means the admissible range,
    not the data, chose the value."""
    errors = shifted_bag_errors(clf, X_val, y_val, classes, grid=grid, n_bags=n_bags, bag_size=bag_size,
                                random_state=random_state, kde_factory=kde_factory)
    scored = {b: float(np.mean(v)) for b, v in errors.items() if v}
    if not errors:
        return BandwidthChoice(DEFAULT_BANDWIDTH, "fallback_class_too_small", float("nan"), {}, n_bags)
    if not scored:
        return BandwidthChoice(DEFAULT_BANDWIDTH, "fallback_all_candidates_failed", float("nan"), errors, n_bags)
    best = min(grid, key=lambda b: (scored[b], list(grid).index(b)) if b in scored else (np.inf, 0))
    status = "selected_at_grid_edge" if best in (grid[0], grid[-1]) else "selected"
    return BandwidthChoice(best, status, scored[best], errors, n_bags)
