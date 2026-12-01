#!/usr/bin/env python
"""The estimator recipe behind the shipped numbers, as data — load it, print it, refuse on conflict.

Why a program and not a paragraph
---------------------------------
Every number in ``results/raw/`` was produced by a runner invocation whose flags travelled in a
SLURM submission environment (``RUNNER_ARGS`` in ``cluster/run_units.slurm``), and
``run_manifest.json`` records positional argv only.  So the shape of the experiment is in
``configs/experiment.toml``, while the recipe that made the estimates was written down in
prose: the OWNER files, the arm_params.json sidecars, and one shell script.  ``configs/protocol.toml``
is those values as data; this module is the only thing that reads it, so there is one place
where "what the arms used" becomes an argv and an environment.

    python scripts/protocol.py arms
    python scripts/protocol.py show      --arm paper_val40_2026-11-12
    python scripts/protocol.py command   --arm paper_val40_2026-11-12
    python scripts/protocol.py command   --arm paper_val40_2026-11-12 --unit adult,4711,0,0,0
    python scripts/protocol.py argv      --arm msdysedy_paper_val40_full_2026-11-29
    python scripts/protocol.py env       --arm msdysedy_qp_val40_full_2026-11-29 --shell
    python scripts/protocol.py check     --arm paper_val40_2026-11-12 --val-fraction 0.25

Modes
-----
arms      every arm the protocol describes, with what it emits and under which quapy.
show      the resolved recipe of one arm, with the runner's own default next to each value —
          the columns that differ are the ones a silent default gets wrong.
argv      the flags only, one per line (what ``RUNNER_ARGS`` would have to be).
env       the environment only; ``--shell`` prefixes each line with ``export ``.
command   the exact copy-pasteable command line for one arm: environment prefix, interpreter,
          ``-m <runner>``, the manifest the arm ran, and the flags.  Add ``--unit`` for a
          single design cell instead of the arm's whole manifest.
check     assert caller flags against the arm's recipe: exit 2 and print the conflict, or exit
          0 silently.  This is the gate ``scripts/ladder.py golden`` applies before computing.
quapy     print the quapy version the arm was produced under, and the one this interpreter has.

``check`` and ``quapy`` are why the module exists for the ladder; the rest is for the reader.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = REPO / "configs" / "protocol.toml"

#: The runner this module can emit a command line for.  The other runners in the protocol are
#: runtime seams (they register estimators the frozen port has never heard of), so the command
#: line they print is for the launcher, not for scripts/ladder.py.
FROZEN_RUNNER = "leafem.experiment.runner_matrix"


class ProtocolError(RuntimeError):
    """The protocol is missing, unreadable, or disagrees with what was asked of it.

    Callers print this and stop.  It is never a warning: running a recipe other than the one
    the arm used is precisely the defect this module was written to make impossible.
    """


def load(path: Path | str = PROTOCOL_PATH) -> dict:
    p = Path(path)
    if not p.is_file():
        raise ProtocolError(
            f"no protocol at {p}\n"
            f"   configs/protocol.toml is the estimator recipe the arms in results/raw/ were run\n"
            f"   with (trees, calibration split, QE flags, environment).  Without it a run falls\n"
            f"   back to the runner's own defaults, which are NOT what the shipped rows used:\n"
            f"   --val-fraction 0.25 instead of 0.40, --min-calibration-samples 1 5 instead of 5,\n"
            f"   --qe-weighting none, --qe-min-calibration-support 0, and no LEAFEM_TREE_CRITERION.\n"
            f"   Restore that file (it is in git) rather than running without it."
        )
    with open(p, "rb") as fh:
        try:
            proto = tomllib.load(fh)
        except tomllib.TOMLDecodeError as exc:
            raise ProtocolError(f"{p} does not parse: {exc}") from exc
    for key in ("val40", "runner_defaults", "arms"):
        if key not in proto:
            raise ProtocolError(f"{p} has no [{key}] block; refusing to guess what is missing")
    return proto


# --------------------------------------------------------------------------------------
# arms
# --------------------------------------------------------------------------------------
def arms(proto: dict) -> dict:
    return proto["arms"]


def arm_names(proto: dict) -> list[str]:
    return sorted(proto["arms"])


def arm(proto: dict, name: str) -> dict:
    """One arm's entry, with a refusal that lists what the file does know about."""
    arms_map = proto["arms"]
    if name not in arms_map:
        known = "\n             ".join(arm_names(proto)) or "(none)"
        raise ProtocolError(
            f"no arm named {name!r} in {PROTOCOL_PATH.name}\n"
            f"   known arms:\n             {known}\n"
            f"   add one only with a provenance comment naming the file its values came from."
        )
    out = {"name": name}
    out.update(arms_map[name])
    return out


