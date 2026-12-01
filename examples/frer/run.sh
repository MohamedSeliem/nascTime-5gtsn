#!/usr/bin/env bash
# Run the frer example (about a minute or less) and print what it showed.
exec "$(dirname "$0")/../run-example.sh" "$(dirname "$0")" FrerTwoPaths FrerPathFailure FrerOff
