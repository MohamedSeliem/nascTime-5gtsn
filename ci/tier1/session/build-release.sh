#!/usr/bin/env bash
# usage: bash build-release.sh <repo> <workspace>. Runs inside the opp_env session, after build-m2.sh. Builds the released
# nascTime library src/libnasctime.so with the top-level make (INSTALL.md step 2) against the workspace's OMNeT++ 6.5.0,
# INET 4.7.0 and Simu5G 1.8.1 trees, and checks that it links the workspace's own libINET.so and libsimu5g.so.
set -euo pipefail
REPO=$1; WSD=$2
bad() { echo "build-release precondition failed: $*"; exit 3; }
[[ "${OMNETPP_ROOT:-}" == "$WSD/omnetpp-6.5.0" ]] || bad "OMNETPP_ROOT=${OMNETPP_ROOT:-unset}"
[[ "${INET_ROOT:-}" == "$WSD/inet-4.7.0" ]] || bad "INET_ROOT=${INET_ROOT:-unset}"
[[ "${SIMU5G_ROOT:-}" == "$WSD/simu5g-1.8.1" ]] || bad "SIMU5G_ROOT=${SIMU5G_ROOT:-unset}"
[[ -f "$INET_ROOT/src/libINET.so" && -f "$SIMU5G_ROOT/src/libsimu5g.so" ]] || bad "libINET.so or libsimu5g.so missing"
[[ "$(command -v opp_makemake)" == "$OMNETPP_ROOT/bin/opp_makemake" ]] || bad "opp_makemake not from OMNETPP_ROOT"
make -C "$REPO" -j"$(nproc)"
L="$REPO/src/libnasctime.so"
[[ -f "$L" ]] || bad "src/libnasctime.so not built"
deps=$(ldd "$L")
grep -qF "$INET_ROOT/src/libINET.so" <<<"$deps" || { echo "$deps"; bad "libnasctime.so does not resolve the workspace libINET.so"; }
grep -qF "$SIMU5G_ROOT/src/libsimu5g.so" <<<"$deps" || { echo "$deps"; bad "libnasctime.so does not resolve the workspace libsimu5g.so"; }
echo "build-release: src/libnasctime.so built and linked against the workspace INET 4.7.0 and Simu5G 1.8.1"
