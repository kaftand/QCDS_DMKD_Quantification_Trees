"""L0 (plan §5.1): the upstream test assets, collected by pytest.

* ``leafem._frozen.test_trees`` — the 70 cross-tree pruning-invariant tests
  (structural support, posterior-merge correctness, column-stochastic response matrix,
  count conservation, sibling collapse, idempotence), one dynamically generated
  ``TestPruning_<factory>`` class per tree factory.  Ported **as-is**, first thing.
* ``leafem._frozen.tree`` — the sklearn-only ``unittest`` suite that ships inside
  ``tree.py`` (14 tests).

Re-exported here so ``pytest tests`` collects them; upstream ran them with
``python -m unittest`` because the pinned env has no pytest — that still works:

    .venv/bin/python -m unittest leafem._frozen.test_trees
    .venv/bin/python -m unittest leafem._frozen.tree
"""

import unittest

from leafem._frozen import test_trees as _frozen_test_trees
from leafem._frozen.tree import TestCalibrationSupportPrunedTree  # noqa: F401

__all__ = ["TestCalibrationSupportPrunedTree"]

for _name, _obj in list(vars(_frozen_test_trees).items()):
    if (
        isinstance(_obj, type)
        and issubclass(_obj, unittest.TestCase)
        and _name.startswith("Test")
    ):
        globals()[_name] = _obj
        __all__.append(_name)
