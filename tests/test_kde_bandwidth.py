"""Tests for KDEy bandwidth selection: what it may look at, and what it must report about itself.

The stub factory records what it was asked to fit and what it was asked to quantify, so the properties under test
are the ones that matter methodologically: the test set is never passed in, folds never hold out training rows,
merge_train only touches the fit side, and a selection that the data did not decide says so.
"""
from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from leafem.experiment.kde_bandwidth import (  # noqa: E402
    DEFAULT_BANDWIDTH, THEIR_GRID, BandwidthChoice, select_kde_bandwidth,
    select_kde_bandwidth_bags, shifted_bag_errors,
)


class Stub:
    """A quantifier whose error is a known function of the bandwidth, so the winner is knowable in advance."""

    calls: list = []

    def __init__(self, bandwidth, optimum=0.1, blow_up=()):
        self.bandwidth = bandwidth
        self.optimum = optimum
        self.blow_up = blow_up

    def fit(self, X, y):
        Stub.calls.append(("fit", self.bandwidth, np.asarray(X).copy(), np.asarray(y).copy()))
        if self.bandwidth in self.blow_up:
            raise RuntimeError("candidate exploded")
        return self

    def quantify(self, X):
        n = np.asarray(X).shape[0]
        # Returns the true-ish prior plus a bandwidth-dependent bias the selector must undo.
        Stub.calls.append(("quantify", self.bandwidth, n, None))
        return np.array([0.5 + 0.1 * abs(float(self.bandwidth if isinstance(self.bandwidth, float) else 1.0)
                                         - self.optimum), 0.5])


def make_data(n_val=120, n_train=200, seed=0):
    rng = np.random.default_rng(seed)
    X_val = rng.normal(size=(n_val, 2))
    y_val = rng.integers(0, 2, n_val)
    X_train = rng.normal(size=(n_train, 2))
    y_train = rng.integers(0, 2, n_train)
    return X_train, y_train, X_val, y_val


