"""The quapy ingest: template conformance, registry coherence, and the overlap ledger.

These collections arrive from an external library into a directory that the frozen runners read
directly, so the tests are the boundary.  The one that matters most is the first: a feature column
that survives as `object` does not fail at load time, it fails inside ``MaxAbsScaler`` in
``helpers.get_xy`` — hundreds of trials into a run, on a cluster, in a runner that is frozen and
must not be edited to explain itself.  So every ``qp_*`` collection is pushed through the same
``get_xy`` call the runner makes, not through a lighter imitation of it.

Run:
    python -m unittest tests.unit.test_quapy_datasets
"""

from __future__ import annotations

import sys
import unittest
import warnings
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

DATA = REPO / "data"
INDEX = DATA / "data_index.csv"            # frozen, 57 rows
QINDEX = DATA / "data_index_quapy.csv"
MANIFEST = DATA / "quapy_manifest.csv"   # the ledger, tracked in git (logs/ is ignored)

# Measured 2026-10-19 (quapy 0.2.0).  `exact` = byte-equal feature matrix against a collection we
# already had; the arrival is kept because a quapy-protocol run should be able to name it, and the
# duplication is recorded here so a later ingest that finds *more* of them is a deliberate edit.
# Four arrivals share a UCI source with a collection already in the repo.  All four are removed, so
# the paper's dataset table lists one collection per source; `data/quapy_manifest.csv` keeps what
# each had in common, including the detail that only one was a true duplicate:
#
#   qp_spambase        same features AND same target as spambase  -> genuinely one dataset
#   qp_breast_cancer   same features, positive class flipped      -> 444 positives vs our 239
#   qp_yeast           same features, different binarisation      -> 1055/429 vs 1021/463
#   qp_yeast_mc        same features, 10 classes vs our 2
#
# The last three are different quantification tasks, not copies — a dataset is its positive class.
# They were deleted for presentation, on the author's decision, and the ingest reproduces them:
# `python scripts/add_quapy_datasets.py --family uci --names spambase breast-cancer yeast --apply`.
REMOVED_OVERLAP = {
    "qp_spambase": "spambase",
    "qp_breast_cancer": "breast_cancer_int",
    "qp_yeast": "yeast_binary",
    "qp_yeast_mc": "yeast_binary",
}

# quapy's UCI lists both contain the name `yeast` — one-vs-rest in the binary list, all 10 classes
# in the multiclass one.  They sanitise to the same directory; the second takes `_mc`.
NAME_COLLISION_INSIDE_QUAPY = {"yeast": ("qp_yeast", "qp_yeast_mc")}

# Protocol floor: §Tree Construction's min_calibration_samples == 5 needs 5 rows of every class in
# every calibration draw.  These two UCI collections have a class with fewer rows in the whole
# dataset (abalone's class 9 is a single instance; nursery has two near-empty classes), so they can
# be stored and inspected but no trial of them can satisfy the protocol.
SMALL_CLASS_SUPPORT = {"qp_abalone", "qp_nursery"}


def _qp_names():
    """The arrivals, from *their* registry — see data/README.md for why there are two files."""
    q = pd.read_csv(QINDEX, sep=";")
    return q, sorted(q.dataset)


class TestRegistry(unittest.TestCase):
    def test_every_quapy_collection_is_registered_exactly_once(self):
        idx, qp = _qp_names()
        self.assertEqual(len(qp), 50, "54 arrived from quapy; 4 share a UCI source with an original "
                                      "collection and were removed so the paper lists one per source")
        self.assertTrue(idx.dataset.is_unique, "data_index.csv has a duplicated dataset row")
        for name in qp:
            self.assertEqual(len(idx[idx.dataset == name]), 1, name)

    def test_the_registry_describes_the_files_that_are_actually_there(self):
        """A row written from a different conversion than the pickle is the failure mode here."""
        idx, qp = _qp_names()
        for name in qp:
            p = DATA / name / "dta.pkl"
            self.assertTrue(p.is_file(), f"{name}: registered, no data on disk")
            dta = pd.read_pickle(p)
            row = idx[idx.dataset == name].iloc[0]
            target = row["target"]
            self.assertIn(target, dta.columns, f"{name}: target {target!r} not a column of dta.pkl")
            self.assertEqual(int(row["classes"]), int(dta[target].nunique()), name)
            self.assertEqual(int(row["size"]), int(dta.shape[0]), name)
            self.assertEqual(int(row["attributes"]), int(dta.shape[1] - 1), name)
            got = list(dta[target].value_counts().sort_index().values)
            want = [int(v) for v in str(row["class_distribution"]).strip("[]").split(",")]
            self.assertEqual(got, want, f"{name}: class_distribution does not match the data")

    def test_the_ingest_added_names_it_did_not_already_own(self):
        _, qp = _qp_names()
        originals = sorted(pd.read_csv(INDEX, sep=";").dataset)
        self.assertEqual(len(originals), 57, "the frozen registry's size is part of the paper's "
                                             "design; the arrivals belong in " + QINDEX.name)
        for name in originals:
            self.assertTrue((DATA / name / "dta.pkl").is_file(),
                            f"{name}: an existing collection lost its data during the ingest")
        self.assertFalse(set(qp) & set(originals))


