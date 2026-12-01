"""The paper's tables as data: transcription integrity, the paper's own arithmetic, its prose.

Nothing here touches the experiment.  These tests establish that the thing being reproduced is
well-formed before any run is allowed to "match" or "fail" it — which matters because the failure
mode of reproduction work is not a wrong experiment but a wrong target: a mistyped cell, a row
shifted by one dataset, a rank quoted from a different table than the one printed.

Checks, in the order they would have caught something:

* the transcription parses to exactly 40x21 and 17x18 cells, all inside [0, 2].  AE is a *sum*
  over classes (§Evaluation Measures), so 2 is the maximum value the metric can take for any K;
  a cell outside that range is a transcription error, not a result.
* the bold/italic markup is self-consistent with the numbers: bold marks a row minimum, italic a
  within-tree minimum.  The captions make that promise, so a mis-keyed digit shows up as a markup
  violation even when the row still looks plausible.
* the row labels map to datasets positionally down DATASET_LIST by class count — and the mapping
  is asserted, not assumed, because `bc-cat`/`breast_cancer_cont` vs `bc-cont`/`breast_cancer_int`
  is a pair whose obvious-looking reading is the wrong one.
* the printed Nemenyi critical differences follow from Demšar's formula given each caption's own
  k and N — checkable without any data at all.
* the prose that quotes a table number is checked against the table, including the places where
  they disagree.  Those are recorded as expected inconsistencies so that a later "fix" of one side
  cannot silently make the other side wrong, and so a reproduction report can say which number it
  is quoting and from where.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

import paper_tables as PT  # noqa: E402


class TestTranscription(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = {w: PT.parse_source(w) for w in ("binary", "multiclass")}

    def test_shapes_are_exact(self):
        expect = {"binary": (40, 21), "multiclass": (17, 18)}
        for w, (rows, cols) in expect.items():
            table, ranks = self.tables[w]
            self.assertEqual(len(table), rows, w)
            for label, d in table.items():
                self.assertEqual(len(d), cols, f"{w}/{label}")
            self.assertEqual(len(ranks["overall"]), cols, w)
            self.assertEqual(len(ranks["per_tree"]), cols, w)

    def test_every_cell_is_a_legal_sum_over_classes_ae(self):
        """AE is summed across classes, so its range is 0-2 for any K (paper §Evaluation Measures)."""
        for w, (table, _) in self.tables.items():
            for label, d in table.items():
                for (t, e), v in d.items():
                    self.assertGreaterEqual(v, 0.0, f"{w}/{label}/{t}/{e}")
                    self.assertLessEqual(
                        v, 2.0 + 1e-9,
                        f"{w}/{label}/{t}/{e} = {v}: a summed-AE cell cannot exceed 2, so this is "
                        f"a transcription error rather than a result")

    def test_markup_agrees_with_the_numbers(self):
        """Bold = row minimum, italic = within-tree minimum, per the captions."""
        for w, (table, _) in self.tables.items():
            src = (PT.TABLES_DIR / f"source_ae_{w}.tex").read_text().splitlines()
            ests = PT.EST_BY_TREE[w]
            for line in src:
                label = line.split("&")[0].strip()
                if label not in table:
                    continue
                cells = line.split("&")[1:]
                vals = PT._numbers(line)
                block = len(ests)
                for i, ((t, e), v) in enumerate(table[label].items()):
                    cell = cells[i]
                    if "\\textbf{" in cell:
                        self.assertLessEqual(
                            v, min(vals) + 1e-9,
                            f"{w}/{label}: bold on {t}/{e}={v} but the row minimum is {min(vals)}")
                    if "\\textit{" in cell:
                        block_vals = [v2 for (t2, _), v2 in table[label].items() if t2 == t]
                        self.assertLessEqual(
                            v, min(block_vals) + 1e-9,
                            f"{w}/{label}: italic on {t}/{e}={v} but the {PT.PAPER_TREE_NAMES[t]} "
                            f"minimum is {min(block_vals)}")

    def test_extracted_csv_is_in_step_with_the_source(self):
        import pandas as pd

        for w in ("binary", "multiclass"):
            table, ranks = self.tables[w]
            path = PT.TABLES_DIR / f"ae_{w}.csv"
            self.assertTrue(path.is_file(), f"run scripts/paper_tables.py extract to create {path}")
            df = pd.read_csv(path)
            self.assertEqual(len(df), len(table) * len(ranks["overall"]))
            for label, d in table.items():
                sub = df[df.row_label == label]
                for (t, e), v in d.items():
                    got = float(sub[(sub.tree == t) & (sub.estimator == e)].ae_paper.iloc[0])
                    self.assertAlmostEqual(got, v, places=3, msg=f"{w}/{label}/{t}/{e}")


class TestRowMapping(unittest.TestCase):
    def test_labels_map_positionally_down_the_dataset_list(self):
        from leafem.config import DATASET_INDEX, DATASET_LIST

        binary = [d for d in DATASET_LIST if int(DATASET_INDEX.loc[d, "classes"]) == 2]
        multi = [d for d in DATASET_LIST if int(DATASET_INDEX.loc[d, "classes"]) > 2]
        self.assertEqual(len(binary), 40, "the paper says 40 binary datasets")
        self.assertEqual(len(multi), 17, "the paper says 17 multiclass datasets")
        self.assertEqual([PT.ROW_TO_DATASET["binary"][a] for a in PT.BINARY_ROWS], binary)
        self.assertEqual([PT.ROW_TO_DATASET["multiclass"][a] for a in PT.MULTICLASS_ROWS], multi)

    def test_row_labels_are_unique_only_within_a_table(self):
        """`bike` means bike_binary in Table 1 and the 4-class bike in Table 2.

        Any reproduction keyed on the printed label alone compares one table's numbers against the
        other's datasets and calls the difference a failure to reproduce.  This is the first thing
        that broke when the mapping was a flat dict, so it is now a stated property.
        """
        shared = set(PT.BINARY_ROWS) & set(PT.MULTICLASS_ROWS)
        self.assertEqual(len(shared), 17, "the two tables share exactly the 17 multiclass labels")
        for a in shared:
            self.assertNotEqual(PT.ROW_TO_DATASET["binary"][a], PT.ROW_TO_DATASET["multiclass"][a],
                                f"{a}: same dataset in both tables means the tables lie")
        self.assertFalse(set(PT.ROW_TO_DATASET["binary"].values())
                         & set(PT.ROW_TO_DATASET["multiclass"].values()))

    def test_the_breast_cancer_pair_is_not_read_by_eye(self):
        """`bc-cat` -> breast_cancer_cont and `bc-cont` -> breast_cancer_int: the reading that
        looks right (cat->int, cont->cont reversed) is the wrong one, so pin the positional one."""
        self.assertEqual(PT.ROW_TO_DATASET["binary"]["bc-cat"], "breast_cancer_cont")
        self.assertEqual(PT.ROW_TO_DATASET["binary"]["bc-cont"], "breast_cancer_int")

    def test_hdy_is_only_in_the_binary_table(self):
        self.assertIn("hdx", PT.EST_BY_TREE["binary"])
        self.assertNotIn("hdx", PT.EST_BY_TREE["multiclass"],
                         "§Quantification Methods: HDy 'was not implemented for multiclass'")


class TestStatisticalClaims(unittest.TestCase):
    def test_critical_differences_follow_from_their_own_k_and_n(self):
        for which, k_all, k_tree, cd_all, cd_tree in (
                ("binary", 21, 7, 4.9518, 1.4245), ("multiclass", 18, 6, 6.3887, 1.8288)):
            n = 40 if which == "binary" else 17
            self.assertAlmostEqual(PT.nemensyi_cd(k_all, n), cd_all, delta=0.005,
                                   msg=f"{which} across-tree CD")
            self.assertAlmostEqual(PT.nemensyi_cd(k_tree, n), cd_tree, delta=0.005,
                                   msg=f"{which} within-tree CD")

    # Ranks recomputed from a table printed to 3 decimals cannot match exactly: rounding creates
    # ties that were not ties in the floats the paper ranked (39 of 40 rows in the binary table
    # contain at least one tied cell, up to 17 tied cells in one row), and a tie splits ranks that
    # the paper resolved strictly.  The observed shift is <= 0.25 of a rank.  0.30 is the slack
    # that buys; a real error — a shifted row, a mis-keyed cell, ranking 7 columns against 21 —
    # moves by whole ranks, not fractions.
    RANK_SLACK = 0.30

    def test_mean_ranks_function_itself_ranks_within_rows(self):
        """The guard the file needed all along: pin mean_ranks(), not just the printed rows, to axis=1.

        The comment below about "a silent, plausible-looking 20.5" described a bug that lived inside this
        module's own mean_ranks() for its within-tree branch — ranking down the datasets instead of across
        a dataset's cells. Nothing caught it because the only test of that axis compared the PRINTED rank
        rows against a reference computed in the test, so the function under test was never the thing being
        checked. A broken axis also stays inside the legal range of the wrong statistic, which is why the
        range assertion is here too.
        """
        import pandas as pd

        for which in ("binary", "multiclass"):
            table, _ = PT.parse_source(which)
            labels = PT.BINARY_ROWS if which == "binary" else PT.MULTICLASS_ROWS
            cols = [(t, e) for t in PT.TREES for e in PT.EST_BY_TREE[which]]
            cell = pd.DataFrame([{"dataset": PT.ROW_TO_DATASET[which][lab], "tree": t, "estimator": e,
                                  "AE": table[lab][(t, e)]} for lab in labels for (t, e) in cols])
            piv = pd.DataFrame({lab: {c: table[lab][c] for c in cols} for lab in labels}).T

            overall, per_tree, n = PT.mean_ranks(cell, which)
            self.assertEqual(n, len(labels), f"{which}: ranked datasets != table rows")
            ref_overall = piv.rank(axis=1, method="average").mean()
            k_tree = len(PT.EST_BY_TREE[which])
            for c in cols:
                self.assertAlmostEqual(overall[c], float(ref_overall[c]), places=6,
                                       msg=f"{which}/{c}: pooled rank drifted")
                self.assertTrue(1.0 <= overall[c] <= len(cols),
                                f"{which}/{c}: pooled rank {overall[c]} outside 1..{len(cols)}")
                self.assertTrue(1.0 <= per_tree[c] <= k_tree,
                                f"{which}/{c}: within-tree rank {per_tree[c]} outside 1..{k_tree} — "
                                "that is the signature of ranking down datasets")
                ref_tree = (piv[[c2 for c2 in cols if c2[0] == c[0]]]
                            .rank(axis=1, method="average").mean()[c])
                self.assertAlmostEqual(per_tree[c], float(ref_tree), places=6,
                                       msg=f"{which}/{c}: within-tree rank drifted from the row-wise reference")

    def test_mean_ranks_ignores_datasets_outside_its_own_table(self):
        """Feeding the other table's datasets in must not move the ranks by one point."""
        import pandas as pd

        which = "binary"
        table, _ = PT.parse_source(which)
        labels = PT.BINARY_ROWS
        cols = [(t, e) for t in PT.TREES for e in PT.EST_BY_TREE[which]]
        rows = [{"dataset": PT.ROW_TO_DATASET[which][lab], "tree": t, "estimator": e,
                 "AE": table[lab][(t, e)]} for lab in labels for (t, e) in cols]
        other = PT.parse_source("multiclass")[0]
        mcols = [(t, e) for t in PT.TREES for e in PT.EST_BY_TREE["multiclass"]]
        rows += [{"dataset": PT.ROW_TO_DATASET["multiclass"][lab], "tree": t, "estimator": e,
                  "AE": other[lab][(t, e)]} for lab in PT.MULTICLASS_ROWS for (t, e) in mcols]
        clean = PT.mean_ranks(pd.DataFrame(rows[: len(labels) * len(cols)]), which)
        mixed = PT.mean_ranks(pd.DataFrame(rows), which)
        for c in cols:
            self.assertAlmostEqual(clean[0][c], mixed[0][c], places=9,
                                   msg=f"{c}: pooled rank depends on datasets not in the table")
            self.assertAlmostEqual(clean[1][c], mixed[1][c], places=9,
                                   msg=f"{c}: within-tree rank depends on datasets not in the table")

    def test_mean_rank_rows_are_mean_ranks_of_the_printed_cells(self):
        """The rank summary rows must be recomputable from the same table they sit under."""
        import pandas as pd

        for which in ("binary", "multiclass"):
            table, ranks = PT.parse_source(which)
            labels = PT.BINARY_ROWS if which == "binary" else PT.MULTICLASS_ROWS
            cols = [(t, e) for t in PT.TREES for e in PT.EST_BY_TREE[which]]
            piv = pd.DataFrame({lab: {c: table[lab][c] for c in cols} for lab in labels}).T
            # axis=1: rank the cells *within a dataset's row*, which is what Demšar ranks.
            # Ranking down the columns instead gives every cell the same number, because it ranks
            # 40 datasets against each other and then averages — a silent, plausible-looking 20.5.
            overall = piv.rank(axis=1, method="average").mean()
            for c in cols:
                self.assertAlmostEqual(float(overall[c]), ranks["overall"][c], delta=self.RANK_SLACK,
                                       msg=f"{which}/{c}: mean rank does not follow from the cells")
            for t in PT.TREES:
                sub = piv[[c for c in cols if c[0] == t]]
                r = sub.rank(axis=1, method="average").mean()
                for c in sub.columns:
                    self.assertAlmostEqual(float(r[c]), ranks["per_tree"][c], delta=self.RANK_SLACK,
                                           msg=f"{which}/{c}: within-tree rank does not follow")
            # The headline claims survive rounding even where a single column's mean rank drifts:
            # the best column by the printed row is still the best column recomputed, in both tables.
            best_printed = min(cols, key=lambda c: ranks["overall"][c])
            best_recomputed = min(cols, key=lambda c: float(overall[c]))
            self.assertEqual(best_printed, best_recomputed,
                             f"{which}: the printed winner is not the winner in its own cells")
            order_printed = sorted(cols, key=lambda c: ranks["overall"][c])[:4]
            order_recomputed = sorted(cols, key=lambda c: float(overall[c]))[:4]
            self.assertEqual(set(order_printed), set(order_recomputed),
                             f"{which}: the top four columns differ: {order_printed} vs "
                             f"{order_recomputed}")


