#!/usr/bin/env python
"""Dataset-summary table for every dataset our AE tables contain.

Membership is read, never typed: the rows are exactly the row indices of
``results/_scratch/ae_binary_merged_cells.csv`` (67) and
``results/_scratch/ae_multiclass_merged_cells.csv`` (26) — the datasets that survived the published
recipe filters.  A label in both files is one row with View = B+M.

Where each field comes from
---------------------------
Abbr.        the row label as our AE tables print it (``scripts/paper_tables.py``'s positional
             row map for the source study's collections, the ``qp_``-stripped registry name for the
             quantification-benchmark arrivals).
Dataset      the source study's name (reference table) for the marked rows; for the arrivals, the
             ``full_names`` dict of the pinned quapy 0.2.0 loader that produced the collection,
             keyed by the exact call recorded in ``data/quapy_calls.json``.
$D$, $N$, $L$  OUR metadata: ``data/data_index.csv`` (the study's frozen registry, byte-identical to
             upstream) for the marked rows, ``data/data_index_quapy.csv`` for the arrivals — the
             feature/instance/class counts of the matrix the protocol loads.  Where the reference
             table supplies a different figure for the same field, both are printed (ours, then the
             reference's in parentheses) and the disagreement is reported; neither is preferred
             silently.
Non-Categorical   the reference table's column, so only the marked collections can answer it.  Our
             registries cannot: ``data_index.csv``'s ``discrete`` flag agrees with the reference for
             all 40 marked rows, but is 0 for every arrival because quapy hands back float32
             matrices, so reading it there would print "Yes" 36 times as though it were measured.
             Those cells are ``--``.
Source       the reference table for the marked rows.  For the arrivals it is UCI, derived from two
             recorded facts and asserted below: ``data/quapy_calls.json`` says which loader built
             each collection, and both of those loaders in quapy 0.2.0 download only from
             archive.ics.uci.edu / the ``fetch_ucirepo`` (ucimlrepo) API.  If that check ever fails
             the cell degrades to ``--`` and is listed, rather than keeping a name we cannot source.
             No repository name in this table is typed by hand.

Outputs (both regenerate from the inputs; neither is hand-edited):
    paper/tables/datasets_summary.tex        booktabs, plain table, \\label{tab:datasets}
    results/_scratch/datasets_summary.md     the same rows without LaTeX, plus the audit trail

Run:  env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV .venv/bin/python scripts/build_dataset_table.py
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
import warnings
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
BINARY_CELLS = REPO / "results" / "_scratch" / "ae_binary_merged_cells.csv"
MULTICLASS_CELLS = REPO / "results" / "_scratch" / "ae_multiclass_merged_cells.csv"
# The source study's dataset table, transcribed verbatim and tracked: this is the authority
# for which rows carry a dagger, and it ships with the deposit rather than living in a scratch
# directory beside one particular machine.
REF_TEX = REPO / "data" / "reference" / "schumacher_datasets.tex"
REGISTRY = REPO / "data" / "data_index.csv"
REGISTRY_Q = REPO / "data" / "data_index_quapy.csv"
QUAPY_CALLS = REPO / "data" / "quapy_calls.json"
OUT_TEX = REPO / "paper" / "tables" / "datasets_summary.tex"
OUT_MD = REPO / "results" / "_scratch" / "datasets_summary.md"

MISSING = "--"                       # the only permitted blank, and it means "not sourced"
DAGGER = r"\textsuperscript{\dagger}"
UCI = "UCI"
VIEWS = ("binary", "multiclass")


# ------------------------------------------------------------------------------------ membership
def cell_table_families() -> dict[str, set[str]]:
    """Row label -> the `family` values it carries in the cell tables it appears in."""
    fam: dict[str, set[str]] = {}
    for path in (BINARY_CELLS, MULTICLASS_CELLS):
        for label, f in pd.read_csv(path, index_col=0)["family"].items():
            fam.setdefault(str(label), set()).add(str(f))
    return fam


def membership() -> pd.DataFrame:
    """Row label -> in_binary / in_multiclass / views, straight off the two cell tables."""
    views: dict[str, dict[str, bool]] = {}
    for view, path in zip(VIEWS, (BINARY_CELLS, MULTICLASS_CELLS)):
        index = pd.read_csv(path, index_col=0).index
        for label in index:
            row = views.setdefault(str(label), {"binary": False, "multiclass": False})
            if row[view]:
                raise SystemExit(f"{label}: duplicated row index in {path.name}")
            row[view] = True
    out = pd.DataFrame.from_dict(views, orient="index").sort_index()
    out["views"] = ["B+M" if r.binary and r.multiclass else ("B" if r.binary else "M")
                    for r in out.itertuples()]
    return out


_ROW_MAP: dict[str, dict[str, str]] = {}


def paper_row_map() -> dict[str, dict[str, str]]:
    """(view, row label) -> registry dataset name, from the paper's own positional map."""
    if not _ROW_MAP:
        sys.path.insert(0, str(REPO / "src"))
        spec = importlib.util.spec_from_file_location("pt", REPO / "scripts" / "paper_tables.py")
        pt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pt)                                  # builds ROW_TO_DATASET on import
        for v in VIEWS:
            _ROW_MAP[v] = dict(pt.ROW_TO_DATASET[v])
    return _ROW_MAP