class TestTemplateConformance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx, cls.qp = _qp_names()
        from leafem.data import helpers, quapy_collections

        cls.helpers = helpers
        cls.qc = quapy_collections

    def test_every_collection_survives_the_runners_own_loader(self):
        failures = []
        for name in self.qp:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    X, y, N, Y, n_classes, y_cts, y_idx = self.qc.load_xy(name)
                import numpy as np

                self.assertEqual(X.dtype.kind, "f", f"{name}: MaxAbsScaler gave {X.dtype}")
                self.assertTrue(np.isfinite(X).all(), f"{name}: non-finite values after scaling")
                self.assertEqual(N, len(y))
                self.assertGreaterEqual(n_classes, 2)
            except Exception as exc:  # collected, so one bad dataset reports all of them
                failures.append(f"{name}: {type(exc).__name__}: {str(exc)[:90]}")
        self.assertEqual(failures, [], "\n  " + "\n  ".join(failures))

    def test_the_frozen_loader_cannot_reach_the_arrivals(self):
        """The boundary is the safety property, so it is asserted rather than assumed.

        Appending these rows to data/data_index.csv would make get_xy work — and would also make
        every script that derives "the paper's 40 binary datasets" from that index see 70.  The
        first version of this ingest did exactly that; scripts/paper_tables.py caught it by
        asserting, and a script that had not asserted would have widened the reproduction grid by
        100k trials and still called itself the paper's design.
        """
        from leafem.config import DATASET_INDEX, DATASET_LIST

        self.assertEqual(len(DATASET_LIST), 57, "the frozen registry grew; arrivals belong in "
                                                + QINDEX.name)
        self.assertEqual(int((DATASET_INDEX.classes == 2).sum()), 40,
                         "the paper's binary-dataset count moved; the paper's own scripts derive "
                         "their design from this frame")
        self.assertFalse([d for d in DATASET_LIST if d.startswith("qp_")])
        for name in ("qp_letter", "qp_iris_1"):
            with self.assertRaises(KeyError, msg=f"{name} is reachable through the frozen loader"):
                self.helpers.get_xy(name)

    def test_the_two_registries_have_the_same_schema_and_never_overlap(self):
        frozen = pd.read_csv(INDEX, sep=";")
        arrivals = pd.read_csv(QINDEX, sep=";")
        self.assertEqual(list(frozen.columns), list(arrivals.columns),
                         "the arrivals' registry drifted from the paper's column schema")
        self.assertFalse(set(frozen.dataset) & set(arrivals.dataset))

    def test_the_prep_contract_holds_for_every_new_directory(self):
        """`get_data(load_from_disk=False)` execs prep.py and calls prep_data(binned)."""
        from importlib.util import module_from_spec, spec_from_file_location

        for name in self.qp:
            prep = DATA / name / "prep.py"
            self.assertTrue(prep.is_file(), f"{name}: no prep.py — the template is dta.pkl + prep.py")
            spec = spec_from_file_location("prep", prep)
            mod = module_from_spec(spec)
            spec.loader.exec_module(mod)
            dta = mod.prep_data()
            self.assertGreater(dta.shape[0], 0, name)
            self.assertEqual(dta.shape, pd.read_pickle(DATA / name / "dta.pkl").shape, name)

    def test_features_are_numeric_without_going_through_the_scaler(self):
        for name in self.qp:
            dta = pd.read_pickle(DATA / name / "dta.pkl")
            target = self.idx[self.idx.dataset == name].iloc[0]["target"]
            feats = dta.loc[:, dta.columns != target]
            bad = [c for c in feats.columns
                   if not (pd.api.types.is_numeric_dtype(feats[c])
                           or pd.api.types.is_bool_dtype(feats[c]))]
            self.assertEqual(bad, [], f"{name}: non-numeric feature columns {bad[:4]}")
            self.assertFalse(dta.isna().any().any(), f"{name}: NaNs stored")

    def test_the_protocol_floor_is_recorded_where_it_is_violated(self):
        thin = set()
        for name in self.qp:
            dta = pd.read_pickle(DATA / name / "dta.pkl")
            target = self.idx[self.idx.dataset == name].iloc[0]["target"]
            if int(dta[target].value_counts().min()) < 5:
                thin.add(name)
        self.assertEqual(thin, SMALL_CLASS_SUPPORT,
                         "the set of collections that cannot satisfy min_calibration_samples=5 moved; "
                         "either quapy changed a source or the ingest changed encoding, and the "
                         "design-selection scripts need to know which")


