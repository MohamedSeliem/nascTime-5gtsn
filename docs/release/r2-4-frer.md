# R2-4 — native IEEE 802.1CB FRER (implementation and test report)

**Topology superseded by R2-6** ([`r2-6-frer-topology.md`](r2-6-frer-topology.md)): one DS-TT per UE, with duplicate elimination in an external TSN switch. This record describes the R2-4 state as merged.

**Base:** `m2/continuation` at `d11137d`.
**Stack:** OMNeT++ 6.5.0, INET 4.7.0, unmodified Simu5G 1.8.1.
**Scope:** downlink only, with no fork, no NR-DC and no nascTime C++.

## Implementation

| File | Content |
|---|---|
| `simulations/frer/FrerBridge.ned` (new) | **Translators:** one NW-TT and one DS-TT (`PassThroughTt`).<br>**Path A:** `upf → gnb1 → ue[0]`. **Path B:** `upf2 → gnb2 → ue[1]` (`gnb2.gateway = "upf2"`).<br>Each UE has its own Ethernet PDU session. |
| `examples/frer/omnetpp.ini` (new) | `FrerTwoPaths`, `FrerPathFailure` and `FrerOff` (path B's N6 link cut 0.4–0.7 s by `ScenarioManager`). M1 settings are reused by `include`. |
| `examples/frer/README.md`, `run.sh` (new) | The example |
| `examples/summarize.py` | `frer` summary and checks, with a small pcapng reader (per-port interface names, VLAN, R-TAG sequence number) |
| `bin/run-examples.sh`, `bin/nasctime-smoke` | `frer` / `ex-frer` added |
| `examples/README.md`, `INSTALL.md` | One row or line each |

**FRER configuration.** INET 4.7 `hasStreamRedundancy` in both TTs, configuration only:

| Function | Where | INET mechanism |
|---|---|---|
| Identification | NW-TT | `StreamIdentifier` packet filter on the `MacAddressReq`, `VlanReq` and `PcpReq` tags (destination MAC, VLAN 42, PCP 5). No packet-name matching, so no custom C++ was needed. |
| Sequence generation | NW-TT | `sequenceNumbering: true` |
| Replication | NW-TT | `StreamSplitter` → `memberA` / `memberB`.<br>`StreamEncoder` → VLAN 1 / VLAN 2 (R-TAG).<br>Static forwarding entries (`talker`, VLAN 1 → `eth0`; VLAN 2 → `eth1`). |
| Decoding | DS-TT | `StreamDecoder` by (port, VLAN) |
| Elimination | DS-TT | `StreamMerger` → `""` |
| Delivery | DS-TT | Static entries VLAN 1 / 2 → `eth2`.<br>`VlanPolicyLayer`: map VLAN 1 / 2 → 42 at `eth2`; per-port VLAN filters. |

**INET 4.7 behaviour found and handled.** Both are handled by configuration, not code:
- **A named merger output re-inserts an R-TAG.** It keeps the sequence number, and `StreamEncoder` adds an R-TAG whenever one is present. Mapping to `""` ends the stream.
- **The direction reverser copies the received encapsulation, R-TAG included, onto the forwarded frame.** This produced an R-TAG with sequence number 0 on every delivered frame. `directionReverser.reverser.excludeEncapsulationProtocols = ["ieee8021rtag"]` turns it off; INET's TSN showcases use the same parameter for the Q-tag.

**Limitation.** INET keeps one elimination history per merger output, so this configuration supports one protected stream per DS-TT. Several streams would need named outputs, and the delivered frames would then carry an R-TAG with INET 4.7.

## Results (1 s; 46 frames sent, the last at t = 1 s)

The evidence is the DS-TT per-port pcapng capture and the module counters.

| | Path A (DS-TT `eth0`) | Path B (DS-TT `eth1`) | Eliminated | To the talker | Delivered 0.41–0.70 s |
|---|---|---|---|---|---|
| `FrerTwoPaths` | 45, VLAN 1, R-TAG seq 0..44 | 45, VLAN 2, R-TAG seq 0..44 | 45 | 45, VLAN 42, no R-TAG | 14 |
| `FrerPathFailure` | 45, VLAN 1, seq 0..44 | 30, VLAN 2, none during the outage | 30 | 45 | 14 |
| `FrerOff` | 0 | 30, VLAN 42 | 0 | 30 | 0 |

**Requirement mapping:**

| Requirement | Evidence |
|---|---|
| The R-TAG crosses the Simu5G Ethernet PDU sessions | Sequence numbers 0..44 arrive at the DS-TT on both UE ports |
| Each member stream uses its designated path | `eth0` carries only VLAN 1, `eth1` only VLAN 2; gnb1 / gnb2 GTP-U 45 / 45 |
| Elimination | One frame per distinct sequence number to the talker, without the R-TAG; eliminated = received − distinct |
| Delivery during the outage | `FrerPathFailure` delivers 14 frames in the outage window, as `FrerTwoPaths` does. `FrerOff` delivers 0 and loses 15 frames. |

## Verification

| Check | Result |
|---|---|
| Clean clone: `make -j8` | rc 0, 0 warnings |
| Clean clone: `make smoke` (all scenarios, `ex-frer` included) | **PASS**, 60 checks |
| Clean clone: `bin/run-examples.sh` | **all 5 as expected** (bridge, gptp-tc, multi-ue, tas, frer) |
| Local tier-0 replica (19 workflow-declared suites) | **19 / 19**, 0 failed |
| Negative control m1: NW-TT forwards both members to `eth0` | 8 frer checks **FAIL** (path separation, numbering per path, elimination count, FrerOff, outage comparison) |
| Negative control m2: DS-TT without the R-TAG exclusion | the 2 elimination / delivery checks **FAIL** (R-TAG reaches the talker) |

**Not changed:**
- `src/`, `.github/`, `simulations/m1/`, `simulations/m2/`;
- upstream Simu5G and INET;
- configurations, evidence, verdicts, registries and gates.

These are engineering checks of a working build, not a scientific evaluation.
