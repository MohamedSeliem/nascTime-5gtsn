# R2-1 — v2 build and launcher integration (technical record)

**Base:** `m2/continuation` at `53875a1`.
**Stack:** OMNeT++ 6.5.0, INET 4.7.0, unmodified Simu5G 1.8.1.

## Problem (gap analysis of 1 Dec 2026)

- The top-level `make` compiled the legacy v1 nodes (`src/nasctime/nodes`) into `libnasctime` together with the v2 modules.
- The legacy NED does not load on Simu5G 1.8.1: `NRUeDsTt` redeclares a scalar `ethg`, while 1.8.1's `NrUe` provides `eth[]` / `ethg[]` natively.
- `bin/nasctime` put the legacy packages on the NED path, so **every** scenario failed through the launcher, v2 ones included, unless the user added `-x nasctime.nodes`.
- `make tests` pointed to a non-existent `tests/fingerprint`.
- The research runners build a separate `libnasctime_m2` with `src/nasctime/m2/build.sh`, whose fallback paths name OMNeT++ 6.4.0.

## Changes

| File | Change |
|---|---|
| `Makefile` | `make` builds `src/libnasctime.so` with every v2 module and excludes the legacy nodes from compilation (`-Xnasctime/nodes`; the sources stay).<br>`make smoke` / `make tests` run `bin/nasctime-smoke`.<br>`make m2lib` builds the research-runner library with this environment's OMNeT++ and INET, so `build.sh`'s fallback paths are never used. |
| `bin/nasctime`, `bin/nasctime_dbg` | NED path `src:simulations:$SIMU5G_ROOT/src:$INET_ROOT/src`. The legacy `tests/` folder is no longer on it.<br>The legacy packages are excluded (`-x nasctime.nodes;nasctime.simulations.demos;nasctime.tests`), merged with any user `-x`.<br>`NASCTIME_NED_EXCLUDE` overrides the list.<br>Clear errors when `INET_ROOT` / `SIMU5G_ROOT` or the library are missing. |
| `bin/nasctime-smoke` (new) | Engineering smoke test (below) |
| `INSTALL.md` | A v2 build-and-run section at the top; the v1 instructions are kept below it, labelled legacy |
| `simulations/m2/check/test_m2s72_a6.py` | The A6 changed-file inventory is scoped to the paths it protects (`src/`, `simulations/m1/`, `simulations/m2/`, `simulations/results/`, `simulations/nt_results.sh`, `docs/migration/`, `.github/`, `ci/`). It was repository-wide, so it rejected any release file. Every A6-declared path is inside the scope, and every other assertion is unchanged. The control test now also asserts that an out-of-scope change (`Makefile`, `bin/`) is ignored while an in-scope one (`simulations/m2/omnetpp.ini`) is still rejected. |

**Not changed:**
- `src/` (legacy and v2), `tests/`, `simulations/demos`;
- `src/nasctime/m2/build.sh`. It lives in the `src/` tree that the A4a, A4b, A5 and A6 preservation tests pin, and every research runner uses it. Its fallback paths are bypassed by `make m2lib`, and the runners always pass `OMNETPP_ROOT` / `INET_ROOT`;
- upstream Simu5G, configurations, evidence, verdicts, registries, production gates and CI.

**Legacy v1:** all 94 tracked files under `src/nasctime/nodes`, `tests/` and `simulations/demos` are unchanged and available. The released v1 state remains the tag `v1.0`.

## The smoke test (`bin/nasctime-smoke`)

Each scenario runs for a short simulated time through `bin/nasctime` with no extra options. The checks read the run's own outputs: scalars, TT logs and gate vectors.

| Scenario | Configuration | Checks |
|---|---|---|
| `classes` | — | The launcher loads the library. The v2 classes are registered (`TtClock`, `TtGateClock`, `TtEpochGate`, `TtPdelayEngine`, `TtSyncIngress`, `TtSyncEgress`, `TtTimestampProcessor`, `TtSyncMonitor`). No legacy v1 class is registered. |
| `m1-bridge` | M1 `S2`, 1 s | Native Ethernet PDU session bridge with the TTs:<br>• DL and UL application packets received;<br>• GTP-U packets at the gNB and the UPF;<br>• frames through the DS-TT and NW-TT relays. |
| `m2-gptp` | `M2S5`, 2 s | NW-TT Sync ingress rows, NW-TT pdelay measurements, and DS-TT `corrected` rows. Every correction must have residence > 0 and `correctionField` set. |
| `multi-ue` | `M2S72-H-q0-Ca-n2`, 1 s | Two UEs with load on UE 1. For each DS-TT, its Syncs are corrected; each UE receives data; UL data is received. |
| `tas` | `TAS-tt` (M2B-3), 1 s | `gateState` changes at the NW-TT and both DS-TTs, with the gates driven by the TT gate clocks. Traffic crosses the gated bridge to both UEs. |

## Verification

| Check | Result |
|---|---|
| Clean clone of the R2-1 commit: `make -j4` | rc 0, **0 warnings**. Only `nasctime/m2` sources are compiled. |
| `make smoke` on the clean clone | **PASS**, 21 / 21 checks, about 15 s |
| Negative control: legacy packages back on the NED path (`NASCTIME_NED_EXCLUDE=""`) | smoke **FAIL** (the legacy NED error); the exclusion is what makes v2 work |
| A user `-x` is merged, not replacing the legacy exclusion | S1 runs to its time limit |
| `make m2lib`, then `make` and `make smoke` in the same tree | Both libraries build; smoke PASS |
| Legacy sources | 0 changed files under `src/`, `tests/`, `simulations/demos` |
| Regression: local tier-0 replica, all 19 suites at their declared lines | **19 / 19, 0 failed**. These include A3 30 / 30 (the research batch runner, stub tools), A4a 14 / 14, A4b 16 / 16, A5 21 / 21 and A6 22 / 22. |
| Research-runner invocation (`libnasctime_m2` from `make m2lib`, the runners' `opp_run … -x nasctime.nodes` form, `M2S72-E0vN-q0-one0-n2-f1`) | runs to its time limit |
| A6 scope mutations (scope widened to everything; scope without `simulations/m2/`) | detected (A6 20 / 22 and 21 / 22) |

## Note: M1 S1 packet counts (1 s run)

**Setup.** Each direction has two 20 ms sources: 46 + 45 = 91 packets sent, the first at 0.1 s and the last exactly at t = 1.000 s.

**Downlink** (listener → talker): 90 received. The DS-TT path delay is a constant 5 ms, so the packet sent at t = 1.000 s cannot arrive before the run ends.

**Uplink** (talker → listener): 88 received. The UL delay varies between 6 and 47 ms (BSR / grant cycle; M1 limitation L4), and the last reception is at 0.983 s. The last few UL packets are still in flight.

**These are end-of-run effects, not losses.** The gap is the same for 1 s, 3 s and 5 s runs:

| Run | DL sent / received | UL sent / received |
|---|---|---|
| 1 s | 91 / 90 | 91 / 88 |
| 3 s | 291 / 290 | 291 / 289 |
| 5 s | 491 / 490 | 491 / 488 |

A real loss rate would make the gap grow with the run length.

**Sink counters.** The sinks' `droppedPackets:count` equals their received count exactly (88 / 90, 289 / 290, 488 / 490). The sink consumes every packet it receives; that counter is not network loss.