def arm_for_raw_dir(proto: dict, raw_dir: Path | str) -> str | None:
    """Which arm a raw directory is, by its name.  None means the protocol does not know it."""
    name = Path(raw_dir).name
    if name in proto["arms"]:
        return name
    for arm_name, entry in proto["arms"].items():
        if entry.get("raw_dir_basename") == name:
            return arm_name
    return None


def recipe_of(proto: dict, entry: dict) -> dict:
    """The recipe block an arm runs under: [recipe] unless the arm says otherwise.

    The frozen arms set recipe = "runner_defaults" because they predate the flags; [recipe] is
    the 60/40 arms.  A name that is not a table in this file is a ProtocolError, not a fallback.
    """
    key = entry.get("recipe")
    if not key:
        raise ProtocolError(
            f"arm {entry['name']} names no recipe block.  There is no default: the shipped arms "
            f"run [val40] and the frozen arms run [runner_defaults], and guessing between them is "
            f"the 0.35-AE error."
        )
    if key not in proto:
        raise ProtocolError(f"arm {entry['name']} names recipe {key!r}, which {PROTOCOL_PATH.name} does not define")
    return proto[key]


#: Recipe keys an arm entry may override without restating the whole block.
RECIPE_KEYS = ("trees", "min_calibration_samples", "val_fraction", "qe_weighting",
               "qe_min_calibration_support", "em_alpha", "kde_bandwidth")


def resolved_recipe(proto: dict, entry: dict) -> dict:
    """The block an arm ran under, with that arm's own overrides folded in.

    The frozen arms need this: their recipe is [runner_defaults], but the trees and the
    calibration sweep are recorded per arm (results/registry.toml has the trees; the arm's CSVs
    have the sweep), so the arm block carries those two keys and everything else comes from the
    block.  An arm that overrides nothing is the common case.
    """
    rec = dict(recipe_of(proto, entry))
    for key in RECIPE_KEYS:
        if key in entry:
            rec[key] = entry[key]
    return rec


def arm_env(proto: dict, entry: dict) -> dict:
    """Environment the arm needs before the runner imports anything."""
    env = dict(recipe_of(proto, entry).get("env", {}))
    if entry.get("registry") == "quapy":
        # src/leafem/config.py:108 reads this at import, and DATASET_INDEX is built at import:
        # setting it after leafem.config is loaded changes nothing, silently.
        env["LEAFEM_INCLUDE_QUAPY"] = "1"
    return env


