#!/usr/bin/env bash
# Cancel the nightly chain: kill the queued run so it never fires, which also means it
# never schedules a successor.  Running jobs are left alone.
set -euo pipefail
ids=$(squeue -u "$USER" -n leafem-ci -h -o "%i" || true)
if [ -z "$ids" ]; then echo "nothing queued under job name leafem-ci"; exit 0; fi
# shellcheck disable=SC2086
scancel $ids
echo "cancelled: $ids"
