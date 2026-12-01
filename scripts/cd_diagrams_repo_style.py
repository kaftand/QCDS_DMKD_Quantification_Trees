"""Draw the paper's critical-difference diagrams with repository code only.

House style, kept
-----------------
The published diagrams were drawn by autorank's ``cd_diagram`` as patched inside the read-only
upstream environment (the paper-style renderer this file replaces documents that route: two-tone
"Tree|Algorithm" labels, serif face, and the axis labelled every second rank instead of every
rank).  This session may not open that tree, so the same four behaviours are implemented here on
top of the *unpatched* autorank shipped in .venv — the geometry (rank positions, ticks, CD bar,
no-significance bars, label pitch) is taken from that function unchanged, and only these change:

  * the scale is labelled on every second integer rank (1, 3, 5, …), not at every 0.5 step;
  * each label is drawn as "Tree|" in the tree's colour followed by the algorithm in its own
    colour, split with measured advance widths so the two pieces sit exactly where one
    "Tree|Algorithm" string would have — see scripts/cd_diagram_colors.json for the palette and
    how it was recovered from the figures the repository already ships;
  * a serif face;
  * no title text inside the image: the critical difference, k and N belong in the caption
    (the same decision the paper-style renderer made, and cd_values.csv still carries them per label).

The critical difference is read from the manifest scripts/build_figure_cells_ms_edy.py wrote —
the same tabulated q-values the captions quote — and re-checked against
leafem.aggregate.stats.critical_difference, so a diagram cannot disagree with its own caption.
k is taken from the rank file, never assumed: adding Median Sweep and EDy moves it from 21 to 27
in the binary all-trees view.

Fidelity check (run it, do not trust the prose)
-----------------------------------------------
    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV MPLCONFIGDIR=$PWD/results/work/mpl \\
        .venv/bin/python scripts/cd_diagrams_repo_style.py --ranks-dir \\
        <ranks the published diagrams were drawn from> --outdir results/work/cd_ref_check

re-draws the diagrams from the ranks the *published* figures were made from — the mean-rank CSVs of
the run before Median Sweep and EDy joined the comparison — and the output can then be differenced
against paper/figures/*.png.  Those reference ranks are an artefact of the working repository's
analysis area, so this variant of the check runs only where they exist; the deposit carries the
result of it instead (the figures under paper/figures, sealed in paper/HASHES.txt).  What does run
here is the second half: ``--compare DIR`` differences a directory of drawings against
paper/figures/*.png and prints, per figure, the pixel-size delta and the count of pixels that moved
— which is how the regeneration above is checked.

Run (new figures)
-----------------
    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV \\
        MPLCONFIGDIR=$PWD/results/work/mpl \\
        .venv/bin/python scripts/cd_diagrams_repo_style.py \\
            --ranks-dir results/work/figures_msedy_2026-11-30/cd_diagrams \\
            --outdir paper/figures
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
from leafem.aggregate.stats import critical_difference  # noqa: E402

PALETTE_PATH = os.path.join(REPO, "scripts", "cd_diagram_colors.json")
PREFIX = {("_tree_gini", "Gini"), ("_tree_qcqb", "CQB"), ("_tree_qeb", "CEB")}


def read_manifest(path):
    m = pd.read_csv(path)
    return {r.label: (int(r.k), int(r.n), float(r.cd)) for r in m.itertuples()}


def diagram_names(ranks_index, label, trees_colours):
    """rank-file index entries -> the 'Tree|Algorithm' strings the diagram shows."""
    pal = load_palette()
    alias = pal.get("display_alias", {})
    prefix = next((tl for suf, tl in PREFIX if label.endswith(suf)), None)
    out = []
    for col in ranks_index:
        if "/" in col:
            tree, algo = col.split("/", 1)
        else:                                       # per-tree rank files list algorithms only
            assert prefix, f"{label}: cannot infer a tree for {col!r}"
            tree, algo = prefix, col
        assert tree in trees_colours, f"{tree!r} not in the palette's trees"
        shown = alias.get(algo, algo)
        assert shown in pal["algorithms"], f"{algo!r} (shown as {shown!r}) has no colour — add it to {PALETTE_PATH}"
        out.append((tree, shown))
    return out


def load_palette():
    return json.load(open(PALETTE_PATH))


#: Base figure size: the taller aspect the author asked for, and the size every published diagram
#: was drawn at (8.0 x 3.8 in, tight-bbox 2182x937 px at 300 dpi).
BASE_FIGSIZE = (8.0, 3.8)
#: The published 3.8 in was chosen when the label-heavy diagrams carried 21 ranks in two columns:
#: at that size the pitch between label rows is 47 px against 43 px of tallest label ink, so rows
#: never touched.  autorank's internal height grows 0.2 units per extra rank and 0.1 per extra
#: no-significance bar, and adding Median Sweep and EDy takes the binary diagrams to 27 ranks and
#: 12 groups — at a fixed 3.8 in those rows would sit 40 px apart, under the ink.  The figure is
#: therefore 3.8 in tall per REF_UNIT_HEIGHT units, floored at 3.8 in: every diagram whose labels
#: still fit (all per-tree ones and every multiclass one) keeps the published size exactly, and
#: only the binary k=27 diagrams grow.
REF_UNIT_HEIGHT = 4.15


def unit_height(n_labels, n_groups):
    """autorank's internal height in its own units, exactly as cd_diagram() computes it below."""
    linesblank = 0.2 + 0.2 + max(0, n_groups - 1) * 0.1
    return 0.4 + 0.25 + ((n_labels + 1) / 2) * 0.2 + max(2 * 0.2, linesblank)