# --------------------------------------------------------------------------------------
# argv / environment
# --------------------------------------------------------------------------------------
def argv_of(proto: dict, entry: dict) -> list[str]:
    """The flags this arm ran with, as a list.  Nothing here is a runner default by accident."""
    rec = resolved_recipe(proto, entry)
    argv: list[str] = []

    def pair(flag: str, value) -> list[str]:
        return [f"--{flag}", str(value)]

    if rec.get("trees"):
        argv += ["--trees", *list(rec["trees"])]
    if rec.get("min_calibration_samples"):
        argv += ["--min-calibration-samples", *[str(v) for v in rec["min_calibration_samples"]]]
    if rec.get("val_fraction") is not None:
        # Two decimals, because that is how every arm's own record spells it
        # (arm_params.json:runner_args ends "--val-fraction 0.40"), and a reader comparing the
        # printed line against that string should see the same characters.
        argv += pair("val-fraction", f"{float(rec['val_fraction']):.2f}")
    if rec.get("qe_weighting"):
        argv += pair("qe-weighting", rec["qe_weighting"])
    if rec.get("qe_min_calibration_support") is not None:
        argv += pair("qe-min-calibration-support", rec["qe_min_calibration_support"])
    if rec.get("em_alpha") is not None:
        argv += pair("em-alpha", f"{float(rec['em_alpha']):g}")
    bw = entry.get("kdey_bandwidth")
    if bw == "selected_per_experiment":
        # The bwapp arms' recorded runner_args carry exactly this flag and no grid/bag flags, so
        # the grid and bag count are the code's own; the protocol says so rather than repeating it.
        argv += pair("kde-bandwidth-selection", "bag_mae")
    elif bw == "fixed_0.05" or bw == "fixed_0.05_superseded":
        argv += pair("kde-bandwidth", f"{float(rec.get('kde_bandwidth', 0.05)):g}")
    # estimators: only when the arm emitted something other than the runner's default seven.
    # If ANY emitted column is outside the default set, the whole list has to be passed —
    # --estimators replaces rather than adds, so passing only the extra one would drop the
    # seven the arm also produced (this is how L4_full_2026-10-16's 8 columns must be requested).
    emitted = list(entry.get("estimators_emitted", []))
    default_seven = list(proto["runner_defaults"].get("estimators", []))
    if emitted and set(emitted) != set(default_seven):
        argv += ["--estimators", *sorted(emitted)]
    # An arm's own extra flags, appended verbatim (dys_binsel's grid, nothing else today).
    if entry.get("extra_args"):
        argv += shlex.split(entry["extra_args"])
    return argv


def env_of(proto: dict, entry: dict) -> dict:
    """Environment for the arm, minus the thread pins (cluster/env.sh owns those)."""
    env = arm_env(proto, entry)
    extra = entry.get("pythonpath_extra")
    if extra:
        # The OWNER writes it as "$PWD/src:$PWD"; expanded here, because a printed line that
        # survives a copy-paste has to contain no shell variables the reader's cwd may not have.
        env["PYTHONPATH"] = extra.replace("$PWD", str(REPO))
    return env


def runner_kwargs(proto: dict, entry: dict) -> dict:
    """The recipe as keyword arguments to ``leafem.experiment.runner_matrix.run_single_unit``.

    This is the ladder's consumption path: the frozen runner is called in-process, so it needs
    kwargs, not argv.  Names here must match that function's signature exactly — the caller
    cannot absorb a typo, ``run_single_unit`` has no **kwargs.
    """
    rec = resolved_recipe(proto, entry)
    out = {
        "trees": list(rec.get("trees", [])),
        "min_calibration_samples_list": list(rec.get("min_calibration_samples", [])),
        "val_fraction": float(rec.get("val_fraction", 0.25)),
        "qe_weighting_policy": rec.get("qe_weighting", "none"),
        "qe_min_calibration_support": int(rec.get("qe_min_calibration_support", 0)),
        "em_alpha": float(rec.get("em_alpha", 1.0)),
        "kde_bandwidth": float(rec.get("kde_bandwidth", 0.05)),
        "kde_bandwidth_selection": "fixed",
    }
    emitted = list(entry.get("estimators_emitted", []))
    if emitted:
        out["estimators"] = [e for e in emitted if e != "leaf_em_dynamic_pruning"] or emitted
    if entry.get("kdey_bandwidth") == "selected_per_experiment":
        out["kde_bandwidth_selection"] = "bag_mae"
    return out


