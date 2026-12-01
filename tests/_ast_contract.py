"""Shared AST helpers for the L0 "single source of truth" contract tests (plan §4 / §7.1).

Phase 1 copies the solvers and the metrics *twice*: once into ``leafem.solvers`` /
``leafem.metrics`` and once inline in each runner (``runner_matrix.py``,
``runner_ensemble.py``).  W1 (Phase 2) deletes the inline copies, so until then these
helpers prove the copies still compute the same thing.

Two comparison strengths are exposed, because the port is not byte-identical:

``dump_function(..., rename=..., strip_annotations=True, strip_docstring=True)``
    *normalised* comparison — identical **bodies**.  This is the hard contract: if a
    runner's arithmetic drifts from the shared implementation, this fails.

``dump_function(..., strip_annotations=False, strip_docstring=False)``
    *strict* comparison — only identifier renaming is applied.  Where this fails and the
    normalised one passes, the drift is cosmetic (type hints / docstrings); the tests
    pin the exact set of such functions instead of pretending it is empty.
"""

from __future__ import annotations

import ast
import copy
import difflib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / "src"

RUNNER_MATRIX = SRC_ROOT / "leafem" / "experiment" / "runner_matrix.py"
RUNNER_ENSEMBLE = SRC_ROOT / "leafem" / "experiment" / "runner_ensemble.py"
RUNNERS = {"runner_matrix": RUNNER_MATRIX, "runner_ensemble": RUNNER_ENSEMBLE}

#: Names the runners prefix with ``_`` (``_ae`` vs ``ae`` …).  Renaming is the only
#: textual difference the contract tolerates unconditionally.
RUNNER_PRIVATE_NAMES = {
    "_calc_eps",
    "_smooth_probs",
    "_ae",
    "_kld",
    "_nkld",
    "_rae",
    "_evaluate",
}


class _Normalizer(ast.NodeTransformer):
    """Rename ``_x`` -> ``x`` and (optionally) drop annotations / docstrings."""

    def __init__(self, rename, strip_annotations, strip_docstring):
        self.rename = set(rename)
        self.strip_annotations = strip_annotations
        self.strip_docstring = strip_docstring

    def visit_FunctionDef(self, node):  # noqa: N802 (ast API name)
        if node.name in self.rename:
            node.name = node.name.lstrip("_")
        if self.strip_annotations:
            node.returns = None
            for a in (list(node.args.args) + list(node.args.kwonlyargs)
                      + list(node.args.posonlyargs)):
                a.annotation = None
            for a in (node.args.vararg, node.args.kwarg):
                if a is not None:
                    a.annotation = None
        if self.strip_docstring and _is_docstring(node):
            node.body = node.body[1:] or [ast.Pass()]
        self.generic_visit(node)
        return node

    def visit_Name(self, node):  # noqa: N802
        if node.id in self.rename:
            node.id = node.id.lstrip("_")
        return node

    def visit_arg(self, node):  # noqa: N802
        if node.arg in self.rename:
            node.arg = node.arg.lstrip("_")
        return node


def _is_docstring(node):
    return (
        bool(node.body)
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    )


def function_node(path, name):
    """Return the ``ast.FunctionDef`` called *name* in the file at *path*."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"no FunctionDef named {name!r} in {path}")


def dump_function(path, name, rename=RUNNER_PRIVATE_NAMES,
                  strip_annotations=True, strip_docstring=True):
    node = copy.deepcopy(function_node(path, name))
    node = _Normalizer(rename, strip_annotations, strip_docstring).visit(node)
    return ast.dump(node)


def short_diff(a_dump, b_dump, n=14):
    """A short unified diff of two ``ast.dump`` strings, for assertion messages."""
    lines = list(
        difflib.unified_diff(
            a_dump.replace("), ", "),\n").splitlines(),
            b_dump.replace("), ", "),\n").splitlines(),
            fromfile="shared",
            tofile="runner",
            n=1,
            lineterm="",
        )
    )
    return "\n".join(lines[:n])
