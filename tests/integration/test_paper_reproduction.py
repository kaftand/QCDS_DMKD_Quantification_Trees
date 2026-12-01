"""Does a raw run reproduce the printed tables?  Thresholds are measured, not chosen.

Reads the JSONs that `scripts/paper_tables.py check-all` writes — one per source directory — and
asserts the magnitudes the measurements established, so the conclusion is re-checkable without a
9M-row scan and trips if a later run, filter, or fix changes it:

    sbatch --wrap="python scripts/paper_tables.py check-all --raw-dir results/raw/L4_full_2026-10-16 \\
            --json results/paper_check_run.json"

Three sources, because "does the code reproduce the paper?" has a different answer for each:

* `run`       — this checkout's full-design run (`results/raw/L4_full_2026-10-16`)
* `engine`    — upstream's own last-run state (`../quantification_paper/results/raw`)
* `published` — the canonical paper directory (`../quantification_paper/results/raw_2026-06-05`)

Measured, on the recipe the tables were actually made with (min_cal=5, AE summed over classes,
rows whose own tree was single-node dropped, mean over survivors):

| source | binary cells within 0.0015 | multiclass | mean \|dAE\| binary | degenerate any/Gini/CQB/CEB % |
|---|---|---|---|---|
| run       | 99.2% | 92.5% | 0.00031 | 31.8 / 14.5 / 29.0 / 28.9 |
| engine    | 99.2% | 92.4% | 0.00031 | 31.8 / 14.5 / 29.0 / 28.9 |
| published |  3.0% |  0.0% | 0.138   | 12.6 / 10.7 /  9.7 /  9.0 |
| *paper*   |   —   |   —   |    —    | **30.4 / 14.1 / 27.5 / 27.4** |

The first two rows are the reproduction result.  The third is the provenance result: the directory
filed as the paper's data is the one artefact here that did not produce the tables filed beside it.
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHECK_DIR = Path(os.environ.get("PAPER_CHECK_DIR", REPO / "results"))
SOURCES = ("run", "engine", "published")

# §Evaluation Measures / §Degenerate Trees, as numbers to hit rather than a sentence.
DEGENERATE_PAPER = {"any_tree": 0.304, "gini": 0.141, "qcqb": 0.275, "qeb": 0.274}


def _load(source: str, table: str):
    path = CHECK_DIR / f"paper_check_{source}_{table}.json"
    if not path.is_file():
        raise unittest.SkipTest(
            f"{path} not written yet; run scripts/paper_tables.py check-all --raw-dir ... "
            f"--json results/paper_check_{source}.json (a full-design scan takes ~10 min on a node)")
    return json.loads(path.read_text())


@unittest.skipUnless(all((CHECK_DIR / f"paper_check_{s}_binary.json").is_file() for s in SOURCES),
                     "no paper-check JSONs in " + str(CHECK_DIR))
class TestPaperReproduction(unittest.TestCase):
    def setUp(self):
        self.data = {(s, t): _load(s, t) for s in SOURCES for t in ("binary", "multiclass")}

    def test_the_recipe_recorded_in_the_json_is_the_one_that_reproduces(self):
        """Guards against re-running the check with the literal reading of §Evaluation Measures.

        The sentence says trials with *any* degenerate tree are excluded; the tables were made by
        excluding, per column, the rows where that tree was degenerate.  Under the sentence as
        written 34.2% of binary cells reproduce and the paper's headline ranking changes, so a
        JSON produced with `--drop any_tree` must not be read as a reproduction result.
        """
        for (source, table), d in self.data.items():
            self.assertEqual(
                d["filters"]["drop"], "own_tree",
                f"{source}/{table}: this comparison used drop={d['filters']['drop']}; the recipe "
                f"that reproduces the printed tables is own_tree (see paper/README.md)")

    # ---- the reproduction
    def test_the_run_reproduces_the_printed_cells_to_printed_precision(self):
        """Mean |ΔAE| is the 3-decimal rounding of the printed value, not a modelling difference."""
        for source in ("run", "engine"):
            for table, floor in (("binary", 0.95), ("multiclass", 0.88)):
                got = self.data[(source, table)]["cells_within_tolerance_fraction"]
                self.assertGreaterEqual(got, floor, f"{source}/{table}: {got:.1%}")
            diffs = [c["abs_diff"] for c in self.data[(source, "binary")]["cells"].values()]
            mean = sum(diffs) / len(diffs)
            self.assertLess(mean, 0.001, f"{source}: mean |dAE| {mean:.5f} against 0.0003 measured")
            self.assertLess(max(diffs), 0.006,
                            f"{source}: worst binary cell {max(diffs):.4f}; the measured maximum is "
                            f"0.0020, an order of magnitude inside the divergence the wrong filter "
                            f"produced (0.24)")

    def test_the_canonical_directory_is_the_worst_match_not_the_best(self):
        """raw_2026-06-05 is where the printed numbers should live, and it is the least like them."""
        for table, ceiling in (("binary", 0.10), ("multiclass", 0.05)):
            got = self.data[("published", table)]["cells_within_tolerance_fraction"]
            self.assertLessEqual(got, ceiling, f"published/{table}: {got:.1%}")
        d = self.data[("published", "binary")]["degenerate"]
        self.assertLess(d["any_tree"], 0.20,
                        "the canonical directory's pruning became paper-like; the provenance "
                        "conclusion needs redoing")

    def test_a_run_that_cannot_be_computed_cannot_be_claimed(self):
        """Every printed cell has raw rows behind it, in every source."""
        for (source, table), d in self.data.items():
            self.assertEqual(d["n_missing"], 0, f"{source}/{table}: {d['cells_missing_from_run'][:4]}")

    # ---- the paper's own filter statistics, independent of its cells
    def test_recipe_reproduces_the_papers_degenerate_trial_statistics(self):
        """30.4 / 14.1 / 27.5 / 27.4 % are the paper's counting, not its cells: a fingerprint."""
        for source in ("run", "engine"):
            dg = self.data[(source, "binary")]["degenerate"]
            flat = {"any_tree": dg["any_tree"], **dg["per_tree"]}
            for k, want in DEGENERATE_PAPER.items():
                self.assertAlmostEqual(flat[k], want, delta=0.02,
                                       msg=f"{source}: degenerate {k} = {flat[k]:.3f} vs the "
                                           f"paper's {want}")

    def test_the_30_4_percent_sentence_describes_the_binary_table_only(self):
        """"Overall, 30.4% of trials had at least one degenerate tree" is not a pooled figure.

        Multiclass trials give 14.6% under the same recipe.  The paper's design is 40 binary
        datasets at 2,880 trials and 17 multiclass at 600, which pools to 24.9% — no weighting of
        those two tables produces 30.4% unless the number is binary-only.
        """
        b = self.data[("run", "binary")]["degenerate"]["any_tree"]
        m = self.data[("run", "multiclass")]["degenerate"]["any_tree"]
        self.assertGreater(b, 0.28)
        self.assertLess(m, 0.20)
        self.assertLess(abs(b - DEGENERATE_PAPER["any_tree"]), 0.02)

    def test_critical_differences_reproduce_from_each_caption(self):
        for table, cd_all, cd_tree in (("binary", 4.9518, 1.4245), ("multiclass", 6.3887, 1.8288)):
            for source in SOURCES:
                got = self.data[(source, table)]["nemenyi_cd_recomputed"]
                self.assertAlmostEqual(got["across"], cd_all, delta=0.01, msg=f"{source}/{table}")
                self.assertAlmostEqual(got["per_tree"], cd_tree, delta=0.01, msg=f"{source}/{table}")

    def test_the_two_matching_sources_agree_trial_for_trial(self):
        """Our run and the engine anchor share the design exactly, so cell agreement is numeric."""
        for table in ("binary", "multiclass"):
            r = self.data[("run", table)]["degenerate"]
            e = self.data[("engine", table)]["degenerate"]
            self.assertEqual(r["trials"], e["trials"])
            self.assertGreater(r["trials"], 1000)
            self.assertEqual(r["trials_kept"], e["trials_kept"])

    def test_the_divergence_that_remains_is_uniform_over_estimators(self):
        """Under the right filter no estimator stands out; the residual is printed rounding.

        This is the test that would have caught the wrong filter without asking: under whole-trial
        exclusion the per-estimator means sit at 0.010-0.020 and the per-tree ones at 0.006 vs
        0.027, which looked like a property of the trees.  Nothing should be that structured now.
        """
        for table in ("binary", "multiclass"):
            pe = self.data[("run", table)]["per_estimator"]
            ests = {k: v["mean_abs_diff"] for k, v in pe.items() if "/" not in k}
            trees = {k.split("/")[0]: v["mean_abs_diff"] for k, v in pe.items() if "/" in k}
            self.assertLess(max(ests.values()), 0.002, f"{table}: an estimator diverges: {ests}")
            self.assertLess(max(trees.values()) / max(min(trees.values()), 1e-9), 3.0,
                            f"{table}: a tree diverges: {trees}")


if __name__ == "__main__":
    unittest.main()