def quapy_of_this_interpreter() -> str:
    try:
        from importlib.metadata import version
        return version("quapy")
    except Exception:
        return "absent"


def replayability(proto: dict, entry: dict) -> tuple[bool, str]:
    """Can scripts/ladder.py replay this arm in-process, and if not, why not?

    A refusal here is not a limitation of the protocol — it is the arm's provenance: estimators
    registered at runtime under a second interpreter cannot be produced by an in-process call
    into the frozen runner under this one.
    """
    runner = entry.get("runner", FROZEN_RUNNER)
    if runner != FROZEN_RUNNER:
        return False, (
            f"arm {entry['name']} was run by {runner}, a runtime seam that registers\n"
            f"   " + ", ".join(entry.get("estimators_emitted", [])) + " on a quapy "
            f"{entry.get('quapy_version')} interpreter ({entry.get('interpreter')}).\n"
            f"   ladder golden calls {FROZEN_RUNNER}.run_single_unit in this process, which cannot\n"
            f"   emit those columns.  Regenerate this arm through its launcher instead:\n"
            f"   python scripts/protocol.py command --arm {entry['name']}"
        )
    want = entry.get("quapy_version")
    have = quapy_of_this_interpreter()
    if want and want != have:
        return False, (
            f"arm {entry['name']} was produced under quapy {want}; this interpreter has\n"
            f"   quapy {have}.  The tree and the posteriors are bit-comparable for most columns,\n"
            f"   but hdx/kdey are quapy code, so a mismatch is a different estimator.  Run under\n"
            f"   the interpreter the arm used: {entry.get('interpreter', '?')}"
        )
    emitted = set(entry.get("estimators_emitted", []))
    # Exactly runner_matrix.ESTIMATOR_CHOICES (:467) plus gini's sibling trees; anything else is
    # in an arm's rows but cannot be asked for — leaf_em_dynamic_pruning is commented out of the
    # choices list, ms/dys/edy are registered at runtime by a different module.
    requestable = {"leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx"}
    odd = sorted(emitted - requestable)
    if odd:
        return False, (
            f"arm {entry['name']} emits {', '.join(odd)}, which {FROZEN_RUNNER} cannot produce\n"
            f"   on this code state (runner_matrix.py:467 ESTIMATOR_CHOICES).  Those rows can be\n"
            f"   read and aggregated, not recomputed.  Nothing to replay here."
        )
    return True, ""


