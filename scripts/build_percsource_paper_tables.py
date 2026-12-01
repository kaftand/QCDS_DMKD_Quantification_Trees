"""Per-source copies of the two merged AE appendix tables, in the published house style.

Emits, for each view (binary, multiclass) x dataset source (paper = original study, quapy =
quantification benchmark collections):

    results/work/ae_<view>_paper.tex      40 / 17 rows
    results/work/ae_<view>_quapy.tex      26 /  9 rows

The binary quapy table is 26 rows because the WDBC collection the arrivals re-fetched is excluded as a
duplicate of the study's own ``bc-cat``; see EXCLUDED_DATASETS in scripts/build_merged_paper_tables.py.

The formatting is not reimplemented here.  ``scripts/build_merged_paper_tables.py`` holds the only
reviewed version of the layout (sidewaystable, resizebox, per-tree multicolumn spans with cmidrule,
bold = row minimum, italic = within-tree-block minimum, both when they coincide, mean block at the
bottom); its ``main()`` is suppressed by scripts/load_merged_builder.py and the table is rendered by
that committed ``tex_table`` after exactly two surgical edits:

  1. the source-separator ``\\midrule`` inside the row loop is dropped -- with one source per file
     there is no second block to separate, and
  2. the caption names the single dataset source and states that N, the Friedman test, the ranks and
     both Nemenyi critical differences are computed over that set alone.

Both edits are asserted against the committed text, so if the builder's layout ever changes the
edits stop applying loudly instead of silently rendering a stale layout.  k and N for the caption
come from the table that is being written (k = len(columns) = 3 trees x 9/7 estimators, N = number of
datasets in that file), NOT from the merged table and NOT from the per-tree diagrams' k = 7/6.
"""
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from load_merged_builder import function_text, load                                   # noqa: E402
from leafem.aggregate.stats import critical_difference                                # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "results", "work")
SOURCES = [("paper", "paper"), ("quapy", "quapy")]
PHRASE = {                                                     # caption wording per dataset source
    "paper": "the original study's collections",
    "quapy": "the quantification benchmark collections",
}
# ---- the CD gate every per-source table is held to, keyed by (view, N of the per-source table) ----------
# Derived, not remembered: every value is ``leafem.aggregate.stats.critical_difference(k, n)``
# evaluated at k = EXPECTED_K[view] (3 trees x its estimators) and n = the row count of THIS
# per-source table (EXPECTED_ROWS), never the merged table's N.  Since 2026-11-29 the estimators per
# tree are 9 binary / 7 multiclass: Median Sweep (binary-only in quapy) and EDy joined the tables
# and DyS was removed from the paper (author decision), so k is 27/21 where it used to be 21/18.
# The dict is computed, not typed, so changing EXPECTED_K or EXPECTED_ROWS moves the gate with it;
# check_cd below still compares it against the CD the builder computes for the table it is writing,
# at the same 5e-5 tolerance, so a table that silently loses or gains a row stops here.
EXPECTED_ROWS = {("binary", "paper"): 40, ("binary", "quapy"): 26,
                 ("multiclass", "paper"): 17, ("multiclass", "quapy"): 9}
EXPECTED_K = {"binary": 27, "multiclass": 21}
EXPECTED_CD = {(view, n): float(critical_difference(EXPECTED_K[view], n))
               for (view, _tag), n in EXPECTED_ROWS.items()}

