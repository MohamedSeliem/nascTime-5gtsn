#!/usr/bin/env bash
# Run the frer example (one to two minutes) and print what it showed.
exec "$(dirname "$0")/../run-example.sh" "$(dirname "$0")" FrerTwoPaths FrerPathFailure FrerOff \
  UplinkFrerTwoPaths UplinkFrerPathFailure UplinkFrerOff
