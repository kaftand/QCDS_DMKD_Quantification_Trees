"""Unit manifest + task sharding (plan §4 ``experiment/``, issue P0-01 / test T-X1).

The upstream runners shard inline::

    my_units = all_units[args.task_id::args.n_tasks]

which is correct *as a function*, and the P0-01 bug lives one level up: the SLURM
header asks for ``--array=0-399`` (400 array ids: 0..399) while passing
``--n-tasks 399``, so ids 0..398 cover the manifest once and id 399 re-runs the tail
(314 duplicated units); the ensemble header used ``--array=0-3999 --n-tasks 30000``,
so only 4000/30000 = 13.3% of the stride is ever requested and, combined with the
125,400-unit manifest, only ~15.9% of units were ever run.

Freezing semantics means the port keeps the stride function exactly as is — the fix
is in the *launcher* (see ``slurm/`` and ``tests/unit/test_sharding.py``), not here.
"""

from __future__ import annotations

from pathlib import Path


def select_units(all_units: list, task_id: int, n_tasks: int) -> list:
    """The frozen upstream sharding: every ``n_tasks``-th unit starting at ``task_id``."""
    return all_units[task_id::n_tasks]


def covered_indices(n_units: int, task_ids: list[int], n_tasks: int) -> list[int]:
    """Which manifest indices the given array ids cover (used by T-X1 to find gaps/dups)."""
    covered: list[int] = []
    for task_id in task_ids:
        covered.extend(range(task_id, n_units, n_tasks))
    return covered


def read_manifest(path: str | Path) -> list[list[str]]:
    """``dataset,seed,dt_idx,train_idx,test_idx`` per line, as upstream parses it."""
    with open(path) as fh:
        return [line.strip().split(",") for line in fh if line.strip()]


def write_manifest(path: str | Path, lines: list[str]) -> None:
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def build_manifest_lines(
    dataset_list,
    dataset_classes,
    seeds,
    train_test_ratios,
    training_distributions,
    test_distributions,
) -> list[str]:
    """Port of ``new_experiment/create_manifest.py`` — same loop order, same output.

    Upstream wrote ``manifest.txt`` into the CWD; here the caller passes a path.
    """
    lines: list[str] = []
    for dta_name in dataset_list:
        n_classes = int(dataset_classes[dta_name])
        train_ds = training_distributions[n_classes]
        test_ds = test_distributions[n_classes]
        for seed_idx, seed in enumerate(seeds):
            for dt_idx in range(len(train_test_ratios)):
                for tr_idx in range(len(train_ds)):
                    for te_idx in range(len(test_ds)):
                        lines.append(f"{dta_name},{seed},{dt_idx},{tr_idx},{te_idx}")
    return lines
