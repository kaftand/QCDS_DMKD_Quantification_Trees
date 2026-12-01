"""Calibration-support pruning (plan §4 `pruning/`).  Re-export of the frozen engine.

The *single* pruning implementation used by the production runner is
`CalibrationSupportPrunedTree`; the ensemble runner still carries its own
older redirect-style pruner (issue A-06) — it is frozen, not shared.
"""
from leafem._frozen.tree import (
    CalibrationSupportPrunedTree,
    DictTreeAdapter,
    PrunableTreeAdapter,
    SklearnTreeAdapter,
)

__all__ = [
    "CalibrationSupportPrunedTree",
    "PrunableTreeAdapter",
    "SklearnTreeAdapter",
    "DictTreeAdapter",
]
