# A6 — executor runbook: Stage 5 batch staging, Stage 6 evaluation entry, bundle, rehearsal and closure

**Status:** A6, development level 2. This runbook lists only commands that are **implemented and tested** (`simulations/m2/check/test_m2s72_a6.py`, `test_m2s72_a5.py`). Workflows that are not implemented, or that are blocked, are listed in §6 and are never to be improvised. Nothing here is scientific evidence or acceptance.

**Base:** `m2/continuation` at `78eb48c` (A5 merged). Decisions A6-D1 … D5 (maintainer review of the A6 preparation inventory).

All paths below are relative to `simulations/m2/` unless stated otherwise.

## 1. Environment (all runner modes)

| Variable | Requirement |
|---|---|
| `S5_E0VN_MODE` | `production` or `test`, explicitly. Production refuses every `S5_TEST_*` / `STUB_*` variable. |
| `OMNETPP_ROOT`, `INET_ROOT`, `SIMU5G_ROOT` | Set explicitly. `$SIMU5G_ROOT/Version` must read `1.8.1`. |
| `NASCTIME_RESULTS_ROOT` | An absolute isolated root (`nt_results.sh`). The repository's `results/` is never written. |

## 2. Stage 5 batch staging (P1, `m2s72s5n.sh`)

A batch is described by a **batch spec**. Its format, `nasctime-m2-batch/1`, is documented in `check/m2s72_e0vn_batch.py`. The spec is produced from an approved protocol; A6 provides no spec.

**What a spec fixes:**
- the batch name;
- `stage=5`;
- the committed protocol and its sha256;
- an **allowlisted** evaluator key (at present only `s5n21`, the pinned WP-A1 wrapper, evaluating `m2s72s5.ini` E0v-N configurations at seed 0);
- `run_bytes` and `run_limit_s`;
- the runs.

The runner never takes an evaluator path, a size or a time limit from the environment in batch modes.

**Validate a spec** (no runner, no simulation):

```bash
python3 -I -B check/m2s72_e0vn_batch.py batch-spec <spec> "$PWD"
```

**Plan** (no simulation, no decision record needed). Writes `$NASCTIME_RESULTS_ROOT/m2/M2-S7.2a-batch-[TEST-]plan-<batch>/records/plan.txt`, containing every exact simulation and evaluation command and the production requirements:

```bash
./m2s72s5n.sh batch-plan <spec>
```

**Execute.** Layout `$NASCTIME_RESULTS_ROOT/m2/M2-S7.2a-batch-[TEST-]<batch>/{runs,records,manifests}`:

```bash
./m2s72s5n.sh batch <spec>
```

**Inputs required in both modes, as for `e0vn`** (AG-1 and the environment gates are unchanged):
- `S5_E0VN_DECISIONS`, `S5_E0VN_DECISIONS_SIG`, `S5_E0VN_ALLOWED_SIGNERS`;
- `S5N_ADAPTER_VALIDATED` and `S5_ENV_DECISION`, which must agree with the decision record. The runner compares them and never sets them.

**Production additionally requires:**
- `S5_BATCH_AUTH`: an authorization record, format `nasctime-m2-batch-auth/1`, binding the spec's sha256, its batch name and its protocol (path, sha256, approval reference);
- `S5_BATCH_AUTH_SIG`: its signature, `ssh-keygen -Y sign` in the namespace `nasctime-m2-batch-approval`, verified against `S5_E0VN_ALLOWED_SIGNERS`.

Production is refused at present in any case: neither AG-1 (`AUTH_GATE_APPROVAL`) nor the batch gate (`BATCH_GATE_APPROVAL`) has been approved.

**Test mode** is synthetic and never evidence. Its hooks are `S5_TEST_SKIP_BUILD=1` and `S5_TEST_BATCH_EVALUATOR=<stub>`.

**Per run:**
1. The free-space rule is applied.
2. The simulation runs with the exact command from `plan.txt`.
3. The run is classified (`m2s72s5_lib.py`: OK / SIM-ABORT / TIMEOUT / ERROR).
4. A manifest is written to `manifests/<cfg>-s<seed>.manifest.sha256`.
5. The allowlisted evaluator runs (`records/<cfg>/`).
6. A row is written to `records/runs.tsv`: configuration, seed, commit, ini sha256, stack, outcome, check, manifest, tier.

**Exit codes:**

