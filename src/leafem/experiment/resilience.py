"""W1 seams inside the ported runner: P1-03 (one unit's exception discards a whole task),
P1-02 (a cancel discards every completed unit), E-05/E-06 (a run that does not record its own
shape), and M-01 (flags that silently do nothing).

Both issues come from the same three lines of the runner: accumulate ``all_rows``, write one CSV
after the loop.  The consequences were measured in Phase 1 — upstream's own ``raw_*`` directories
contain tasks that wrote nothing while their array-mates wrote thousands of rows, and a single
``synthetic_draw`` overflow on unit 400 of 400 loses 400 units of CPU (errata P1-02, P1-03, D-02).

With the switches off (the default, and what ``paper-frozen`` means) :func:`guard_unit` returns
the function it was handed and :func:`begin_task` does nothing: upstream semantics, including
upstream's failure mode.  With them on:

``P1-03`` — a unit that raises is recorded and skipped.  The failure goes to stderr *and* to a
sidecar, because a warning nobody reads is a warning that didn't happen (see S-01 for how that
played out with the EM warning).

``P1-02`` — completed rows are appended to ``<task>.partial`` as they finish, and the file is
removed when the task completes normally and writes its own canonical CSV.  Two deliberate
details:

* the name does **not** end in ``.csv``, so the aggregation glob (``analysis.py`` reads ``*.csv``)
  cannot silently ingest a truncated task.  A partial task is evidence, not an input; promoting
  it is a human decision, which is the friction we want here.
* the flush is append-only and driven by completed units, not by wall-clock, so a SIGKILL (no
  handler runs) still loses at most ``flush_every`` units rather than the whole task.

Neither fix changes a single published number: rows that a frozen run produced are the rows a
fixed run produces, and rows a frozen run *lost* are additions, not edits.  That is why both are
``numbers_change=False`` in :mod:`leafem.fixes` even though a re-run of a partially-failed array
will contain more rows.
"""

from __future__ import annotations

import atexit
import os
import signal
import sys
import threading
import time
from pathlib import Path

FLUSH_UNITS_ENV = "LEAFEM_FLUSH_UNITS"
PARTIAL_SUFFIX = ".partial"          # deliberately not ".csv" — see module docstring


def _fixes():
    from leafem import fixes
    return fixes