class TestProseAgainstTables(unittest.TestCase):
    """Claims lifted from the abstract/results text, checked against the tables in this repo.

    `agrees` entries must hold.  `documented_inconsistencies` are cases where the prose and the
    table disagree in the paper as given; the test pins *both* readings so nobody resolves the
    discrepancy by quietly editing one side, and a reproduction report knows which to quote.
    """

    AGREES = [
        ("abstract: CQB+SLD best overall mean rank (binary)", ("binary", "qcqb", "sld"), "overall", 4.47),
        ("abstract: Leaf EM best within-tree rank on Gini", ("binary", "gini", "leaf_em"), "per_tree", 2.35),
        ("results: Gini+Leaf EM second best overall", ("binary", "gini", "leaf_em"), "overall", 4.70),
        ("results: CEB+SLD third", ("binary", "qeb", "sld"), "overall", 4.72),
        ("multiclass: SLD+Gini best overall", ("multiclass", "gini", "sld"), "overall", 1.65),
        ("multiclass: SLD+Gini best within Gini", ("multiclass", "gini", "sld"), "per_tree", 1.18),
        ("multiclass: SLD+CEB overall 4.65", ("multiclass", "qeb", "sld"), "overall", 4.65),
    ]

    DOCUMENTED_INCONSISTENCIES = [
        # prose claim, where it was read, what the table actually says
        ("§Results binary: 'Leaf EM ... mean overall rank: 3.45' on the Gini tree",
         ("binary", "gini", "leaf_em"), "overall", 3.45, 4.70),
        ("§Results multiclass: 'SLD applied to the CQB tree (mean rank: 3.94)'",
         ("multiclass", "qcqb", "sld"), "overall", 3.94, 2.88),
        ("§Results binary: 'ACC ... mean rank of 6.10-10.60 across all trees'",
         ("binary", "gini", "acc"), "overall", 6.10, 13.38),
    ]

    @classmethod
    def setUpClass(cls):
        cls.tables = {w: PT.parse_source(w)[1] for w in ("binary", "multiclass")}

    def test_claims_that_agree_still_agree(self):
        for title, key, bucket, quoted in self.AGREES:
            got = self.tables[key[0]][bucket][key[1:]]
            self.assertAlmostEqual(got, quoted, places=2, msg=title)

    def test_documented_disagreements_are_still_the_ones_we_recorded(self):
        """Each of these is quoted in the text and contradicted by the table beneath it."""
        for title, key, bucket, quoted, actual in self.DOCUMENTED_INCONSISTENCIES:
            got = self.tables[key[0]][bucket][key[1:]]
            self.assertAlmostEqual(got, actual, places=2,
                                   msg=f"{title}: the table changed; re-derive both readings")
            self.assertNotAlmostEqual(quoted, got, places=1,
                                      msg=f"{title}: the prose now matches the table — remove it "
                                          f"from DOCUMENTED_INCONSISTENCIES, it is no longer one")

    def test_ranks_sum_to_the_middle_of_their_own_range(self):
        """Mean ranks have to average to (k+1)/2, or a column was ranked against a different k."""
        for which in ("binary", "multiclass"):
            table, ranks = PT.parse_source(which)
            labels = PT.BINARY_ROWS if which == "binary" else PT.MULTICLASS_ROWS
            cols = [(t, e) for t in PT.TREES for e in PT.EST_BY_TREE[which]]
            n_col = len(cols)
            mean_overall = sum(ranks["overall"][c] for c in cols) / n_col
            self.assertAlmostEqual(mean_overall, (n_col + 1) / 2, delta=0.02,
                                   msg=f"{which}: overall mean ranks do not average to "
                                       f"{(n_col + 1) / 2}, so they are not ranks of these cells")
            for t in PT.TREES:
                sub = [c for c in cols if c[0] == t]
                mean_tree = sum(ranks["per_tree"][c] for c in sub) / len(sub)
                self.assertAlmostEqual(mean_tree, (len(sub) + 1) / 2, delta=0.02,
                                       msg=f"{which}/{t}: within-tree mean ranks are inconsistent")

if __name__ == "__main__":
    unittest.main()
