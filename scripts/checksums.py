"""R-STEP-3 data contract + env lock artefacts.

    python scripts/checksums.py write          # results/data_checksums.sha256
    python scripts/checksums.py check
    python scripts/checksums.py env            # results/env_lock.json (env hash + versions)

The checksum registry is the contract: upstream ``prep.py`` scripts re-download from UCI
and are best-effort (plan §8), but the arrays behind every published row are pinned by
these digests, and ``leafem.data.helpers.get_xy`` is what consumes them.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from leafem.provenance import (  # noqa: E402
    check_data_checksums,
    env_report,
    write_data_checksums,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["write", "check", "env"])
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--manifest", default=None)
    args = ap.parse_args()

    if args.cmd == "write":
        out = write_data_checksums(
            Path(args.manifest) if args.manifest else None,
            Path(args.data_dir) if args.data_dir else None,
        )
        n = len(out.read_text().splitlines()) - 1
        print(f"wrote {out} ({n} entries)")
        return 0

    if args.cmd == "check":
        rep = check_data_checksums(
            Path(args.manifest) if args.manifest else None,
            Path(args.data_dir) if args.data_dir else None,
        )
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1

    if args.cmd == "env":
        rep = env_report()
        out = REPO_ROOT / "results" / "env_lock.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(rep, indent=2))
        print(f"wrote {out}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