class SelectKdeBandwidth(unittest.TestCase):
    def setUp(self):
        Stub.calls = []
        self.X_train, self.y_train, self.X_val, self.y_val = make_data()
        self.classes = np.array([0, 1])

    def _run(self, **kw):
        Stub.calls = []
        optimum = kw.pop("optimum", 0.1)
        return select_kde_bandwidth(
            clf=object(), X_train=self.X_train, y_train=self.y_train, X_val=self.X_val, y_val=self.y_val,
            classes=self.classes, kde_factory=lambda b: Stub(b, optimum=optimum), **kw)

    def test_picks_the_lowest_error_candidate(self):
        got = self._run(grid=(0.02, 0.05, 0.1, 0.2))
        self.assertEqual(got.bandwidth, 0.1)
        self.assertEqual(got.status, "selected")
        self.assertTrue(np.isfinite(got.mean_error))

    def test_ties_go_to_the_earlier_grid_entry(self):
        # Two candidates equidistant from the optimum have identical error; the choice must not depend on dict order.
        got = self._run(grid=(0.05, 0.15, 0.1), optimum=0.1)
        self.assertEqual(got.bandwidth, 0.1)
        self.assertEqual(Stub(0.05, 0.1).quantify(np.zeros((3, 1))).tolist(),
                         Stub(0.15, 0.1).quantify(np.zeros((3, 1))).tolist())

    def test_winner_on_the_border_is_flagged(self):
        # The data did not choose 0.02, the grid's left edge did; that has to be visible, not silently reported
        # as a selection, because it means the grid should be widened before the value is believed.
        got = self._run(grid=(0.001, 0.02, 0.5), optimum=0.001)
        self.assertEqual(got.bandwidth, 0.001)
        self.assertEqual(got.status, "selected_at_grid_edge")
        self.assertEqual(self._run(grid=(0.02, 0.1, 0.2), optimum=0.2).status, "selected_at_grid_edge")

    def test_all_candidates_failing_returns_the_default_labelled(self):
        grid = (0.02, 0.05)
        Stub.calls = []
        got = select_kde_bandwidth(
            clf=object(), X_train=self.X_train, y_train=self.y_train, X_val=self.X_val, y_val=self.y_val,
            classes=self.classes, grid=grid,
            kde_factory=lambda b: Stub(b, blow_up=grid))
        self.assertEqual(got.bandwidth, DEFAULT_BANDWIDTH)
        self.assertEqual(got.status, "fallback_default")
        self.assertTrue(np.isnan(got.mean_error))

    def test_folds_hold_out_calibration_rows_only(self):
        """The leak the design exists to avoid: an in-sample held-out fold scores an overfit tree's spiky
        in-sample density and rewards a narrow bandwidth."""
        self._run(n_splits=4, pool_cap=0)
        pool = {tuple(map(float, r)) for r in self.X_val}
        for tag, bw, X, y in Stub.calls:
            if tag != "fit":
                continue
            for row in np.asarray(X):
                self.assertIn(tuple(map(float, row)), pool, "a fit used a row that is not from the calibration set")

    def test_merge_train_adds_a_real_number_of_rows_to_the_fit_side(self):
        self._run(n_splits=3, pool_cap=60, merge_train=True)
        fits = [X for tag, bw, X, y in Stub.calls if tag == "fit"]
        val_pool = {tuple(map(float, r)) for r in self.X_val}
        train_pool = {tuple(map(float, r)) for r in self.X_train}
        widest = max(fits, key=len)
        n_train_rows = sum(1 for r in widest if tuple(map(float, r)) in train_pool)
        # "At least one" was the original assertion and it passed while the implementation added exactly one
        # row, which is a no-op wearing a flag. The training side has its own budget, so it must be material.
        self.assertGreaterEqual(n_train_rows, 30, f"merge_train added only {n_train_rows} training rows")
        quantified = [n for tag, bw, n, _ in Stub.calls if tag == "quantify"]
        self.assertLessEqual(max(quantified), 60)

    def test_default_factory_never_hands_back_the_held_out_fold(self):
        """KDEyML takes a val_split for its own second stage. If that split were the whole calibration set, every
        fold would receive its own held-out rows back and the selection would be scoring its own leak. Checked
        against real quapy, because that is the path the arm actually runs."""
        from sklearn.tree import DecisionTreeClassifier
        import quapy.method.aggregative as agg

        seen, real = [], agg.KDEyML

        class Spy(real):
            def __init__(self, *a, **kw):
                vs = kw.get("val_split")
                if isinstance(vs, tuple):
                    seen.append({tuple(map(float, r)) for r in np.asarray(vs[0])})
                super().__init__(*a, **kw)

        agg.KDEyML = Spy
        try:
            clf = DecisionTreeClassifier(max_depth=3, random_state=0).fit(self.X_train, self.y_train)
            got = select_kde_bandwidth(clf, self.X_train, self.y_train, self.X_val, self.y_val,
                                       self.classes, grid=(0.05, 0.2), pool_cap=80, random_state=1)
        finally:
            agg.KDEyML = real
        self.assertIn(got.status, ("selected", "selected_at_grid_edge", "fallback_default"))
        self.assertTrue(seen, "no KDEyML was built, so the leak check proved nothing")
        pool = {tuple(map(float, r)) for r in self.X_val}
        for s in seen:
            self.assertTrue(s <= pool, "a val_split reached outside the calibration set")
            # A fold-fit holds out 1/k of the pool, so a val_split as large as the pool can only be the leak.
            self.assertLess(len(s), 80, "a val_split spanned the whole pool and must contain the held-out fold")

    def test_pool_cap_bounds_the_selection_cost(self):
        big_val = make_data(n_val=5000)[2:]
        Stub.calls = []
        select_kde_bandwidth(clf=object(), X_train=self.X_train, y_train=self.y_train,
                             X_val=big_val[0], y_val=big_val[1], classes=self.classes,
                             kde_factory=lambda b: Stub(b), pool_cap=200, n_splits=5)
        fits = [len(X) for tag, bw, X, y in Stub.calls if tag == "fit"]
        self.assertLessEqual(max(fits), 200)
        Stub.calls = []
        select_kde_bandwidth(clf=object(), X_train=self.X_train, y_train=self.y_train,
                             X_val=big_val[0], y_val=big_val[1], classes=self.classes,
                             kde_factory=lambda b: Stub(b), pool_cap=200, n_splits=5, merge_train=True)
        fits = [len(X) for tag, bw, X, y in Stub.calls if tag == "fit"]
        self.assertTrue(200 < max(fits) <= 400, f"merged fits were {max(fits)} rows, expected between the caps")

    def test_warp_resample_reaches_the_requested_prevalence(self):
        """The shifted objective is only meaningful if the resampled fold really does sit at the warped prior."""
        from leafem.experiment.kde_bandwidth import _resample_to_prior, _warp_prior
        y = np.array([0] * 70 + [1] * 30)
        X = np.arange(len(y)).reshape(-1, 1).astype(float)
        prior = np.array([0.7, 0.3])
        target = _warp_prior(prior, 2.0)                       # sharpen toward class 0
        self.assertGreater(target[0], prior[0])
        Xs, ys = _resample_to_prior(X, y, [0, 1], target, np.random.default_rng(0))
        share = float((ys == 0).mean())
        self.assertAlmostEqual(share, float(target[0]), places=2)
        # The resample is drawn per class with replacement, so what must match the target is the class COUNTS,
        # not the total size — round(n x share) over two classes lands back on n far more often than not, and
        # asserting a size change tested nothing about prevalence.
        for j, c in enumerate([0, 1]):
            self.assertAlmostEqual(float((ys == c).mean()), float(target[j]), places=2)
        self.assertTrue(np.isin(ys, [0, 1]).all() and len(ys) >= len(y) * 0.5,
                        "the resample lost a class or most of the fold")
        flat = _warp_prior(prior, 1.0)
        np.testing.assert_allclose(flat, prior)                 # gamma 1 must be the identity, not a renormalise

    def test_gammas_multiply_the_scoreings_and_survive_garbage(self):
        import os as _os
        _os.environ.pop("LEAFEM_KDE_BW_GAMMAS", None)           # a probe may have left it set in the shell
        Stub.calls = []
        base = select_kde_bandwidth(clf=object(), X_train=self.X_train, y_train=self.y_train,
                                    X_val=self.X_val, y_val=self.y_val, classes=self.classes,
                                    kde_factory=lambda b: Stub(b), grid=(0.05, 0.2), n_splits=4)
        plain = len([1 for tag, bw, n, _ in Stub.calls if tag == "quantify"])
        _os.environ["LEAFEM_KDE_BW_GAMMAS"] = "0.5,1.0,2.0"
        try:
            Stub.calls = []
            got = select_kde_bandwidth(clf=object(), X_train=self.X_train, y_train=self.y_train,
                                       X_val=self.X_val, y_val=self.y_val, classes=self.classes,
                                       kde_factory=lambda b: Stub(b), grid=(0.05, 0.2), n_splits=4)
            warped = len([1 for tag, bw, n, _ in Stub.calls if tag == "quantify"])
        finally:
            _os.environ.pop("LEAFEM_KDE_BW_GAMMAS", None)
        self.assertEqual(warped, plain * 3, "the warps did not multiply the number of scoreings")
        self.assertTrue(all(len(v) == got.n_folds * 3 for v in got.table.values()),
                        "the error table lost the per-warp rows, so its mean would not be over what was scored")
        self.assertEqual(base.n_folds, got.n_folds)             # folding must not depend on the warps
        _os.environ["LEAFEM_KDE_BW_GAMMAS"] = "1.0,,-2,banana"
        try:
            from leafem.experiment.kde_bandwidth import _gammas
            self.assertEqual(_gammas(), (1.0,), "garbage in the env must fall back to plain CV, not to nothing")
        finally:
            _os.environ.pop("LEAFEM_KDE_BW_GAMMAS", None)

    def test_selection_is_deterministic_for_a_seed(self):
        a, b = self._run(pool_cap=80), self._run(pool_cap=80)
        self.assertEqual(a.bandwidth, b.bandwidth)
        self.assertEqual({k: len(v) for k, v in a.table.items()}, {k: len(v) for k, v in b.table.items()})

    def test_the_test_set_is_not_a_parameter(self):
        """Selection must not be able to reach the test distribution; the signature is the guarantee."""
        import inspect
        params = set(inspect.signature(select_kde_bandwidth).parameters)
        self.assertFalse(any("test" in p for p in params), params)
        self.assertNotIn("X_test", params)

    def test_every_candidate_that_ran_gets_a_score_row(self):
        got = self._run(grid=(0.02, 0.05, 0.1), n_splits=3)
        self.assertEqual({k: len(v) for k, v in got.table.items()}, {0.02: 3, 0.05: 3, 0.1: 3})

    def test_choice_carries_a_string_form_for_the_row(self):
        got = self._run(grid=(0.05, 0.1))
        self.assertEqual(got.bandwidth_str, "0.1")
        self.assertEqual(BandwidthChoice("scott", "selected", 0.01).bandwidth_str, "scott")


