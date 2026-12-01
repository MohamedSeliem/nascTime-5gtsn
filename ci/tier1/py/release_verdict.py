"""Verdict of the release full-stack check (.github/workflows/release-full-stack.yml).

Reads the C-rows written by evaluate.py and requires C-1 .. C-12 and C-14 to be PASS. C-13 (the A2-V1 wrapper suite of
the research evaluation) is not part of the release check. The build stages and the validation must have succeeded,
and the guard must not have stopped the run. Exit 0 only on RELEASE FULL-STACK PASS.
usage: release_verdict.py (environment: EV, STEP_OUTCOMES, GITHUB_STEP_SUMMARY)
"""
import json
import os

REQUIRED_ROWS = [f"C-{i}" for i in range(1, 13)] + ["C-14"]
REQUIRED_STEPS = ["setup", "bootstrap", "verify", "runtime", "b_omnetpp", "b_inet", "b_simu5g", "b_nasctime", "validate",
                  "srcchanges", "lockend"]


def main():
    ev = os.environ["EV"]
    outcomes = {k: v.get("outcome") for k, v in json.loads(os.environ.get("STEP_OUTCOMES") or "{}").items()}
    try:
        state = json.load(open(os.path.join(ev, "c-rows.json")))
    except (OSError, ValueError):
        state = {"stop": False, "guard_failure": True, "rows": []}
    rows = {r["id"]: r for r in state["rows"]}
    failed_steps = [s for s in REQUIRED_STEPS if outcomes.get(s) != "success"]
    failed_rows = [i for i in REQUIRED_ROWS if rows.get(i, {}).get("result") != "PASS"]
    if state.get("stop"):
        v = "STOP"
    elif state.get("guard_failure"):
        v = "INFRASTRUCTURE FAILURE"
    elif not failed_steps and not failed_rows:
        v = "RELEASE FULL-STACK PASS"
    else:
        v = "RELEASE FULL-STACK FAIL"
    lines = [f"# Release full-stack check: {v}", "",
             "Builds the pinned OMNeT++ 6.5.0 / INET 4.7.0 / unmodified Simu5G 1.8.1 stack with opp_env and Nix, builds "
             "nascTime (src/libnasctime.so and the research-runner library), and validates binaries, linkage and the "
             "C++ runtime. No simulation is executed.", "",
             f"Failed steps: {failed_steps or 'none'}; failed criteria: {failed_rows or 'none'}", "",
             "| ID | Criterion | Result | Detail |", "|---|---|---|---|"]
    lines += [f"| {i} | {rows[i]['criterion']} | {rows[i]['result']} | {rows[i]['detail']} |" for i in REQUIRED_ROWS if i in rows]
    text = "\n".join(lines) + "\n"
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text)
    print(text)
    return 0 if v == "RELEASE FULL-STACK PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
