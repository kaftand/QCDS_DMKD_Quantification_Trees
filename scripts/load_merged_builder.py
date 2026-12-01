"""Load scripts/build_merged_paper_tables.py as a module WITHOUT executing it.

The committed builder is the single acceptable source of the house table style and of the filtering
recipe, but its last line is a bare ``main()`` call, so importing it would rebuild every table as a
side effect (and re-read ~4.4M raw rows).  This helper reads the file, drops that final call, and
executes the rest verbatim, compiled with the real path so tracebacks and linecache still point at
the committed source.

Nothing here edits or copies the builder: it hands back the module object, whose ``read_arm``,
``build_cells``, ``tex_table``, ``rank_rows``, ``cd``, ``friedman_p``, ``TREES``, ``TREE_LABEL``,
``LABEL`` and ``EST`` are the committed objects.
"""
import os
import types

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(REPO, "scripts", "build_merged_paper_tables.py")
_CACHE = {}


def load():
    """The committed builder as a module, with its module-level main() call removed."""
    if "m" in _CACHE:
        return _CACHE["m"]
    with open(PATH) as fh:
        lines = fh.readlines()
    hits = [i for i, ln in enumerate(lines) if ln.strip() == "main()"]
    assert len(hits) == 1, f"expected exactly one bare main() call in {PATH}, found {len(hits)}"
    cut = hits[0]
    trailing = [ln for ln in lines[cut + 1:] if ln.strip()]
    assert not trailing, f"unexpected content after main() at line {cut + 1}: {trailing}"
    # Everything above the final call keeps its committed line numbers; only that call is dropped.
    src = "".join(lines[:cut] + [ln for ln in trailing])
    mod = types.ModuleType("merged_builder_noexec")
    mod.__file__ = PATH
    exec(compile(src, PATH, "exec"), mod.__dict__)              # noqa: S102 - committed source, no main()
    _CACHE["m"] = mod
    return mod


def source_text():
    with open(PATH) as fh:
        return fh.read()


def function_text(name):
    """The committed source of one top-level def, verbatim, for surgical transformation."""
    import re
    txt = source_text()
    m = re.search(r"(?ms)^def %s\(.*?(?=^def |^main\(\)|\Z)" % re.escape(name), txt)
    assert m, "function %s not found in %s" % (name, PATH)
    return m.group(0)


if __name__ == "__main__":
    m = load()
    print("loaded", m.__file__)
    print("names:", sorted(n for n in vars(m) if not n.startswith("__"))[:20])
