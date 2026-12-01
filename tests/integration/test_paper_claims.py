"""Claim-by-claim reproduction ledger, recomputed from raw rows — and from the wrong filter too.

Cells are the wrong unit for the paper's conclusions, which are rankings and significance
statements: a table can miss most of its cells by 0.005 AE and still support everything it claims,
or reproduce every cell and lose the headline.  Both directions are live here.  The second one
happened — to a filter reading, not to the code — so this ledger keeps two recomputations of the
same 840 binary cells:

* **own_tree** (the recipe the tables were made with): mean |ΔAE| 0.00031, every claim below
  reproduces.
* **any_tree** (the literal reading of §Evaluation Measures, "exclude all trials where at least one
  tree was degenerate"): mean |ΔAE| 0.013, and SLD-on-CQB falls from mean rank 4.47 and first place
  to 5.28 and sixth, which is a different paper.  `test_the_wrong_reading_of_one_sentence_moves_the_
  headline` pins that counterfactual so the mistake has somewhere to live besides a commit message.

Verdicts: **reproduces** — agrees with the printed claim.  **reproduces, fragile** — agrees, by a
margin the data does not protect.  **inconsistent in the paper** — prose and table disagree; our
recomputation follows the table.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
CHECK_DIR = Path(os.environ.get("PAPER_CHECK_DIR", REPO / "results"))


def _frames(source: str, table: str, pop: str = "own_tree"):
    """(printed, recomputed) cell frames, indexed by paper row label, columned by (tree, estimator).

    `pop` selects a population from the attribution JSONs (scripts/paper_filter_attribution.py):
    own_tree, paper (= whole-trial), none, own_tree_bad, own_ok_others_bad.
    """
    import pandas as pd

    if pop == "own_tree":
        path = CHECK_DIR / f"paper_check_{source}_{table}.json"
        if not path.is_file():
            raise unittest.SkipTest(f"{path} missing; see test_paper_reproduction.py")
        d = json.loads(path.read_text())
        rows = [(k.split("|")[0], k.split("|")[1], k.split("|")[2], c["paper"], c["recomputed"])
                for k, c in d["cells"].items()]
        df = pd.DataFrame(rows, columns=["label", "tree", "est", "printed", "ours"])
        other = None
    else:
        path = CHECK_DIR / f"paper_attr_{source}_{table}.json"
        if not path.is_file():
            raise unittest.SkipTest(f"{path} missing; run scripts/paper_filter_attribution.py")
        d = json.loads(path.read_text())
        df = pd.DataFrame(d["cells"])
        df = df.rename(columns={"row_label": "label", "estimator": "est"})
        df["ours"] = df.printed + df[pop]
        df["printed"] = df.printed
        other = pop
    printed = df.pivot_table(index="label", columns=["tree", "est"], values="printed", observed=True)
    ours = df.pivot_table(index="label", columns=["tree", "est"], values="ours", observed=True)
    return printed, ours, other


_HAS = all((CHECK_DIR / f"paper_check_run_{t}.json").is_file() for t in ("binary", "multiclass"))
_HAS_ATTR = all((CHECK_DIR / f"paper_attr_run_{t}.json").is_file() for t in ("binary", "multiclass"))


@unittest.skipUnless(_HAS, "no paper-check JSONs")
class TestBinaryClaims(unittest.TestCase):
    CD_OVERALL = 4.9518
    CD_TREE = 1.4245

    @classmethod
    def setUpClass(cls):
        cls.P, cls.O, _ = _frames("run", "binary")
        cls.ro = cls.O.rank(axis=1, method="average").mean()
        cls.rp = cls.P.rank(axis=1, method="average").mean()
        cls.gini_rank = cls.O[[c for c in cls.O.columns if c[0] == "gini"]].rank(axis=1).mean()

    def test_sld_on_cqb_is_the_best_tree_quantifier_combination_overall(self):
        """Abstract + §Results: "achieved the best overall mean rank (4.47 of 21)".

        Reproduces: first of 21 again, Spearman of the 21 mean ranks 0.9974, every column within
        0.25 of a rank.  Under whole-trial exclusion this same data put it sixth — which is the
        measure of how much one clause in §Evaluation Measures is worth.
        """
        order = self.ro.sort_values()
        self.assertEqual(tuple(order.index[0]), ("qcqb", "sld"), f"our winner: {order.index[0]}")
        self.assertEqual(tuple(self.rp.sort_values().index[0]), ("qcqb", "sld"))
        self.assertGreater(self.rp.corr(self.ro, method="spearman"), 0.99)
        self.assertLess((self.ro - self.rp).abs().max(), 0.30)

    def test_leaf_em_is_the_best_quantifier_on_gini_trees(self):
        """Abstract: "best within-tree mean rank on Gini trees (2.35 out of 7)".  Reproduces exactly."""
        m = self.gini_rank.sort_values()
        self.assertEqual(tuple(m.index[0]), ("gini", "leaf_em"), f"within-Gini best: {m.index[0]}")
        self.assertAlmostEqual(float(m.iloc[0]), 2.35, delta=0.06)
        for est, printed in (("sld", 3.12), ("hdx", 3.20), ("kdey", 3.38), ("pacc", 3.80)):
            self.assertAlmostEqual(float(m[("gini", est)]), printed, delta=0.06)
        self.assertAlmostEqual(float(m[("gini", "acc")]), 6.30, delta=0.06)
        self.assertAlmostEqual(float(m[("gini", "sld_ts")]), 5.85, delta=0.06)

    def test_the_post_hoc_significance_claims_reproduce(self):
        """§Results/Discussion: Gini-Leaf EM significantly better than ACC, PACC and SLD (TS)."""
        m = self.gini_rank
        self.assertGreater(float(m[("gini", "acc")] - m[("gini", "leaf_em")]), self.CD_TREE)
        self.assertGreater(float(m[("gini", "sld_ts")] - m[("gini", "leaf_em")]), self.CD_TREE)
        self.assertGreater(float(m[("gini", "pacc")] - m[("gini", "leaf_em")]), self.CD_TREE)

    def test_the_pacc_half_of_that_claim_is_true_by_003_of_a_rank(self):
        """Reproduces, fragile: Leaf EM - PACC = 1.45 against a critical difference of 1.4245.

        Printed gap is the same 1.45, so this is a property of the result rather than of either
        filter reading — and it is a significance claim resting on 0.026 of a rank out of a
        possible 6.  Worth knowing before it is quoted; the same claim on ACC (3.93) and SLD (TS)
        (3.52) has room to spare.
        """
        gap = float(self.gini_rank[("gini", "pacc")] - self.gini_rank[("gini", "leaf_em")])
        self.assertGreater(gap, self.CD_TREE)
        self.assertLess(gap, self.CD_TREE + 0.10,
                        f"the Leaf EM vs PACC separation is now {gap:.2f} against CD {self.CD_TREE}: "
                        f"no longer marginal, and the paper's sentence could be strengthened")

    def test_sld_is_the_best_quantifier_on_the_quantification_trees(self):
        """Both blocks reproduce column by column: 1.35 / 3.08 / 3.52 / 4.19 / 4.54 / 5.49 / 5.84."""
        for t, expect in (("qcqb", {"sld": 1.35, "pacc": 3.08, "kdey": 3.52, "hdx": 4.19,
                                    "leaf_em": 4.50, "acc": 5.53, "sld_ts": 5.78}),
                          ("qeb", {"sld": 1.35, "pacc": 3.27, "kdey": 3.45, "hdx": 4.20,
                                   "leaf_em": 4.42, "acc": 5.55, "sld_ts": 5.75})):
            cols = [c for c in self.O.columns if c[0] == t]
            ours = self.O[cols].rank(axis=1).mean()
            printed = self.P[cols].rank(axis=1).mean()
            for e, want in expect.items():
                self.assertAlmostEqual(float(ours[(t, e)]), want, delta=0.06, msg=f"{t}/{e}")
                # 0.12: re-ranking the printed 3-decimal cells introduces tie-splits the paper's
                # floats did not have, and it moves the *printed* table's own within-tree ranks by
                # up to 0.10 of a rank (qeb/PACC: table row 3.27, table re-ranked from its own
                # cells 3.175, our recomputation 3.275).  The comparison against the printed row
                # above, at 0.06, is the one with teeth; this one is a consistency check on ties.
                self.assertAlmostEqual(float(ours[(t, e)]), float(printed[(t, e)]), delta=0.12,
                                       msg=f"{t}/{e} does not match the printed within-tree rank")
            self.assertEqual(tuple(ours.sort_values().index[0]), (t, "sld"))

    def test_temperature_scaling_still_makes_sld_worse(self):
        for t in ("gini", "qcqb", "qeb"):
            cols = [c for c in self.O.columns if c[0] == t]
            ours = self.O[cols].rank(axis=1).mean()
            self.assertGreater(float(ours[(t, "sld_ts")]), float(ours[(t, "sld")]), f"{t}")
            self.assertGreater(float(ours[(t, "sld_ts")]), 5.0, f"{t}")

    def test_acc_is_among_the_worst_quantifiers_on_every_tree(self):
        for t in ("gini", "qcqb", "qeb"):
            cols = [c for c in self.O.columns if c[0] == t]
            ours = self.O[cols].rank(axis=1).mean()
            self.assertGreater(float(ours[(t, "acc")]), 5.0, f"{t}")

    def test_per_dataset_winners_reproduce(self):
        """87.5% of rows keep their overall winner and 95% their within-Gini winner (bold/italic)."""
        same_all = float((self.O.idxmin(axis=1) == self.P.idxmin(axis=1)).mean())
        gini = [c for c in self.O.columns if c[0] == "gini"]
        same_gini = float((self.O[gini].idxmin(axis=1) == self.P[gini].idxmin(axis=1)).mean())
        self.assertGreater(same_all, 0.80)
        self.assertGreater(same_gini, 0.90)


@unittest.skipUnless(_HAS, "no paper-check JSONs")
class TestMulticlassClaims(unittest.TestCase):
    CD_TREE = 1.8288

    @classmethod
    def setUpClass(cls):
        cls.P, cls.O, _ = _frames("run", "multiclass")
        cls.ro = cls.O.rank(axis=1, method="average").mean()
        cls.rp = cls.P.rank(axis=1, method="average").mean()

    def test_every_conclusion_in_the_multiclass_section_reproduces(self):
        self.assertGreater(self.rp.corr(self.ro, method="spearman"), 0.999)
        self.assertEqual(tuple(self.ro.sort_values().index[0]), ("gini", "sld"))
        self.assertEqual(tuple(self.ro.sort_values().index[-1]), ("qeb", "sld_ts"))
        self.assertLess((self.ro - self.rp).abs().max(), 0.20)

    def test_within_gini_ordering_reproduces(self):
        cols = [c for c in self.O.columns if c[0] == "gini"]
        ours = self.O[cols].rank(axis=1).mean()
        for e, want in (("sld", 1.18), ("kdey", 2.71), ("pacc", 3.35), ("acc", 3.59),
                        ("leaf_em", 4.41), ("sld_ts", 5.76)):
            self.assertAlmostEqual(float(ours[("gini", e)]), want, delta=0.06, msg=f"gini/{e}")

    def test_sld_beats_leaf_em_on_every_multiclass_tree_by_more_than_the_cd(self):
        for t in ("gini", "qcqb", "qeb"):
            cols = [c for c in self.O.columns if c[0] == t]
            ours = self.O[cols].rank(axis=1).mean()
            self.assertGreater(float(ours[(t, "leaf_em")] - ours[(t, "sld")]), self.CD_TREE, f"{t}")

    def test_row_winners_reproduce(self):
        same_all = float((self.O.idxmin(axis=1) == self.P.idxmin(axis=1)).mean())
        gini = [c for c in self.O.columns if c[0] == "gini"]
        self.assertGreater(same_all, 0.88)
        self.assertGreater(float((self.O[gini].idxmin(axis=1) == self.P[gini].idxmin(axis=1)).mean()),
                           0.99)


def _mean_abs(a, b):
    """Mean |a-b| over the cells that exist: a population with no rows in it is missing, not zero."""
    import numpy as np

    d = (a - b).abs().to_numpy(dtype="float")
    return float(np.nanmean(d))


@unittest.skipUnless(_HAS_ATTR, "no paper_attr_*.json; run scripts/paper_filter_attribution.py")
class TestTheFilterReadingIsTheResult(unittest.TestCase):
    """Same 840 cells, two readings of one sentence, two different papers.

    Kept as a test rather than a paragraph because the wrong reading is the natural one, and it
    produces numbers that look entirely reasonable — 34% cell agreement and a coherent-looking
    ranking in which the paper's headline result is the sixth-best combination.
    """

    def test_the_wrong_reading_of_one_sentence_moves_the_headline(self):
        printed, whole_trial, pop = _frames("run", "binary", pop="paper")
        self.assertEqual(pop, "paper")
        ro = whole_trial.rank(axis=1, method="average").mean()
        order = list(ro.sort_values().index)
        self.assertEqual(tuple(order[0]), ("gini", "kdey"),
                         f"whole-trial reading winner: {order[0]}")
        self.assertGreaterEqual(order.index(("qcqb", "sld")), 4,
                                "the whole-trial reading stopped moving the headline; re-derive both")
        good, ours, _ = _frames("run", "binary")
        self.assertGreater(
            _mean_abs(whole_trial, printed),
            20 * _mean_abs(ours, printed),
            "the two readings stopped differing by two orders of magnitude in mean |dAE| (measured "
            "0.0135 vs 0.00031); if they converge, the filter no longer matters and this test is stale")

    def test_the_excluded_rows_are_where_the_degenerate_trees_live(self):
        """Trials where the cell's own tree *was* single-node sit ~0.5 AE away from the printed cells."""
        printed, own_bad, pop = _frames("run", "binary", pop="own_tree_bad")
        self.assertEqual(pop, "own_tree_bad")
        self.assertGreater(_mean_abs(own_bad, printed), 0.30,
                           "the degenerate-row population should be far from the printed table; "
                           "that gap is the justification for excluding it at all")


if __name__ == "__main__":
    unittest.main()