# ------------------------------------------------------------------------------------- reference
def reference_table() -> pd.DataFrame:
    """The source study's 40-row dataset table, parsed out of its LaTeX (nothing retyped)."""
    rows = []
    for line in REF_TEX.read_text().splitlines():
        s = line.strip()
        if not s.endswith(r"\\") or any(k in s for k in ("toprule", "midrule", "bottomrule", "Abbr.")):
            continue
        cells = [c.strip() for c in s.rstrip("\\").strip().split("&")]
        if len(cells) != 7:
            raise SystemExit(f"reference row has {len(cells)} cells, expected 7: {s[:60]!r}")
        rows.append(cells)
    ref = pd.DataFrame(rows, columns=["name", "abbr", "D", "NC", "N", "L", "Source"])
    ref["name"] = ref["name"].str.replace(r"\s+", " ", regex=True).str.strip()
    if ref["abbr"].duplicated().any():
        raise SystemExit("reference table has duplicated abbreviations")
    for c in ("D", "N", "L"):
        ref[c] = ref[c].astype(int)
    return ref.set_index("abbr")


# ----------------------------------------------------------------------- quapy provenance (arrivals)
def quapy_source_code() -> str:
    """Source of the pinned quapy dataset loaders — the file that says where the arrivals came from."""
    import quapy

    path = Path(quapy.__file__).resolve().parent / "data" / "datasets.py"
    if not path.is_file():
        raise SystemExit(f"cannot audit provenance: {path} not found")
    return path.read_text(encoding="utf-8", errors="replace")


def _loader_constants(src: str, fname: str):
    """full_names / identifiers / pos_class dicts, plus every data URL inside the loader's code."""
    with warnings.catch_warnings():                     # quapy's own sources carry a bad `\s` literal
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == fname:
            named: dict[str, dict] = {}
            for st in node.body:
                if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name) \
                        and st.targets[0].id in ("full_names", "identifiers", "pos_class"):
                    try:
                        named[st.targets[0].id] = ast.literal_eval(st.value)
                    except ValueError:
                        pass
            doc = ast.get_docstring(node) or ""
            body = ast.get_source_segment(src, node) or ""
            urls = [u for u in re.findall(r"[\"']((?:https?|ftp)://[^\"'\\ ]+)", body)
                    if u.rstrip(">.") not in doc]                    # docstring citations are not hosts
            return (named.get("full_names", {}), named.get("identifiers", {}),
                    named.get("pos_class", {}), sorted(set(urls)))
    raise SystemExit(f"quapy's {fname} is gone; the arrivals' provenance cannot be checked")


def quapy_provenance() -> pd.DataFrame:
    """qp_* dataset -> full name / UCI id / loader, with the UCI attribution verified not assumed."""
    src = quapy_source_code()
    bin_names, bin_ids, bin_pos, bin_urls = _loader_constants(src, "fetch_UCIBinaryLabelledCollection")
    mc_names, mc_ids, _, mc_urls = _loader_constants(src, "fetch_UCIMulticlassLabelledCollection")
    hosts = {re.sub(r"^https?://([^/?]+).*$", r"\1", u) for u in bin_urls + mc_urls}
    verified = bool(hosts) and hosts <= {"archive.ics.uci.edu"} and "fetch_ucirepo(id" in src
    rows = {}
    for ds, call in json.loads(QUAPY_CALLS.read_text()).items():
        binary = "fetch_UCIBinary" in call
        names, ids = (bin_names, bin_ids) if binary else (mc_names, mc_ids)
        qname = re.search(r"\(\s*['\"]([^'\"]+)['\"]", call).group(1)
        loader = "quapy 0.2.0 " + ("UCI binary" if binary else "UCI multiclass") + " loader"
        name, uci_id = names.get(qname), ids.get(qname)
        if name and name.endswith("(x)") and bin_pos.get(qname):     # quapy's placeholder for iris.1
            name = name[: -len("(x)")] + "(" + str(bin_pos[qname]).split("-")[-1] + ")"
        if name:                                       # "Database(setosa)" -> "Database (setosa)"
            name = re.sub(r"(?<=[A-Za-z0-9])\((?=[A-Za-z])", " (", name)
        rows[ds] = dict(quapy_name=qname, full_name=name, uci_id=uci_id, loader=loader,
                        uci_verified=verified, hosts=",".join(sorted(hosts)) or "none found")
    return pd.DataFrame.from_dict(rows, orient="index")