if __name__ == "__main__":
    unittest.main()


class BagStub:
    """Returns the bag's own prevalence only at the optimum width, and a flat 0.5/0.5 elsewhere, so the score is
    zero at exactly one candidate whatever the bags look like."""
    calls, priors = [], []

    def __init__(self, bandwidth, optimum=0.08):
        self.bw, self.optimum = bandwidth, optimum
        self.y = None

    def fit(self, X, y):
        self.y = np.asarray(y)
        BagStub.calls.append(("fit", self.bw, len(self.y), None))
        return self

    def quantify(self, X):
        share = float(np.mean(self.y == 1))
        BagStub.priors.append(share)
        if abs(float(self.bw) - self.optimum) < 1e-9:
            return np.array([1.0 - share, share])
        return np.array([0.5, 0.5])


class ShiftedBagSelection(unittest.TestCase):
    def setUp(self):
        self.X_train, self.y_train, self.X_val, self.y_val = make_data(n_val=300)
        self.classes = np.unique(self.y_val)
        BagStub.calls, BagStub.priors = [], []

    def _run(self, **kw):
        kw.setdefault("grid", THEIR_GRID)
        kw.setdefault("n_bags", 5)
        kw.setdefault("kde_factory", BagStub)                       # not passed positionally: callers override it
        return select_kde_bandwidth_bags(clf=object(), X_val=self.X_val, y_val=self.y_val,
                                         classes=self.classes, **kw)

    def test_bags_are_drawn_off_the_calibration_prevalence(self):
        """The whole reason this procedure exists: a width must never be chosen on a holdout that sits at the
        prevalence the calibration set happens to have."""
        cal_share = float(np.mean(self.y_val == 1))
        self._run()
        self.assertGreater(len(set(BagStub.priors)), 2, "every bag had the same prevalence")
        self.assertGreater(max(BagStub.priors) - min(BagStub.priors), 0.02, "the bags did not span prevalences")
        self.assertGreater(min(abs(p - cal_share) for p in BagStub.priors), 0.0,
                           "a bag was drawn at exactly the calibration prevalence")

    def test_picks_the_lowest_error_candidate(self):
        got = self._run()
        self.assertEqual(got.bandwidth, 0.08)
        self.assertEqual(got.status, "selected")
        # Not exactly zero: the stub can only see the labelled half of each bag, while the error is scored against
        # the empirical prevalence of the half that got quantified, so half-split noise survives by design.
        self.assertLess(got.mean_error, 0.01, "the optimum did not separate from the flat candidates")

    def test_winners_on_the_boundaries_of_their_grid_are_flagged(self):
        for optimum in (0.01, 0.2):
            BagStub.calls, BagStub.priors = [], []
            got = self._run(kde_factory=lambda b, _o=optimum: BagStub(b, optimum=_o))
            self.assertEqual(got.status, "selected_at_grid_edge", f"boundary width {optimum} not flagged")

    def test_class_with_too_few_rows_gives_the_labelled_fallback(self):
        y = self.y_val.copy()
        idx = np.flatnonzero(y == 1)
        y[idx[2:]] = 0                                             # leave class 1 with two rows, under min_per_class
        got = select_kde_bandwidth_bags(clf=object(), X_val=self.X_val, y_val=y, classes=self.classes,
                                        grid=THEIR_GRID, n_bags=3, kde_factory=BagStub)
        self.assertEqual(got.status, "fallback_class_too_small")
        self.assertEqual(got.bandwidth, DEFAULT_BANDWIDTH)
        self.assertEqual(BagStub.calls, [], "a selection ran over a reduced class set")

    def test_a_selection_that_ran_and_failed_is_labelled_differently(self):
        """'undefined for this unit' and 'ran and every candidate blew up' both end at the default width, but
        only one of them means the protocol could not be applied at all, and the probe cannot read its own
        results without the difference."""
        class AlwaysBroken:
            def __init__(self, bandwidth):
                pass
            def fit(self, X, y):
                raise RuntimeError("no candidate survives")

        got = select_kde_bandwidth_bags(clf=object(), X_val=self.X_val, y_val=self.y_val, classes=self.classes,
                                        grid=(0.05, 0.1), n_bags=2, kde_factory=AlwaysBroken)
        self.assertEqual(got.status, "fallback_all_candidates_failed")

    def test_deterministic_for_a_seed(self):
        a, b = self._run(), self._run()
        self.assertEqual(a.bandwidth, b.bandwidth)
        self.assertEqual(BagStub.priors[:5], BagStub.priors[5:10])

    def test_the_real_quapy_path_never_refits_the_classifier(self):
        """fit_classifier=False is the whole reason this is not GridSearchQ: the object of study is the tree the
        experiment fitted, and a selection loop that re-learns it would be scoring somebody else's classifier."""
        from sklearn.tree import DecisionTreeClassifier
        import quapy.method.aggregative as agg

        refits = {"n": 0}

        class Counting(DecisionTreeClassifier):
            def fit(self, X, y, *a, **kw):
                refits["n"] += 1
                return super().fit(X, y, *a, **kw)

        clf = Counting(max_depth=3, random_state=0).fit(self.X_train, self.y_train)
        refits["n"] = 0
        got = select_kde_bandwidth_bags(clf=clf, X_val=self.X_val, y_val=self.y_val, classes=self.classes,
                                        grid=(0.05, 0.1), n_bags=2, bag_size=200, random_state=1)
        self.assertIn(got.status, ("selected", "selected_at_grid_edge", "fallback_class_too_small",
                                   "fallback_all_candidates_failed"))
        self.assertTrue(got.table and got.table[0.05], "no bag was scored, so the zero below proves nothing")
        self.assertEqual(refits["n"], 0, "the selection loop refitted the classifier")

    def test_selection_cannot_reach_the_test_set(self):
        for fn in (shifted_bag_errors, select_kde_bandwidth_bags):
            params = list(inspect.signature(fn).parameters)
            self.assertFalse(any("test" in p for p in params), f"{fn.__name__} takes {params}")