| Exit | Meaning |
|---|---|
| 0 | Every run completed and evaluated |
| 1 | Refused |
| 3 | Stopped by the free-space rule |
| 5 | Non-OK simulation outcome (tier B kept) |
| 6 | Evaluator rc ≠ 0 (tier B kept) |

Raw outputs of passing runs are kept (tier C pending). **Releasing batch outputs is not part of A6.**

**Existing modes** (`plan`, `e0vn`, `select`, `release`) are unchanged. See `results/M2-S7.2a-e0vn-protocol.md`.

## 3. Stage 6 evaluation entry (A5, `check/check_m2s72_stage6.py`)

The A5 entry evaluates a pair of runs. Rule AR here is the accepted I-5 rule: it checks **input / term consistency, not a complete shared-resource attribution**.

```bash
python3 -B check/check_m2s72_stage6.py ar <runs> <cfg> <rep> <ref runs> <ref cfg> <ref rep> <slaves> [--clocks ideal|Ca|Eall] [--control] --out <new dir>
```

```bash
python3 -B check/check_m2s72_stage6.py outside <ref runs> <ref cfg> <runs> <cfg> <rep> <affected|-> [--canary] --out <new dir>
```

- **Exit codes:** 0 PASS, 1 FAIL, 2 error or refusal, 3 NOT EVALUATED.
- **`outside` refusal:** the mode refuses an affected set that leaves no meaningful unaffected comparison (S-1 … S-4).
- **No runner:** there is no runner for Stage 6. Its execution ownership is deferred until the specification exists (A6-D1).

## 4. Bundle and offline rehearsal (P2, `check/m2s72_closure.py`)

Preparation only. These commands re-run no simulation and are not Stage 9 acceptance.

```bash
python3 -B check/m2s72_closure.py bundle <ref> <records path>... -- <new out dir>
```

```bash
python3 -B check/m2s72_closure.py rehearse <bundle dir> <new work dir> --expect <commit> [--suite check/test_<name>.py]...
```

**`bundle`** writes:
- the git bundle of `<ref>`;
- `bundle.manifest.sha256`;
- `records.manifest.sha256` (the committed records under the given repository-relative paths);
- `bundle.txt`.

**`rehearse`** performs, in a new directory:
- **R-1:** the bundle against its manifest;
- **R-2:** `git bundle verify`;
- **R-2b / R-2c:** the bundle head equals the recorded commit, which equals `--expect` (the commit to reproduce);
- **R-3:** a fresh clone at the recorded commit;
- **R-4:** the committed records against their manifest;
- **R-5:** the `check` mode of `m2s72_gen.py`, `m2s72s5_gen.py` and `m2s72s5e_gen.py`;
- **R-6:** each `--suite`.

It writes `rehearsal.txt`. Exit codes: 0 VERIFIED, 1 NOT VERIFIED, 2 refused.

## 5. Results-document closure (P3)

**Template:** `simulations/m2/results/templates/M2-S7.2a-stage8-results-template.md`. It contains placeholders only: no verdicts and no numbers. A results document is filled from committed records and checked with:

```bash
python3 -B check/m2s72_closure.py closure <document> [<commit>]
```

The check fails on:
- any unfilled placeholder;
- a missing or duplicate cited-record id;
- a cited path that is not committed at that commit;
- a cited sha256 that differs from the committed content.

It checks the integrity of the citations only.

## 6. Not implemented or blocked (do not improvise)

| Workflow | State | Blocked on |
|---|---|---|
| FI-1 … FI-8, their affected sets; CN-1 … CN-4; Block E; NC-ar-swap; shared-resource attribution of AR; CP3 protocol and acceptance | Not implemented | Private design §7 |
| Block F configurations and the empirical seed audit; Block T traces | Not implemented | Design §11; decision O-5 / S5-2-D1 |
| Stage 6–9 runner ownership | Deferred | A6-D1, until the specifications exist |
| E1 and E3 evaluators (per-run evaluation of E1-idle / E3v names) | Not implemented; outside A6 | C6-3; E3 protocol |
| Batch-output release (records committed, then raw deleted) for batch modes | Not implemented | A later reviewed increment |
| Production batch execution | Refused | AG-1 and batch-gate approval by the maintainer |
| Stage 8 results document, G0, Stage 9 fresh-clone reproduction of the final tip | Not started | Completed stages 1–7; independent execution |
| Static RNG audit of the E1 N = 4 configurations (P5) | Excluded from A6 | A6-D4 |
| Hosted CI coverage of the A4a / A4b / A5 / A6 suites | Not changed | CI-1 (A6-D5) |