# ------------------------------------------------------------------------------------------ build
def tex_escape(s: str) -> str:
    return re.sub(r"([&#%_$])", r"\\\1", s)


def has(value) -> bool:
    """False for the None/NaN a missing reference figure arrives as."""
    return value is not None and not (isinstance(value, float) and pd.isna(value))


def num(value) -> str:
    return f"{int(value):,}"


def fmt(value, ref_value, show_ref: bool) -> str:
    """Our figure, with the reference's alongside it where the two disagree."""
    if show_ref and has(ref_value) and int(ref_value) != int(value):
        return f"{num(value)}\\,({num(ref_value)})"
    return num(value)


def build() -> tuple[pd.DataFrame, list[str], list[str]]:
    memb = membership()
    ref = reference_table()
    row_map = paper_row_map()
    reg = pd.read_csv(REGISTRY, sep=";").set_index("dataset")
    reg_q = pd.read_csv(REGISTRY_Q, sep=";").set_index("dataset")
    prov = quapy_provenance()

    families = cell_table_families()
    conflict = {l: s for l, s in families.items() if len(s) > 1}
    assert not conflict, f"a label is a study collection in one view and an arrival in the other: {conflict}"

    disagreements: list[str] = []
    unresolved: list[str] = []
    rows = []
    for label in memb.index:
        fam = next(iter(families[label]))
        marked = label in ref.index

        datasets = {v: (row_map[v][label] if fam == "paper" else f"qp_{label}")
                    for v in VIEWS if memb.at[label, v]}
        table = reg if fam == "paper" else reg_q
        reg_row = {}
        for v, ds in datasets.items():
            if ds not in table.index:
                raise SystemExit(f"{label} ({v} view) resolves to {ds!r}, absent from "
                                 f"{REGISTRY.name if fam == 'paper' else REGISTRY_Q.name}")
            reg_row[v] = table.loc[ds]

        # the multiclass variant is what describes the collection; the binary row is its binarisation
        desc = reg_row.get("multiclass") if reg_row.get("multiclass") is not None else reg_row["binary"]
        d, n, l = int(desc["attributes"]), int(desc["size"]), int(desc["classes"])
        registry_source = ("data/data_index.csv (frozen registry)" if fam == "paper"
                           else "data/data_index_quapy.csv (arrivals registry)")

        ref_row = ref.loc[label] if marked else None
        if marked:
            if int(ref_row["D"]) != d:
                disagreements.append(f"{label} — $D$: ours {d}, reference {int(ref_row['D'])}")
            if int(ref_row["N"]) != n:
                nb = int(reg_row["binary"]["size"]) if "binary" in reg_row else None
                extra = ("" if nb != int(ref_row["N"])
                         else f" (the binary view of the same source loads {nb}, the figure the "
                              f"reference table gives)")
                disagreements.append(f"{label} — $N$: ours {n}, reference {int(ref_row['N'])}{extra}")
            if int(ref_row["L"]) != l:
                disagreements.append(f"{label} — $L$: ours {l}, reference {int(ref_row['L'])}")
            name = str(ref_row["name"])
            noncat, source = str(ref_row["NC"]), str(ref_row["Source"])
            name_src = noncat_src = src_src = "reference table (source study)"
        else:
            key = datasets.get("multiclass") or datasets.get("binary")
            p = prov.loc[key]
            name = str(p["full_name"]) if p["full_name"] else label
            name_src = "quapy 0.2.0 `full_names` of the ingesting loader"
            noncat, noncat_src = MISSING, "not recorded locally (see the note below)"
            if p["uci_verified"] and p["full_name"]:
                source = UCI
                src_src = f"{p['loader']}: downloads only from {p['hosts']} / `fetch_ucirepo` (ucimlrepo)"
            else:
                source, src_src = MISSING, f"unverified loader hosts: {p['hosts']}"
                unresolved.append(label)

        rows.append(dict(
            abbr=label, name=name, name_src=name_src, marked=marked, d=d, n=n, l=l,
            noncat=noncat, noncat_src=noncat_src, source=source, source_src=src_src,
            views=memb.at[label, "views"], family=fam, datasets=datasets,
            d_ref=int(ref_row["D"]) if marked else None,
            n_ref=int(ref_row["N"]) if marked else None,
            l_ref=int(ref_row["L"]) if marked else None,
            n_binary=int(reg_row["binary"]["size"]) if "binary" in reg_row else None,
            n_multiclass=int(reg_row["multiclass"]["size"]) if "multiclass" in reg_row else None,
            uci_id=prov.loc[datasets.get("multiclass") or datasets.get("binary"), "uci_id"]
            if fam == "quapy" else None,
            counts_src=registry_source,
        ))

    out = (pd.DataFrame(rows)
           .assign(_group=lambda t: t["name"].str.replace(r"\s*\([^)]*\)\s*$", "", regex=True).str.casefold())
           .sort_values(["_group", "abbr"]).drop(columns="_group").reset_index(drop=True))
    return out, disagreements, unresolved