# ---- the two edits, written out so each one is checked against the committed text ----
EDITS = [
    # (label, old, new)
    ("single-source signature",
     "def tex_table(view, wide, cd_all, cd_tree, p_overall, n_paper, path):",
     "def tex_table_percsource(view, wide, cd_all, cd_tree, p_overall, source, path):"),
    ("caption names one source",
     '        "Absolute Error by %s Dataset, Tree Type, and Algorithm, for the original study\'s collections "\n'
     '        "followed by the quantification benchmark collections. Every row uses a 60/40 split of the "\n',
     '        "Absolute Error by %s Dataset, Tree Type, and Algorithm, for %s. Every row uses a 60/40 split of the "\n'),
    ("caption statistics belong to this table",
     '        "lowest value within each tree type per row. A Friedman test indicated statistical significance "\n'
     '        "(p \\\\num{%.2g}) of performance differences. Summary rows report mean rank across datasets "\n'
     '        "(Nemenyi critical difference: %.4f) and mean rank within each tree type (Nemenyi critical "\n'
     '        "difference: %.4f).") % (kind, p_overall, cd_all, cd_tree)\n',
     '        "lowest value within each tree type per row. This table covers %s only, and the Friedman "\n'
     '        "test, both mean-rank rows and both Nemenyi critical differences are computed over its %d "\n'
     '        "datasets and their %d tree-and-algorithm columns (%d algorithms per tree), so they are not "\n'
     '        "comparable with the other dataset source. A Friedman test indicated statistical significance "\n'
     '        "(p \\\\num{%.2g}) of performance differences. Summary rows report mean rank across datasets "\n'
     '        "(Nemenyi critical difference: %.4f) and mean rank within each tree type (Nemenyi critical "\n'
     '        "difference: %.4f).") % (kind, source["phrase"], source["phrase"], len(wide), len(cols),\n'
     '                             len(ests), p_overall, cd_all, cd_tree)\n'),
    ("label is per source, not merged",
     '           r"\\label{tab:ae_%s_merged}" % view,',
     '           r"\\label{tab:ae_%s_%s}" % (view, source["tag"]),'),
    ("no separator for an absent second block",
     '    for i, d in enumerate(wide.index):\n'
     '        if i == n_paper:\n'
     '            out.append(r"\\midrule")                       # original study above, quantification below\n',
     '    for i, d in enumerate(wide.index):\n'),
]


def build_percsource_renderer():
    """The committed tex_table with EDITS applied, in the committed module's namespace."""
    txt = function_text("tex_table")
    for label, old, new in EDITS:
        n = txt.count(old)
        assert n == 1, "edit %r matched %d times in the committed tex_table, expected 1" % (label, n)
        txt = txt.replace(old, new)
        print("  applied edit: %s" % label)
    assert "n_paper" not in txt, "the merged-table row-split argument survived into the per-source table"
    g = dict(load().__dict__)
    exec(compile(txt, "<per-source tex_table derived from build_merged_paper_tables.py>", "exec"), g)
    return g["tex_table_percsource"]


# --------------------------------------------------------------------------- checks
def parse_tex_rows(path, strip_markers=True):
    """{dataset label: [printed cell strings]} for the data rows of one of these tables."""
    rows = {}
    for ln in open(path):
        ln = ln.rstrip("\n")
        if not ln.endswith(r"\\") or "multicolumn" in ln or "cmidrule" in ln or "tabular" in ln:
            continue
        cells = [c.strip() for c in ln[:-2].split(" & ")]
        name = cells[0].replace(r"\_", "_")
        if name.startswith("Mean Rank") or name == "Dataset":
            continue
        if strip_markers:
            vals = [re.sub(r"\\text(?:bf|it)\{([^{}]*)\}", r"\1",
                           re.sub(r"\\text(?:bf|it)\{([^{}]*)\}", r"\1", c)) for c in cells[1:]]
        else:
            vals = list(cells[1:])
        assert name not in rows, "%s: duplicate dataset row %r" % (path, name)
        rows[name] = vals
    return rows


def count_source_separators(path):
    """How many \\midrule lines sit between two dataset rows (the merged table had exactly one)."""
    lines = [ln.rstrip("\n") for ln in open(path)]

    def kind(ln):
        if not ln.endswith(r"\\") or "multicolumn" in ln or "cmidrule" in ln or "tabular" in ln:
            return None
        first = ln.split(" & ")[0].strip()
        if first == "Dataset":
            return "header"
        return "summary" if first.startswith("Mean Rank") else "data"

    kinds = [(kind(ln), i) for i, ln in enumerate(lines)]
    sep = 0
    for i, ln in enumerate(lines):
        if ln.strip() != r"\midrule":
            continue
        prev = next((k for k, j in reversed(kinds[:i]) if k), None)
        nxt = next((k for k, j in kinds[i + 1:] if k), None)
        if prev == "data" and nxt == "data":
            sep += 1
    return sep


