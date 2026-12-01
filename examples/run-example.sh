#!/usr/bin/env bash
# Run one nascTime 2.0 example through bin/nasctime and print what it showed.
#   examples/run-example.sh <example dir> <config>...
# Results go to <example dir>/results/<config> (replaced on every run); the simulation log of each config is
# <example dir>/results/<config>.log. Needs the OMNeT++ environment and INET_ROOT / SIMU5G_ROOT, and a built nascTime.
set -euo pipefail
EX_DIR=$(cd "$1" && pwd); shift
ROOT=$(cd "$(dirname "$0")/.." && pwd)
NAME=$(basename "$EX_DIR")
cd "$EX_DIR"
rm -rf results && mkdir -p results
for cfg in "$@"; do
  echo "running $NAME / $cfg ..."
  if ! "$ROOT/bin/nasctime" -u Cmdenv -f omnetpp.ini -c "$cfg" --result-dir="$EX_DIR/results/$cfg" \
         --cmdenv-express-mode=true > "results/$cfg.log" 2>&1; then
    echo "$NAME / $cfg: the simulation failed; see $EX_DIR/results/$cfg.log" >&2
    tail -5 "results/$cfg.log" >&2
    exit 2
  fi
done
echo
python3 "$ROOT/examples/summarize.py" "$NAME" results