def registry_url_witness(table: pd.DataFrame) -> dict:
    """What the registries' own download URLs say about the Source column.

    ``data_index.csv`` (byte-identical to upstream) records a URL per collection, but for nine of the
    marked rows that field is a bare filename — upstream downloaded those by hand — so the reference
    table is the only in-repo record of their repository.  Where a host does exist it must agree.
    """
    reg = pd.read_csv(REGISTRY, sep=";").set_index("dataset")
    row_map = paper_row_map()
    checked, hostless, contradicted = 0, [], []
    for r in table[table.marked].itertuples():
        url = str(reg.loc[row_map["binary"][r.abbr], "url"])
        m = re.match(r"https?://([^/]+)", url)
        if not m:
            hostless.append(r.abbr)
            continue
        checked += 1
        host = m.group(1)
        host_repo = "UCI" if "uci" in host else ("Kaggle" if "kaggle" in host else host)
        if host_repo != r.source:
            contradicted.append(f"{r.abbr}: reference says {r.source}, the registry URL is {host}")
    return dict(checked=checked, hostless=hostless, contradicted=contradicted)


# ---------------------------------------------------------------------------------------- checks
def run_checks(table: pd.DataFrame, unresolved: list[str]) -> dict:
    """Everything that must hold before a byte is written."""
    memb = membership()
    ref = reference_table()
    union = set(memb.index)
    checks: dict[str, bool] = {}

    assert set(table.abbr) == union, (
        f"table has {len(table)} rows, the union of the two cell tables' indices has {len(union)}: "
        f"missing {sorted(union - set(table.abbr))}, extra {sorted(set(table.abbr) - union)}")
    assert table.abbr.is_unique, "one abbreviation appears twice"
    checks[f"row count ({len(table)}) == union of the two cell tables' row indices ({len(union)})"] = True

    marked = table[table.marked]
    assert set(marked.abbr) == set(ref.index) & union, (
        "the dagger must mark exactly the reference-table datasets present in our tables")
    assert not (set(ref.index) - union), f"reference rows missing from our tables: {sorted(set(ref.index) - union)}"
    checks[f"every reference-table dataset in our tables is marked ({len(marked)} of {len(ref)})"] = True

    allowed = set(ref["Source"]) | {UCI, MISSING}
    bad = sorted({s for s in table.source if s not in allowed})
    assert not bad, f"Sources with no traceable origin: {bad}"
    for r in table.itertuples():
        if r.source == MISSING:
            assert r.abbr in unresolved, f"{r.abbr} prints '--' for Source but is not listed unresolved"
        elif r.source == UCI and not r.marked:
            assert r.family == "quapy", f"{r.abbr}: UCI printed without a loader to read it from"
    checks["no fabricated Source (reference table, verified UCI loaders, or '--')"] = True

    for col in ("name", "abbr", "d", "n", "l", "noncat", "source", "views"):
        empty = [r.abbr for r in table.itertuples() if str(getattr(r, col)).strip() in ("", "nan", "None")]
        assert not empty, f"empty {col} in {empty}"
    assert set(table.views) <= {"B", "M", "B+M"}, sorted(set(table.views) - {"B", "M", "B+M"})
    for r in table.itertuples():
        assert int(r.d) > 0 and int(r.n) > 0 and int(r.l) >= 2, f"{r.abbr}: implausible D/N/L"
    checks["no empty cells other than an explicit '--'"] = True

    reg = pd.read_csv(REGISTRY, sep=";").set_index("dataset")
    row_map = paper_row_map()
    mismatch = [r.abbr for r in table[table.marked].itertuples()
                if ("No" if int(reg.loc[row_map["binary"][r.abbr], "discrete"]) == 1 else "Yes") != r.noncat]
    assert not mismatch, f"registry 'discrete' contradicts the reference Non-Categorical on {mismatch}"
    checks[f"registry 'discrete' reproduces the reference Non-Categorical for all {int(table.marked.sum())} "
           f"marked rows"] = True

    # The registry's own download URL is the only in-repo witness for the reference's Source column.
    witness = registry_url_witness(table)
    contradicted = witness["contradicted"]
    hostless = witness["hostless"]
    assert not contradicted, f"Source column contradicted by the registry URL: {contradicted}"
    checks[f"registry URL host agrees with the reference Source "
           f"({int(table.marked.sum()) - len(hostless)}/{int(table.marked.sum())} marked rows carry a "
           f"host; {len(hostless)} store a bare filename)"] = True

    assert (table.loc[~table.marked, "noncat"] == MISSING).all(), \
        "an arrival carries a Non-Categorical value we did not source"
    checks[f"arrivals' Non-Categorical left as '--' ({int((~table.marked).sum())} cells)"] = True

    reg_q = pd.read_csv(REGISTRY_Q, sep=";").set_index("dataset")
    for r in table.itertuples():
        want = {v for v, on in zip(VIEWS, (r.views in ("B", "B+M"), r.views in ("M", "B+M"))) if on}
        assert set(r.datasets) == want, f"{r.abbr}: resolved datasets do not match its views"
        src = {"paper": reg, "quapy": reg_q}[r.family]
        assert str({"paper": REGISTRY, "quapy": REGISTRY_Q}[r.family].name) in r.counts_src, \
            f"{r.abbr}: counts credited to the wrong registry"
        for v, ds in r.datasets.items():
            assert ds in src.index, f"{r.abbr}/{v}: {ds} not registered"
            assert int(src.loc[ds, "size"]) > 0 and int(src.loc[ds, "attributes"]) > 0, \
                f"{r.abbr}/{v}: empty collection"
    checks["every row's registry dataset resolves for each view it appears in"] = True
    return checks