def check_row_counts(parts, merged):
    """Check 1: per-source row counts add up to the merged table and partition its datasets."""
    print("\n=== check 1: row counts and dataset partition ===")
    ok = True
    for view, (pw, qw) in parts.items():
        n_paper, n_quapy = EXPECTED_ROWS[(view, "paper")], EXPECTED_ROWS[(view, "quapy")]
        total = len(pw) + len(qw)
        overlap = sorted(set(pw.index) & set(qw.index))
        union_ok = sorted(set(pw.index) | set(qw.index)) == sorted(merged[view].index)
        good = (len(pw) == n_paper and len(qw) == n_quapy and total == len(merged[view])
                and not overlap and union_ok)
        ok = ok and good
        print("  [%-10s] paper=%d (expect %d) + quapy=%d (expect %d) = %d vs merged %d | "
              "disjoint=%s | union==merged:%s  %s"
              % (view, len(pw), n_paper, len(qw), n_quapy, total, len(merged[view]),
                 not overlap, union_ok, "PASS" if good else "FAIL"))
        if overlap:
            print("      overlap: %s" % overlap)
        if not union_ok:
            print("      missing from the pair: %s"
                  % sorted(set(merged[view].index) - set(pw.index) - set(qw.index)))
    print("  check 1: %s" % ("PASS" if ok else "FAIL"))
    return ok


def check_cd(cd_by, parts):
    """Check 3 (run before anything is written): CD k = 27/21 at the per-source N, as derived."""
    print("\n=== check 3 (pre-flight): Nemenyi CD against values verified this session ===")
    # The two EXPECTED_* tables must describe the same four tables, or the gate below could pass while
    # checking an N that no longer exists.
    from_leafem = {}
    for (view, n), want in sorted(EXPECTED_CD.items()):
        k = EXPECTED_K[view]
        from_leafem[(view, n)] = float(critical_difference(k, n))
        assert abs(from_leafem[(view, n)] - want) < 5e-5, (
            "EXPECTED_CD[%r] = %.4f is not critical_difference(%d, %d) = %.4f; the gate no longer "
            "states the value its own (k, N) pair implies"
            % ((view, n), want, k, n, from_leafem[(view, n)]))
    assert sorted(EXPECTED_CD) == sorted((v, n) for (v, t), n in EXPECTED_ROWS.items()), (
        "EXPECTED_CD and EXPECTED_ROWS do not describe the same four tables: %s vs %s"
        % (sorted(EXPECTED_CD), sorted((v, n) for (v, t), n in EXPECTED_ROWS.items())))
    ok = True
    for (view, n), want in sorted(EXPECTED_CD.items()):
        got = cd_by.get((view, n))
        src = [tag for fam, tag in SOURCES if len(parts[view][SOURCES.index((fam, tag))]) == n]
        good = got is not None and abs(got - want) < 5e-5
        ok = ok and good
        print("  %-10s k=%2d N=%2d (%-5s table): CD=%.4f  expected %.4f  k=%d  %s"
              % (view, EXPECTED_K[view], n, ",".join(src) or "?", got if got else float("nan"),
                 want, EXPECTED_K[view], "PASS" if good else "FAIL"))
    print("  check 3: %s" % ("PASS" if ok else "FAIL"))
    return ok


