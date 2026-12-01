"""Validate the GFM pipe tables in generated markdown reports.

Why this exists
---------------
A shipped table generator once emitted a separator row one
cell shorter than its header: `"|---" + "---|" * (6 + has_p)` fuses the leading
`|---` with the first repetition, so it emits `6 + has_p` dash groups under a
`7 + has_p`-column header.  Nothing about the numbers was wrong — but in
GitHub-flavoured markdown a table whose delimiter row does not have exactly as
many cells as the header row is **not a table at all**: cmark-gfm, markdown-it
and GitHub itself fall back to a paragraph, so all eighteen ranking tables in
the report rendered as one wall of text.  pandoc is
looser and silently drops the trailing column instead, which is a worse failure
because it looks like it worked.

A broken separator moves no number, so every numeric assertion in this repo
passes over it.  The emitted *markdown* therefore gets checked too: every
generator here that writes a table calls :func:`assert_markdown_tables` on the text before
writing it, and `ci.sh` re-checks each markdown file that ships with this release, so the
defect above cannot come back unnoticed.

The rules (per table block; all enforced, all loud)
---------------------------------------------------
1. the block is preceded by a blank line (or starts the document) and followed
   by one (or ends the document) — a table that abuts prose is not a table;
2. the block has at least two lines and its second line is a valid delimiter
   row — so a whole table emitted as one giant line is rejected;
3. every row of the block has the same number of column delimiters as the
   header, counted escape-aware: a `\\|` inside a cell is content, not a
   delimiter;
4. the delimiter row has exactly as many dash groups as the header has columns,
   and every group looks like `---`, `:---`, `---:` or `:---:`;
5. no cell contains an unescaped `|`, and every row opens and closes with a
   delimiter pipe (a row that lost its tail is a truncated row, not a style
   choice, in these generators);
6. no tab, carriage return, non-breaking space, zero-width space or literal
   `\\n` / `\\r` / `\\t` two-character sequence anywhere inside a table row.

Usage: `python scripts/md_table_check.py FILE.md [FILE.md ...]` (exit 1 if any
file is bad), or import :func:`check_markdown_tables` / :func:`assert_markdown_tables`
from a generator.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# A delimiter-row cell may only be this (GFM: >=1 hyphen, optional alignment colons).
_DASH_GROUP = re.compile(r":?-+:?")
# Characters that silently change how a row parses, or that a viewer eats.
_BAD_CHARS = {"\t": "tab", "\r": "carriage return", "\u00a0": "non-breaking space",
              "\u200b": "zero-width space"}
_BAD_SEQUENCES = ("\\n", "\\r", "\\t")

USAGE = "usage: md_table_check.py FILE.md [FILE.md ...]"


def _split_pipe_row(line: str) -> tuple[list[str], bool, bool] | None:
    """Split a pipe-table row into cells, honouring backslash escapes.

    Returns `(cells, opens_with_pipe, closes_with_pipe)`, or None when the line
    is not a table row — i.e. when it neither opens nor closes with an
    *unescaped* `|`.  Prose that merely mentions a pipe ("Mean |recomputed -
    printed| AE ...") therefore never parses as a row, which is what keeps this
    checker from crying wolf on narrative text.
    """
    s = line.strip()
    cells: list[str] = []
    cur: list[str] = []
    opens = s.startswith("|")
    closes = False
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:              # `\|` is cell content, not a delimiter
            cur.append(s[i:i + 2])
            i += 2
            continue
        if c == "|":
            cells.append("".join(cur))
            cur = []
            closes = (i == n - 1)
            i += 1
            continue
        cur.append(c)
        i += 1
    cells.append("".join(cur))
    if not (opens or closes):
        return None
    if opens:
        cells = cells[1:]
    if closes:
        cells = cells[:-1]
    return cells, opens, closes


def _bad_chars(text: str) -> str | None:
    hits = [name for ch, name in _BAD_CHARS.items() if ch in text]
    hits += [f"literal {seq!r} sequence" for seq in _BAD_SEQUENCES if seq in text]
    return ", ".join(hits) or None


def check_markdown_tables(text: str, where: str = "<markdown>") -> list[str]:
    """Return one message per malformed table block; an empty list means all good."""
    lines = text.split("\n")
    parsed = [_split_pipe_row(l) for l in lines]
    problems: list[str] = []
    i = 0
    while i < len(lines):
        if parsed[i] is None:
            i += 1
            continue
        j = i
        while j + 1 < len(lines) and parsed[j + 1] is not None:
            j += 1

        def say(line_no: int, msg: str) -> None:
            problems.append(f"{where}:{line_no}: {msg}")

        if j == i:                                # a lone '|' line: no delimiter row at all
            say(i + 1, "lone table row with no delimiter row under it — a viewer renders "
                       f"this as a paragraph, not a table: {lines[i][:70]!r}")
            i = j + 1
            continue
        if i > 0 and lines[i - 1].strip() != "":
            say(i, f"table not preceded by a blank line (previous line is "
                   f"{lines[i - 1][:60]!r}) — most renderers then swallow the table "
                   f"into that paragraph")
        if j + 1 < len(lines) and lines[j + 1].strip() != "":
            say(j + 2, f"table not followed by a blank line (next line is "
                       f"{lines[j + 1][:60]!r})")

        header = parsed[i][0]
        sep_cells = parsed[i + 1][0]
        sep_width_reported = False
        if not (sep_cells and all(_DASH_GROUP.fullmatch(c.strip()) for c in sep_cells)):
            say(i + 2, f"second line of the table is not a delimiter row: "
                       f"{lines[i + 1][:70]!r} (every cell must look like '---') — the "
                       f"block renders as a paragraph")
        elif len(sep_cells) != len(header):
            sep_width_reported = True
            say(i + 2, f"delimiter row has {len(sep_cells)} dash group(s) but the header "
                       f"has {len(header)} column(s) — a GFM table with a ragged "
                       f"delimiter row is not a table at all")

        for k in range(i, j + 1):
            cells, opens, closes = parsed[k]
            tag = "header" if k == i else ("delimiter" if k == i + 1 else "row")
            if len(cells) != len(header) and not (k == i + 1 and sep_width_reported):
                how = ("missing leading '|'" if not opens else
                       "missing closing '|'" if not closes else
                       "unescaped '|' inside a cell, or a row of a different width")
                say(k + 1, f"{tag} has {len(cells)} cell(s), header has "
                           f"{len(header)} ({how}): {lines[k][:70]!r}")
            elif not (opens and closes):
                say(k + 1, f"{tag} is not fenced by a '|' at both ends: {lines[k][:70]!r}")
            for cell in cells:      # defensive: the escape-aware split above already
                if re.search(r"(?<!\\)\|", cell):   # guarantees this, keep it anyway
                    say(k + 1, f"{tag} cell contains an unescaped '|': {cell.strip()[:60]!r}")
            bad = _bad_chars(lines[k])
            if bad:
                say(k + 1, f"table row contains {bad}: {lines[k][:70]!r}")
        i = j + 1
    return problems


def assert_markdown_tables(text: str, where: str = "<markdown>") -> None:
    """Generator-side gate: refuse to emit a document with a malformed table."""
    problems = check_markdown_tables(text, where)
    if problems:
        raise SystemExit(f"markdown table check FAILED — refusing to write "
                         f"{where}:\n  " + "\n  ".join(problems))


def check_file(path: str | Path) -> list[str]:
    p = Path(path)
    return check_markdown_tables(p.read_text(encoding="utf-8"), str(p))


def count_tables(text: str) -> int:
    lines = text.split("\n")
    parsed = [_split_pipe_row(l) for l in lines]
    return sum(1 for k, r in enumerate(parsed)
               if r is not None and (k == 0 or parsed[k - 1] is None))


def main(argv: list[str]) -> int:
    if not argv:
        print(USAGE)
        return 2
    bad = 0
    for a in argv:
        problems = check_file(a)
        n = count_tables(Path(a).read_text(encoding="utf-8"))
        if problems:
            bad += 1
            print(f"FAIL {a}  ({n} table block(s))")
            for p in problems:
                print(f"  {p}")
        else:
            print(f"ok   {a}  ({n} table block(s) checked)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
