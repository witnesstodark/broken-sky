#!/usr/bin/env bash
# Build the editor target from any working directory. Linux twin of Tools/build.ps1. Run setup.py first.
set -euo pipefail

dry_run=0
engine=""
for arg in "$@"; do
  if [[ "$arg" == '--dry-run' ]]; then
    dry_run=1
  elif [[ -z "$engine" ]]; then
    engine="$arg"
  fi
done
engine="${engine:-${BROKEN_SKY_ENGINE:-}}"
if [[ -z "$engine" ]]; then
  echo 'Set BROKEN_SKY_ENGINE to the folder containing Engine.' >&2
  exit 1
fi

project="$(cd "$(dirname "$0")/../.." && pwd)/BrokenSky.uproject"
script="$engine/Engine/Build/BatchFiles/RunUBT.sh"

args=(BrokenSkyEditor Linux Development "-Project=$project" -WaitMutex)

if [[ "$dry_run" -eq 1 ]]; then
  echo "$script" "${args[@]}"
  exit 0
fi

if [[ ! -f "$script" ]]; then
  echo "Missing $script" >&2
  exit 1
fi

exec "$script" "${args[@]}"