def figure_size(n_labels, n_groups, base=BASE_FIGSIZE):
    return (base[0], round(max(base[1], base[1] * unit_height(n_labels, n_groups)
                               / REF_UNIT_HEIGHT), 2))


def cd_diagram(sorted_ranks, names, groups, cd, ax, width, pal, font_kw, tick_step, renderer):
    """autorank's cd_diagram geometry, with the two documented drawing-side changes."""
    from autorank._util import RankResult                        # noqa: F401  (kept for the type)

    def plot_line(line, color=None, **kwargs):
        ax.plot([pos[0] / width for pos in line], [pos[1] / height for pos in line],
                color=color or axis_colour, **kwargs)

    def plot_text(x, y, s, **kwargs):
        ax.text(x / width, y / height, s, **kwargs)

    axis_colour = pal.get("axis", "#000000")
    trees, algos = pal["trees"], pal["algorithms"]

    lowv = min(1, int(math.floor(min(sorted_ranks))))
    highv = max(len(sorted_ranks), int(math.ceil(max(sorted_ranks))))
    cline = 0.4
    textspace = 1
    scalewidth = width - 2 * textspace

    def rankpos(rank):
        return textspace + scalewidth / (highv - lowv) * (rank - lowv)

    linesblank = 0.2 + 0.2 + (len(groups) - 1) * 0.1
    distanceh = 0.25
    cline += distanceh
    minnotsignificant = max(2 * 0.2, linesblank)
    height = cline + ((len(sorted_ranks) + 1) / 2) * 0.2 + minnotsignificant

    ax.set_axis_off()
    ax.plot([0, 1], [0, 1], c="w")
    ax.set_xlim(0, 1)
    ax.set_ylim(1, 0)

    plot_line([(textspace, cline), (width - textspace, cline)], linewidth=0.7)
    bigtick, smalltick = 0.1, 0.05

    # Scale: a tick every half rank, big at integers; the axis is labelled every `tick_step`
    # integer ranks (published: 1, 3, 5 …) instead of at every 0.5 as unpatched autorank does.
    for a in list(np.arange(lowv, highv, 0.5)) + [highv]:
        tick = smalltick
        if a == int(a):
            tick = bigtick
            if (int(a) - lowv) % tick_step == 0:
                plot_text(rankpos(a), cline - tick / 2 - 0.05, str(int(a)),
                          ha="center", va="bottom", color=axis_colour, **font_kw)
        plot_line([(rankpos(a), cline - tick / 2), (rankpos(a), cline)], linewidth=0.7)

    left_n = math.ceil(len(sorted_ranks) / 2)
    axw = ax.get_window_extent(renderer=renderer).width

    def width_of(s, **kw):
        """Advance width of a string, in axes fractions — the unit the label positions use."""
        t = ax.text(0, 0, s, **kw)
        w = t.get_window_extent(renderer=renderer).width / axw
        t.remove()
        return w

    def two_tone(x, y, tree, algo, ha):
        """"Tree" + "|" + "Algorithm" butted together with measured advance widths, so the three
        pieces occupy exactly the box a single "Tree|Algorithm" string would have.  The pipe is
        drawn in black, as in every published diagram."""
        kw = dict(font_kw)
        wt = width_of(tree, color=trees[tree], **kw)
        wp = width_of("|", color=axis_colour, **kw)
        wa = width_of(algo, color=algos[algo], **kw)
        if ha == "right":
            ax.text(x, y, algo, ha="right", va="center", color=algos[algo], **kw)
            ax.text(x - wa, y, "|", ha="right", va="center", color=axis_colour, **kw)
            ax.text(x - wa - wp, y, tree, ha="right", va="center", color=trees[tree], **kw)
        else:
            ax.text(x, y, tree, ha="left", va="center", color=trees[tree], **kw)
            ax.text(x + wt, y, "|", ha="left", va="center", color=axis_colour, **kw)
            ax.text(x + wt + wp, y, algo, ha="left", va="center", color=algos[algo], **kw)

    for i in range(left_n):                          # left column, top -> bottom
        chei = cline + minnotsignificant + i * 0.2
        plot_line([(rankpos(sorted_ranks.iloc[i]), cline), (rankpos(sorted_ranks.iloc[i]), chei),
                   (textspace - 0.1, chei)], linewidth=0.7)
        two_tone((textspace - 0.2) / width, chei / height, names[i][0], names[i][1], "right")

    for i in range(left_n, len(sorted_ranks)):       # right column, bottom -> top
        chei = cline + minnotsignificant + (len(sorted_ranks) - i - 1) * 0.2
        plot_line([(rankpos(sorted_ranks.iloc[i]), cline), (rankpos(sorted_ranks.iloc[i]), chei),
                   (textspace + scalewidth + 0.1, chei)], linewidth=0.7)
        two_tone((textspace + scalewidth + 0.2) / width, chei / height,
                 names[i][0], names[i][1], "left")

    # CD bar
    begin, end = rankpos(lowv), rankpos(lowv + cd)
    plot_line([(begin, distanceh), (end, distanceh)], linewidth=0.7)
    plot_line([(begin, distanceh + bigtick / 2), (begin, distanceh - bigtick / 2)], linewidth=0.7)
    plot_line([(end, distanceh + bigtick / 2), (end, distanceh - bigtick / 2)], linewidth=0.7)
    plot_text((begin + end) / 2, distanceh - 0.05, "CD", ha="center", va="bottom",
              color=axis_colour, **font_kw)

    # no-significance bars
    side, no_sig_height, start = 0.05, 0.1, cline + 0.2
    for l, r in groups:
        plot_line([(rankpos(sorted_ranks.iloc[l]) - side, start),
                   (rankpos(sorted_ranks.iloc[r]) + side, start)], linewidth=2.5)
        start += no_sig_height


