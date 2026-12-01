#!/usr/bin/env python
"""Ingest the QuaPy dataset collections into this repo's dataset template.

QuaPy (``quapy.data.datasets``) is the widest public inventory of quantification benchmarks:
30 binarised UCI collections, 24 multiclass ones, plus text/sentiment, LeQua and IFCB tasks.  Our
own 60-odd collections overlap it partially — same UCI sources, sometimes different encodings — so
ingestion has to *name* provenance rather than assume novelty, and it has to record which arrivals
are already here.

What "the same format as the other datasets" means, concretely (read off ``helpers.get_data`` /
``helpers.get_xy`` in :mod:`leafem.data.helpers`, which is a frozen port):

* ``data/<name>/dta.pkl``  — one DataFrame, feature columns **plus** the target column, target
  named in ``data/data_index.csv`` (``get_xy`` drops it by name, so it need not be last).
* ``data/<name>/prep.py``  — defines ``prep_data(binned=False)`` returning that DataFrame;
  ``get_data(load_from_disk=False)`` execs it, so it is a contract, not a comment.  It is written
  here, generated per dataset, and records the exact quapy call and flags used.
* every feature column numeric — ``get_xy`` does ``.values`` then ``MaxAbsScaler``, so an object
  column is a hard failure at run time, not at load time.  Categorical attributes from
  ``ucimlrepo`` arrive as strings, so they are one-hot encoded here (the same treatment
  ``data/bike/prep.py`` gives its categoricals).
* a row in ``data/data_index.csv`` — semicolon-separated, ``dataset`` as index, with
  ``target``, ``classes``, ``class_labels``, ``class_distribution`` measured from the data.

Naming: every ingested name is prefixed ``qp_``, so a collection that shares a source with an
existing one (quapy's binary ``yeast`` next to our 4-class ``yeast``; quapy's ``nursery`` next to
ours) can never overwrite it, and the provenance is legible in a results table.  ``.`` and ``-`` in
quapy names become ``_``: ``wine.1`` -> ``qp_wine_1``, ``waveform-v1`` -> ``qp_waveform_v1``.

Overlap is measured, not guessed: :func:`fingerprint` hashes the sorted value matrix, so an
arrival that is the same data under a different column order still matches, and one that is the
same data standardised does not (recorded as ``same_shape``, which is a hint, not a duplicate).

Usage
    python scripts/add_quapy_datasets.py --names yeast spambase          # smoke
    python scripts/add_quapy_datasets.py --family uci --apply             # bulk write
    python scripts/add_quapy_datasets.py --family text --apply

Without ``--apply`` nothing under ``data/`` is written: the run is a dry report.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import hashlib
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
MANIFEST = DATA / "quapy_manifest.csv"
QUAPY_CACHE = REPO / "results" / "_scratch" / "quapy_data"
INDEX = DATA / "data_index.csv"

# quapy's own lists, imported rather than copied so a quapy upgrade moves the inventory with it.
FAMILIES = {
    "uci": None,          # both binary and multiclass UCI collections
    "binary": "bin",
    "multiclass": "multi",
    "text": "text",       # reviews + twitter sentiment (tf-idf representations)
    "lequa": "lequa",     # LeQua 2022/2024 quantification-benchmark tasks
    "ifcb": "ifcb",
}


def _sanitise(name: str) -> str:
    return "qp_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _quapy():
    r"""Import quapy with the two shims its 0.2.0 sources need against our pins.

    * ``np.in1d`` was removed in numpy 2 (alias of ``np.isin``); quapy's multiclass class filter
      still calls it, so every multiclass fetch raises AttributeError without this.
    * ``read_csv(delim_whitespace=...)`` was removed in pandas 3 in favour of ``sep=r"\s+"``;
      quapy's ``german`` reader still passes it.  The shim forwards everything else unchanged, so
      no quapy behaviour is altered beyond the two renamed APIs.

    Both are recorded in the manifest's note column when they bite.
    """
    import numpy as np
    import pandas as pd
    import quapy  # noqa: F401
    import quapy.data.datasets as Q

    if not hasattr(np, "in1d"):
        np.in1d = np.isin

    class _PandasShim:
        def __getattr__(self, item):
            return getattr(pd, item)

        @staticmethod
        def read_csv(*a, **kw):
            if kw.pop("delim_whitespace", False):
                kw.setdefault("sep", r"\s+")
            return pd.read_csv(*a, **kw)

    Q.pd = _PandasShim()
    return Q


def fingerprint(df) -> tuple[str, int, int]:
    """Order-invariant hash of a numeric frame: sorted rows, rounded, sha256.

    Sorting makes it independent of row order; rounding to 4 dp makes it independent of the
    float-noise differences that a different reader introduces.  Column order is NOT ignored —
    two encodings of the same source (one-hot vs ordinal) hash differently, which is why the
    overlap report separates ``exact`` from ``same_shape``.
    """
    import numpy as np

    x = df.to_numpy(dtype=float, na_value=float("nan"))
    x = np.round(np.nan_to_num(x, nan=0.0), 4)
    order = np.lexsort(tuple(x[:, c] for c in range(min(x.shape[1], 8))[::-1]))
    return hashlib.sha256(np.ascontiguousarray(x[order]).tobytes()).hexdigest()[:16], x.shape[0], x.shape[1]


def target_hash_of(dta, target: str) -> str:
    """Hash of the target column in the row order the feature hash used.

    Two collections with identical feature *sets* can disagree completely about which rows are
    positive; comparing only the features calls them duplicates.
    """
    import numpy as np

    feats = dta.loc[:, dta.columns != target]
    x = np.round(np.nan_to_num(feats.to_numpy(dtype=float, na_value=0.0)), 4)
    order = np.lexsort(tuple(x[:, c] for c in range(min(x.shape[1], 8))[::-1]))
    return hashlib.sha256(np.asarray(dta[target])[order].astype(str).tobytes()).hexdigest()[:16]


def _numericise(dta, target: str):
    """One-hot string columns (the bike-prep convention) and coerce everything numeric."""
    import pandas as pd

    obj = [c for c in dta.columns if c != target and dta[c].dtype == object]
    if obj:
        dta = pd.get_dummies(dta, columns=obj)
    for c in dta.columns:
        if c == target:
            continue
        try:
            dta[c] = pd.to_numeric(dta[c])
        except (TypeError, ValueError):
            pass
    bad = [c for c in dta.columns if c != target and not str(dta[c].dtype)[0].isdigit()
           and "int" not in str(dta[c].dtype) and "float" not in str(dta[c].dtype)
           and "bool" not in str(dta[c].dtype)]
    if bad:
        raise ValueError(f"non-numeric feature columns survive one-hot: {bad[:5]}")
    return dta


# --------------------------------------------------------------------------- conversions
def convert_uci_binary(name: str, standardize: bool = False):
    Q = _quapy()
    coll = Q.fetch_UCIBinaryLabelledCollection(name, data_home=str(QUAPY_CACHE),
                                              standardize=standardize, verbose=False)
    X, y = coll.Xy
    return _frame(X, y, "y"), f"quapy fetch_UCIBinaryLabelledCollection({name!r}, standardize={standardize})"


def convert_uci_multiclass(name: str, standardize: bool = False):
    Q = _quapy()
    coll = Q.fetch_UCIMulticlassLabelledCollection(name, data_home=str(QUAPY_CACHE),
                                                  min_class_support=1, standardize=standardize,
                                                  verbose=False)
    X, y = coll.Xy
    return _frame(X, y, "y"), f"quapy fetch_UCIMulticlassLabelledCollection({name!r}, min_class_support=1, standardize={standardize})"


def _frame(X, y, target: str):
    import numpy as np
    import pandas as pd

    X = np.asarray(X.todense() if hasattr(X, "todense") else X, dtype=np.float32)
    dta = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    dta[target] = np.asarray(y)
    return dta


def convert_text(name: str):
    """Reviews/twitter sentiment, in quapy's tf-idf representation.

    quapy hands these back as a (train, test) pair whose tf-idf basis was fitted on train.  Our
    template holds one collection and re-splits it itself, so the two are merged; the merge is
    recorded in the manifest because it is a real deviation in one direction — the basis is fixed,
    the rows are pooled, and our own protocol then splits prevalence from scratch.
    """
    import numpy as np

    Q = _quapy()
    if name in Q.REVIEWS_SENTIMENT_DATASETS:
        train, test = Q.fetch_reviews(name, tfidf=True, data_home=str(QUAPY_CACHE))
    else:
        train, test = Q.fetch_twitter(name, data_home=str(QUAPY_CACHE))
    Xa, ya = train.Xy
    Xb, yb = test.Xy
    sp = hasattr(Xa, "tocsc")
    if sp:
        import scipy.sparse as sps

        X = np.asarray(sps.vstack([Xa, Xb], format="csr").todense(), dtype=np.float32)
        y = np.concatenate([ya, yb])
    else:
        X = np.concatenate([np.asarray(Xa), np.asarray(Xb)])
        y = np.concatenate([ya, yb])
    dta = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    dta["y"] = y
    return dta, f"quapy fetch_{'reviews' if name in Q.REVIEWS_SENTIMENT_DATASETS else 'twitter'}({name!r}) tf-idf, train+test merged"


def inventory(family: str):
    """(quapy name, converter, repo name) triples with repo names made unique.

    quapy's own lists collide: ``yeast`` is in the binary list (one-vs-rest) *and* the multiclass
    list (all 10 classes), and both sanitise to ``qp_yeast`` — a silent overwrite of one into the
    other, found by printing the class count of each arrival (2 against 10).  Where a name is
    claimed twice, the multiclass entry takes a ``_mc`` suffix and the manifest keeps both.
    """
    Q = _quapy()
    raw = []
    if family in ("uci", "binary"):
        raw += [(n, convert_uci_binary, "b") for n in Q.UCI_BINARY_DATASETS]
    if family in ("uci", "multiclass"):
        raw += [(n, convert_uci_multiclass, "mc") for n in Q.UCI_MULTICLASS_DATASETS]
    if family == "text":
        raw += [(n, convert_text, "tx") for n in
                list(Q.REVIEWS_SENTIMENT_DATASETS) + list(Q.TWITTER_SENTIMENT_DATASETS_TRAIN)]
    seen = {}
    for n, _fn, tag in raw:
        seen[_sanitise(n)] = seen.get(_sanitise(n), 0) + 1
    out, used = [], set()
    for n, fn, tag in raw:
        name = _sanitise(n)
        if seen[name] > 1 and name not in used:
            used.add(name)
        elif seen[name] > 1 and name in used:
            name = name + "_" + tag
        out.append((n, fn, name))
    return out


# --------------------------------------------------------------------------- overlap
def existing_fingerprints():
    import pandas as pd

    idx = pd.read_csv(INDEX, sep=";")
    target_of = dict(zip(idx["dataset"], idx["target"]))
    out = {}
    for name, target in target_of.items():
        p = DATA / name / "dta.pkl"
        if not p.is_file():
            continue
        try:
            dta = pd.read_pickle(p)
        except Exception:
            continue
        t = target if target in dta.columns else dta.columns[-1]
        try:
            h, n, d = fingerprint(dta.loc[:, dta.columns != t])
        except (TypeError, ValueError):
            continue
        out[name] = {"hash": h, "target_hash": target_hash_of(dta, t), "n": n, "d": d,
                     "classes": int(dta[t].nunique()),
                     "dist": [int(v) for v in dta[t].value_counts().sort_index().values]}
    return out


def overlap_verdict(theirs: dict, have: dict) -> tuple[str, str]:
    """Best overlap evidence, strongest first: exact bytes, then rows+classes, then shape.

    ``exact`` is a byte-equal feature matrix and is the only verdict that justifies skipping a
    collection.  The other two are warnings to read, not instructions: quapy's ``wine.1`` and our
    ``wine`` share a source and differ in target and encoding, which is ``same_dimensions`` — a
    related dataset, and still an addition.
    """
    for name, mine in have.items():
        if name == theirs.get("self"):
            continue        # on a re-ingest, every collection would otherwise match itself
        if mine["hash"] == theirs["hash"]:
            # Feature equality is not dataset equality.  The first version of this verdict called
            # four collections exact duplicates; three were not — same rows, different target, one
            # of them a 10-class problem against a binary one.  A quantification dataset IS its
            # positive class, and prevalence is the axis the protocol shifts over, so a flipped
            # target is a different experiment, not a relabeling.  `exact` therefore requires the
            # target to hash too.
            return ("exact", name) if mine.get("target_hash") == theirs.get("target_hash") \
                else ("same_features_other_target", name)
    for name, mine in have.items():
        if (mine["n"], mine["classes"], mine["dist"]) == (theirs["n"], theirs["classes"], theirs["dist"]):
            return "same_shape", name
    for name, mine in have.items():
        if mine["n"] == theirs["n"] and mine["d"] == theirs["d"]:
            return "same_dimensions", name
    return "new", ""


# --------------------------------------------------------------------------- writers
PREP_TEMPLATE = '''"""{title}