# --------------------------------------------------------------------------------------
# the conflict gate
# --------------------------------------------------------------------------------------
def conflicts(proto: dict, entry: dict, caller: dict) -> list[str]:
    """Caller flags that disagree with the arm's protocol.  Non-empty means: do not compute.

    Subset is allowed (replaying 2 of an arm's 3 trees computes the same rows); anything else
    is a different experiment.  Values are compared as strings after normalising numbers, so
    ``--val-fraction 0.4`` and ``0.40`` are the same request.
    """
    rec = resolved_recipe(proto, entry)
    out: list[str] = []

    def same(a, b) -> bool:
        return str(a) == str(b)

    def num(a) -> str:
        try:
            return f"{float(a):g}"
        except (TypeError, ValueError):
            return str(a)

    trees = caller.get("trees")
    if trees:
        arm_trees = list(rec.get("trees", []))
        extra = [t for t in trees if t not in arm_trees]
        if extra:
            out.append(
                f"--trees {' '.join(trees)}: this arm has no {' '.join(extra)}; "
                f"its trees are {' '.join(arm_trees)}"
            )
    ests = caller.get("estimators")
    if ests:
        emitted = list(entry.get("estimators_emitted", []))
        extra = [e for e in ests if e not in emitted]
        if extra:
            out.append(
                f"--estimators {' '.join(ests)}: this arm emitted none of {' '.join(extra)} "
                f"(its CSVs carry {', '.join(emitted) or 'nothing recorded'})"
            )
    vf = caller.get("val_fraction")
    if vf is not None and num(vf) != num(rec.get("val_fraction")):
        out.append(
            f"--val-fraction {vf}: this arm ran {float(rec.get('val_fraction')):.2f} "
            f"(the runner's own default is {float(proto['runner_defaults']['val_fraction']):.2f}; "
            f"the split changes, the design cells do not — which is why nothing downstream complains)"
        )
    mcs = caller.get("min_calibration_samples")
    if mcs:
        arm_mcs = [str(v) for v in rec.get("min_calibration_samples", [])]
        extra = [str(v) for v in mcs if str(v) not in arm_mcs]
        if extra:
            out.append(
                f"--min-calibration-samples {' '.join(map(str, mcs))}: this arm swept only "
                f"{' '.join(arm_mcs)}; {' '.join(extra)} rows do not exist in it"
            )
    qw = caller.get("qe_weighting")
    if qw and qw != rec.get("qe_weighting"):
        out.append(f"--qe-weighting {qw}: this arm ran --qe-weighting {rec.get('qe_weighting')}")
    qms = caller.get("qe_min_calibration_support")
    if qms is not None and int(qms) != int(rec.get("qe_min_calibration_support", 0)):
        out.append(
            f"--qe-min-calibration-support {qms}: this arm ran "
            f"{rec.get('qe_min_calibration_support')}"
        )
    ea = caller.get("em_alpha")
    if ea is not None and num(ea) != num(rec.get("em_alpha")):
        out.append(f"--em-alpha {ea}: this arm ran --em-alpha {num(rec.get('em_alpha'))}")
    if caller.get("kde_bandwidth_selection") and caller["kde_bandwidth_selection"] != (
        "bag_mae" if entry.get("kdey_bandwidth") == "selected_per_experiment" else "fixed"
    ):
        out.append(
            f"--kde-bandwidth-selection {caller['kde_bandwidth_selection']}: this arm's KDEy column is "
            f"{entry.get('kdey_bandwidth')}"
        )
    env_over = caller.get("env", {}) or {}
    arm_env_map = arm_env(proto, entry)
    for k, v in env_over.items():
        if k in arm_env_map and not same(v, arm_env_map[k]):
            out.append(f"{k}={v} in the environment: this arm ran {k}={arm_env_map[k]}")
    return out


# --------------------------------------------------------------------------------------
# printing
# --------------------------------------------------------------------------------------
def format_command(proto: dict, entry: dict, *, manifest: str | None = None,
                   one_unit: str | None = None, raw_out: str | None = None) -> str:
    """The exact command line, wrapped for a shell.  Copy-pasteable as it stands."""
    env = env_of(proto, entry)
    if not manifest:
        manifest = entry.get("manifest")
    runner = entry.get("runner", FROZEN_RUNNER)
    python = entry.get("interpreter", ".venv/bin/python")
    raw_out = raw_out or f"results/_scratch/protocol_replay/{entry['name']}"
    # A single cell: the runner takes a manifest FILE, not a unit, so the printed block makes
    # that file first and then runs — verbatim in bash, with no placeholder to fill in.
    warnings = []
    # Only meaningful when the printed line goes to the frozen runner: an arm run through an
    # adapter (scripts.run_quapy023_arms, scripts.run_quapy020_dys_binsel) produces its own
    # columns at that command, so there is nothing to warn about there.
    if runner == FROZEN_RUNNER:
        requestable = {"leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx"}
        not_here = sorted(set(entry.get("estimators_emitted", [])) - requestable)
        if not_here:
            warnings.append(
                "# NOTE: this arm's rows also carry " + ", ".join(not_here) + ", which "
                + FROZEN_RUNNER + " cannot be\n"
                "#       asked to produce on this code state (ESTIMATOR_CHOICES, runner_matrix.py:467)."
                "  The line\n#       below regenerates every other column of this arm and none of those.")
    if entry.get("recipe") == "runner_defaults":
        warnings.append(
            "# NOTE: recipe [runner_defaults] — this arm was run with NO recipe flags, which is\n"
            "#       why the line below carries none of the 60/40 flags.  Do not paste it at an\n"
            "#       arm whose recipe is [val40]; the split and the tree would both change.")
    lines: list[str] = []
    if one_unit:
        unit_manifest = f"{raw_out}/unit.manifest"
        lines.append(f"mkdir -p {shlex.quote(raw_out)} && "
                     f"printf '%s\\n' {shlex.quote(one_unit)} > {shlex.quote(unit_manifest)}")
        manifest_arg = unit_manifest
    else:
        manifest_arg = manifest or "<MANIFEST>"
    prefix = [f"{k}={shlex.quote(str(v))}" for k, v in sorted(env.items())]
    # One continuation per line, so a copy-paste runs and a diff of two arms' lines is readable.
    lines.append(
        " \\\n    ".join([
            f"LEAFEM_RAW_OUT={shlex.quote(raw_out)}",
            *prefix,
            f"{shlex.quote(python)} -m {runner}",
            f"--manifest {shlex.quote(manifest_arg)} --task-id 0 --n-tasks 1",
            " ".join(argv_of(proto, entry)),
            "--load-from-disk",
        ])
    )
    # Two separate statements, not one continuation: the first creates the file the second reads.
    return "\n".join(warnings + lines)


