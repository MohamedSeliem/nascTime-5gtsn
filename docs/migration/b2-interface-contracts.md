# nascTime 2.0 — B2 architecture interface contracts (IF-1 … IF-7)

**Status: proposal for independent review (B2, documentation only).** No implementation code, configuration, accepted interface, record or decision is changed. Each contract becomes binding only once the maintainer approves it.

**Baseline:** `m2/continuation` at `36f6eaa` (PR #22 merged: A4a and A4b at level 2).

**Starting point:**
- `docs/migration/architecture-convergence-review.md`: §4.1 (IF-1 … IF-7) and §4.6 (planning dispositions MD-1 … MD-7);
- the accepted implementation listed in §0.

This note resolves each interface **to the extent the existing implementation and decisions allow**. Where a contract depends on a private design specification (MD-6: S7.2b, S7.3, M3, Stage 6), it fixes the **constraints and the decision point**, not the design.

**Rules for every contract:**
- Extend the existing component rather than add a parallel one.
- Never redefine an accepted identity (a configuration, generator, checker, record or verdict).
- Every new behaviour is default-off.
- No new generator, evaluation-wrapper layer or runner unless the contract names it as the single owner of a gap that no existing component may fill.

---

## 0. Accepted interfaces preserved (not reopened by B2)

| Interface | Owner | Fixed by |
|---|---|---|
| S7.2a configuration generation | `tools/m2s72_gen.py` → `m2s72.ini`; `tools/m2s72s5_gen.py` → `m2s72s5.ini` (frozen; self-hashing); `tools/m2s72s5e_gen.py` → `m2s72s5e.ini` (**the single owner of every further Stage 5 section**) | MD-3; A4a / A4b |
| S-CFG compiler | `tools/tsnaf_compile.py`: S-CFG/1 (`nasctime-scfg/1`), S-CFG/2 (`/2` = /1 + `tas`, optional `time_reference`). 37 T-compat cases pinned to `m2s72.ini` / `m2s72s5.ini`; committed `.scfg.ini` outputs. | `m2b-scfg-interface.md`; M2B-3; M2B-5 |
| Timing path | `TtPtpPort` (engine, `syncIn` / `syncOut`, `ttClock`, `monitor`), `TtTimestampLayer`, `TtTimestampProcessor` / `TtEgressPairer`, `TtClock` (pure), `TtGateClock` (adapter), `TtEpochGate`; S-META tags `TtSyncIngressTag`, `TtTimestampTag` | M2-S0 … S6, S7.1, M2B-2 … M2B-5 |
| Evidence | per-run `<cfg>.check.txt` + `<cfg>.digest.json` (S5-1 / S5-2); manifests and lifecycle (`m2s72s5_lib.py`); frozen records, fixtures, FGO registry, verdicts | S5-1, S5-2, A3, WP-A1 |
| Per-UE identity | `m2s72_runs.Run72.node_id`, from the run's `.sca` (`par M2S72Bridge.ue[k].cellularNic.nrMac macNodeId`) | S5-2; A4b-R1 |

---

## IF-1 — S-CFG schema architecture and compatibility (B3, BX-VT, D3, BX-ME)

**Established precedent, adopted as the rule:**
- The `schema` string selects the allowed section set.
- S-CFG/2 added one required top-level section (`tas`).
- M2B-5 added an **optional** field (`tas.time_reference`) inside `/2` without a version change, because its absence reproduces the previous output byte for byte.
- Unknown fields are refused at every level; there is no partial output.

| Clause | Contract |
|---|---|
| C1-1 Versions | A new **schema version** `nasctime-scfg/<n+1>` is introduced only when a capability adds a **new top-level section** or changes the meaning of an existing field. An optional field within an existing section may join the current version **only if** its absence leaves every existing output byte-identical. |
| C1-2 Compatibility | Every valid S-CFG/1 and S-CFG/2 specification compiles to **byte-identical** output under every later compiler. Enforced by:<br>• the 37 T-compat cases;<br>• the committed `m2b3/s72-q0-tas.scfg.ini` and `m2b5/s72-q0-epoch.scfg.ini`;<br>• the four committed S-CFG/1 specifications (hash comparison).<br>No version is ever removed. |
| C1-3 Capability namespace | New capabilities are separate, **optional top-level sections**. The names are reserved here; each section's content is defined by its consumer's design (MD-2: no speculative fields):<br>• `vlan`: VID classification and DS-TT translation (BX-VT);<br>• `drb_templates`: per-UE DRB templates;<br>• `tscai`;<br>• `topology` (IF-5);<br>• `paths`: S-PATH member streams. **`paths` is reserved only; its semantics are reconciled with D1 first.**<br>`/3` is cut when the first of them ships. Each later capability is either added to `/3` under C1-1, or opens `/4`. |
| C1-4 Placement | The compiler writes **fragments** (`*.scfg.ini`) only. A configuration uses a fragment by `include` in a hand-written or generated test configuration. The compiler never reads or writes an S7.2a configuration. The S7.2a generators never consume compiler output (MD-3). |
| C1-5 Validation | Unchanged from S-CFG/1 §5: type checks at the schema boundary, every error reported, no partial output, no overwrite. Each new section brings its own type-sweep test and conflict rules. |
| C1-6 Ownership | `tools/tsnaf_compile.py` is the **single** S-CFG emitter. A capability is a module-level section checker plus an emitter within it, not a second compiler. |

**Approval needed:** B2-D1 (C1-1 … C1-6).

---

## IF-2 — Runtime observation convention (B6-R, C4, D3)

**Established precedent:**
- **Checkers read logs, PCAP and scalars** (the S-OBS rule). Per-module CSV logs carry **integer picoseconds**.
- The library declares one measurement signal (`TtSyncMonitor.residenceExceeded`, `record=count`); `TtGateClock` emits only INET's clock-contract `timeChanged`.
- The accepted configurations already set `**.trafficConditionerLayer.**.statistic-recording = false` and `**.measurementLayer.**.statistic-recording = false`, and vector recording is off by default (`m2s72.ini`).

| Clause | Contract |
|---|---|
| C2-1 Evidence hierarchy | Logs and PCAP remain the **primary evidence**. A runtime signal or statistic is a **derived convenience**. It may be used as evidence only after a test shows that it equals the existing log or PCAP oracle on the same run (B6-R: `bridgeResidence` = `bridge_delay.py`). |
| C2-2 Passivity | An emitting module must not schedule events, draw random numbers, change, delay or drop a packet, or change a tag, because of observation. Required test: with the module present and recording on, every non-console output of the run is identical to the same run with recording off (the A2 twin method). |
| C2-3 Default-off | A signal is emitted only by a module that a configuration explicitly enables (typename or boolean). Every accepted configuration resolves unchanged, and the existing `statistic-recording = false` entries keep new statistics off there. The emission code checks `mayHaveListeners()` before computing a value. |
| C2-4 Naming | Declared with `@signal` / `@statistic` in the emitting module's NED:<br>• the signal name is a camelCase quantity (`bridgeResidence`, `syncState`, `frerRecovered`);<br>• the statistic carries the same name;<br>• a second key (PCP, stream) uses the statistic name `<signal>:<key>`, for example `bridgeResidence:pcp5`.<br>The emitting module instance carries the port or entity key. |
| C2-5 Units and exactness | Durations are emitted as `simtime_t` and recorded in seconds (`@unit(s)`). **Exact comparisons are made on the integer-ps logs, never on recorded statistics.** State values are `long` codes with a code table declared in the NED documentation. |
| C2-6 Scope | B6-R (residence), C4 (S7.3 state, once IF-4 places it) and D3 (FRER recovery) follow C2-1 … C2-5. Simu5G modules are never instrumented: there is no upstream change, and the S-OBS rule is kept. |

**Approval needed:** B2-D2 (the detailed signal contract behind MD-4).

---

## IF-3 — TT composition contract (BX-VT, BX-SB, C2, C4, D2, D3)

**Established composition:**
- The NW-TT and the DS-TT are `nasctime.tt.PassThroughTt` (an INET `TsnSwitch`, every TSN feature off).
- Their TSN port `eth[1]` is a `LayeredEthernetInterface` with:
  - `measurementLayer` = `TtTimestampLayer`;
  - `trafficConditionerLayer` = `TtPtpPort`.
- The switch-level `clock` is `TtGateClock`; the Qbv gates are `TtEpochGate` in `macLayer.queue` (opt-in).

| Clause | Contract |
|---|---|
| C3-1 Node type | The TTs stay `PassThroughTt`. A new TT node type needs a contract showing that no slot, switch feature or bridging element can host the function, **and** a maintainer decision. |
| C3-2 Order of preference | For each new function:<br>(1) an INET `TsnSwitch` feature or INET element, enabled by configuration (for example `hasEgressTrafficShaping`, already used; `hasStreamRedundancy` for FRER, D2's probe);<br>(2) an existing nascTime slot module, extended;<br>(3) a new nascTime module in an existing slot;<br>(4) a new slot.<br>The function's own design records which step applied and why the earlier ones do not. |
| C3-3 Slot ownership (fixed) | • `eth[1].measurementLayer`: per-frame timestamping (S-META ingress / egress).<br>• `eth[1].trafficConditionerLayer`: link-local gPTP (Pdelay termination, Sync / Follow_Up correction, monitor).<br>• `macLayer.queue`: Qbv gating.<br>• Switch `clock`: the gate clock.<br>• The **bridging layer**: data-plane stream functions (VLAN translation, 802.1CB replication / elimination).<br>A function is placed by this table unless its contract shows otherwise. |
| C3-4 gPTP isolation | Data-plane functions must not match, change or reorder link-local gPTP frames (01-80-C2-00-00-0E, EtherType 0x88F7), which the port layers terminate or correct. Each data-plane function has a test showing that gPTP outputs are byte-identical with and without it. |
| C3-5 Tag preservation | Region tags (`TtTimestampTag`, `TtSyncIngressTag`) must survive every added function between ingress and egress (S-META). Each function has a test that the M2B-4 per-frame pairing still matches every bridged frame. |
| C3-6 Enablement | One switch per function (a typename or a boolean), default off. Every accepted configuration resolves identically (verified on OMNeT++'s resolution, as the generators' `verify`). |
| C3-7 S7.2b | **Preferred, not assumed** (F-16): the UL and UE-to-UE roles are first evaluated as `TtPtpPort` role flags (`syncIngress` at the DS-TT, `syncEgress` at the NW-TT). C1, with the MD-6 specification, decides whether new C++ is required. |

**Approval needed:** B2-D3.

---

## IF-4 — Clock-state ownership (C3 / C4, S8)

**MD-5 (PARTIAL):** `TtClock` purity is preserved; the state owner awaits C3. B2 fixes the obligations of whatever owner C3 chooses.

| Clause | Contract |
|---|---|
| C4-1 Purity | `TtClock` and `TtGateClock` are not modified for S7.3. The S5 / S6 records depend on `TtClock` being a pure function of simulation time. |
| C4-2 Owner candidates | (a) a new `ITtSyncMonitor` implementation at `TtPtpPort.monitor` (the established optional slot), or (b) an engine-side module inside `TtPtpPort`. **C3 decides**, with the MD-6 S7.3 specification. |
| C4-3 Observation | The state and its transitions are observable through a CSV log (integer ps; the primary evidence) and an IF-2 state signal (C2-5 code table). The independent state oracle of C3 reads the log. |
| C4-4 Faults | Window fault injection reuses or extends the test-only `SyncFaultInjectorLayer` / `PdelayFaultInjectorLayer`. No injector reaches any non-test configuration. |
| C4-5 Feedback | Detection and state (L-det / L-state) are passive with respect to timing. If L-rec (experimental, F2) needs a corrective action on the clock, it is a separate, labelled module that leaves `TtClock` unchanged, and needs its own decision. |

**Approval needed:** B2-D4 (C4-1, C4-3 … C4-5 now). C4-2 stays with C3.

---

## IF-5 — Scenario and topology extension (C2, BX-ME, D2)

| Clause | Contract |
|---|---|
| C5-1 Extend `M2S72Bridge` | New behaviour comes through **new default-off parameters**; the existing defaults stay unchanged. Every accepted configuration of `m2s72.ini`, `m2s72s5.ini` and `m2s72s5e.ini` must resolve identically before and after: the generators' `verify` / `check` plus the T-compat suite. |
| C5-2 New network only for structural change | A new network is justified only where the module graph itself changes (for example a second gNB / UPF for TP-3, if D1 needs it). It must reuse `PassThroughTt`, the slot contract (IF-3) and the same naming (`ue[k]`, `dsTt[k]`, `talker[k]`, `listener`, `nwTt`), so that the run readers and the per-UE identity (IF-6) apply unchanged. C1 / D1 decide with MD-6. |
| C5-3 Compiler binding | The constants of `tsnaf_compile.py` that are bound to the topology (`PORTS`, the `ds-tt[k]` naming, the queue path, `NTC`) become the **default topology profile** `m2s72bridge`. Other profiles arrive only through the IF-1 `topology` section, when a consumer needs one, each with its own compatibility tests. |
| C5-4 N | N ∈ {1, 2, 4, 8} for S7.2a stays as declared (DR-05). BX-ME's N = 3 and the S7.2b roles are parameters of the same network, generated by the single owner `m2s72s5e_gen.py`, or by the compiler for non-S7.2a scenarios (MD-3). |

**Approval needed:** B2-D5. C5-2's network decision stays with C1 / D1.

---

## IF-6 — Evaluation façade and record format (A5, A6, C2, C4, D3; the E1 evaluator)

**Established layers (unchanged):**
- **Accepted row functions:** Block B, I-2H, E0, A-2, A-2.1.
- **Per-run entries:** `check_m2s72_s5v.py` (N = 1), `check_m2s72_s5n.py` (N > 1, S5-2), the WP-A1 entry `check_m2s72_s5n21.py`.
- **Batch logic:** `m2s72_e0vn_batch.py`, `m2s72_e1sel.py`.
- **Leaf rows:** `m2s72_mg2.py` (MG-2), `m2s72_strand.py` (NS-1), `m2s72_a2d.py` (A2).

| Clause | Contract |
|---|---|
| C6-1 Depth rule | A stage evaluation entry may call:<br>(i) accepted row functions, imported unchanged;<br>(ii) leaf rows, through their functions.<br>It **never** calls another entry's CLI, and never wraps a wrapper. The accepted WP-A1 → S5-2 layering stays as it is, as historical. |
| C6-2 One entry per stage | At most one evaluation entry per stage:<br>• E1: the **E1 evaluator** (`check/m2s72_e1eval.py`, after this approval);<br>• E3: the E3 evaluator;<br>• Stage 6: A5's comparator entry.<br>A stage that the existing entries already evaluate (E0v, E0v-N) gets none. |
| C6-3 E1 evaluator | • **Loaded groups** (the accepted E0v-N names at f_E1) are evaluated by the accepted N > 1 functions exactly as E0v-N.<br>• **E1-idle groups** (`M2S72-E1v-…`) are evaluated with the same row functions, parameterised from the generator's group map (`m2s72s5e_gen.e1_groups`), not from name parsing. `check_m2s72_s5v.parse_name` stays pinned.<br>• It adds the leaf rows NS-1 and MG-2.<br>• Rule AR comes from A5. |
| C6-4 Per-UE identity (genuine runs) | **Every genuine-run evaluation takes UE k's NR MAC node id from that run's own `.sca`** (`par M2S72Bridge.ue[k].cellularNic.nrMac macNodeId`, read by the accepted `m2s72_runs.pars()` / `Run72.node_id`). A missing, non-integer, duplicate or out-of-range id, or a log entity of no mapped UE, is an **evaluation error**, never a guess. Identity is never inferred from log order or entity presence. |
| C6-5 Fixture node maps | **JSON node maps are fixture-only.** They may be used only by explicitly identified fixture tests, for example `check/fixtures/a2v1-first-chain.meta.json`, whose `node_ids` were extracted from a recorded `.sca`. A stage entry (C6-2) passes the run's `.sca` to every leaf and refuses a JSON map. The NS-1 CLI currently accepts both forms. Restricting its JSON form to fixtures in code (for example a required fixture flag) is part of the E1 evaluator increment. |
| C6-6 Record format | Each stage entry writes the established pair `<cfg>.check.txt` + `<cfg>.digest.json`. The digest keeps the S5-1 / S5-2 keys (`config`, `kind`, `correctness.gate_failures`, `correctness.rows`, `performance`, `mac_grammar_census`) and **adds** `provenance`:<br>• `commit`;<br>• `ini` (file → sha256);<br>• `generator` sha256;<br>• `stack`;<br>• `node_map` (`.sca` path and sha256);<br>• `leaf_versions`.<br>No existing key changes meaning. |
| C6-7 Vocabulary and exit codes | Row status: PASS, FAIL, NOT EVALUATED, NOT APPLICABLE, INFO. INFO is never a gate; NOT EVALUATED is never a pass. New entries use the exit codes of the leaf rows: 0 PASS, 1 FAIL, 2 evaluation error or refusal, 3 NOT EVALUATED, 4 NOT APPLICABLE. Existing tools keep their own codes. |
| C6-8 Correctness vs performance | Gate rows and measurements stay separate in every record (plan RD-6). A measurement never becomes a gate without a declared protocol row. |

**Approval needed:** B2-D6.

---

## IF-7 — Runner contract (E3, E1 + E4, A6)

**Established runners:**

| Runner | Scope | State |
|---|---|---|
| `m2s72.sh` | CP1 / CP2 | accepted, pinned |
| `m2s72s5.sh` | Stage 5, N = 1: regen, smoke, E0v | S5-1, accepted, pinned |
| `m2s72s5n.sh` | Stage 5, N > 1 batches: plan, `e0vn`, select | A3, approved |
| `m2s72a2v1.sh` | A2-V1, a single-use wrapper | historical |

The lifecycle library `m2s72s5_lib.py` provides outcome classification, the space rule, durable manifests, verification and retention.

| Clause | Contract |
|---|---|
| C7-1 One runner per stage family | • **Stage 5 N > 1 batches** (E0v-N, E3, E1 + E4) have one owner: **`m2s72s5n.sh`, extended with new modes.** Its existing modes, their pins and their outputs stay unchanged, and the A3 tests stay green.<br>• **Stages 6–9** (CP3, Block F, fresh-clone closure) get one new runner, owned by A5 / A6. No other runner is added. |
| C7-2 Shared lifecycle | Every mode uses `m2s72s5_lib.py`: classification (OK / SIM-ABORT / TIMEOUT / ERROR), the space rule, manifests (sha256, fsync), the tier actions and retention. There is no second lifecycle implementation. |
| C7-3 Gates retained | Fail closed on:<br>• a missing `NASCTIME_RESULTS_ROOT`;<br>• a Simu5G version other than 1.8.1;<br>• an existing output directory;<br>• accepted-identity pins (`m2s72.ini`, `m2s72s5.ini`, `m2s72s5e.ini` when it is used, the FGO registry, the WP-A1 wrapper);<br>• the maintainer's signed decision record (AG-1, A3).<br>A runner never sets `S5N_ADAPTER_VALIDATED` and never writes the FGO registry or the repository's `results/`. |
| C7-4 Artefact layout | `$NASCTIME_RESULTS_ROOT/m2/<stage-batch>/{runs,records,manifests}`, with one `runs.tsv` ledger per batch: configuration, seed, commit, regeneration hashes, stack identity, outcome and tier action. |
| C7-5 Evaluation | Each run is evaluated by its stage entry (IF-6); a runner contains no evaluation logic. |
| C7-6 Pin adjustment | Extending `m2s72s5n.sh` needs the A4b preservation test's list (`test_m2s72_a4b.py`, which pins it since `9b2bbf3`) to be adjusted in the same reviewed PR, and A3's own tests to stay green. This is the only accepted-path list that changes. |

**Approval needed:** B2-D7.

---

## Decisions requested, and implementation gates

| Decision | Contract | Unblocks (only after approval) |
|---|---|---|
| B2-D1 | IF-1 (C1-1 … C1-6) | B3 capability increments; BX-VT (with `vlan`); D3's `paths` after D1 |
| B2-D2 | IF-2 | B6-R; the C4 and D3 signals |
| B2-D3 | IF-3 | BX-VT, BX-SB; the D2 probe; the C2 / C4 placement |
| B2-D4 | IF-4 (C4-1, C4-3 … C4-5) | C3 design; C4 after C3 |
| B2-D5 | IF-5 | C2, BX-ME; the D2 topology |
| B2-D6 | IF-6 | The E1 evaluator; A5's comparator entry; the C2 / C4 / D3 checkers |
| B2-D7 | IF-7 | The E3 / E1 + E4 runner modes; A6's runner |

**Not started until approved:** A5, A6, S7.2b (C1 / C2), M3 (D1 … D3), and the E1 evaluator. S7.2b, S7.3 and M3 additionally need the MD-6 specifications.

**Duplicates explicitly avoided:**

| Avoided duplicate | Prevented by |
|---|---|
| A second S-CFG emitter | C1-6 |
| A second Stage 5 generator | §0; C5-4 |
| A second lifecycle library | C7-2 |
| A wrapper over a wrapper | C6-1 |
| A second runner per stage family | C7-1 |
| A new TT node type | C3-1 |
| A second clock model | C4-1 |
| Statistics replacing the log oracles | C2-1 |
