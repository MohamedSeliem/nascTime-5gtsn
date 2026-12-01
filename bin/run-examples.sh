#!/usr/bin/env bash
# Run every nascTime 2.0 example (examples/*/run.sh) and report each one. Exit 0 when every example ran and showed
# what it is meant to show. Needs the OMNeT++ environment, INET_ROOT / SIMU5G_ROOT and a built nascTime (make).
ROOT=$(cd "$(dirname "$0")/.." && pwd)
failed=()
for ex in bridge gptp-tc multi-ue tas frer; do
  echo "================================================================ $ex"
  "$ROOT/examples/$ex/run.sh" || failed+=("$ex")
done
echo "================================================================"
if [ ${#failed[@]} -eq 0 ]; then echo "examples: all 5 as expected"; else echo "examples: FAILED: ${failed[*]}"; exit 1; fi