def format_show(proto: dict, entry: dict) -> str:
    rec = resolved_recipe(proto, entry)
    dflt = proto["runner_defaults"]
    emitted = list(entry.get("estimators_emitted", []))
    rows = []
    labels = {
        "trees": "trees",
        "min_calibration_samples": "min-calibration-samples",
        "val_fraction": "val-fraction",
        "qe_weighting": "qe-weighting",
        "qe_min_calibration_support": "qe-min-calibration-support",
        "em_alpha": "em-alpha",
        "kde_bandwidth": "kde-bandwidth",
    }
    for key, label in labels.items():
        if key not in rec:
            continue
        used = rec[key]
        default = dflt.get(key, "(none)")
        diff = "  <-- differs" if str(used) != str(default) else ""
        rows.append(f"  {label:<28} {str(used):<32} runner default: {default}{diff}")
    bw = entry.get("kdey_bandwidth", "(no KDEy column in this arm)")
    rows.append(f"  {'kdey bandwidth':<28} {bw}")
    if "ensemble_val_fraction" in dflt:
        rows.append(
            f"  {'(ensemble val-fraction)':<28} {dflt['ensemble_val_fraction']}  <-- no arm attests "
            f"this; it is runner_ensemble.py:602's default")
    env_lines = [f"  {k}={v}" for k, v in sorted(arm_env(proto, entry).items())] or \
                ["  (nothing beyond cluster/env.sh)"]
    out = [
        f"arm            {entry['name']}",
        f"recipe block   [{entry['recipe']}]   (the flags this arm ran; [runner_defaults] is "
        f"what an unflagged run would do)",
        f"registry       {entry.get('registry','?')}"
        + ("   (LEAFEM_INCLUDE_QUAPY=1)" if entry.get("registry") == "quapy" else ""),
        f"runner         {entry.get('runner', FROZEN_RUNNER)}",
        f"interpreter    {entry.get('interpreter', '.venv/bin/python')}   quapy {entry.get('quapy_version', '?')}"
        + ("   (this interpreter: quapy " + quapy_of_this_interpreter() + ")" if entry.get("quapy_version") else ""),
        f"manifest       {entry.get('manifest', '(not recorded)')}",
        f"estimators     emitted: {', '.join(emitted) or '(none recorded)'}",
        f"feeds shipped  {', '.join(entry.get('feeds_shipped_cells', [])) or '(nothing: not in the paper tables)'}",
        "used flags",
        *rows,
        "environment",
        *env_lines,
    ]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("Modes")[-1])
    ap.add_argument("--protocol", default=str(PROTOCOL_PATH),
                    help="path to protocol.toml (default: configs/protocol.toml)")
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("arms", help="every arm the protocol knows")
    for name in ("show", "argv", "env", "command"):
        s = sub.add_parser(name)
        s.add_argument("--arm", required=True)
        if name == "env":
            s.add_argument("--shell", action="store_true", help="prefix each line with 'export '")
        if name == "command":
            s.add_argument("--manifest", default=None, help="default: the manifest the arm ran")
            s.add_argument("--unit", default=None,
                           help="one design cell, dataset,seed,dt_idx,train_idx,test_idx")
            s.add_argument("--raw-out", default=None,
                           help="where the runner writes (default results/_scratch/protocol_replay/<arm>: "
                                "never results/raw/, which is read-only provenance)")
    c = sub.add_parser("check", help="exit 2 if caller flags conflict with the arm's recipe")
    c.add_argument("--arm", required=True)
    c.add_argument("--trees", nargs="*", default=None)
    c.add_argument("--estimators", nargs="*", default=None)
    c.add_argument("--val-fraction", type=float, default=None)
    c.add_argument("--min-calibration-samples", nargs="*", type=int, default=None)
    c.add_argument("--qe-weighting", default=None)
    c.add_argument("--qe-min-calibration-support", type=int, default=None)
    c.add_argument("--em-alpha", type=float, default=None)
    sub.add_parser("quapy", help="arm's quapy version vs this interpreter's")
    args = ap.parse_args(argv)

    proto = load(args.protocol)

    if args.mode == "arms":
        width = max(len(n) for n in arm_names(proto))
        for n in arm_names(proto):
            e = arm(proto, n)
            print(f"{n:<{width}}  quapy {e.get('quapy_version','?'):<6} "
                  f"{e.get('registry','?'):<7} emits {','.join(e.get('estimators_emitted',[])) or '?':<58} "
                  f"feeds {','.join(e.get('feeds_shipped_cells',[])) or '-'}")
        return 0

    if args.mode == "quapy":
        a = arm(proto, args.arm)
        print(f"arm  {a['name']}: quapy {a.get('quapy_version','?')}  "
              f"({a.get('interpreter','.venv/bin/python')})")
        print(f"here: quapy {quapy_of_this_interpreter()}  ({sys.executable})")
        return 0

    entry = arm(proto, args.arm)

    if args.mode == "show":
        print(format_show(proto, entry))
        return 0
    if args.mode == "argv":
        for tok in argv_of(proto, entry):
            print(tok)
        return 0
    if args.mode == "env":
        pre = "export " if args.shell else ""
        for k, v in sorted(arm_env(proto, entry).items()):
            print(f"{pre}{k}={v}")
        return 0
    if args.mode == "command":
        print(f"# arm {entry['name']}  ·  recipe [{entry['recipe']}]  ·  {Path(args.protocol)}")
        print("# thread pins are cluster/env.sh's job; add OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1")
        print(format_command(proto, entry, manifest=args.manifest, one_unit=args.unit,
                             raw_out=args.raw_out))
        return 0
    if args.mode == "check":
        caller = {k: getattr(args, k) for k in
                  ("trees", "estimators", "val_fraction", "min_calibration_samples",
                   "qe_weighting", "qe_min_calibration_support", "em_alpha")}
        bad = conflicts(proto, entry, caller)
        if bad:
            print("PROTOCOL CONFLICT for arm " + entry["name"] + ":", file=sys.stderr)
            for b in bad:
                print("   - " + b, file=sys.stderr)
            return 2
        return 0
    raise SystemExit(f"unhandled mode {args.mode}")   # pragma: no cover


if __name__ == "__main__":
    sys.exit(main())