# --------------------------------------------------------------------------------------- output
def _view_counts(table: pd.DataFrame) -> dict[str, int]:
    return {v: int((table.views == v).sum()) for v in ("B", "M", "B+M")}


def row_count_mechanism() -> dict:
    """Why thrm/yeast load different row counts per view — read from the prep scripts, not assumed.

    The claim in the markdown mirror is only as good as these two lines, so they are asserted here
    rather than paraphrased from memory: each multiclass prep drops a slice of the file its binary
    sibling keeps, which is exactly the gap between the two counts and the reference table's figure.
    """
    thm = (REPO / "data" / "theorem" / "prep.py").read_text()
    yst = (REPO / "data" / "yeast" / "prep.py").read_text()
    assert 'dta["res"] != 2' in thm, "theorem's prep no longer drops the res == 2 rows"
    assert 'dta["class"] < 4' in yst, "yeast's prep no longer drops the merged fifth class"
    return {
        "thrm": ("data/theorem/prep.py", 'dta = dta[dta["res"] != 2]',
                 "drops the res == 2 rows its binary sibling keeps; that sibling binarises the whole "
                 "file (data/theorem_binary/prep.py)"),
        "yeast": ("data/yeast/prep.py", 'dta = dta.loc[dta["class"] < 4]',
                  "collapses ME2/ME1/EXC/VAC/POX/ERL into a fifth class and then keeps only classes "
                  "0-3; the binary sibling (data/yeast_binary/prep.py) keeps every row"),
    }