def draw_one(ranks_csv, label, k_n_cd, outdir, pal, font_pt, dpi, figsize=None, tick_step=2):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from autorank._util import RankResult, get_sorted_rank_groups

    ranks = pd.read_csv(ranks_csv, index_col=0)["mean_rank"]
    k, n, cd_ref = k_n_cd
    assert k == len(ranks), f"{label}: manifest k={k}, rank file has {len(ranks)}"
    cd = critical_difference(k, n)
    assert abs(cd - cd_ref) < 1e-6, f"{label}: manifest cd={cd_ref:.6f} recomputed cd={cd:.6f}"
    names = diagram_names(ranks.index, label, pal["trees"])

    result = RankResult._make([None] * len(RankResult._fields))
    result = result._replace(rankdf=pd.DataFrame({"meanrank": [float(v) for v in ranks.values]},
                                                 index=[f"{t}|{a}" for t, a in names]), cd=cd)
    sorted_ranks, _names, groups = get_sorted_rank_groups(
        result._replace(rankdf=result.rankdf.sort_values(by="meanrank")), False)

    plt.rcParams.update({"font.family": pal["font_family"],
                         "font.serif": pal["font_serif_chain"],
                         "pdf.fonttype": 42})
    font_kw = {"fontsize": font_pt, "family": pal["font_family"]}
    size = figure_size(len(sorted_ranks), len(groups)) if figsize is None else tuple(figsize)
    fig, ax = plt.subplots(figsize=size)
    cd_diagram(sorted_ranks, names, groups, cd, ax, 8, pal, font_kw, tick_step,
               fig.canvas.get_renderer())
    os.makedirs(outdir, exist_ok=True)
    wrote = []
    for ext in ("pdf", "png"):
        p = os.path.join(outdir, f"cd_diagram_{label}.{ext}")
        fig.savefig(p, bbox_inches="tight", dpi=dpi if ext == "png" else None)
        wrote.append(p)
    plt.close(fig)
    return k, n, cd, len(groups), size, wrote


