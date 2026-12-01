"""``leafem`` command line (plan §4 ``cli.py``).

Every subcommand is a thin, path-safe front for a module that already exists; nothing
here reimplements a computation, so there is exactly one place where numbers are made.

======================  ==========================================================
``leafem manifest``      build the work-unit manifest (was ``create_manifest.py``)
``leafem run-units``     run manifest units (single-model or ensemble runner)
``leafem aggregate``     raw CSVs → summaries / pivots (was ``analysis.py``)
``leafem stats``         Friedman / Nemenyi / critical difference (``schumacher_stats``)
``leafem tables``        LaTeX tables from the pivots (``create_latex*.py``)
``leafem ladder``        L1 golden / L2 mini-grid / L3 aggregation comparisons
``leafem provenance``    checksums, env hash, registry, port parity
======================  ==========================================================

Output location for ``run-units`` is ``$LEAFEM_RAW_OUT`` (default
``results/raw``), and every run drops a ``run_manifest.json`` sidecar recording
``git_sha`` + ``env_hash`` (plan §4 decision 3 — the frozen row schema is not touched).
"""

from __future__ import annotations

import argparse
import json
import runpy
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _delegate(module: str, argv: list[str]) -> int:
    sys.argv = [module, *argv]
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=False)
    except SystemExit as exc:  # argparse / sys.exit inside the module
        return int(exc.code or 0)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="leafem", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("manifest", help="build/shard the work-unit manifest")
    m.add_argument("--out", default=str(REPO_ROOT / "manifest.txt"))
    m.add_argument("--dry-run", action="store_true", help="count units, do not write")

    for name, mod, help_ in (
        ("run-units", "leafem.experiment.runner_matrix", "run manifest units (single model)"),
        ("run-ensemble", "leafem.experiment.runner_ensemble", "run manifest units (10× ensemble)"),
        ("aggregate", "leafem.aggregate.analysis", "raw CSVs → summaries/pivots/ranks"),
        ("stats", "leafem.aggregate.stats", "Friedman/Nemenyi/CD over a pivot"),
        ("tables", "leafem.aggregate.latex", "LaTeX table from pivot_AE_binary.csv"),
        ("tables-rank", "leafem.aggregate.latex_rank", "rank-annotated LaTeX table"),
    ):
        s = sub.add_parser(name, help=help_)
        s.add_argument("args", nargs=argparse.REMAINDER, help="passed through verbatim")
        s.set_defaults(module=mod)

    l = sub.add_parser("ladder", help="L1/L2/L3 reproduction ladder")
    l.add_argument("args", nargs=argparse.REMAINDER)

    v = sub.add_parser("provenance", help="env hash, checksums, port parity, registry")
    v.add_argument(
        "what",
        choices=["env", "checksums", "check-checksums", "port-parity", "registry"],
    )
    return p


def cmd_manifest(args) -> int:
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from leafem.config import (
        DATASET_INDEX,
        DATASET_LIST,
        GLOBAL_SEEDS,
        TEST_DISTRIBUTIONS,
        TRAINING_DISTRIBUTIONS,
        TRAIN_TEST_RATIOS,
    )
    from leafem.experiment.sharding import build_manifest_lines, write_manifest

    classes = {d: DATASET_INDEX.loc[d, "classes"] for d in DATASET_LIST}
    lines = build_manifest_lines(
        DATASET_LIST,
        classes,
        GLOBAL_SEEDS,
        TRAIN_TEST_RATIOS,
        TRAINING_DISTRIBUTIONS,
        TEST_DISTRIBUTIONS,
    )
    print(f"Total work units: {len(lines)}")
    if not args.dry_run:
        write_manifest(args.out, lines)
        print(f"wrote {args.out}")
    return 0


def cmd_provenance(args) -> int:
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from leafem.provenance import (
        check_data_checksums,
        env_report,
        git_sha,
        write_data_checksums,
    )

    if args.what == "env":
        print(json.dumps(env_report() | {"git_sha": git_sha()}, indent=2))
        return 0
    if args.what == "checksums":
        out = write_data_checksums()
        print(f"wrote {out}")
        return 0
    if args.what == "check-checksums":
        rep = check_data_checksums()
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    if args.what == "port-parity":
        return runpy.run_path(
            str(REPO_ROOT / "scripts" / "port_engine.py"), run_name="__main__"
        ) or 0
    if args.what == "registry":
        reg = REPO_ROOT / "results" / "registry.toml"
        print(reg.read_text() if reg.is_file() else f"(no registry at {reg})")
        return 0
    return 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "manifest":
        return cmd_manifest(args)
    if args.cmd == "provenance":
        return cmd_provenance(args)
    if args.cmd == "ladder":
        return _ladder(args.args)
    return _delegate(args.module, [a for a in args.args if a != "--"])


def _ladder(argv: list[str]) -> int:
    script = REPO_ROOT / "scripts" / "ladder.py"
    sys.argv = [str(script), *argv]
    try:
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit as exc:
        return int(exc.code or 0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