def lint_tex(text: str, table: pd.DataFrame) -> None:
    """Structural check of what we are about to hand a LaTeX compiler — there is no pdflatex here."""
    body = [ln for ln in text.splitlines() if ln.endswith(r"\\") and "Dataset &" not in ln]
    assert len(body) == len(table), f"{len(body)} body rows vs {len(table)} datasets"
    for ln in body:
        assert len(re.findall(r"(?<!\\)&", ln)) == 7, f"a row does not have 8 columns: {ln[:60]!r}"
    for frag in (r"\begin{table}", r"\end{table}", r"\begin{tabular}", r"\end{tabular}",
                 r"\toprule", r"\midrule", r"\bottomrule", r"\label{tab:datasets}"):
        assert frag in text, f"missing {frag}"
    for banned in ("sidewaystable", "resizebox", "adjustbox", "scriptsize", "\tiny",
                   r"\textbf{", r"\textit{", r"\rowcolor", r"\rowcolors", r"\resizebox"):
        assert banned not in text, f"{banned} is not wanted in this table"
    assert text.count("{") == text.count("}"), "unbalanced braces"
    outside = re.sub(r"\\(?:textsuperscript|emph|dagger|&)", "", "\n".join(body))
    stray = [c for c in ("_", "%", "#", "~") if re.search(rf"(?<!\\)[{c}]", outside)]
    assert not stray, f"unescaped LaTeX specials in a cell: {stray}"
    marked_rows = [ln for ln in body if DAGGER in ln]
    assert len(marked_rows) == int(table.marked.sum()), \
        f"{len(marked_rows)} rows carry the dagger, {int(table.marked.sum())} datasets are marked"
    assert text.count(r"\dagger") == text.count(DAGGER), \
        "the dagger appears only as the superscript marker on a dataset name"
    assert len(re.findall(r"\$[^$]*\$", text)) >= 2, "the $D$/$N$/$L$ headers should be math mode"


