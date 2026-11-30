# nascTime 2.0 — B2 architecture interface contracts (IF-1 … IF-7)

**Status: revision 1 (B2-R1), approved in principle by the maintainer; proposed for adoption as B2-D1 … B2-D7 (documentation only).** No implementation code, configuration, accepted interface, record or decision is changed. Each contract becomes binding only once the maintainer approves it.

**How to read the clauses.**
- **[B] = binding principle.** It holds for every downstream design once approved.
- **[D] = downstream design decision.** The named package's design makes it within the [B] principles. B2 fixes only who decides and against which evidence.

B2 is not a roadmap: order and dates stay in `remaining-work-roadmap.md`.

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
| C1-1 [B] Version rule | A **schema version change** is required when a capability adds a required section, or changes the meaning of an existing field or section. A **backward-compatible optional field or section** may join an existing version only if every specification valid before it compiles to byte-identical output. Which of the two a capability is, is **[D]**: it is decided when that capability's consumer contract is implemented, not here. |
| C1-2 [B] Compatibility | Every valid S-CFG/1 and S-CFG/2 specification compiles to **byte-identical** output under every later compiler. Enforced by:<br>• the 37 T-compat cases;<br>• the committed `m2b3/s72-q0-tas.scfg.ini` and `m2b5/s72-q0-epoch.scfg.ini`;<br>• the four committed S-CFG/1 specifications (hash comparison).<br>No version is ever removed. |
| C1-3 [B] Reserved names only | The names below are **reserved to avoid collisions; nothing else is committed**:<br>• `vlan` (BX-VT: VID classification / translation);<br>• `drb_templates`;<br>• `tscai`;<br>• `topology` (IF-5);<br>• `paths` (S-PATH; semantics reconciled with D1 first).<br>A reservation fixes **no** schema version, no required or optional status and no field: those are [D] under C1-1, decided with each consumer's contract (MD-2). No field or schema is defined before its consumer is designed. |
| C1-4 [B] Placement | The compiler writes **fragments** (`*.scfg.ini`) only. A configuration uses a fragment by `include` in a hand-written or generated test configuration. The compiler never reads or writes an S7.2a configuration. The S7.2a generators never consume compiler output (MD-3). |
| C1-5 [B] Validation | Unchanged from S-CFG/1 §5: type checks at the schema boundary, every error reported, no partial output, no overwrite. Each new section brings its own type-sweep test and conflict rules. |
| C1-6 [B] Ownership | `tools/tsnaf_compile.py` is the **single** S-CFG emitter. A capability is a module-level section checker plus an emitter within it, not a second compiler. |

