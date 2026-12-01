# R2-8 — uplink gPTP, UE-to-UE synchronisation and uplink FRER (implementation and test report)

**Base:** `m2/continuation` at `edcee49` (R2-6 merged).
**Stack:** OMNeT++ 6.5.0, INET 4.7.0, unmodified Simu5G 1.8.1.
**Scope:** configuration and example checks only; no C++. The configurations come from the R2-7 assessment probes.

## Changes

| File | Change |
|---|---|
| `examples/gptp-tc/omnetpp.ini`, `run.sh` | `UplinkNoCorrection` and `UplinkTimeAware`, from `M2S5-passive` with the roles reversed.<br>**gPTP roles:** grandmaster `talker` (UE side), slave `listener`.<br>**DS-TT port:** Sync ingress, peer-delay requester toward the grandmaster. **NW-TT port:** Sync egress. |
| `examples/multi-ue/omnetpp.ini`, `run.sh` | `UeToUe` (`M2S72-B-q0-Ca-n2`, drifting clocks).<br>**gPTP roles:** grandmaster `talker[0]`; slaves `talker[1]` and `listener`.<br>**DS-TT 0:** Sync ingress, requester. **DS-TT 1 and NW-TT:** Sync egress. |
| `examples/frer/omnetpp.ini`, `run.sh` | `UplinkFrerTwoPaths`, `UplinkFrerPathFailure` (path B's N6 link, `upf2` → NW-TT, cut 0.4–0.7 s) and `UplinkFrerOff`.<br>**`sw`:** identifies, numbers and replicates. **DS-TTs:** transparent. **NW-TT:** decodes and eliminates, with the R2-6 elimination settings. |
| `examples/summarize.py` | Uplink gPTP and UE-to-UE checks. The FRER checks are generalised to both directions (`frer_direction`); the downlink checks are unchanged. |
| `bin/nasctime-smoke` | The `ex-*` scenarios run the new configurations |
| `examples/*/README.md`, `examples/README.md` | The new configurations and their reference output |

**Unchanged:**
- the five top-level examples and their existing configurations and checks;
- `src/`, `.github/`, `simulations/` (research configurations);
- upstream Simu5G and INET;
- evidence, verdicts, registries and gates.

## Results (reference build)

**Uplink gPTP** (3 s, ideal clocks; slave minus grandmaster, t ≥ 0.5 s):

| | Largest slave error | Syncs |
|---|---|---|
| `UplinkNoCorrection` | 46 004 µs | not corrected |
| `UplinkTimeAware` | 0.000 µs | 23 timestamped at the DS-TT, 23 corrected at the NW-TT; uplink residence median 20 ms, max 33 ms |

**UE-to-UE** (2 s, drifting clocks):

| Slave | Syncs corrected | Largest error, t ≥ 0.5 s | After convergence, t ≥ 1.5 s |
|---|---|---|---|
| `talker[1]` | 15 / 15 at DS-TT 1 | 4.4 µs | 0.001 µs |
| `listener` | 15 / 15 at the NW-TT | 3.9 µs | 0.002 µs |

**Uplink FRER** (46 frames sent):

| | NW-TT path A | NW-TT path B | Eliminated | To the listener | During the outage |
|---|---|---|---|---|---|
| `UplinkFrerTwoPaths` | 45, VLAN 1, seq 0..44 | 45, VLAN 2, seq 0..44 | 45 | 45, VLAN 42, no R-TAG | 15 |
| `UplinkFrerPathFailure` | 45 | 30 | 30 | 45 | 15 |
| `UplinkFrerOff` | 0 | 30 | 0 | 30 (15 lost) | 0 |

In every FRER run, each DS-TT forwarded exactly the frames it received, with the same VLANs and R-TAGs.

## Verification

| Check | Result |
|---|---|
| Clean clone: `make` | rc 0, 0 warnings |
| Clean clone: `make smoke` | **PASS**, 87 checks, 0 failed (46 s) |
| Clean clone: `bin/run-examples.sh` | **all 5 as expected** (50 checks), existing and new configurations |
| Existing configurations | report lines identical to the R2-6 run |
| Local tier-0 replica (19 suites) | **19 / 19**, 0 failed |
| Negative control: `UplinkTimeAware` without NW-TT Sync egress | 2 checks **FAIL** (no correction, slave not synchronised) |
| Negative control: `UeToUe` without DS-TT 1 Sync egress | 2 checks **FAIL** |
| Negative control: `UplinkFrerTwoPaths` without the NW-TT R-TAG exclusion | 1 check **FAIL** (R-TAG reaches the listener) |

These are engineering checks: one seed and short runs. They are not the research contract for uplink synchronisation (roadmap S7.2b: V0-UL, U0–U3), which stays deferred with the scientific evaluation.

**Limitations:**
- downlink and uplink FRER are never combined in one run;
- one protected stream per eliminating node;
- the FRER outage is on N6, not on the radio leg;
- in UE-to-UE, every TT that receives the Sync is configured as egress (the Sync is flooded to all sessions and to N6).
