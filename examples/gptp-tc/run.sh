#!/usr/bin/env bash
# Run the gptp-tc example (one to two minutes) and print what it showed.
exec "$(dirname "$0")/../run-example.sh" "$(dirname "$0")" NotTimeAware TimeAware UplinkNoCorrection UplinkTimeAware
