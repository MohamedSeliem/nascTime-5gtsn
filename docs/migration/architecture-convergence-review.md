# nascTime 2.0 — Architecture convergence and development-completion review

**Status: revision 1 (step 163-R1), accepted in principle by the maintainer with corrections; documentation only. No implementation code, configuration, frozen record or acceptance decision is changed.**

**Revision 1 (163-R1) applies the maintainer's corrections:**
1. Verified facts are separated from proposed directions (§1).
2. The S-CFG/3 recommendation is refined into one schema architecture with incremental capability delivery (IF-1).
3. Dispositions MD-1 … MD-7 are recorded as current planning dispositions (§4.6).
4. The RNG-probe interpretation is corrected (F-10).
5. The PR sequence is provisional (§6); the dependency graph (§4.5) is the primary planning artefact.
6. The scope stays documentation only.

**Baseline:** `m2/continuation` at `e413d83` (PR #19 merged, 25 Nov 2026).

**Purpose.** Before A4 starts, this review:
- verifies the merged work against the source;
- maps component responsibilities and the interfaces between them;
- resolves the cross-package dependencies of the remaining development (A4–A6, B, C, D, E4);
- defines what "development complete" means for each package.

The target is a **development-complete release candidate (level 2)**. Independent scientific validation (level 3) follows when the maintainer returns, and is out of scope here.

**Relation to existing records.** This document does not restate them:
- package definitions: `travel-development-plan.md` §2;
- the order and held queue: `remaining-work-roadmap.md` §3–§4;
- status: `authoritative-migration-status.md` §9;
- decisions: `migration-decisions-register.md`, DR-01 … DR-18.

It adds only:
- the findings (§1);
- the interface agreements needed before code (§4.1);
- the per-package completion criteria (§5);
- a provisional PR sequence (§6), subordinate to the dependency graph (§4.5);
- risks (§7);
- a release-candidate checklist (§8).

New labels are **F-x** (finding), **IF-x** (interface agreement) and **MD-x** (planning disposition). They do not renumber anything.

**Method.**
- Read the four migration records above and the M2B-1 … M2B-5 records.
- Inventoried `src/`, `simulations/m2/` (NED, ini, `tools/`, `check/`, `scfg/`, `m2b*/`; `check/` holds about 41 000 lines of Python), `.github/workflows/` and `ci/tier1/` at the baseline.
- Every claim in §1 cites a file. Nothing was built or run, except one pure-Python suite (`test_bridge_delay.py`, 33 / 33, run to classify it for F-14).

**Source limits.** The M2-A design documents that define the S7.2b, S7.3 and M3 interfaces are private (class R, `document-index.md` §4.2): `m2-s7-roadmap.md` §5.3 / §5.4 / §9, `m2-s7.2a-design.md` §7 and `revised-migration-roadmap.md` §1. Where this review depends on them, it says so (F-11, MD-6).

---

## 1. Findings: the actual baseline

### 1.1 Verified against the records

**How to read this table.**
- The **Finding** and **Evidence** columns are verified against the inspected source at the baseline.
- The **Assessment** column is interpretation:
  - "proposed direction" means a preference that still requires contract verification (the reviewed design contract, or a probe) before it binds any implementation;
  - "consequence" means a direct implication of the verified fact.

| # | Finding (verified) | Evidence | Assessment |
|---|---|---|---|
| F-1 | **The records lag the source.** A2 is merged (PR #19, `e413d83`), with per-UE RNG isolation and 17 tests. Status §9.2 and roadmap §3.3 still say "pending review". | `git log`; roadmap §3.3 A2 row | A one-line status update in the next documentation PR. Not done here, to keep this PR to the review itself. |
| F-2 | **Two code layers share the tree.**<br>• The active 2.0 library is `src/nasctime/m2` (50 source files, about 6 600 lines). It is built alone by `src/nasctime/m2/build.sh` and by tier-1 (`ci/tier1/session/build-m2.sh`).<br>• A **legacy layer** is also present: `src/nasctime/nodes/` (`NwTt`, `DsTt` with their translators, `TsnAf`, `StaticBmca`, `GptpSideband`, `frer/FrerReplicator`, `FrerRecovery`, `IFrerTransportBinding`, `NrDcMux`), plus `simulations/demos/`, `tests/*_test` and the root `Makefile` target `tests` (which refers to the missing `tests/fingerprint`). | `build.sh` and `build-m2.sh` build only `m2/`; the 2.0 runners load NED with `-x nasctime.nodes` (e.g. `m2s72.sh` lines 121, 131); `nasctime.nodes` is imported only by `simulations/demos/*` | The legacy names coincide with planned 2.0 functions: TSN AF, StaticBmca, GptpSideband, FRER recovery, the DS-TT translator. This risks wrong reuse, confused reviews and a misleading release tree (R-A1). |
| F-3 | **The 2.0 NW-TT / DS-TT are composed by configuration, not by node type.**<br>• Both are `nasctime.tt.PassThroughTt`, an INET `TsnSwitch` with every TSN feature off.<br>• Their behaviour comes from typename assignments in the ini files: `eth[1].measurementLayer` = `TtTimestampLayer`; `eth[1].trafficConditionerLayer` = `TtPtpPort`, with submodules `engine`, `syncIn` / `syncOut`, `ttClock` (`TtClock`) and `monitor` (`TtSyncMonitor`); the switch-level `clock` = `TtGateClock`; the Qbv gates = `TtEpochGate`.<br>• The TSN-side port is an INET `LayeredEthernetInterface` with `StreamingTransmitter` / `DestreamingReceiver`. | `M2S72Bridge.ned`; `PassThroughTt.ned`; `m2s72.ini` lines 115–342 and 2590–2593 | **Consequence:** this is the TT architecture of every accepted 2.0 configuration.<br>**Proposed direction:** compose new TT functions (VLAN translation, FRER elements, S7.3 detection) the same way, by configuration, before considering new node types. **Not assumed:** that each such function fits an *existing* slot. The placement of each one is decided by its own contract in the IF-3 review; a new slot, a bridging-layer element or a new module remains possible. |
| F-4 | **Three configuration emitters with fixed roles.**<br>• `tools/m2s72_gen.py` (accepted) writes `m2s72.ini`.<br>• `tools/m2s72s5_gen.py` imports it unchanged and writes `m2s72s5.ini` (Stage 5).<br>• `tools/tsnaf_compile.py` (S-CFG/1 bearer, S-CFG/2 TAS and common epoch) writes standalone ini fragments, and checks itself against both generators: 37 T-compat cases pinned to the committed SHA-256 of both files. | `m2s72s5_gen.py` docstring; `test_tsnaf_compile.py` lines 33–42 | **Consequence:** travel plan §1 says the compiler "becomes the general emitter". For S7.2a, the accepted records require the generators to regenerate byte-identically. The compiler is the emitter for **new** scenarios and the compatibility oracle for the existing ones (**MD-3: APPROVED**). |
| F-5 | **The compiler is bound to one topology.** `tsnaf_compile.py` hard-codes `PORTS = {"5gs": 0, "tsn": 1}`, the `ds-tt[k]` naming, the `PassThroughTt` queue path, `NTC = 8` and `M2S72Bridge` endpoint conventions. | `tsnaf_compile.py` lines 59–73 | **Proposed direction:** scenarios beyond `M2S72Bridge` (S8 with N = 3, S7.2b UL GM, M3 two paths) need either a topology binding in the schema or a deliberate restriction to `M2S72Bridge`. Decided per consumer (IF-1, IF-5). |
| F-6 | **Observation is log- and PCAP-based.** The M2 library declares one measurement signal of its own (`TtSyncMonitor.residenceExceeded`). Besides it, `TtGateClock` emits only INET's clock-contract `timeChanged` signal. Every checker reads logs, PCAP and scalars; Simu5G headers are never read (the S-OBS rule). | `grep @signal`, `registerSignal`, `emit(` in `src/nasctime/m2` | B6-R (`bridgeResidence`), S7.3 state and M3 recovery statistics would introduce the **first data-path runtime signals**. One convention is needed before the first of them (IF-2). |
| F-7 | **One clock function, two access paths, no clock state.**<br>• `TtClock` is a pure function of simulation time (model A2: θ0, y, D, update sawtooth, tick, noise), placed at `TtPtpPort.ttClock`.<br>• `TtGateClock` presents the same function as an INET `IClock` for gating; there is no second oscillator.<br>• There is no servo, no lock state and no holdover. | `TtClock.ned`; `TtGateClock.ned` | **Consequence:** S7.3 L-det / L-state needs a state owner, and nothing owns it today. `TtClock` stays a pure function, because the S5 and S6 records depend on it (**MD-5: PARTIAL**). Where the state lives awaits C3 (IF-4). |
| F-8 | **Fault injection already exists, test-only.**<br>• `SyncFaultInjectorLayer`: TX or RX, fits a measurement or traffic-conditioner slot.<br>• `PdelayFaultInjectorLayer`.<br>• `TestClockServo`. | `SyncFaultInjector.ned`; `PdelayFaultInjector.ned` | **Proposed direction:** S7.3's window fault injectors extend these where the C3 contract allows, rather than add a parallel mechanism. To be verified against the S7.3 fault model (MD-6). |
| F-9 | **The H5 interface type is used in 2.0.** The TT TSN-side ports (`eth[1]`) use INET `LayeredEthernetInterface` with `StreamingTransmitter` / `DestreamingReceiver` (F-3). | `m2s72.ini` lines 336–342 | **Consequence:** the H5 analysis has a concrete 2.0 counterpart to compare against.<br>**Not established:** H5 equivalence. Use of the same interface type does not show equivalent configuration, timing behaviour (streaming-PHY parameters, preemption, the interaction with the legacy node structure) or coverage of the legacy H5 tests. The BX-H5 equivalence analysis remains required; DR-02 keeps the H5 retirement pending until then. It may be scoped from this counterpart. |
| F-10 | **A runtime RNG-draw probe exists.** `TtSyncMonitorRngProbe` records, at finish, `cRNG::getNumbersDrawn()` for each **physical RNG** as the scalar `rngDrawn:<k>` (M2-S7.1 closure diagnostic). | `TtSyncMonitorRngProbe.cc:18` | **Consequence:** the A2 record (protocol §2.3, L-7) should be qualified, not reversed. OMNeT++ records no RNG statistics by default, but this probe can count the **total draws per physical RNG**.<br>**Limits:**<br>• The probe does not attribute draws to modules.<br>• Under the A2 P2 mapping, a non-zero count on RNG 4, 5 or 6 is consistent with draws by that RNG's single mapped consumer, but attribution still rests on the static mapping (`rng-check`, the S5-2 audit).<br>• RNG 0 has many consumers (the scheduler tie-breaks, the MACs, the PHYs, the LTE legs), so the probe **cannot** show that a detached LTE-leg channel model never draws from RNG 0.<br>**MD-7: DEFERRED.** V-6 is not altered. Any annotation of the A2 record follows in a later documentation PR. |
| F-11 | **The S7.2b, S7.3 and M3 interface specifications are private.** The gates V0-UL and U0–U3, the rows S0–S4, the classes TP-1 … TP-3 and the CP3 / Block D–E design live in class-R documents. | `document-index.md` §4.2 | **Consequence:** C1, C3, D1 and A5 cannot be designed to their acceptance definitions without the original specifications. This is the main travel-period blocker for design work (**MD-6: REQUIRED INPUT**). |
| F-12 | **The evaluation layer is a chain of wrappers.** The freeze rules created: A-2 (frozen) → A-2.1 → WP-A1 `m2s72_e0vn21.py` → A3 `m2s72_e0vn_batch.py`, with A2 `m2s72_a2d.py` beside it. | `simulations/m2/check/` | **Proposed direction:** each layer is justified by a freeze rule. A5 (the Stage 6 comparator) should avoid adding another layer with its own record format (IF-6). |
| F-13 | **Runners proliferate.** `m2s72.sh`, `m2s72s5.sh`, `m2s72s5n.sh` and `m2s72a2v1.sh`, plus per-stage scripts. A6 adds "`m2s72.sh all` staging". | `simulations/m2/*.sh` | **Proposed direction:** agree a runner contract before A6 (IF-7). |
| F-14 | **Hosted-CI gaps.** 11 of the 26 suites in `check/` are not in tier-0.<br>• **Two are pure Python and pass locally:** `test_tsnaf_compile_epoch.py` (32 / 32; Q-4) and `test_bridge_delay.py` (33 / 33).<br>• The rest need a simulator or a build: M2B-2 … M2B-5 bridge and gate suites, `test_m2s72a2v1_wrapper.py` and `test_m2s72_compare.py`. | `tier0-python.yml` | R-10 of the roadmap; CI-1 could cover both pure-Python suites in one approved change. |
| F-15 | **A4 is coupled to B3 through a pinned hash.** `test_tsnaf_compile.py` pins the SHA-256 of `m2s72s5.ini`. Any A4 append to that file breaks tier-0 unless the same PR updates the pin and, for any new bearer variant, adds T-compat cases. | `test_tsnaf_compile.py` lines 41–42 | This is intended behaviour (a regression oracle), but A4 must plan for it (§5, A4). |
| F-16 | **TT gPTP roles are already per-direction flags.** `TtPtpPort.syncIngress` (RX; the NW-TT in DL) and `syncEgress` (TX; the DS-TT in DL) are independent booleans on one module present in both TTs. | `TtPtpPort.ned` lines 22–36 | **Proposed direction:** S7.2b (UL GM, UE-to-UE) should first be evaluated as a configuration of the existing roles (ingress at the DS-TT, egress at the NW-TT), extending them before replacing them.<br>**Not assumed:** that S7.2b is configuration-only. Its complete contract (V0-UL, U0–U3, the UL residence claims and the per-ingress-TT key for UE-to-UE) is in the private S7 roadmap §5.3 and has not been reviewed (F-11). C1 decides the extent of new C++. |

### 1.2 No change needed

- **The default-off discipline holds everywhere checked.** M2B and A2 additions are opt-in by typename or by mixin, and accepted configurations regenerate byte-identically (tier-0 preservation tests).
- **The S-META seam** (`TtSyncIngressTag`, `TtTimestampTag`) is used consistently by gPTP and by the M2B-4 data-frame observer.
- **The S-CLK seam** (M2B-2) is an adapter, not a second clock model.

---

## 2. Current-state architecture

```mermaid
flowchart LR
  subgraph OFF["Offline (Python, tier-0)"]
    SRC["omnetpp.ini<br/>(source configs)"] --> GEN["m2s72_gen.py<br/>(accepted)"] --> INI1["m2s72.ini"]
    INI1 --> GEN5["m2s72s5_gen.py"] --> INI5["m2s72s5.ini"]
    SPEC["S-CFG JSON<br/>scfg/*.json"] --> COMP["tsnaf_compile.py<br/>S-CFG/1 bearer, S-CFG/2 TAS / epoch"] --> FRAG["*.scfg.ini fragments"]
    COMP -. "T-compat oracle<br/>(pinned hashes)" .-> INI1
    COMP -.-> INI5
    HAND["hand-written mixins<br/>m2s72a2v.ini, m2s72a2d.ini,<br/>m2b3..m2b5/*.ini"]
  end

  subgraph SIM["Simulation: M2S72Bridge (OMNeT++ 6.5.0 / INET 4.7.0 / Simu5G 1.8.1 unmodified)"]
    L["listener<br/>(gPTP GM, DL apps)"] --- NW
    subgraph NW["nwTt: PassThroughTt (INET TsnSwitch)"]
      NW1["eth[1]: LayeredEthernetInterface<br/>measurementLayer: TtTimestampLayer<br/>trafficConditionerLayer: TtPtpPort<br/>(engine, syncIn, ttClock=TtClock, monitor)"]
      NWC["clock: TtGateClock (opt-in)<br/>Qbv gates: TtEpochGate (opt-in)"]
    end
    NW --- UPF["Upf (bridging, MAC learning)"] --- GNB["gNodeB"] --- UE["ue[k]: NrUe<br/>BearerConfigurator rules"]
    UE --- DS
    subgraph DS["dsTt[k]: PassThroughTt"]
      DS1["eth[1]: TtTimestampLayer + TtPtpPort<br/>(engine, syncOut, ttClock, monitor)"]
      DSC["clock: TtGateClock; Qbv gates (opt-in)"]
    end
    DS --- T["talker[k]<br/>(gPTP slave k, UL apps)"]
  end

  INI1 --> RUN["runners<br/>m2s72.sh, m2s72s5.sh,<br/>m2s72s5n.sh, m2s72a2v1.sh"]
  INI5 --> RUN
  FRAG --> HAND
  HAND --> RUN
  RUN --> SIM
  SIM --> OUT["logs, PCAP, .sca/.vec, eventlog"]
  OUT --> CHK["checkers: check_m2s*.py, bridge_delay.py,<br/>A-2 → A-2.1 → e0vn21 → e0vn_batch; a2d"]
  CHK --> REC["records (results/*.md, JSON)"]

  LEG["LEGACY (not built in 2.0):<br/>src/nasctime/nodes/*, simulations/demos/*, tests/*_test"]
  style LEG fill:#eee,stroke:#999,stroke-dasharray: 4 4
```

**Seams** (travel plan §1), as implemented:

| Seam | Implemented by | State |
|---|---|---|
| S-CFG | The generators (S7.2a); `tsnaf_compile.py` (new scenarios, S-CFG/1–2) | Two emitter families (F-4) |
| S-META | `TtSyncIngressTag`, `TtTimestampTag` | Stable |
| S-CLK | `TtClock`, read by `TtGateClock` | Stable; no state (F-7) |
| S-OBS | Logs, PCAP, one signal | Convention needed (F-6) |
| S-PATH | Legacy `IFrerTransportBinding.h` only | Not started |
| S-RAD | Per-scenario radio settings | No single include |

---

## 3. Component responsibility and interface matrix

**Owner** is the single place that should own the responsibility in 2.0. "→" means extend.

| Concern | 2.0 owner today | Interfaces (in / out) | Duplication or gap | Remaining work (package) | Rule |
|---|---|---|---|---|---|
| **Ethernet PDU-session transport** | Simu5G 1.8.1 unmodified: `Upf` bridging, `NrUe`, `gNodeB`; `M2S72Bridge` | In: BearerConfigurator rules (S-CFG). Out: frames to the TT 5GS ports (`eth[0]`) | Legacy PPP / IP transport (`nodes/NwTt`, `DsTt`) retired (H1, H2, S1, S3), **still in the tree** (F-2) | None in C++. Coverage evidence in B1 | Never modified (DR-01) |
| **NW-TT / DS-TT** | `PassThroughTt` + slot layers (F-3) | In: typename assignments per port. Out: frames, tags, logs | Legacy `NwTt`, `DsTt` and translators are parallel, unbuilt implementations (F-2) | BX-VT (VLAN translation); D2 / D3 (FRER elements); C2 / C4 roles | Proposed: compose by configuration first; placement per function contract (IF-3) |
| **PCP / 5QI / QoS mapping** | S7.2a: the generators. New scenarios: `tsnaf_compile.py` S-CFG/1 (PCP → QFI → DRB, profiles) | In: S-CFG JSON. Out: `dlQfiRules`, `ulQfiRules`, `staticDrbs`, `drbProfiles` | VID is metadata only, never a predicate (S-CFG/1 §3a); per-UE templates deferred | B3: VID classification, per-UE DRB templates; BX-VT interacts with VID | One S-CFG schema architecture, capabilities delivered incrementally (IF-1, MD-2) |
| **TSN AF / configuration generation** | `tsnaf_compile.py` (offline) | In: JSON. Out: ini fragments, placed by hand | Legacy runtime `TsnAf.cc`; output not placed into ini sections; topology fixed (F-5) | B3: TSCAI, ini placement, S-PATH member streams | Compiler = emitter for new scenarios and compatibility oracle; generators authoritative for S7.2a (MD-3: APPROVED) |
| **gPTP timing and residence** | `TtPtpPort` (`TtPdelayEngine`, `TtSyncIngress`, `TtSyncEgress`), `TtTimestampLayer`, `TtTimestampProcessor` | In: frames, `TtClock`. Out: corrected Follow_Up, tags, logs | Legacy `GptpSideband` (G2 sideband) unbuilt | C2: UL roles (F-16, subject to C1); BX-SB: labelled sideband baseline | Prefer extending the roles (contract per C1); the sideband is a separate, labelled default-off module |
| **TSN scheduling and gate observation** | INET `Ieee8021qTimeAwareShaper` + `TtEpochGate`; `TtGateClock`; compiler S-CFG/2 | In: S-CFG/2. Out: gate state vectors (opt-in) | None | B5 hosted path (Q-3); protocol BX-P | No new code before BX-P |
| **Bridge residence observation** | `TtTimestampProcessor` + `TtEgressPairer` (per-frame, in simulation); `bridge_delay.py` (offline) | In: tags, PCAP. Out: logs, offline tables | No runtime signal or statistics (B6-R) | B6-R: `bridgeResidence` signal and `@statistic` per port pair / PCP | Extend `TtTimestampProcessor`; follow the signal convention (IF-2) |
| **Clock state and synchronization** | `TtClock` (pure function), `TtGateClock` (adapter), `TtSyncMonitor` (residence / lag monitoring) | In: simulation time, parameters. Out: readings | **No state owner** (F-7) | C3 / C4: L-det / L-state; S8 (Q-1) | `TtClock` stays pure (MD-5); state owner decided in C3 (IF-4) |
| **FRER replication, elimination, path bindings** | None in 2.0 | — | Legacy `FrerReplicator`, `FrerRecovery`, `IFrerTransportBinding`, `NrDcMux` (unbuilt) | D1 → D2 (INET elements) → D3 (`FrerRecovery` as an INET merger extension; S-PATH via S-CFG) | Legacy code is reference only; INET elements first |
| **Static BMCA** | None in 2.0 | — | Legacy `StaticBmca.cc` (runtime) | B4: offline validator over the resolved configuration | Offline, not runtime (DR-03) |
| **Scenarios** | `M2S72Bridge` (N DS-TTs, one UPF, one gNB); test networks `M2S4LinkTest`, `M2S5ChainTest`, `M2S6InetBridgeTest`, `m2b2` | Parameters: `numUe`; listener / talker types | N = 3 not in the S7.2a set; no UL GM; no second path | BX-ME (N = 3); C2; D2 | Reuse `M2S72Bridge` with default-off parameters before adding networks (IF-5) |
| **Instrumentation** | Logs; PCAP recorders; `TtSyncMonitor`; `TtSyncMonitorRngProbe`; eventlog | — | One signal only (F-6) | B6-R, C4, D3 | IF-2 |
| **Validation tooling** | `check/` (checkers, wrappers, registry), `tools/m2s72_verify_eff.py`, `m2s72_rngaudit.py` | In: run outputs. Out: records | Wrapper chain (F-12); runner sprawl (F-13) | A5 (comparator), A6 (staging) | Evaluation façade and runner contract (IF-6, IF-7) |
| **CI** | tier-0 (15 suites), tier-1 (build, link, audited queries) | — | 11 suites unhosted, 2 of them pure Python (F-14) | CI-1, CI-2 | Maintainer approval |

---

## 4. Cross-package dependencies

### 4.1 Interfaces to agree before implementation

Each is a short section of **one** B2 architecture note, reviewed before the code it governs. They are not separate documents.

| IF | Agreement | Governs | Content (minimum) |
|---|---|---|---|
| **IF-1** | **S-CFG schema architecture and compatibility strategy** (MD-2: approved in principle) | B3, BX-VT, D3, BX-ME | **Architecture (agreed in B2):**<br>• how capabilities extend the schema (namespacing, versioning, the refusal of unknown fields);<br>• the compatibility rule: every valid S-CFG/1 and S-CFG/2 specification compiles to byte-identical output, and T-compat stays green;<br>• where topology binding (IF-5) and ini placement fit.<br>**Capabilities delivered incrementally, each with its consumer:**<br>• VID classification (after a probe of the INET filter field), with BX-VT;<br>• per-UE DRB templates;<br>• TSCAI.<br>No field is implemented before its consumer is designed.<br>**S-PATH (FRER) semantics are reconciled with D1** before any field is defined. |
| **IF-2** | **Runtime observation convention** (MD-4: principles approved; the detailed signal contract is B2) | B6-R, C4, D3 | Signal naming, units (ps as integer-valued doubles, as M2B), keys (port pair, PCP, stream), default-off recording, a passive-only rule (no scheduling, no random draws, no frame changes), and the relation to log-based checkers (the signal is checked against the existing log or PCAP oracle). |
| **IF-3** | **TT composition contract** | BX-VT, BX-SB, C2, C4, D2, D3 | Preferred: composition by configuration (F-3). For each function, its contract decides whether it uses an existing slot, a new slot, a bridging-layer element or a new module. Candidates: measurement (`TtTimestampLayer`), traffic conditioner (`TtPtpPort`), bridging layer (VLAN translation, INET 802.1CB elements), switch-level (`clock`, gates). The order relative to the Qbv queue and to tag handling; what an "opt-in" typename means. Prefer INET elements; nascTime C++ only where INET cannot express the function. |
| **IF-4** | **Clock-state ownership** | C3 / C4, S8 | `TtClock` stays a pure function (MD-5). Where L-det / L-state live is decided in C3, against the S7.3 contract (MD-6). Candidates: a new `ITtSyncMonitor` implementation at `TtPtpPort.monitor`, or engine-side. How state is observed (IF-2); how faults are injected (the F-8 injectors). |
| **IF-5** | **Scenario and topology extension** | C2, BX-ME, D2 | `M2S72Bridge` extensions as default-off parameters (UL GM placement, N = 3, a second path) versus new networks; the corresponding compiler topology binding (F-5). |
| **IF-6** | **Evaluation façade and record format** | A5, A6, C2, C4, D3 checkers | One entry point per stage that calls frozen modules unchanged; one record schema (verdict, rows, canaries, provenance). No new wrapper around a wrapper unless a freeze rule requires it. |
| **IF-7** | **Runner contract** | A6, later stages | One runner per stage family with modes, not one script per step. A fixed artefact layout and manifest; the A3 / A2 signed-decision gates retained. |

### 4.2 Independent work: can start now

| Package | Why it is independent |
|---|---|
| **A4** | Generator-only (`m2s72s5_gen.py`, append-only) plus the G-2 / G-3 checker rows; touches no seam. Its only coupling is F-15, handled inside the PR. |
| **B1, B7, BX-H5** | Documentation. BX-H5 is scoped from its 2.0 counterpart (F-9); equivalence is still to be shown. |
| **B4 conditions (2) and (3)** | Analysis and tests against the resolved configuration; no seam. |
| **E4 drafts** | README 2.0, compatibility table, claim-scoping. |
| **CI-1** | A pure-Python tier-0 extension (F-14). Maintainer approval only. |

### 4.3 Combine or reorder to avoid rework

| Change | Reason |
|---|---|
| **B2 carries IF-1 … IF-7** and is reviewed **before** B3, B6-R, BX-VT, BX-SB, A5, A6 and C2 code | Seven interface decisions in one review instead of seven piecemeal ones |
| **B3's VID classification delivered with BX-VT, under the IF-1 schema architecture** | Both define VID semantics; one architecture avoids incompatible revisions, while each capability ships with its consumer |
| **S-PATH semantics reconciled with D1 first; emission implemented with D3** | Avoids a schema field with no consumer, and rework when D1 fixes TP-1 / TP-2 |
| **BX-H5 analysis delivered alongside B1** | F-9 gives the 2.0 counterpart; the equivalence analysis itself is still required before the retirement |
| **C1 and C3 reviewed together** | Both are expected to touch the `TtPtpPort` roles and the monitor slot (F-16, IF-4); one review. Both need MD-6. |
| **A5 after IF-6, A6 after IF-7** | Prevents a sixth evaluation layer and a fifth runner |
| **BX-ME after C2** | Unchanged (UL gPTP); listed so it is not built on DL-only assumptions |

### 4.4 Extend, do not replace (preferred directions)

These are preferred directions. Each is confirmed or revised by the contract of the package that would use it.

| Prefer extending | Instead of |
|---|---|
| `m2s72s5_gen.py` (A4 sections) | A new generator, or migrating S7.2a emission into the compiler |
| `tsnaf_compile.py` (S-CFG capabilities under IF-1) | A second compiler, or reviving the legacy runtime `TsnAf` |
| `TtPtpPort` roles (S7.2b, subject to C1) | New UL port modules |
| `TtTimestampProcessor` (B6-R signal) | A new observer module |
| `ITtSyncMonitor` and the F-8 fault injectors (S7.3, subject to C3) | A parallel monitor or injector family |
| INET `Ieee8021qTimeAwareShaper` + `TtEpochGate` | Any nascTime gate model |
| INET 802.1CB elements, with `FrerRecovery` as an INET merger extension (D3) | Porting the legacy `FrerReplicator` / `FrerRecovery` |
| `M2S72Bridge` with default-off parameters | New networks per package, unless IF-5 shows otherwise |

### 4.5 Dependency graph of the remaining development (primary planning artefact)

This graph, not the PR list of §6, is the planning artefact. Solid arrows are implementation dependencies (I-dep). Dashed arrows are decisions or extracts.

```mermaid
flowchart TD
  REV["This review<br/>(assessed)"] --> A4
  REV --> B2
  MD6{{"MD-6: private design extracts<br/>(S7 roadmap §5.3/5.4/§9; S7.2a design §7)"}}

  A4["A4 generator sections<br/>G-1 E3v/E1, G-2, G-3 rest"] --> A5
  B2["B2 architecture note<br/>IF-1 … IF-7"] --> A5
  MD6 -.-> A5
  A5["A5 Stage 6 comparator, canaries,<br/>Block D/E, CP3 protocol"] --> A6["A6 stages 7–9 staging"]
  B2 --> A6

  B2 --> B3a["B3 S-CFG architecture + first capabilities<br/>(VID with BX-VT, per-UE DRB; compat kept)"]
  B3a --> BXVT["BX-VT DS-TT VLAN translation"]
  B2 --> B6R["B6-R bridgeResidence signal"]
  B2 --> BXSB["BX-SB GptpSideband baseline"]

  MD6 -.-> C13["C1 + C3 designs"]
  B2 --> C13
  C13 --> C2["C2 S7.2b"]
  C13 --> C4["C4 S7.3"]
  C2 --> BXME["BX-ME S8 scenario N = 3"]
  B3a --> BXME

  MD6 -.-> D1["D1 M3 design"]
  B2 --> D1
  D1 --> D2["D2 INET-element probe"]
  D2 --> D3["D3 FrerRecovery + S-PATH emission<br/>(semantics reconciled with D1)"]
  B3a --> D3

  B1["B1 coverage + BX-H5"]:::doc
  B7["B7 clock-error note"]:::doc
  B4["B4 conditions 2, 3 → validator"]
  E4["E4 README 2.0, compat table, skills, nightly"]:::doc
  CI["CI-1 / CI-2 (approval)"]
  BXVT --> B1
  B7 -.-> Q1{{"Q-1: S8 in 2.0?"}}

  RC(["Development-complete RC (§8)"])
  A6 --> RC
  BXVT --> RC
  B6R --> RC
  BXSB --> RC
  C4 --> RC
  BXME --> RC
  D3 --> RC
  B1 --> RC
  B4 --> RC
  E4 --> RC
  classDef doc fill:#f6f6ff,stroke:#88a
```

### 4.6 Planning dispositions (maintainer, 163-R1)

These are **current planning dispositions**, recorded here pending any required formal registration. They do **not** amend or rewrite the historical decisions of `migration-decisions-register.md` (DR-01 … DR-18). Where a disposition would change a registered decision, for example the travel plan §1 wording under MD-3, formal registration remains a separate step. The open questions Q-1 … Q-7 (status §9.6) stand and are not repeated.

| MD | Subject | Disposition | Effect on development |
|---|---|---|---|
| **MD-1** | The legacy layer (F-2) | **APPROVED.** Distinguish legacy reference modules without deleting them. | A marker (for example `src/nasctime/nodes/LEGACY.md`), the README 2.0 boundary statement and a note on the root `Makefile` `tests` target, in a documentation PR. Deletion or relocation is not proposed (DR-17 applies). |
| **MD-2** | The S-CFG schema (IF-1) | **APPROVED IN PRINCIPLE.** A shared schema architecture with incremental capability delivery. | B2 defines the architecture and the compatibility rule. VID, DRB and TSCAI arrive incrementally with their consumers. S-PATH is reconciled with D1. S-CFG/1 and S-CFG/2 stay compatible. |
| **MD-3** | Emitter roles (F-4) | **APPROVED.** The accepted S7.2a generators remain authoritative; the compiler handles new scenarios and compatibility. | A4 extends `m2s72s5_gen.py`; the compiler never re-emits accepted S7.2a configurations. |
| **MD-4** | The runtime observation convention (IF-2) | **PRINCIPLES APPROVED.** The detailed signal contract remains with B2. | No runtime signal (B6-R, C4, D3) before the B2 signal contract. |
| **MD-5** | Clock-state ownership (IF-4) | **PARTIAL.** `TtClock` purity is preserved; state ownership awaits C3. | `TtClock` is not modified for S7.3. The state owner is chosen in C3. |
| **MD-6** | The private design specifications (F-11) | **REQUIRED INPUT.** Obtain the original design specifications before dependent implementation. | C1, C3, D1 and the dependent part of A5 wait for them: `m2-s7-roadmap.md` §5.3, §5.4, §9; `m2-s7.2a-design.md` §7, §11; the relevant part of `revised-migration-roadmap.md` §1. Preparatory notes may be written only as "provisional, to be reconciled". |
| **MD-7** | `TtSyncMonitorRngProbe` in V-6 (F-10) | **DEFERRED.** V-6 is not altered now. | The A2 configuration and protocol stay as merged. |

---

## 5. Development completion criteria per package

"Level 2" throughout: code complete and CI-validated. The deferred column is what the independent executor and the maintainer do later. Every package also carries these **common gates**:
- accepted configurations and generators regenerate byte-identically;
- tier-0 green with any new suite at its declared line;
- tier-1 green for C++ / NED changes;
- new behaviour default-off;
- frozen modules and records untouched;
- a record under `simulations/m2/results/` or `docs/migration/`.

| WP | Implementation deliverables | Component and integration tests | Configuration and regression | Documentation | Deferred independent validation | Dependencies / blockers |
|---|---|---|---|---|---|---|
| **A4** | G-1 E3v and E1 sections in `m2s72s5_gen.py` (append-only); G-2 per-UE S7.1 rows (Q1 metrics, cohorts); G-3 per-UE no-stranding row in `check_m2s72_s5v.py` | New-name and new-value tests; a mutation control per row; synthetic per-UE inputs | Existing sections and T0 byte-identical; the `test_tsnaf_compile.py` pin updated **in the same PR**, plus T-compat cases for any new bearer variant (F-15); `verify` on OMNeT++ resolution | Implementation record; E3 / E1 protocol addendum (predictions, stop rules, storage tiers, as A3) | E3, then E1 + E4 (V-7) | None for implementation. E1 acceptance needs V-3 / f_E1. |
| **A5** | Exact comparator; canaries CN-1 … CN-4; rule AR; Block D (FI-1 … FI-8) and Block E configurations; CP3 protocol | Canary self-tests; comparator on synthetic identical and divergent pairs | New configurations append-only and resolved | CP3 protocol; record | CP3 (V-8) | A4; IF-6; MD-6 (design §7) |
| **A6** | Staging mode per IF-7; results-document template | Dry-run tests with stub simulator (as A3) | Runner never writes frozen paths | Executor runbook section | Block F; fresh-clone closure (V-8) | A5; IF-7 |
| **B1** | Coverage table G1–G6, H1–H6, S1–S8, F1–F4 + VLAN translation, with the evidence column | — | — | The table | The evidence column for Phase 0 items (P-1) | P-1 for the legacy evidence column only |
| **BX-H5** | — | — | — | Equivalence analysis: configuration, streaming-PHY timing and legacy test coverage against the 2.0 counterpart (F-9) | — | Maintainer decision on the H5 retirement (DR-02) |
| **B2** | — (design) | — | — | One architecture note with IF-1 … IF-7 (including the S-CFG architecture and compatibility rule, and the detailed signal contract), the seam table updated | — | Review; MD-2, MD-4 |
| **B3 (capability increments)** | Per the IF-1 architecture, one capability per PR, each with its designed consumer: VID classification (after a probe of the INET filter field; with BX-VT); per-UE DRB templates; TSCAI; topology binding and ini placement where a consumer needs them | Per capability: schema and validation tests (as S-CFG/1: the type sweep, conflicts, no partial output); T-compat stays 37 / 37 | Every existing S-CFG/1 and S-CFG/2 specification compiles byte-identically | Schema section per capability | Scenario runs using its output | B2; MD-2, MD-3; its consumer's design |
| **B3 (S-PATH)** | S-PATH member-stream emission | As above | As above | As above | With D3 | D1 (semantics reconciled); B2 |
| **B4** | Conditions (2) and (3); then the offline validator | One test per legacy check; the recorded fail-closed difference | Reads resolved configurations only | Validator note | Legacy scalar check | Condition (1): P-2 (A-dep) |
| **B6-R** | `bridgeResidence` signal and `@statistic` per port pair / PCP, preferably in `TtTimestampProcessor`, default-off | Signal equals `bridge_delay.py` on the same run (oracle); off by default ⇒ outputs identical | M2B-4 suites unchanged | Observer section of B2; record | Observer rows (V-9) | B2 detailed signal contract (MD-4); tier-1 |
| **BX-VT** | DS-TT VLAN translation, default-off: INET elements evaluated first, nascTime C++ only if needed; placement per IF-3 | Translation oracle from configuration; negative controls (unknown VID, PCP preserved, gPTP untouched) | Accepted configurations unchanged | Record; B1 entry | Translation row in the M2-B functional set | B3 VID capability; B2 |
| **BX-SB** | `GptpSideband` labelled idealised baseline, default-off, new module (not the legacy one) | Baseline correctness against the oracle; isolation from in-band gPTP | As above | Record with the "idealised baseline" label | Baseline comparison runs | B2 (IF-3) |
| **B7** | — | — | — | Clock-error analysis note | — | Decides Q-1 |
| **C1 + C3** | — (designs) | — | — | Designs with gates (V0-UL first), oracles, controls; the independent state oracle; C1 decides the extent of new C++ for S7.2b; C3 decides the state owner | — | **MD-6 (required input)**; IF-4; IF-5 |
| **C2** | UL GM / UE-to-UE per the approved C1 contract: role configuration of `TtPtpPort` where it suffices (F-16), new C++ where C1 requires it; default-off network parameters | UL and UE-to-UE checker paths on synthetic logs; configuration resolution | Generated configurations append-only | Record; protocol V0-UL, U0–U3 | V-10 | C1 approved; IF-5 |
| **C4** | L-det / L-state in the owner chosen by C3 (`TtClock` unchanged); window fault injection, preferably by extending the F-8 injectors (test only); L-rec experimental | State-machine unit tests; independent state oracle; fault-window tests | Off by default ⇒ outputs identical | Record; protocol S0–S4 | V-10 | C3 approved; IF-2; IF-4 |
| **BX-ME** | S8 scenario: N = 3, bidirectional | Checker on synthetic and resolved configuration | — | Record | M2-B multi-endpoint row | C2; B3; IF-5 |
| **D1** | — (design) | — | — | TP-1 … TP-3 vs RP; INET elements; S-PATH F1 / F2 semantics (to be reconciled with the IF-1 architecture); oracles; HARQ wording | — | **MD-6 (required input)**; IF-1; IF-3 |
| **D2** | Configuration-only probe on `M2S72Bridge` | R-TAG placement from PCAP (development smoke under DR-15 or a reviewed tier-1 query) | — | Probe record | — | D1 |
| **D3** | `FrerRecovery` as an INET merger extension (preferred; per D1); S-PATH emission (B3, S-PATH) | Unit tests: zero duplicates, surviving-path delivery, sequence wrap, timeout | Off by default | Record | M3 functional and protocol rows; the legacy F1 / F2 comparison (V-11) | D2; B3 (S-PATH) |
| **E4** | README 2.0 (boundary statement, MD-1), compatibility table, `opp_env` check (B9), skill drafts, nightly `simu5g@dev` job | The nightly job has run once | — | The drafts | Clean-machine install (M4) | DR-10; DR-18; B8 for the fingerprint skill |
| **CI-1** | Tier-0 steps for `test_tsnaf_compile_epoch.py` and `test_bridge_delay.py` | Declared lines | No other gate changed | Workflow comment | — | Maintainer approval (Q-4) |
| **CI-2** | Tier-1 query extension for the M2B configurations | Audited queries | C-1 … C-15 preserved | `ci/tier1/README.md` | — | Maintainer approval (Q-3) |

---

## 6. Provisional PR sequence

**Provisional.** The 21 PRs below are an estimate of how the graph of §4.5 might be cut into reviewable pieces. They are not a fixed contract. Splitting, merging or reordering them is expected as designs are reviewed, provided the dependencies of §4.5 and the B2 gate are respected. Phases are an order, not a schedule; items in the same phase can run in parallel.

| # | PR | Phase | Depends on | Notes |
|---|---|---|---|---|
| 0 | **This review** | 0 | — | Documentation |
| 1 | Status sync (F-1; MD-1 legacy marker) + **B1** coverage table + **B7** note; **BX-H5** analysis started | 1 | 0 | Documentation; unblocks Q-1. The H5 retirement waits for the completed analysis (F-9). |
| 2 | **A4a**: G-3 core remainder and the G-1 E3v section | 1 | 0 | Updates the compiler pin (F-15) |
| 3 | **A4b**: G-2 per-UE S7.1 rows, the per-UE no-stranding row, the G-1 E1 section | 1 | 2 | E1 protocol addendum |
| 4 | **B2** architecture note (IF-1 … IF-7; the detailed contracts behind MD-2, MD-4) | 1 | 0 | **Review gate** for cross-cutting C++ (phases 2–4) |
| 5 | **CI-1** (if approved) | 1 | — | Two pure-Python suites |
| 6 | **A5** Stage 6 comparator and CP3 protocol | 2 | 3, 4, MD-6 | Follows IF-6 |
| 7 | **B3** S-CFG architecture + first capability with its consumer | 2 | 4 | Further capabilities as consumers are designed |
| 8 | **B6-R** runtime signal | 2 | 4 | Follows IF-2 |
| 9 | **A6** staging and results template | 2 | 6 | Follows IF-7 |
| 10 | **BX-VT** VLAN translation | 3 | 7 | |
| 11 | **BX-SB** sideband baseline | 3 | 4 | |
| 12 | **C1 + C3** designs | 3 | 4, MD-6 (required input) | Documentation; review gate |
| 13 | **D1** design | 3 | 4, MD-6 (required input) | Documentation; review gate |
| 14 | **C2** S7.2b | 4 | 12 | |
| 15 | **C4** S7.3 | 4 | 12 | |
| 16 | **D2** probe | 4 | 13 | |
| 17 | **B3** S-PATH emission (and TSCAI if its consumer is designed) | 4 | 7, 13 | S-PATH reconciled with D1 |
| 18 | **D3** FRER recovery and bindings | 4 | 16, 17 | |
| 19 | **BX-ME** S8 scenario | 4 | 14, 7 | |
| 20 | **B4** validator | any | conditions | |
| 21 | **E4** README 2.0 and release groundwork; CI-2 if approved | throughout; final in 4 | MD-1 | Last PR before the RC: release-candidate checklist (§8) |

**A4 and the B2 gate (maintainer, 163-R1).**
- **A4 proceeds independently of B2.** It extends the authoritative generator (MD-3) and its checker rows, and handles the compiler pin itself (F-15).
- **Cross-cutting C++ implementations respect the B2 interface review gate:** B6-R, BX-VT, BX-SB, C2, C4, D3, and any C++ that A5 / A6 might need.

---

## 7. Architectural risks and mitigations

| ID | Risk | Effect | Mitigation |
|---|---|---|---|
| R-A1 | The legacy layer is mistaken for 2.0 code (F-2) | Wrong reuse; misleading release tree and claims | MD-1: mark as legacy; the README 2.0 boundary statement; reviews check imports of `nasctime.nodes` |
| R-A2 | Incompatible S-CFG extensions (B3, BX-VT, D3), or speculative fields without consumers | Rework of tests and specifications | IF-1: one schema architecture and compatibility rule in B2; capabilities delivered incrementally with their consumers; S-PATH reconciled with D1 |
| R-A3 | Pressure to route S7.2a emission through the compiler | Breaks byte-identity of accepted records | MD-3; T-compat stays an oracle, not a replacement |
| R-A4 | Ad-hoc runtime signals (B6-R, C4, D3) diverge in naming, units and keys | Inconsistent checkers; perturbation risk | IF-2 before the first signal; the passive-only rule; off-by-default identity tests |
| R-A5 | S7.3 state placed inside `TtClock` | Invalidates the S5 / S6 records that depend on its purity | MD-5: `TtClock` purity preserved; state owner chosen in C3 |
| R-A6 | Designs for C1, C3, D1 and A5 without the original specifications | Designs drift from acceptance definitions; rework after travel | MD-6 (required input): no dependent implementation before the specifications are obtained; preparatory notes labelled provisional |
| R-A7 | A sixth evaluation layer and a fifth runner (F-12, F-13) | Maintenance cost; review difficulty | IF-6 and IF-7 before A5 and A6 |
| R-A8 | Topology hard-coding in the compiler (F-5) | S8, S7.2b and M3 scenarios cannot be emitted | IF-5, within the IF-1 architecture, when a consumer needs it |
| R-A9 | Simulator-based M2B suites outside hosted CI (F-14) | Silent regressions of TAS, residence and epoch | CI-1 (Python part) now; CI-2 or DR-15 runs for the rest; local regressions recorded per PR |
| R-A10 | A4 breaks tier-0 through the compiler pin (F-15) | A red CI on an otherwise correct PR | Plan the pin update and T-compat cases inside A4 |
| R-A12 | A preferred direction of this review (F-3, F-8, F-9, F-16) treated as a verified contract | Under-scoped designs (for example S7.2b as configuration-only); premature H5 retirement | Each preferred direction is confirmed by its package contract (C1, C3, IF-3, BX-H5) before it binds implementation |
| R-A11 | Development completes, but independent validation queues up behind it (V-0 … V-11) | A release candidate that cannot be accepted quickly | Every package ships its protocol and exact commands (as A2 / A3); evidence-volume estimates kept current (R-7) |

---

## 8. Development-completion checklist for nascTime 2.0 (release candidate, level 2)

A release candidate is **development complete** when every box holds. Each box is a level-2 statement; none is scientific acceptance.

**Architecture and interfaces**
- [ ] B2 note approved, with IF-1 … IF-7, the S-CFG architecture and compatibility rule (MD-2) and the detailed signal contract (MD-4)
- [ ] The legacy layer marked per MD-1 (not deleted); no 2.0 code imports `nasctime.nodes`
- [ ] The original design specifications obtained for C1, C3, D1 and A5 (MD-6)
- [ ] Every seam (S-CFG, S-META, S-CLK, S-OBS, S-PATH, S-RAD) has one owner and an interface section

**M2-A (timing)**
- [ ] S7.2a: A4, A5, A6 merged; protocols and exact commands for E3, E1, E4, CP3, Block F and the fresh clone
- [ ] S7.2b: C2 merged (default-off), with V0-UL and U0–U3 protocols
- [ ] S7.3: C4 merged (L-det / L-state; L-rec experimental), with S0–S4 protocols and an independent state oracle
- [ ] S8: per Q-1 (B7 written)

**M2-B (bridge functions)**
- [ ] B1 coverage table complete; the BX-H5 equivalence analysis complete and the H5 retirement decided
- [ ] B3: the S-CFG capabilities that have designed consumers merged; S-CFG/1 and S-CFG/2 specifications byte-identical; the T-compat oracle green
- [ ] B4 validator merged (conditions (2) and (3)); condition (1) recorded as an A-dep
- [ ] B5: the hosted-evidence path decided (Q-3); BX-P protocol written
- [ ] B6-R merged; signal equal to `bridge_delay.py` on the same run
- [ ] BX-VT, BX-SB and BX-ME merged, default-off, each with an oracle and negative controls

**M3 (FRER)**
- [ ] D1 approved; D2 probe record; D3 merged with unit tests (zero duplicates, surviving path, wrap, timeout)

**Regression and CI**
- [ ] Tier-0 green with every pure-Python suite hosted (CI-1)
- [ ] Tier-1 green on the release-candidate head; the M2B configuration path decided (CI-2 or DR-15)
- [ ] All accepted configurations and generators byte-identical; frozen modules and records untouched (preservation tests)
- [ ] The local regression of the simulator-based suites recorded on the release-candidate head

**Release groundwork (M4, development part)**
- [ ] README 2.0 draft with the boundary statement and claim-scoping (DR-10); compatibility table
- [ ] `opp_env` check (B9); skill drafts; the nightly `simu5g@dev` job has run once
- [ ] Release notes list every deferred validation (V-5 … V-11, P-1 … P-3, M4 clean-machine install) and every BLOCKED item (B8 fingerprint, Phase 0 datasets)

**Explicitly not part of development completion:** every level-3 acceptance row (roadmap §4); Phase 0 regeneration; the legacy comparisons; the M4 clean-machine install. These are scheduled after the maintainer's return.
