#!/usr/bin/env bash
# Run the bridge example (about a minute or less) and print what it showed.
exec "$(dirname "$0")/../run-example.sh" "$(dirname "$0")" BridgeIdle BridgeLoaded
