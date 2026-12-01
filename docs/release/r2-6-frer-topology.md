# R2-6 — FRER topology correction (implementation and test report)

**Base:** `m2/continuation` at `88fecfd` (R2-4 merged).
**Stack:** OMNeT++ 6.5.0, INET 4.7.0, unmodified Simu5G 1.8.1.
**Scope:** configuration and network only; no C++. Downlink FRER as in R2-4, with no new FRER mode.

## Change

R2-4 connected both UEs to one shared DS-TT, which did the duplicate elimination. Now each UE has its own DS-TT, and elimination happens in an external INET `TsnSwitch` where the paths converge (assessed in R2-5, with a scratch probe):

```
                 +-- eth0 -- upf  -- gnb1 ~~ ue[0] -- DS-TT[0] -- eth0 --+
listener -- NW-TT                                                        sw -- talker
                 +-- eth1 -- upf2 -- gnb2 ~~ ue[1] -- DS-TT[1] -- eth1 --+
```

| File | Change |
|---|---|
| `simulations/frer/FrerBridge.ned` | `dsTt` → `dsTt[2]`, one per UE. A new `sw` (INET `TsnSwitch`) sits between the DS-TTs and the talker. |
| `examples/frer/omnetpp.ini` | **NW-TT:** identification, sequence numbering and replication unchanged.<br>**`sw`:** the R2-4 elimination settings, moved unchanged from `dsTt` (decoder, merger → `""`, R-TAG excluded at the direction reverser, VLAN policy 1 / 2 → 42, static entries).<br>**DS-TT[k]:** no FRER function; a VLAN filter `[1, 2, 42]` and one static entry towards the switch.<br>**Captures:** pcapng at every port of both DS-TTs and the switch.<br>The three configurations and the path B interruption are unchanged. |
| `examples/summarize.py` | The `frer` checks read the DS-TT and switch captures and the switch's merger counter. A new check: each DS-TT forwards exactly what it receives (same frames, VLANs and R-TAGs). |
| `examples/frer/README.md`, `examples/README.md` | The new topology |
| `docs/release/r2-4-frer.md` | One line stating that this record supersedes its topology |

**Unchanged:**
- the other four examples, `bin/run-examples.sh` and `bin/nasctime-smoke`;
- `src/`, `.github/`, `simulations/m1/`, `simulations/m2/`;
- upstream Simu5G and INET;
- evidence, verdicts, registries and gates.

## Results (1 s; 46 frames sent, the last at t = 1 s)

| | DS-TT[0] in / out | DS-TT[1] in / out | `sw` `eth0` (path A) | `sw` `eth1` (path B) | Eliminated by `sw` | To the talker | Delivered 0.41–0.70 s |
|---|---|---|---|---|---|---|---|
| `FrerTwoPaths` | 45 / 45, identical | 45 / 45, identical | 45, VLAN 1, R-TAG seq 0..44 | 45, VLAN 2, R-TAG seq 0..44 | 45 | 45, VLAN 42, no R-TAG | 14 |
| `FrerPathFailure` | 45 / 45 | 30 / 30 | 45, seq 0..44 | 30, none during the outage | 30 | 45 | 14 |
| `FrerOff` | 0 / 0 | 30 / 30 | 0 | 30, VLAN 42, no R-TAG | 0 | 30 (15 lost) | 0 |

**What the results show:**

| Requirement | Evidence |
|---|---|
| Each UE has its own DS-TT | DS-TT[0] carries only path A's frames and DS-TT[1] only path B's |
| Both paths carry their R-tagged member streams | Path A carries only VLAN 1 and path B only VLAN 2, with consecutive sequence numbers |
| The DS-TTs don't eliminate | Each DS-TT forwards what it receives, with the same frames, VLANs and R-TAGs |
| The switch eliminates and delivers clean frames | One frame per sequence number, VLAN 42, no R-TAG; eliminated = received − distinct |
| FRER keeps delivery through the outage | Delivery continues during path B's outage |
| FRER-off comparison | Without FRER, 15 frames are lost |

## Verification

| Check | Result |
|---|---|
| Clean clone: `make -j8` | rc 0, 0 warnings |
| Clean clone: `make smoke` | **PASS**, 61 checks, 0 failed |
| Clean clone: `bin/run-examples.sh` | **all 5 as expected** |
| Local tier-0 replica (19 workflow-declared suites) | **19 / 19**, 0 failed |
| Negative control m1: the DS-TTs eliminate (FRER decode and merge enabled in them) | 9 frer checks **FAIL**; some of these runs also abort |
| Negative control m2: switch without the R-TAG exclusion | the 2 delivery checks **FAIL** (R-TAG reaches the talker) |

These are engineering checks of a working build, not a scientific evaluation.

**Limitations, as in R2-4:**
- one protected stream per eliminating switch;
- static forwarding;
- downlink only.

The switch is not time-aware, and the example uses no gPTP.