def check_identity(written, merged_csv, merged_tex=None, m=None):
    """Check 2: every printed number in a per-source file equals the merged table's for that cell.

    The reference is results/work/ae_<view>_merged_cells.csv -- the merged-cells file this
    same run of the pipeline wrote one stage earlier, i.e. the same
    per-dataset values the merged table is built from, read back as printed strings ("%.3f", the
    house rounding).  The bold/italic marking is re-derived from those values and compared too, so
    the check covers the emphasis rule and not just the digits.  When ae_<view>_merged.tex is
    present it is used as an extra string-for-string reference.
    """
    print("\n=== check 2: printed-value identity against the merged table ===")
    m = m or load()                                       # same EST/TREES the renderer laid out with
    ok = True
    trees = list(m.TREES)                      # same tree order the renderer used
    for view, paths in written.items():
        # Not a list of our own: the same EST the renderer laid the columns out with, so this check
        # can never compare the printed 9/7-column table against a 7/6-column reference and call the
        # difference a bug.  (It used to spell the list out here, and silently did exactly that when
        # Median Sweep and EDy joined the tables on 2026-11-29.)
        ests = list(m.EST[view])
        ref = pd.read_csv(merged_csv[view], index_col=0)
        fam_of = ref["family"]
        ref = ref.drop(columns=["family"])
        ref.columns = pd.MultiIndex.from_tuples([tuple(c.split("|")) for c in ref.columns])
        ref = ref.reindex(columns=pd.MultiIndex.from_product([trees, ests]))
        per_raw, per_fam = {}, {}
        for tag, p in paths.items():
            for d, vals in parse_tex_rows(p, strip_markers=False).items():
                assert d not in per_raw, "%s: %s appears in two per-source files" % (view, d)
                per_raw[d] = vals
                per_fam[d] = tag
        bad_val, bad_mark = [], []
        for d in sorted(per_raw):
            if d not in ref.index:
                bad_val.append((d, "row not in the merged cells CSV"))
                continue
            assert fam_of[d] == per_fam[d], "%s: %s is in the %s file but the CSV says %s" % (
                view, d, per_fam[d], fam_of[d])
            vals = [float(x) for x in ref.loc[d].to_numpy(dtype=float)]
            row_min = min(vals)
            tree_min = {t: min(vals[i * len(ests):(i + 1) * len(ests)]) for i, t in enumerate(trees)}
            for i, cell in enumerate(per_raw[d]):
                t = trees[i // len(ests)]
                want = "%.3f" % vals[i]
                want_mark = ("bf" if abs(vals[i] - row_min) < 1e-12 else "") + \
                            ("it" if abs(vals[i] - tree_min[t]) < 1e-12 else "")
                shown = re.sub(r"\\text(?:bf|it)\{([^{}]*)\}", r"\1",
                               re.sub(r"\\text(?:bf|it)\{([^{}]*)\}", r"\1", cell))
                if shown != want:
                    bad_val.append((d, "%s col %d: %s vs %s" % (t, i, cell, want)))
                elif cell != _mark(want, want_mark):
                    bad_mark.append((d, i, cell, _mark(want, want_mark)))
        good = not bad_val and not bad_mark and sorted(per_raw) == sorted(ref.index)
        ok = ok and good
        print("  [%-10s] rows per-source=%d merged CSV rows=%d | values compared=%d | bad values=%d | "
              "bad emphasis=%d  %s" % (view, len(per_raw), len(ref), len(per_raw) * len(ests) * 3,
                                       len(bad_val), len(bad_mark), "PASS" if good else "FAIL"))
        for d, msg in bad_val[:5]:
            print("      %s: %s" % (d, msg))
        for d, i, a, b in bad_mark[:5]:
            print("      emphasis at %s col %d: file=%r expected=%r" % (d, i, a, b))
        if merged_tex and os.path.exists(merged_tex[view]):
            m_raw = parse_tex_rows(merged_tex[view], strip_markers=False)
            diff = [(d, i) for d in sorted(set(per_raw) & set(m_raw))
                    for i, (a, b) in enumerate(zip(per_raw[d], m_raw[d])) if a != b]
            ok = ok and not diff and sorted(per_raw) == sorted(m_raw)
            print("               vs ae_%s_merged.tex as well: %d rows, %d differing cells"
                  % (view, len(m_raw), len(diff)))
        else:
            print("               ae_%s_merged.tex is absent from the workspace; the merged cells CSV "
                  "is the reference (it holds the same values)" % view)
        sep = {tag: count_source_separators(p) for tag, p in paths.items()}
        assert all(v == 0 for v in sep.values()), "%s: a source separator leaked into %s" % (view, sep)
        print("               source-separator midrules in the per-source files: %s" % sep)
    print("  check 2: %s" % ("PASS" if ok else "FAIL"))
    return ok


def _mark(num, mark):
    if mark == "bfit":
        return r"\textit{\textbf{%s}}" % num
    if mark == "bf":
        return r"\textbf{%s}" % num
    if mark == "it":
        return r"\textit{%s}" % num
    return num


def main():
    render = build_percsource_renderer()
    m = load()
    merged_tex = {v: os.path.join(OUT, "ae_%s_merged.tex" % v) for v in ("binary", "multiclass")}
    merged_csv = {v: os.path.join(OUT, "ae_%s_merged_cells.csv" % v) for v in ("binary", "multiclass")}
    for v, p in merged_csv.items():
        assert os.path.exists(p), "missing reference cells %s; run build_merged_paper_tables.py first" % p

    parts, merged, cd_by, written = {}, {}, {}, {}
    print("\nbuilding per-source tables")
    for view in ("binary", "multiclass"):
        subs = {}
        for fam, tag in SOURCES:
            wide, _ = m.build_cells(fam, view)
            subs[tag] = wide
        parts[view] = (subs["paper"], subs["quapy"])
        merged[view] = pd.concat([subs["paper"], subs["quapy"]])
        assert EXPECTED_K[view] == len(merged[view].columns) == len(subs["paper"].columns), (
            "%s: caption k must be 3 trees x %d estimators = %d, got %d"
            % (view, len(m.EST[view]), EXPECTED_K[view], len(subs["paper"].columns)))
        for fam, tag in SOURCES:
            cd_by[(view, len(subs[tag]))] = m.cd(len(subs[tag].columns), len(subs[tag]))

    if not check_cd(cd_by, parts):
        print("\nSTOP: recomputed CD does not match the values verified this session. "
              "Check whether k (%s) or N (the rows of THIS table) "
              "is being taken from the wrong place. Nothing was written."
              % ", ".join("%d %s columns" % (k, v) for v, k in sorted(EXPECTED_K.items())))
        return 2

    print("\nwriting per-source tables")
    for view in ("binary", "multiclass"):
        written[view] = {}
        for fam, tag in SOURCES:
            wide = parts[view][SOURCES.index((fam, tag))]
            flat = wide.copy()
            flat.columns = ["%s/%s" % (m.TREE_LABEL[t], m.LABEL[e]) for t, e in wide.columns]
            _, p_all = m.friedman_p(flat)
            cd_all = m.cd(len(wide.columns), len(wide))
            cd_tree = m.cd(len(m.EST[view]), len(wide))
            path = os.path.join(OUT, "ae_%s_%s.tex" % (view, tag))
            render(view, wide, cd_all, cd_tree, p_all,
                   {"tag": tag, "phrase": PHRASE[tag]}, path)
            written[view][tag] = path
            print("      %-10s %-5s -> %s  rows=%d value-cols=%d (k=%d)  CD(all)=%.4f CD(per-tree)=%.4f"
                  % (view, tag, os.path.basename(path), len(wide), len(wide.columns),
                     len(wide.columns), cd_all, cd_tree))

    ok1 = check_row_counts(parts, merged)
    ok2 = check_identity(written, merged_csv, merged_tex, m)
    if not (ok1 and ok2):
        for view in written:
            for tag, p in written[view].items():
                os.remove(p)
                print("  removed unverified %s" % os.path.basename(p))
        print("\nSTOP: a check failed; the per-source tables were not left in place.")
        return 3
    print("\nall three checks passed; 4 tables in %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