class ParseBandwidthGrid(unittest.TestCase):
    def test_empty_spec_is_the_selector_default_not_an_error(self):
        """The CLI default is "" so that nobody has to retype the twenty-number grid; the branch reads a falsy
        result as 'use THEIR_GRID', which is the only reason a probe can ask for the authors' protocol by name."""
        from leafem.experiment.kde_bandwidth import parse_bandwidth_grid
        self.assertEqual(parse_bandwidth_grid(""), ())
        self.assertEqual(parse_bandwidth_grid("   "), ())
        self.assertFalse(parse_bandwidth_grid(""), "an empty spec must be falsy so the caller falls back")

    def test_floats_and_rule_names_pass_through(self):
        from leafem.experiment.kde_bandwidth import parse_bandwidth_grid
        self.assertEqual(parse_bandwidth_grid("0.05, 0.1 ,scott"), (0.05, 0.1, "scott"))
        self.assertEqual(parse_bandwidth_grid("silverman"), ("silverman",))

    def test_rejects_values_kdey_would_refuse_and_unknown_names(self):
        from leafem.experiment.kde_bandwidth import parse_bandwidth_grid
        for bad in ("1.0", "0", "-0.05", "bamwidth", "0.05,guassian"):
            with self.assertRaises(ValueError, msg=bad):
                parse_bandwidth_grid(bad)


class OneBadWidthDoesNotSilenceTheRest(unittest.TestCase):
    def test_later_candidates_are_still_scored(self):
        """break-vs-continue in the per-candidate handler: with break, a width that raises early in the grid took
        the remaining nineteen with it, and the selector honestly reported fallback_default for a cause that was
        entirely internal to the selector."""
        class Flammable:
            def __init__(self, bandwidth):
                self.bw = bandwidth
            def fit(self, X, y):
                self.y = np.asarray(y)
                if self.bw == 0.02:
                    raise RuntimeError("narrow width blows up")
                return self
            def quantify(self, X):
                share = float(np.mean(self.y == 1))
                return np.array([1.0 - share, share])

        X_train, y_train, X_val, y_val = make_data(n_val=300)
        table = shifted_bag_errors(clf=object(), X_val=X_val, y_val=y_val, classes=np.unique(y_val),
                                   grid=(0.02, 0.05, 0.10), n_bags=4, kde_factory=Flammable)
        self.assertEqual(table[0.02], [], "the failing width was recorded as if it had scored")
        self.assertEqual(len(table[0.05]), 4, "a later width lost bags to an earlier one's failure")
        self.assertEqual(len(table[0.10]), 4, "the grid was truncated by a per-candidate exception")
