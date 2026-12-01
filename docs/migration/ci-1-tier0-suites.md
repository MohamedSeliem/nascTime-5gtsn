# CI-1 — hosted tier-0 coverage of the A4a, A4b, A5 and A6 suites

**Status:** CI-only change, development level 2. Not scientific evidence; no acceptance decision changes.
**Base:** `m2/continuation` at `a7e31b6` (A6 merged).
**Branch:** `ci/ci-1-tier0-suites`.
**Authorisation:** the maintainer's CI-1 approval of 1 December 2026, Option 1 with restrictions 1–7.

## 1. Change

`.github/workflows/tier0-python.yml` gains four steps, the 16th to 19th suites. Each runs in the default mode, with the same gate conditions as the existing steps (runner prepared, fixture gate and Simu5G 1.8.1 identity gate passed):

| Step | Command | Declared final line |
|---|---|---|
| Suite `test_m2s72_a4a.py` | `run_suite.sh test_m2s72_a4a.py "…"` | `A4a tests: 14 / 14 PASS, 0 FAIL` |
| Suite `test_m2s72_a4b.py` | `run_suite.sh test_m2s72_a4b.py "…"` | `A4b tests: 16 / 16 PASS, 0 FAIL` |
| Suite `test_m2s72_a5.py` | `run_suite.sh test_m2s72_a5.py "…"` | `A5 Stage 6 tests: 21 / 21 PASS, 0 FAIL` |
| Suite `test_m2s72_a6.py` | `run_suite.sh test_m2s72_a6.py "…"` | `A6 staging tests: 22 / 22 PASS, 0 FAIL` |

`run_suite.sh` is unchanged. It runs `cd simulations/m2/check; python3 -B <suite>` and requires all of the following:
- exit 0;
- the final line exactly as declared;
- every non-success count zero.

**Each line is the suite's own summary `print`:**

| Suite | Summary `print` |
|---|---|
| A4a | `test_m2s72_a4a.py`: `A4a tests: {n} / {len(RESULTS)} PASS, {…} FAIL` |
| A4b | `test_m2s72_a4b.py`: `A4b tests: …` |
| A5 | `test_m2s72_a5.py`: `A5 Stage 6 tests: …` |
| A6 | `test_m2s72_a6.py`: `A6 staging tests: …` |

**The counts are the post-CI-1 counts:** each suite has one new negative-control test, and A6 has two (§3).

**Unchanged:**
- the 15 existing suite steps, their invocation and expected lines;
- the fixture gate and the Simu5G identity gate;
- the runner;
- triggers, permissions and the 30-minute timeout.

**Replaced lines (3):** the declared suite count in the header comment, and the two job-summary lines that compare the number of results with the declared count (15 → 19).

**No OMNeT++ is needed.** A4a and A4b read recorded OMNeT++ resolutions. A6 uses a stub simulator, a stub evaluator and TEST-ONLY throwaway `ssh-keygen` keys. All four pass with OMNeT++ off the `PATH`.

**Timeout review.** Measured locally:

| Suite | Time |
|---|---|
| A4a | about 3 s |
| A4b | about 4 s |
| A5 | about 1 s |
| A6 | about 40–47 s |

That is under a minute in total. The existing hosted job takes about 10–12 minutes, dominated by the A3 suite at about 7–8 minutes. The 30-minute timeout is kept.

## 2. Why the preservation tests needed an exception

**The conflict.** Each of A4a, A4b, A5 and A6 contains a historical preservation test whose pin list includes `.github`. It requires no tracked file under `.github/` to be modified, renamed or deleted since the suite's base commit (`632b45f`, `9b2bbf3`, `ee18880`, `78eb48c`). A6 additionally requires its exact changed-file inventory relative to `78eb48c`. CI-1 must modify `.github/workflows/tier0-python.yml`, so with the workflow change alone, the four suites being added failed:

| Suite | Result |
|---|---|
| A4a | 12 / 13 |
| A4b | 14 / 15 |
| A5 | 19 / 20 |
| A6 | 18 / 20 |

**The fix.** The precedent is A3's suite, which already excepts this one file (`":(exclude).github/workflows/tier0-python.yml"`, "the one authorised CI change"). The same single exception is applied to the four pins.

## 3. Exact permitted paths and their regression coverage

| Test file | Change | Permitted path(s) |
|---|---|---|
| `test_m2s72_a4a.py`, `test_m2s72_a4b.py`, `test_m2s72_a5.py`, `test_m2s72_a6.py` | Pin list: `".github"` kept, plus exactly one exclude pathspec | `.github/workflows/tier0-python.yml` only |
| `test_m2s72_a6.py` | Inventory `A6_FILES` extended | `.github/workflows/tier0-python.yml` (M), `docs/migration/ci-1-tier0-suites.md` (A). The four preservation tests were already in the inventory (A4a, A4b, A5: M; A6: A). |

**Unchanged:**
- every other pin entry;
- the add-only rules for the A6-extended files (`m2s72s5n.sh`, `m2s72_e0vn_batch.py`);
- all historical preservation assertions;
- every other test.

**Negative controls (new tests; they run in hosted tier-0 with their suites):**
- **Pathspec control** (one per suite: A4a, A4b, A5, A6). It replays the suite's own pin list in a scratch git repository:
  - a modification of `tier0-python.yml` is accepted;
  - a modification of `.github/workflows/tier1-full-stack.yml` is **rejected**;
  - a modification of `.github/CODEOWNERS` is **rejected**;
  - a modification of a pinned non-`.github` path (`src/…`) is **rejected**;
  - a deletion of a `.github` file is **rejected**;
  - a rename of a `.github` file is **rejected**;
  - the pin list holds exactly one exclude, and `.github` itself is still pinned.
- **Inventory control** (A6). Synthetic `git diff --name-status` inputs:
  - the declared A6 + CI-1 set is accepted, and so are A6's own regression records;
  - **rejected:** another `.github` file, a deleted `.github` file, a pinned configuration, an undeclared document, an untracked undeclared file, the source of a rename, and `tier0-python.yml` with the wrong change type (added instead of modified).
- **Mutation checks of the controls** are recorded in §4.

## 4. Verification (local, before push)

**All 19 workflow-declared suites** were run with the local replica of the hosted steps. It parses every `run_suite.sh` line of the workflow and runs each suite as declared, with WP-A1 isolated. **Result: 19 suites at their declared lines, 0 failed.**

The four new suites:

| Suite | Result | Time |
|---|---|---|
| A4a | 14 / 14 | 2 s |
| A4b | 16 / 16 | 3 s |
| A5 | 21 / 21 | 1 s |
| A6 | 22 / 22 | 37 s |

**Mutation and end-to-end controls** (each restored afterwards; the suites then passed again):

| Control | Result |
|---|---|
| m1: A4a pin exclude widened to all of `.github` | A4a 13 / 14: the CI-1 control fails |
| m2: A4a exclude removed (with the CI-1 workflow change present) | A4a 12 / 14: preservation and the control fail |
| m3: the A6 inventory accepts any `.github` path | A6 21 / 22: the inventory control fails |
| m4: `.github/workflows/tier1-full-stack.yml` actually modified in the working tree | A4a 13 / 14, A4b 15 / 16, A5 20 / 21, A6 20 / 22: every pin still rejects it |

The hosted results are reported with the PR.

## 5. Boundaries

Nothing else is changed:
- simulation code, generators, configurations, evaluators, the registry, evidence, verdicts or production gates;
- any tier-1 label;
- any simulation.