**Approval needed:** B2-D1 ([B] clauses C1-1, C1-2, C1-3, C1-4, C1-5, C1-6; C1-1's per-capability choice is [D]).

---

## IF-2 — Runtime observation convention (B6-R, C4, D3)

**Established precedent:**
- **Checkers read logs, PCAP and scalars** (the S-OBS rule). Per-module CSV logs carry **integer picoseconds**.
- The library declares one measurement signal (`TtSyncMonitor.residenceExceeded`, `record=count`); `TtGateClock` emits only INET's clock-contract `timeChanged`.
- The accepted configurations already set `**.trafficConditionerLayer.**.statistic-recording = false` and `**.measurementLayer.**.statistic-recording = false`, and vector recording is off by default (`m2s72.ini`).

| Clause | Contract |
|---|---|
| C2-1 [B] Evidence hierarchy | Logs and PCAP remain the **authoritative evidence**; statistics are optional. A runtime signal or statistic is a **derived convenience**. It may be used as evidence only after a test shows that it equals the existing log or PCAP oracle on the same run (B6-R: `bridgeResidence` = `bridge_delay.py`). |
| C2-2 [B] Passivity, and how it is shown | An emitting module must not schedule events, draw random numbers, or change, delay or drop a packet or tag because of observation. **Non-perturbation test:** the same configuration and seed with recording on vs off must give:<br>(a) **identical packet outcomes**: every PCAP of the run byte-identical (the frames, their order and timestamps);<br>(b) **identical timing**: every pre-existing per-frame and gPTP CSV log identical, in integer ps;<br>(c) **identical pre-existing oracles**: the accepted checker rows of the run give identical verdicts and values (e.g. `bridge_delay.py`, the Block B rows);<br>(d) **identical RNG behaviour**: equal draws per physical RNG (`TtSyncMonitorRngProbe` where configured) and an identical event count;<br>(e) the pre-existing scalars and vectors identical.<br>**Allowed differences, declared:** the new observation's own outputs (its statistics in `.sca` / `.vec`, its own log file), the run header (run id, date, configuration name) and the Cmdenv volatile lines (wall clock, speed). Any other difference fails the test. |
| C2-3 [B] Default-off | A signal is emitted only by a module that a configuration explicitly enables (typename or boolean). Every accepted configuration resolves unchanged, and the existing `statistic-recording = false` entries keep new statistics off there. The emission code checks `mayHaveListeners()` before computing a value. |
| C2-4 [B] Naming | Declared with `@signal` / `@statistic` in the emitting module's NED:<br>• the signal name is a camelCase quantity (`bridgeResidence`, `syncState`, `frerRecovered`);<br>• the statistic carries the same name;<br>• a second key (PCP, stream) uses the statistic name `<signal>:<key>`, for example `bridgeResidence:pcp5`.<br>The emitting module instance carries the port or entity key. |
| C2-5 [B] Units and exactness | Durations are emitted as `simtime_t` and recorded in seconds (`@unit(s)`). **Exact comparisons are made on the integer-ps logs, never on recorded statistics.** State values are `long` codes with a code table declared in the NED documentation. |
| C2-6 [B] Scope | B6-R (residence), C4 (S7.3 state, once IF-4 places it) and D3 (FRER recovery) follow C2-1 … C2-5. Simu5G modules are never instrumented: there is no upstream change, and the S-OBS rule is kept. |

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
| C3-1 [B] Node type | The TTs stay `PassThroughTt`. A new TT node type needs a contract showing that no slot, switch feature or bridging element can host the function, **and** a maintainer decision. |
| C3-2 [B] Order of preference | For each new function:<br>(1) an existing INET feature or element, enabled by configuration (for example `hasEgressTrafficShaping`, already used);<br>(2) an existing nascTime slot module, extended;<br>(3) a new nascTime module in an existing slot;<br>(4) a new slot.<br>The function's own design records which step applied and why the earlier ones do not. |
| C3-3 [B] Established slots (retained) | • `eth[1].measurementLayer`: per-frame timestamping (S-META ingress / egress).<br>• `eth[1].trafficConditionerLayer`: link-local gPTP (Pdelay termination, Sync / Follow_Up correction, monitor).<br>• `macLayer.queue`: Qbv gating.<br>• Switch `clock`: the gate clock.<br>These stay where they are; a new function does not displace them. |
| C3-3a [D] Data-plane stream functions | The placement of DS-TT VLAN translation and of the **802.1CB functions** (stream identification, sequence generation and encoding, replication, elimination / recovery) is **not precommitted** to any layer, including the bridging layer. **D1 decides** the 802.1CB placement, from INET 4.7's actual components (for example the `TsnSwitch` stream features `hasStreamRedundancy`, `hasIncomingStreams`, `hasOutgoingStreams`, which the D2 probe exercises) and the private M3 design requirements (MD-6). BX-VT decides its own under C3-2. Both remain bound by C3-1, C3-4, C3-5 and C3-6. |
| C3-4 [B] gPTP isolation | Data-plane functions must not match, change or reorder link-local gPTP frames (01-80-C2-00-00-0E, EtherType 0x88F7), which the port layers terminate or correct. Each data-plane function has a test showing that gPTP outputs are byte-identical with and without it. |
| C3-5 [B] Tag preservation | Region tags (`TtTimestampTag`, `TtSyncIngressTag`) must survive every added function between ingress and egress (S-META). Each function has a test that the M2B-4 per-frame pairing still matches every bridged frame. |
| C3-6 [B] Enablement | One switch per function (a typename or a boolean), default off. Every accepted configuration resolves identically (verified on OMNeT++'s resolution, as the generators' `verify`). |
| C3-7 [D] S7.2b | **Preferred, not assumed** (F-16): the UL and UE-to-UE roles are first evaluated as `TtPtpPort` role flags (`syncIngress` at the DS-TT, `syncEgress` at the NW-TT). C1, with the MD-6 specification, decides whether new C++ is required. |

**Approval needed:** B2-D3 ([B] C3-1 … C3-6; C3-3a and C3-7 are [D] for D1, BX-VT and C1).

---

## IF-4 — Clock-state ownership (C3 / C4, S8)

**MD-5 (PARTIAL):** `TtClock` purity is preserved; the state owner awaits C3. B2 fixes the obligations of whatever owner C3 chooses.

| Clause | Contract |
|---|---|
| C4-1 [B] Purity | `TtClock` and `TtGateClock` are not modified for S7.3. The S5 / S6 records depend on `TtClock` being a pure function of simulation time. |
| C4-2 [D] Owner candidates | (a) a new `ITtSyncMonitor` implementation at `TtPtpPort.monitor` (the established optional slot), or (b) an engine-side module inside `TtPtpPort`. **C3 decides**, with the MD-6 S7.3 specification. |
| C4-3 [B] Observation | The state and its transitions are observable through a CSV log (integer ps; the primary evidence) and an IF-2 state signal (C2-5 code table). The independent state oracle of C3 reads the log. |
| C4-4 [B] Faults | Window fault injection reuses or extends the test-only `SyncFaultInjectorLayer` / `PdelayFaultInjectorLayer`. No injector reaches any non-test configuration. |
| C4-5 [B] Feedback | Detection and state (L-det / L-state) are passive with respect to timing. If L-rec (experimental, F2) needs a corrective action on the clock, it is a separate, labelled module that leaves `TtClock` unchanged, and needs its own decision. |

**Approval needed:** B2-D4 ([B] C4-1, C4-3 … C4-5; C4-2 is [D] for C3).

---

## IF-5 — Scenario and topology extension (C2, BX-ME, D2)

| Clause | Contract |
|---|---|
| C5-1 [B] Extend `M2S72Bridge` | New behaviour comes through **new default-off parameters**; the existing defaults stay unchanged. Every accepted configuration of `m2s72.ini`, `m2s72s5.ini` and `m2s72s5e.ini` must resolve identically before and after: the generators' `verify` / `check` plus the T-compat suite. |
| C5-2 [B] / [D] New network only for structural change | A new network is justified only where the module graph itself changes (for example a second gNB / UPF for TP-3, if D1 needs it). It must reuse `PassThroughTt`, the slot contract (IF-3) and the same naming (`ue[k]`, `dsTt[k]`, `talker[k]`, `listener`, `nwTt`), so that the run readers and the per-UE identity (IF-6) apply unchanged. C1 / D1 decide with MD-6. |
| C5-3 [B] Compiler binding | The constants of `tsnaf_compile.py` that are bound to the topology (`PORTS`, the `ds-tt[k]` naming, the queue path, `NTC`) become the **default topology profile** `m2s72bridge`. Other profiles arrive only through the IF-1 `topology` section, when a consumer needs one, each with its own compatibility tests. |
| C5-4 [B] N | N ∈ {1, 2, 4, 8} for S7.2a stays as declared (DR-05). BX-ME's N = 3 and the S7.2b roles are parameters of the same network, generated by the single owner `m2s72s5e_gen.py`, or by the compiler for non-S7.2a scenarios (MD-3). |

**Approval needed:** B2-D5 ([B] C5-1, C5-3, C5-4 and the principle of C5-2; whether a new network is needed is [D] for C1 / D1).

---

## IF-6 — Evaluation façade and record format (A5, A6, C2, C4, D3; the E1 evaluator)

**Established layers (unchanged):**
- **Accepted row functions:** Block B, I-2H, E0, A-2, A-2.1.
- **Per-run entries:** `check_m2s72_s5v.py` (N = 1), `check_m2s72_s5n.py` (N > 1, S5-2), the WP-A1 entry `check_m2s72_s5n21.py`.
- **Batch logic:** `m2s72_e0vn_batch.py`, `m2s72_e1sel.py`.
- **Leaf rows:** `m2s72_mg2.py` (MG-2), `m2s72_strand.py` (NS-1), `m2s72_a2d.py` (A2).

| Clause | Contract |
|---|---|
| C6-1 [B] Depth rule | A stage evaluation entry may call:<br>(i) accepted row functions, reused under C6-1a;<br>(ii) leaf rows, through their functions.<br>It **never** calls another entry's CLI, and never wraps a wrapper. The accepted WP-A1 → S5-2 layering stays as it is, as historical. |
| C6-1a [B] Reuse of accepted functions: checked, never assumed | **Importability is verified per module before a design relies on it** (an import test in the new entry's suite). Three classes exist at `36f6eaa`:<br>• **Importable as is:** e.g. `m2s72_peru.py`, `check_m2s72_s5n21.py`.<br>• **Importable only with the established `sys.argv` shim**, because they read arguments at import: `check_m2s5`, `oracle_m2s3`, `check_m2s72_e0`, `check_m2s72_b`, `check_m2s72_i2h`, `check_m2s72_s5v`, `check_m2s72_s5n`; `m2s72_runs` installs the shim itself. Their row functions append to a **module-global row list** (`E.rows`), so a caller records the start index and reads only its own rows (the S5-1 / S5-2 precedent).<br>• **Not importable**, because it executes at import: `simulations/m1/check/check_v181.py`. Reuse is a **verbatim copy of the needed function, pinned by an AST source-equality test** (the NS-1 precedent).<br>A frozen or accepted checker module is never edited to make it importable. |
| C6-1b [B] Shared pure helper (only if necessary) | Where two stage entries would otherwise **duplicate correctness logic**, that logic may move into **one small shared helper module** with these properties:<br>• pure functions;<br>• no CLI, no I/O policy, no verdict aggregation, no row registry;<br>• imports only accepted functions.<br>It is not a façade, and it never changes the behaviour of a frozen checker: frozen modules keep their own code. Its introduction is recorded in the entry's design. |
| C6-2 [B] One entry per stage | At most one evaluation entry per stage:<br>• E1: the **E1 evaluator** (`check/m2s72_e1eval.py`, after this approval);<br>• E3: the E3 evaluator;<br>• Stage 6: A5's comparator entry.<br>A stage that the existing entries already evaluate (E0v, E0v-N) gets none. |
| C6-3 [D] E1 evaluator | • **Loaded groups** (the accepted E0v-N names at f_E1) are evaluated by the accepted N > 1 functions exactly as E0v-N.<br>• **E1-idle groups** (`M2S72-E1v-…`) are evaluated with the same row functions, parameterised from the generator's group map (`m2s72s5e_gen.e1_groups`), not from name parsing. `check_m2s72_s5v.parse_name` stays pinned.<br>• It adds the leaf rows NS-1 and MG-2.<br>• Rule AR comes from A5. |
| C6-4 [B] Per-UE identity (genuine runs) | **Every genuine-run evaluation takes UE k's NR MAC node id from that run's own `.sca`** (`par M2S72Bridge.ue[k].cellularNic.nrMac macNodeId`, read by the accepted `m2s72_runs.pars()` / `Run72.node_id`). A missing, non-integer, duplicate or out-of-range id, or a log entity of no mapped UE, is an **evaluation error**, never a guess. Identity is never inferred from log order or entity presence. |
| C6-5 [B] Fixture node maps | **JSON node maps are fixture-only.** They may be used only by explicitly identified fixture tests, for example `check/fixtures/a2v1-first-chain.meta.json`, whose `node_ids` were extracted from a recorded `.sca`. A stage entry (C6-2) passes the run's `.sca` to every leaf and refuses a JSON map. The NS-1 CLI currently accepts both forms. Restricting its JSON form to fixtures in code (for example a required fixture flag) is part of the E1 evaluator increment. |
| C6-6 [B] Record format | Each stage entry writes the established pair `<cfg>.check.txt` + `<cfg>.digest.json`. The digest keeps the S5-1 / S5-2 keys (`config`, `kind`, `correctness.gate_failures`, `correctness.rows`, `performance`, `mac_grammar_census`) and **adds** `provenance`:<br>• `commit`;<br>• `ini` (file → sha256);<br>• `generator` sha256;<br>• `stack`;<br>• `node_map` (`.sca` path and sha256);<br>• `leaf_versions`.<br>No existing key changes meaning. |
| C6-7 [B] Vocabulary and exit codes | Row status: PASS, FAIL, NOT EVALUATED, NOT APPLICABLE, INFO. INFO is never a gate; NOT EVALUATED is never a pass. New entries use the exit codes of the leaf rows: 0 PASS, 1 FAIL, 2 evaluation error or refusal, 3 NOT EVALUATED, 4 NOT APPLICABLE. Existing tools keep their own codes. |
| C6-8 [B] Correctness vs performance | Gate rows and measurements stay separate in every record (plan RD-6). A measurement never becomes a gate without a declared protocol row. |

**Approval needed:** B2-D6 ([B] C6-1, C6-1a, C6-1b, C6-2, C6-4 … C6-8; C6-3 is the E1 evaluator's [D] design frame).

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
| C7-1 [B] Stage 5 batches | **`m2s72s5n.sh` is the preferred Stage 5 N > 1 batch runner** (E0v-N, E3, E1 + E4), extended with new modes, **subject to** compatibility: its existing modes, pins and outputs unchanged; the A3 tests green; the accepted-path tests adjusted only as C7-6 states. If an extension cannot meet that, the extension's design must show why before any alternative is proposed. |
| C7-1a [B] / [D] Stages 6–9 | **[B]:** Stages 6–9 follow **one runner architecture**: the modes of C7-3 … C7-5 and the shared lifecycle library (C7-2), with no second lifecycle implementation. **[D]:** the executable(s) and the stage coverage of each (CP3, Block F, fresh-clone closure) are decided by A5 / A6 after examining their requirements (MD-6 for the Stage 6 design). B2 does not commit several distinct stages to one executable. |
| C7-2 [B] Shared lifecycle | Every mode uses `m2s72s5_lib.py`: classification (OK / SIM-ABORT / TIMEOUT / ERROR), the space rule, manifests (sha256, fsync), the tier actions and retention. There is no second lifecycle implementation. |
| C7-3 [B] Gates retained | Fail closed on:<br>• a missing `NASCTIME_RESULTS_ROOT`;<br>• a Simu5G version other than 1.8.1;<br>• an existing output directory;<br>• accepted-identity pins (`m2s72.ini`, `m2s72s5.ini`, `m2s72s5e.ini` when it is used, the FGO registry, the WP-A1 wrapper);<br>• the maintainer's signed decision record (AG-1, A3).<br>A runner never sets `S5N_ADAPTER_VALIDATED` and never writes the FGO registry or the repository's `results/`. |
| C7-4 [B] Artefact layout | `$NASCTIME_RESULTS_ROOT/m2/<stage-batch>/{runs,records,manifests}`, with one `runs.tsv` ledger per batch: configuration, seed, commit, regeneration hashes, stack identity, outcome and tier action. |
| C7-5 [B] Evaluation | Each run is evaluated by its stage entry (IF-6); a runner contains no evaluation logic. |
| C7-6 [B] Pin adjustment | Extending `m2s72s5n.sh` needs the A4b preservation test's list (`test_m2s72_a4b.py`, which pins it since `9b2bbf3`) to be adjusted in the same reviewed PR, and A3's own tests to stay green. This is the only accepted-path list that changes. |

**Approval needed:** B2-D7 ([B] C7-1, C7-2 … C7-6 and the architecture part of C7-1a; the executable choice in C7-1a is [D] for A5 / A6).

---

## Decisions requested, and implementation gates

| Decision | Contract | Unblocks (only after approval) |
|---|---|---|
| B2-D1 | IF-1 (C1-1 … C1-6) | B3 capability increments; BX-VT (with `vlan`); D3's `paths` after D1 |
| B2-D2 | IF-2 | B6-R; the C4 and D3 signals |
| B2-D3 | IF-3 | BX-VT, BX-SB; the D2 probe (802.1CB placement decided in D1); the C2 / C4 placement |
| B2-D4 | IF-4 (C4-1, C4-3 … C4-5) | C3 design; C4 after C3 |
| B2-D5 | IF-5 | C2, BX-ME; the D2 topology |
| B2-D6 | IF-6 | The E1 evaluator; A5's comparator entry; the C2 / C4 / D3 checkers |
| B2-D7 | IF-7 | The E3 / E1 + E4 runner modes; the Stage 6–9 runner design (A5 / A6) |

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