class TaskSink:
    """Rows of one task, flushed as they arrive, with the failures alongside."""

    def __init__(self, task_id, out_dir: str | Path, flush_every: int | None = None):
        self.task_id = task_id
        self.out_dir = Path(out_dir)
        self.flush_every = flush_every or int(os.environ.get(FLUSH_UNITS_ENV, "25"))
        self.started_utc = time.strftime("%Y-%m-%d_%H-%M-%S")
        self.partial_path = (self.out_dir / f"tree_matrix_task_{task_id}_{self.started_utc}"
                             f"_pid_{os.getpid()}{PARTIAL_SUFFIX}")
        self._lock = threading.Lock()
        self._written = 0
        self._rows: list[dict] = []
        self.failures: list[dict] = []
        self._fh = None

    # -- writing ---------------------------------------------------------------------
    def _open(self):
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._fh = self.partial_path.open("w", encoding="utf-8")

    def flush(self):
        """Append whatever has not been written yet.  Cheap, and safe to call any number of times."""
        with self._lock:
            if self._written >= len(self._rows):
                return
            import pandas as pd

            if self._fh is None:
                self._open()
            new = self._rows[self._written:]
            pd.DataFrame(new).to_csv(self._fh, index=False, header=not self.partial_path.exists()
                                     or self._fh.tell() == 0)
            self._fh.flush()
            os.fsync(self._fh.fileno())
            self._written = len(self._rows)

    def finish(self, keep_partial: bool = False):
        """Task ended: close, and drop the partial file (the canonical CSV is the record)."""
        with self._lock:
            if self._fh is not None:
                self._fh.close()
                self._fh = None
        if self.failures:
            self._write_failures()
        if not keep_partial and self.partial_path.exists() and not self.failures:
            self.partial_path.unlink()
        elif self.failures:
            # Keep it: a task that lost units is not the same artefact as one that did not.
            print(f"[resilience] partial task file kept: {self.partial_path}", file=sys.stderr)

    def _write_failures(self):
        import json

        path = self.partial_path.with_name(self.partial_path.name + ".failures.json")
        path.write_text(json.dumps({"task_id": self.task_id, "failures": self.failures},
                                   indent=2) + "\n", encoding="utf-8")
        print(f"[resilience] {len(self.failures)} unit(s) failed; wrote {path}", file=sys.stderr)

    # -- accumulation ----------------------------------------------------------------
    def add(self, rows):
        with self._lock:
            self._rows.extend(rows)
            due = len(self._rows) and (len(self._rows) // self.flush_every) > \
                  (self._written // self.flush_every)
        if due:
            self.flush()

    def fail(self, unit, exc):
        import traceback

        with self._lock:
            self.failures.append({
                "unit": [str(u) for u in unit],
                "error": type(exc).__name__,
                "message": str(exc)[:400],
                "rows_so_far": len(self._rows),
            })
        print(f"[resilience] unit {unit} raised {type(exc).__name__}: {exc}\n"
              + "".join(traceback.format_exception(exc)[-3:]), file=sys.stderr)


_SINK: TaskSink | None = None
_PREV_SIGTERM = None


def begin_task(task_id, out_dir: str | Path | None = None) -> TaskSink | None:
    """Start recording a task.  No-op unless a W1 fix is switched on."""
    global _SINK, _PREV_SIGTERM
    fixes = _fixes()
    if not (fixes.enabled("P1-02") or fixes.enabled("P1-03")):
        return None
    _SINK = TaskSink(task_id, out_dir or os.environ.get("LEAFEM_RAW_RESULT_FILES_PATH", "results/raw"))
    if fixes.enabled("P1-02"):
        _install_sigterm()
        atexit.register(_SINK.finish)
    return _SINK


def finish_task() -> None:
    if _SINK is not None:
        _SINK.finish()


def current_sink() -> TaskSink | None:
    return _SINK


def _install_sigterm() -> None:
    global _PREV_SIGTERM
    if _PREV_SIGTERM is not None:                     # already installed
        return

    def _on_sigterm(signum, frame):
        try:
            if _SINK is not None:
                _SINK.flush()
                _SINK.finish(keep_partial=True)
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)   # let SLURM kill us as usual
            os.kill(os.getpid(), signal.SIGTERM)

    _PREV_SIGTERM = signal.signal(signal.SIGTERM, _on_sigterm)


def guard_unit(fn):
    """Wrap ``run_single_unit``.  Identity when neither fix is enabled — that is the important
    property: with the switches off this must not change what a raise does, because the paper's
    surviving tasks are exactly the ones that did not raise."""
    fixes = _fixes()
    if not (fixes.enabled("P1-03") or fixes.enabled("P1-02")):
        return fn
    isolate = fixes.enabled("P1-03")
    record = fixes.enabled("P1-02")

    def wrapper(*args, **kwargs):
        unit = (kwargs.get("dta_name"), kwargs.get("seed"), kwargs.get("dt_ratio"),
                kwargs.get("train_distr"), kwargs.get("test_distr"))
        try:
            rows = fn(*args, **kwargs)
        except Exception as exc:                       # noqa: BLE001 — by design, see P1-03
            if not isolate:
                raise
            if _SINK is not None:
                _SINK.fail(unit, exc)
            return []
        if record and _SINK is not None:
            _SINK.add(rows)
        return rows

    wrapper.__name__ = getattr(fn, "__name__", "guarded_unit")
    wrapper.__doc__ = fn.__doc__
    wrapper.__wrapped__ = fn
    return wrapper


def write_provenance(out_path: str | Path, argv: list[str]) -> None:
    """E-05 / E-06 seam inside the runner: record what the CSV alone cannot say.

    Off by default so a `paper-frozen` run produces exactly the files a frozen run produced —
    the file *set* is part of the behaviour being frozen.  When on, it writes one
    ``run_manifest.json`` next to the results: git sha, env hash, the fix selection, the BLAS
    thread count (E-05) and whether this task's slice of the SLURM array was well-formed
    (E-06/P0-01).
    """
    fixes = _fixes()
    if not (fixes.enabled("E-05") or fixes.enabled("E-06")):
        return
    from leafem import provenance

    try:
        provenance.run_manifest(Path(out_path).parent, runner="run_tree_matrix", argv=argv)
    except OSError as exc:                              # provenance must never fail a run
        print(f"[resilience] could not write run_manifest.json: {exc}", file=sys.stderr)


# argparse defaults of the two inert HDX controls, from the runner's own parser.
HDX_BINS_DEFAULT = 300
HDX_GRID_SIZE_DEFAULT = 1001


def reject_inert_args(args) -> None:
    """M-01: `--hdx-bins` / `--hdx-grid-size` are threaded through six call layers and read by nothing.

    They belonged to `_FittedHDXEstimator`, a Platt-calibrated histogram HDX that the matrix
    runner never constructs — the row named `hdx` is quapy's `HDy` (M-06/A-06).  Deleting the
    class is safe; deleting the *flags* would break any caller that passes them, so the seam
    keeps accepting them and, with M-01 on, refuses a run that **sets them to a non-default
    value** — the case where someone believes they configured something.

    Frozen default: silent, exactly as upstream, because a paper-frozen invocation passes them.
    """
    if not _fixes().enabled("M-01"):
        return
    inert = []
    if getattr(args, "hdx_bins", HDX_BINS_DEFAULT) != HDX_BINS_DEFAULT:
        inert.append(f"--hdx-bins={args.hdx_bins}")
    if getattr(args, "hdx_grid_size", HDX_GRID_SIZE_DEFAULT) != HDX_GRID_SIZE_DEFAULT:
        inert.append(f"--hdx-grid-size={args.hdx_grid_size}")
    if inert:
        raise SystemExit(
            f"{' '.join(inert)}: no effect in this runner.  The 'hdx' row is quapy HDy; the "
            f"Platt/histogram estimator these flags fed has no caller (errata M-01/M-06).  The "
            f"ensemble runner does have a live implementation (A-06), so if you meant to move an "
            f"HDX number, that is where they apply."
        )