def compare_with(outdir, refdir, dpi):
    """Pixel-level fidelity check of this renderer against the figures already in the paper."""
    from PIL import Image
    rows = []
    for f in sorted(glob.glob(os.path.join(outdir, "cd_diagram_*.png"))):
        ref = os.path.join(refdir, os.path.basename(f))
        if not os.path.exists(ref):
            rows.append((os.path.basename(f), "no reference", "", "", ""))
            continue
        a = np.asarray(Image.open(f).convert("L")).astype(int)
        b = np.asarray(Image.open(ref).convert("L")).astype(int)
        h = min(a.shape[0], b.shape[0])
        w = min(a.shape[1], b.shape[1])
        moved = int((np.abs(a[:h, :w] - b[:h, :w]) > 40).sum())
        rows.append((os.path.basename(f), f"{a.shape[1]}x{a.shape[0]}", f"{b.shape[1]}x{b.shape[0]}",
                     moved, round(100.0 * moved / (h * w), 3)))
    print(f"{'figure':45s} {'new px':>12s} {'published px':>13s} {'moved px':>9s} {'%':>6s}")
    for r in rows:
        print(f"{r[0]:45s} {str(r[1]):>12s} {str(r[2]):>13s} {str(r[3]):>9s} {str(r[4]):>6s}")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ranks-dir", default=os.path.join(REPO, "results/work/figures_msedy_2026-11-30",
                                                        "cd_diagrams"))
    ap.add_argument("--outdir", default=os.path.join(REPO, "paper", "figures"))
    ap.add_argument("--compare", default=None, help="directory of published PNGs to diff against")
    ap.add_argument("--font-pt", type=float, default=None, help="override the palette's type size")
    ap.add_argument("--dpi", type=int, default=None)
    ap.add_argument("--figsize", default=None,
                    help="WxH in inches.  Unset = the palette's base width with the height that "
                         "keeps the label rows apart (see figure_size); set it only to force one size")
    args = ap.parse_args()

    pal = load_palette()
    manifest = read_manifest(os.path.join(args.ranks_dir, "cd_values.csv"))
    files = sorted(glob.glob(os.path.join(args.ranks_dir, "*", "mean_ranks_*.csv")))
    assert files, f"no mean_ranks_*.csv under {args.ranks_dir}; run scripts/build_figure_cells_ms_edy.py"
    font_pt = args.font_pt if args.font_pt is not None else pal["font_pt"]
    dpi = args.dpi if args.dpi is not None else pal["png_dpi"]
    figsize = tuple(float(x) for x in args.figsize.lower().split("x")) if args.figsize else None
    for f in files:
        label = os.path.basename(f)[len("mean_ranks_"):-len(".csv")]
        view = os.path.basename(os.path.dirname(f))
        assert label in manifest, f"{label} missing from cd_values.csv"
        k, n, cd, ngroups, size, wrote = draw_one(f, label, manifest[label], args.outdir, pal,
                                                  font_pt, dpi, figsize, pal["tick_label_step_ranks"])
        print(f"  {view:11s} {label:34s} k={k:2d} N={n:3d} CD={cd:.4f} groups={ngroups:2d} "
              f"fig={size[0]}x{size[1]} -> " + ", ".join(os.path.basename(w) for w in wrote))
    if args.compare:
        print()
        compare_with(args.outdir, args.compare, dpi)


if __name__ == "__main__":
    main()