class TestOverlapLedger(unittest.TestCase):
    def test_no_quapy_arrival_shares_a_source_with_an_original_collection(self):
        """The presentation requirement, enforced: the paper's table has one collection per source."""
        _, qp = _qp_names()
        self.assertFalse([d for d in qp if d in REMOVED_OVERLAP],
                         "an overlapping arrival came back; it would appear twice in the dataset "
                         "table under two names")
        for arrival in REMOVED_OVERLAP:
            self.assertFalse((DATA / arrival).exists(), f"data/{arrival} should have been removed")
        for original in set(REMOVED_OVERLAP.values()):
            self.assertTrue((DATA / original / "dta.pkl").is_file(),
                            f"{original} is the copy the paper keeps and it is missing")

    def test_the_removals_are_recorded_rather_than_silently_dropped(self):
        """Three of the four were NOT duplicates; the ledger is where that fact survives."""
        if not MANIFEST.is_file():
            self.skipTest(f"{MANIFEST} not present; re-run scripts/add_quapy_datasets.py")
        m = pd.read_csv(MANIFEST).set_index("repo_name")
        for arrival, original in REMOVED_OVERLAP.items():
            self.assertIn(arrival, m.index, f"{arrival} left no trace; the ingest looks lossy")
            self.assertEqual(str(m.loc[arrival, "status"]), "removed_duplicate")
            self.assertIn(original, str(m.loc[arrival, "overlap"]),
                          f"{arrival}'s record should name what it overlapped")
        self.assertTrue(str(m.loc["qp_yeast_mc", "overlap"]).startswith("same_features"),
                        "the ledger must not imply qp_yeast_mc was a copy: it is 10 classes against "
                        "our 2, and its removal was an editorial choice, not a deduplication")

    def test_a_target_flip_changes_the_verdict_that_would_delete_a_dataset(self):
        """The converter's `exact` now requires the target to hash, not just the features."""
        import importlib

        import numpy as np

        A = importlib.import_module("add_quapy_datasets")
        dta = pd.DataFrame({"f0": [0.0, 1.0, 2.0, 3.0], "f1": [1.0, 1.0, 0.0, 5.0],
                            "y": [0, 1, 1, 0]})
        flipped = dta.assign(y=1 - dta["y"])
        self.assertEqual(A.fingerprint(dta[["f0", "f1"]])[0], A.fingerprint(flipped[["f0", "f1"]])[0],
                         "the feature hash should be blind to the target")
        self.assertNotEqual(A.target_hash_of(dta, "y"), A.target_hash_of(flipped, "y"),
                            "the target hash must see a polarity flip; without it, 'exact' is a "
                            "feature-only claim and three distinct datasets look removable")

    def test_quapys_internal_name_collision_is_split_not_overwritten(self):
        """Checked against the converter's inventory, since both yeasts were later removed.

        `yeast` is in quapy's binary list (one-vs-rest) and its multiclass list (10 classes), and
        both sanitise to `qp_yeast`.  Left alone, the second silently overwrites the first and the
        repo ships one of the two with no error.  The split is asserted where it is decided — in
        the name assignment — rather than on files that no longer exist.
        """
        import importlib

        A = importlib.import_module("add_quapy_datasets")
        names = [o for _n, _f, o in A.inventory("uci")]
        self.assertEqual(len(names), len(set(names)), "two quapy collections map to one directory")
        self.assertIn("qp_yeast", names)
        self.assertIn("qp_yeast_mc", names)
        self.assertEqual(names.count("qp_yeast"), 1)

    def test_quapy_is_still_the_version_the_ingest_assumed(self):
        """The shims in the converter exist for quapy 0.2.0 against numpy 2 / pandas 3."""
        import quapy

        self.assertEqual(quapy.__version__, "0.2.0",
                         "quapy changed; re-derive the inventory and check whether the np.in1d and "
                         "delim_whitespace shims can go")

    def test_the_shims_still_do_what_they_claim(self):
        sys.path.insert(0, str(REPO / "scripts"))
        import importlib

        A = importlib.import_module("add_quapy_datasets")
        import numpy as np

        Q = A._quapy()
        self.assertTrue(hasattr(np, "in1d"), "the np.in1d shim is no longer installed")
        self.assertTrue(callable(Q.pd.read_csv))


if __name__ == "__main__":
    unittest.main()