def write_tex(table: pd.DataFrame, path: Path) -> None:
    v = _view_counts(table)
    split = [(r.abbr, int(r.n_binary), int(r.n)) for r in table.itertuples()
             if has(r.n_binary) and int(r.n_binary) != int(r.n)]
    split_txt = ("" if not split else
                 " The binary view of " + " and ".join(f"\\emph{{{a}}}" for a, _, _ in split)
                 + " loads " + " and ".join(str(b) for _, b, _ in split)
                 + " instances respectively, which are the counts the source study gives; its "
                   "multiclass variants of those two sources hold "
                 + " and ".join(str(m) for _, _, m in split)
                 + " and are what this column prints.")
    caption = (
        f"Datasets underlying the AE tables of this reproduction: all {len(table)} collections that "
        f"survive the published filters, {v['B'] + v['M']} of them in one view and {v['B+M']} in both. "
        r"The View column gives the views a dataset appears in (B: binary, M: multiclass, B+M: both). "
        r"\textsuperscript{\dagger} marks a collection taken from the source study's own dataset "
        r"table. $D$ and $N$ are the feature and instance counts of the matrix our protocol loads, "
        r"after ingestion and before any split; for a collection present in both views they describe "
        r"the multiclass variant, whose binary variant is the same rows binarised." + split_txt +
        r" A parenthesised figure is the source study's value for the same field, shown wherever it "
        r"differs from ours. Non-Categorical is the source study's own column and reads `--' for the "
        r"collections it does not list, for which our registries record no attribute types. Source is "
        r"the repository a collection was obtained from.")

    lines = [r"\begin{table}[htbp]", r"\centering", r"\caption{" + caption + "}",
             r"\label{tab:datasets}", r"\begin{tabular}{@{}llcrrllc@{}}", r"\toprule",
             r"Dataset & Abbr. & $D$ & Non-Cat. & $N$ (used) & $L$ & Source & View \\", r"\midrule"]
    for r in table.itertuples():
        cells = [tex_escape(r.name) + (DAGGER if r.marked else ""), tex_escape(r.abbr),
                 fmt(r.d, r.d_ref, r.marked), r.noncat, fmt(r.n, r.n_ref, r.marked),
                 fmt(r.l, r.l_ref, r.marked), r.source, r.views]
        assert all(str(c).strip() for c in cells), f"empty cell in row {r.abbr}"
        assert "\\\\" not in " ".join(cells[:-1])
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    text = "\n".join(lines) + "\n"
    lint_tex(text, table)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_md(table: pd.DataFrame, disagreements: list[str], unresolved: list[str], checks: dict,
             path: Path, tex: Path) -> None:
    v = _view_counts(table)
    witness = registry_url_witness(table)
    n_bin = len(pd.read_csv(BINARY_CELLS, index_col=0))
    n_mc = len(pd.read_csv(MULTICLASS_CELLS, index_col=0))
    out = ["# Dataset summary — mirror of `paper/tables/datasets_summary.tex`", "",
           f"Rows are exactly the row indices of `results/_scratch/ae_binary_merged_cells.csv` ({n_bin}) "
           f"and `results/_scratch/ae_multiclass_merged_cells.csv` ({n_mc}).",
           "",
           f"**{len(table)} datasets** — {v['B']} binary only, {v['M']} multiclass only, {v['B+M']} in "
           f"both views. **{int(table.marked.sum())} carry a †**: the collections present in the "
           "source study's dataset table, transcribed as `data/reference/schumacher_datasets.tex`.", "",
           f"Counts are ours (what the protocol loads); a value in parentheses is the reference "
           f"table's, shown where the two differ. `--` = not sourced, spelled out below.", "",
           "| Dataset | Abbr. | $D$ | Non-Cat. | $N$ (used) | $L$ | Source | View |",
           "|---|---|--:|:-:|--:|:-:|---|:-:|"]
    for r in table.itertuples():
        both = lambda ours, ref_, on: (f"{int(ours)} ({int(ref_)})" if on and has(ref_)
                                       and int(ref_) != int(ours) else str(int(ours)))
        out.append(f"| {r.name}{'' if not r.marked else ' †'} | `{r.abbr}` | {both(r.d, r.d_ref, r.marked)} "
                   f"| {r.noncat} | {both(r.n, r.n_ref, r.marked)} | {both(r.l, r.l_ref, r.marked)} "
                   f"| {r.source} | {r.views} |")
    out += ["", "## Where each column comes from", "", "| column | source |", "|---|---|",
            "| `Abbr.` | the row label of the two cell tables — `scripts/paper_tables.py`'s positional "
            "row map for the study's collections, the `qp_`-stripped name in `data/data_index_quapy.csv` "
            "for the arrivals |",
            "| `Dataset` | reference table (marked rows); `full_names` of the pinned quapy 0.2.0 loader "
            "that ingested the collection, keyed by the call recorded in `data/quapy_calls.json` "
            "(arrivals) |",
            "| `$D$`, `$N$`, `$L$` | " + ", ".join(sorted(set(table.counts_src))) +
            " — the counts of the matrix the protocol loads |",
            "| `Non-Cat.` | reference table only (see below) |",
            "| `Source` | reference table (marked rows); UCI for the arrivals, from "
            "`data/quapy_calls.json` + the download hosts of quapy 0.2.0's two UCI loaders |",
            "| `View` | membership in `ae_binary_merged_cells.csv` / `ae_multiclass_merged_cells.csv` |",
            "",
            "Two limits worth stating rather than glossing:", "",
            f"1. `data/data_index.csv` records a download URL for {witness['checked']} of the "
            f"{int(table.marked.sum())} marked collections and every one of those hosts agrees with "
            f"the reference's Source; the other {len(witness['hostless'])} "
            f"({', '.join(f'`{h}`' for h in witness['hostless'])}) store a bare filename, so for them "
            f"— all {int((table.marked & (table.source == 'Kaggle')).sum())} of the "
            f"Kaggle-attributed collections and "
            f"{len([h for h in witness['hostless'] if h in set(table.loc[table.marked & (table.source == 'UCI'), 'abbr'])])} "
            "of the UCI ones — the reference table is the only in-repo record of the repository. "
            "Nothing here contradicts it; nothing here independently confirms it either.",
            "2. The arrivals' registry `url` field is `quapy:<name>`, i.e. it names the loader rather "
            "than the repository. The repository comes from that loader's own download hosts, quoted "
            "per row in the receipts below.",
            "", "## Disagreements with the reference table (both values, neither preferred)", ""]
    out += [f"* {d}" for d in disagreements] or ["* none"]
    out += ["", "The upstream files do not agree with each other either, which is worth knowing "
                "before choosing a side: the source study's own copy of this table — the file "
                "transcribed here as `data/reference/schumacher_datasets.tex`, byte-identical to "
                "their original — carries thrm $L=3$ and yeast $L=5$, while `data/datasets.csv`, "
                "the CSV their LaTeX of that table was generated from, carries $L=5$ and $4, "
                "which is what "
                "`data/data_index.csv` registers and what the protocol loads.",
            ""]
    n_nc = int((~table.marked).sum())
    nos = sorted(table.loc[table.marked & (table.noncat == "No"), "abbr"])
    mech = row_count_mechanism()
    out += ["### Why those two row counts differ, from the prep scripts themselves", "",
            "| dataset | prep | line | what it does |", "|---|---|---|---|"]
    for abbr in ("thrm", "yeast"):
        if abbr not in mech:
            continue
        f, line, what = mech[abbr]
        out.append(f"| `{abbr}` | `{f}` | `{line}` | {what} |")
    out += ["", "So the reference figure is the whole file and ours is that file after its own "
                "multiclass preprocessing; the binary view of both datasets loads the whole file, "
                "which is why the two readings of `N` are both defensible and why neither is "
                "silently preferred here.", ""]
    out += ["## Cells we could not source", "",
            f"* **Non-Categorical: `--` for all {n_nc} arrivals.** `data/data_index.csv`'s `discrete` "
            f"flag reproduces the reference column exactly on the {int(table.marked.sum())} marked "
            f"collections (`No` for {', '.join(f'`{a}`' for a in nos)}; `Yes` for the rest), but "
            "`data/data_index_quapy.csv` records `discrete = 0` for every arrival — our ingest stores "
            "those matrices as float32, so the flag reports nothing about the attributes. Reading it "
            f"anyway would print `Yes` {n_nc} times as though it had been measured, and would call "
            "`tictactoe` and `connect_4`, whose attributes are purely categorical, non-categorical.",
            f"* **Source: `--` for {len(unresolved)} datasets**"
            + (": " + ", ".join(f"`{u}`" for u in unresolved)
               if unresolved else " — every arrival is traceable to a named repository.") + "",
            ""]
    out += ["## Provenance receipts", "",
            "| Abbr. | † | registry dataset (view) | UCI id | Source basis |", "|---|:-:|---|:-:|---|"]
    for r in table.itertuples():
        ds = ", ".join(f"`{v}` ({k[0].upper()})" for k, v in sorted(r.datasets.items()))
        out.append(f"| `{r.abbr}` | {'†' if r.marked else ''} | {ds} | "
                   f"{'' if not has(r.uci_id) else int(r.uci_id)} | {r.source_src} |")
    out += ["", "## Checks that ran before these files were written", ""]
    out += [f"- [x] {k}" for k in checks]
    rel = tex.relative_to(REPO) if str(tex).startswith(str(REPO)) else tex
    out += ["", f"Generated by `scripts/build_dataset_table.py`; LaTeX twin at `{rel}`.", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


# ------------------------------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tex", default=str(OUT_TEX))
    ap.add_argument("--md", default=str(OUT_MD))
    args = ap.parse_args(argv)

    table, disagreements, unresolved = build()
    checks = run_checks(table, unresolved)
    assert all(checks.values()), checks
    tex_path, md_path = Path(args.tex), Path(args.md)
    write_tex(table, tex_path)
    write_md(table, disagreements, unresolved, checks, md_path, tex_path)
    for p in (tex_path, md_path):
        assert p.is_file() and p.stat().st_size > 0, f"{p} was not written"

    v = _view_counts(table)
    print(f"datasets: {len(table)} = union of the two cell tables "
          f"(binary-only {v['B']}, multiclass-only {v['M']}, both {v['B+M']})")
    print(f"marked \\textsuperscript{{\\dagger}}: {int(table.marked.sum())} "
          f"(reference table rows: {len(reference_table())}, all of which are in our tables)")
    print(f"per column: Abbr.=cell-table row labels; Dataset=reference table + quapy loaders; "
          f"D/N/L={', '.join(sorted(set(table.counts_src)))}; "
          f"Non-Cat.=reference table; Source=reference table + verified quapy UCI loaders")
    print(f"disagreements with the reference table: {len(disagreements)}")
    for d in disagreements:
        print(f"  - {d}")
    print(f"Source '--': {len(unresolved)} datasets" + (f" -> {unresolved}" if unresolved else ""))
    print(f"Non-Categorical '--': {int((table.noncat == MISSING).sum())} datasets (every arrival)")
    print("checks:")
    for k in checks:
        print(f"  [ok] {k}")
    print(f"wrote {tex_path} ({tex_path.stat().st_size:,} bytes)")
    print(f"wrote {md_path} ({md_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