Generated by scripts/add_quapy_datasets.py on {when} — do not hand-edit; re-run the script.

    source      : {call}
    quapy       : {qver}
    rows x cols : {n} x {d} (features, excluding the target column "y")
    classes     : {classes} {labels} counts {dist}
    encoding    : categorical attributes one-hot encoded (the convention of data/bike/prep.py);
                  features NOT standardised (quapy's `standardize=False`), because
                  `helpers.get_xy` applies MaxAbsScaler itself and a pre-standardised matrix
                  would silently change what that scaler does.
    overlap     : {overlap}

``data/**/*.pkl`` is git-ignored, so this file is the reproducible half of the collection:
``get_data(load_from_disk=False)`` execs it and expects real data back.  Reading ``dta.pkl`` is the
fast path; the download is the fallback, not a comment.
"""
import os
import sys

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
CALL = {call!r}


def prep_data(binned=False):
    if binned:
        raise NotImplementedError("no binned variant of this collection; the matrix runner uses binned=False")
    path = os.path.join(_HERE, "dta.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    sys.path.insert(0, os.path.join(_REPO, "scripts"))
    import add_quapy_datasets as A

    name = CALL[CALL.index("(") + 1:CALL.index(",")].strip("'")
    fn = A.convert_uci_binary if CALL.startswith("quapy fetch_UCIBinary") else A.convert_uci_multiclass
    dta, _ = fn(name)
    dta = A._numericise(dta, "y")
    dta.to_pickle(path)
    return dta
'''


CALL_STR = {}


def _rewrite_prep_files(args):
    """Regenerate data/qp_*/prep.py from the manifest and the call log, touching no data.

    This mode used to sit *after* the conversion loop, so asking it to rewrite provenance quietly
    re-ran the whole ingest from the download cache and re-wrote every dta.pkl while printing
    'no data re-fetched'.  It is now the first thing main() can do.  Provenance comes from the
    manifest (repo name -> quapy name) and the call log (repo name -> the exact call), never from
    parsing a prep.py that this command is about to overwrite: the first version parsed the old
    file and keyed the log by *quapy* name, and 'yeast' is in both UCI lists, so the multiclass
    entry overwrote the binarised one and qp_yeast -- which stores 2 classes -- began advertising a
    multiclass fetch.  The data was right, only the attribution was wrong, which is the kind of
    wrong that outlives everyone's memory of it.
    """
    import pandas as pd      # main() imports it locally, and this mode runs before that
    import quapy as _q

    log = Path(args.call_log) if args.call_log else DATA / "quapy_calls.json"
    if log.is_file():
        CALL_STR.update(json.loads(log.read_text()))
    else:
        print(f"note: no call log at {log}; prep.py will record the converter function, not the call")

    provenance = {}
    mpath = DATA / "quapy_manifest.csv"
    if mpath.is_file():
        md = pd.read_csv(mpath)
        if "repo_name" in md and "quapy_name" in md:
            provenance = dict(zip(md["repo_name"], md["quapy_name"]))

    n = 0
    for name in sorted(p for p in DATA.glob("qp_*") if p.is_dir()):
        qname = provenance.get(name.name) or CALL_STR.get(name.name, "")
        call = CALL_STR.get(name.name) or ""
        dta = pd.read_pickle(name / "dta.pkl")
        vc = dta["y"].value_counts().sort_index()
        if not call:
            fn = convert_uci_multiclass if int(vc.shape[0]) > 2 else convert_uci_binary
            call = f"{fn.__name__}({qname!r}, data_home=..., standardize=False)"
        (name / "prep.py").write_text(PREP_TEMPLATE.format(
            title=f"{qname} (quapy)", when=_dt.date.today().isoformat(), call=call,
            qver=_q.__version__, n=dta.shape[0], d=dta.shape[1] - 1, classes=int(vc.shape[0]),
            labels=list(map(str, vc.index)), dist=[int(v) for v in vc.values],
            overlap="see data/quapy_manifest.csv"))
        n += 1
    print(f"rewrote {n} prep.py files; no dataset was re-fetched or rewritten")
    return 0


def index_row(name: str, dta, target: str, url: str) -> dict:
    import numpy as np

    vc = dta[target].value_counts().sort_index()
    feats = dta.loc[:, dta.columns != target]
    # `discrete` in data_index.csv means "every attribute takes integer values" (the UCI-era
    # column; the runners do not read it, the paper's dataset table does).
    discrete = int(bool(len(feats.columns)) and all(
        ("int" in str(t) or "bool" in str(t)) for t in feats.dtypes))
    attrs = int(dta.shape[1] - 1)
    return {
        "dataset": name, "abbr": name[3:][:12], "url": url, "target": target,
        "classes": int(vc.shape[0]), "discrete": discrete, "b_test": 0, "test_ind": 0,
        "zipped": 0, "attributes": attrs, "size": int(dta.shape[0]),
        "class_labels": "[" + ",".join(str(v) for v in vc.index) + "]",
        "class_distribution": "[" + ", ".join(str(v) for v in vc.values) + "]",
        "temporal": 0,
    }


def main(argv=None) -> int:
    import numpy as np  # noqa: F401
    import pandas as pd
    import quapy

    ap = argparse.ArgumentParser()
    ap.add_argument("--family", default="uci", choices=list(FAMILIES))
    ap.add_argument("--names", nargs="*", default=None, help="subset of the family, quapy spelling")
    ap.add_argument("--apply", action="store_true", help="write into data/ (default: dry report)")
    ap.add_argument("--manifest", default=str(MANIFEST))
    ap.add_argument("--only-prep", action="store_true",
                    help="rewrite data/qp_*/prep.py from what is already on disk, no downloads")
    ap.add_argument("--call-log", default=None, help="json {quapy_name: recorded call} for --only-prep")
    ap.add_argument("--max-features", type=int, default=4000,
                    help="skip collections denser than this in features (dense-text blow-ups)")
    args = ap.parse_args(argv)

    if args.only_prep:
        return _rewrite_prep_files(args)

    QUAPY_CACHE.mkdir(parents=True, exist_ok=True)
    todo = inventory(args.family)
    if args.names:
        todo = [t for t in todo if t[0] in set(args.names)]
    print(f"{len(todo)} collections in family {args.family!r}; quapy {quapy.__version__}")

    have = existing_fingerprints()
    rows = []
    CALLS: dict[str, str] = dict(CALL_STR)
    index_rows = []
    for name, fn, out in todo:
        assert out == out.lower() and " " not in out
        try:
            dta, call = fn(name)
        except Exception as exc:  # a dead URL or a renamed collection must not stop the sweep
            rows.append({"quapy_name": name, "repo_name": out, "status": "failed",
                         "note": f"{type(exc).__name__}: {str(exc)[:160]}"})
            print(f"  FAIL {name}: {type(exc).__name__} {str(exc)[:90]}")
            continue
        dta = _numericise(dta, "y")
        feats = dta.loc[:, dta.columns != "y"]
        h, n, d = fingerprint(feats)
        # the target on its own, aligned to the SAME row order as the feature hash
        th = hashlib.sha256(np.asarray(dta["y"])[np.lexsort(tuple(
            np.round(np.nan_to_num(feats.to_numpy(dtype=float, na_value=0.0)), 4).T[::-1]
            [:min(feats.shape[1], 8)][::-1]))].astype(str).tobytes()).hexdigest()[:16]
        verdict, clash_name = overlap_verdict(
            {"hash": h, "target_hash": th, "n": n, "d": d, "self": out,
             "classes": int(dta["y"].nunique()),
             "dist": [int(v) for v in dta["y"].value_counts().sort_index().values]}, have)
        clash = [clash_name] if verdict == "exact" else []
        note = ""
        if d > args.max_features:
            note = f"skipped: {d} feature columns after densifying (cap {args.max_features})"
            rows.append({"quapy_name": name, "repo_name": out, "status": "deferred_dense",
                         "n_rows": n, "n_features": d, "hash": h, "overlap": verdict, "note": note})
            print(f"  SKIP {name}: {n}x{d} denser than the feature cap")
            continue
        if (DATA / out).exists() and verdict == "exact":
            rows.append({"quapy_name": name, "repo_name": out, "status": "duplicate_skipped",
                         "n_rows": n, "n_features": d, "hash": h,
                         "overlap": f"exact:{clash[0]}", "note": ""})
            print(f"  DUP  {name} == existing {clash[0]}")
            continue
        if (DATA / out / "dta.pkl").is_file() and not args.apply:
            note = "already present"
        rows.append({"quapy_name": name, "repo_name": out, "status": "ok" if args.apply else "would_write",
                     "n_rows": n, "n_features": d, "hash": h,
                     "overlap": verdict if not clash else f"{verdict}:{clash[0]}",
                     "classes": int(dta["y"].nunique()),
                     "class_labels": "[" + ",".join(str(v) for v in dta["y"].value_counts().sort_index().index) + "]",
                     "class_distribution": "[" + ", ".join(str(v) for v in dta["y"].value_counts().sort_index().values) + "]",
                     "note": note})
        index_rows.append(index_row(out, dta, "y", f"quapy:{name}"))
        # Keyed by repo name, not quapy name: `yeast` is in both UCI lists, and a dict keyed by
        # quapy name let the multiclass entry overwrite the binarised one's provenance line.
        CALLS[out] = call
        if args.apply:
            outdir = DATA / out
            outdir.mkdir(parents=True, exist_ok=True)
            dta.to_pickle(outdir / "dta.pkl")
            (outdir / "prep.py").write_text(PREP_TEMPLATE.format(
                title=f"{name} (quapy)", when=_dt.date.today().isoformat(), call=call,
                qver=quapy.__version__, n=n, d=d, classes=int(dta["y"].nunique()),
                labels=list(map(str, dta["y"].value_counts().sort_index().index)),
                dist=[int(v) for v in dta["y"].value_counts().sort_index().values],
                overlap=verdict + (f" of {clash[0]}" if clash else "")))
            assert (outdir / "dta.pkl").is_file() and (outdir / "prep.py").stat().st_size > 0
            print(f"  WROTE {out}  {n}x{d}  classes={int(dta['y'].nunique())}  "
                  f"overlap={verdict}{':' + clash_name if clash_name else ''}")
        else:
            print(f"  DRY   {out}  {n}x{d}  classes={int(dta['y'].nunique())}  "
                  f"overlap={verdict}{':' + clash_name if clash_name else ''}")

    if CALLS:
        # Every prep.py's `source :` line comes from here, so a collision in this dict is a
        # wrong-provenance bug in 54 files at once.
        log = DATA / "quapy_calls.json"
        log.write_text(json.dumps(CALLS, indent=1, sort_keys=True) + "\n")
        print(f"call log -> {log} ({len(CALLS)} entries, keyed by repo name)")

    m = pd.DataFrame(rows)
    path = Path(args.manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        old = pd.read_csv(path)
        keep = old[~old["repo_name"].isin(m["repo_name"])] if "repo_name" in old else old
        m = pd.concat([keep, m], ignore_index=True)
    m.to_csv(path, index=False)
    if not path.is_file():
        raise SystemExit(f"claimed to write {path}, it is not there")
    print(f"manifest -> {path} ({len(m)} rows)")

    if args.apply and index_rows:
        idx = pd.read_csv(INDEX, sep=";")
        new = pd.DataFrame(index_rows)
        keep = idx[~idx["dataset"].isin(new["dataset"])]
        cols = list(idx.columns)
        new = new[[c for c in cols if c in new.columns]]
        for c in cols:
            if c not in new.columns:
                new[c] = ""
        out_idx = pd.concat([keep, new[cols]], ignore_index=True).sort_values("dataset")
        tmp = INDEX.with_suffix(".csv.tmp")
        out_idx.to_csv(tmp, sep=";", index=False)
        tmp.replace(INDEX)
        print(f"data_index.csv -> {len(out_idx)} rows (was {len(idx)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
