"""Every markdown table in a generated report must actually parse as a GFM table.

Why this exists: commit 982dc13 emitted results/paper_tables_replicated.md with all
eighteen ranking tables built by a hand-written delimiter row,
`"|---" + "---|" * (6 + has_p)`.  The leading `"|---"` fuses with the first repetition,
so the row carried one dash group FEWER than the eight-column header.  Every number in
the file was right; the tables were not tables — GFM rejects a table whose delimiter
row is not exactly as wide as its header, so viewers printed a wall of pipes.  No
numeric assertion in this repo can see that, so the markdown itself is asserted here.

Two directions are tested, because a validator that silently stops validating is the
same bug wearing a hard hat:

* the committed reports are well-formed (blank-line fenced, rectangular, delimiter row
  as wide as its header, no unescaped '|', no tabs/CR/NBSP/literal \\n inside a row);
* each of the ways a generator can break a table is still caught.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from md_table_check import check_markdown_tables, count_tables  # noqa: E402

# Committed reports that ship tables.  The first three are emitted by scripts/
# reproduce_paper_tables.py and scripts/compare_variant.py — those generators now gate
# their own output — and the last two are hand-written prose that still has to render.
# All five are checked, because a viewer cannot tell which kind of file it is parsing.
REPORTS_WITH_TABLES = [
    "results/paper_tables_replicated.md",
    "results/variant_vs_frozen_s1.md",
    "results/variant_vs_frozen_s5.md",
    "results/variant_conclusions.md",
    "results/README.md",
]

GOOD = "| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n"

BROKEN = {
    "delimiter row shorter than the header (the 982dc13 defect)":
        "| a | b | c |\n|---|---|\n| 1 | 2 | 3 |\n",
    "delimiter row longer than the header":
        "| a | b | c |\n|---|---|---|---|\n| 1 | 2 | 3 |\n",
    "separator row with no pipes at all":
        "| a | b | c |\n--- --- ---\n| 1 | 2 | 3 |\n",
    "no blank line before the table":
        "prose\n" + GOOD,
    "no blank line after the table":
        GOOD + "prose\n",
    "unescaped '|' inside a cell":
        "| a | b | c |\n|---|---|---|\n| 1 | 2 (1) | 3 | x |\n",
    "row missing its closing pipe":
        "| a | b | c |\n|---|---|---|\n| 1 | 2 | 3\n",
    "whole table on one line":
        "| a | b ||---|---|| 1 | 2 |\n",
    "tab inside a row":
        "| a | b | c |\n|---|---|---|\n| 1\t| 2 | 3 |\n",
    "literal backslash-n instead of a newline":
        "| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\\n| 4 | 5 | 6 |\n",
    "non-breaking space inside a row":
        "| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n".replace("2 ", "2 "),
}


class ReportsAreTables(unittest.TestCase):
    def test_generated_reports_parse_as_tables(self):
        for rel in REPORTS_WITH_TABLES:
            path = REPO / rel
            self.assertTrue(path.is_file(), f"{rel} is committed and missing")
            text = path.read_text(encoding="utf-8")
            self.assertGreater(count_tables(text), 0, f"{rel} has no tables to check")
            self.assertEqual([], check_markdown_tables(text, rel), f"{rel} has a bad table")

    def test_escaped_pipe_in_a_cell_is_legal_and_not_counted_as_a_column(self):
        # The recipes table has `mean \|Δ\|` — content, not structure.
        text = "| t | mean \\|Δ\\| |\n|---|---|\n| a | 0.00031 |\n"
        self.assertEqual([], check_markdown_tables(text, "escape.md"))


class ValidatorStillValidates(unittest.TestCase):
    def test_control_table_is_clean(self):
        self.assertEqual([], check_markdown_tables(GOOD, "good.md"))

    def test_every_broken_shape_is_still_caught(self):
        for name, text in BROKEN.items():
            with self.subTest(shape=name):
                self.assertTrue(check_markdown_tables(text, "broken.md"),
                                f"validator stopped catching: {name}")

    def test_the_shipped_982dc13_defect_is_what_this_catches(self):
        # Rebuild the exact generator expression that caused it, and prove the validator
        # rejects what it produced: "|---" + "---|" * (6 + has_p) emits ncol-1 groups.
        for has_p, ncol in ((True, 8), (False, 7)):
            sep = "|---" + ("---|" * (6 + has_p))
            header = "| " + " | ".join(f"c{i}" for i in range(ncol)) + " |"
            body = "| " + " | ".join(["1"] * ncol) + " |"
            text = "\n".join([header, sep, body, ""])
            self.assertEqual(sep.count("|") - 1, ncol - 1, "the off-by-one reproduces here")
            self.assertTrue(check_markdown_tables(text, "982dc13.md"),
                            f"has_p={has_p}: validator let the 982dc13 shape through")
            fixed = "|" + "|".join(["---"] * ncol) + "|"
            self.assertEqual([], check_markdown_tables(
                "\n".join([header, fixed, body, ""]), "fixed.md"))


if __name__ == "__main__":
    unittest.main()
