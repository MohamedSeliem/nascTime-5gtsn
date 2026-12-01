#!/usr/bin/env python3
"""A6 tests (no simulation, no evidence): P1 Stage 5 batch-spec staging (m2s72_e0vn_batch.py batch-*, m2s72s5n.sh
batch-plan / batch with a STUB simulator and a STUB evaluator), P2 bundle and offline rehearsal and P3 results-document
closure (m2s72_closure.py), and the preservation of everything accepted. Every number is synthetic.

    python3 -B check/test_m2s72_a6.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
M2 = os.path.dirname(HERE)
NASCTIME = os.path.dirname(os.path.dirname(M2))
sys.path.insert(0, HERE)
import m2s72_e0vn_batch as BAT  # noqa: E402
import m2s72s5_lib as LIB  # noqa: E402
import m2s72_closure as CL  # noqa: E402

BASE = "78eb48c"                      # m2/continuation at the start of A6 (PR #24 merged)
PROTOCOL = "simulations/m2/results/M2-S7.2a-e0vn-protocol.md"     # a committed protocol (TEST specs cite it only as one)
C1, C2 = "M2S72-E0vN-q0-one0-n1-f1", "M2S72-E0vN-q0-one0-n2-f1"
CLOSURE = os.path.join(HERE, "m2s72_closure.py")
TEMPLATE = os.path.join(M2, "results", "templates", "M2-S7.2a-stage8-results-template.md")
# CI-1: .github/workflows/tier0-python.yml is the one authorised workflow change (every other .github path stays pinned)
UNCHANGED = ["simulations/m2/m2s72.sh", "simulations/m2/m2s72s5.sh", "simulations/m2/m2s72a2v1.sh",
             "simulations/m2/m2s72.ini", "simulations/m2/m2s72s5.ini", "simulations/m2/m2s72s5e.ini",
             "simulations/m2/omnetpp.ini", "simulations/m2/tools", "simulations/m2/scfg", "simulations/nt_results.sh",
             "simulations/m2/check/m2s72s5_lib.py", "simulations/m2/check/m2s72_e1sel.py",
             "simulations/m2/check/check_m2s72_s5n21.py", "simulations/m2/check/check_m2s72_stage6.py",
             "simulations/m2/check/check_m2s72_s5v.py", "simulations/m2/check/check_m2s72_s5n.py",
             "simulations/m2/check/check_m2s72_b.py", "simulations/m2/check/m2s72_compare.py",
             "simulations/m2/check/m2s72_fgo_registry.json", "simulations/m2/check/expect",
             "simulations/m2/check/fixtures", "simulations/m2/check/test_m2s72_e0vn_batch.py",
             "simulations/m2/results", "src", ".github",
             ":(exclude).github/workflows/tier0-python.yml", "docs/migration/b2-interface-contracts.md"]
# the only lines A6 replaces in the two extended files (every other existing line is unchanged; A3 suite green)
A6_REPLACED = {
    "simulations/m2/m2s72s5n.sh": {
        '[ -n "$MODE" ] || die "usage: m2s72s5n.sh plan <h16|h5> | e0vn <h16|h5> | select | release <stage>"',
        'if [ "$MODE" = e0vn ] || [ "$MODE" = select ]; then',
        '  dmsg=$("${BAT[@]}" decisions "$S5_E0VN_DECISIONS" "$( [ "$MODE" = select ] && echo select || echo "$SEG")") '
        '|| die "decision record refused: $dmsg"'},
    "simulations/m2/check/m2s72_e0vn_batch.py": {
        '    if segment not in ("h16", "h5", "select"):', "def authorize(record, sig, allowed):",
        '    statement and the signer key fingerprint"""',
        '        r = subprocess.run([kg, "-Y", "verify", "-f", allowed, "-I", AUTH_PRINCIPAL, "-n", AUTH_NAMESPACE, "-s", sig],',
        '        raise Refused(f"the signature does not verify for {AUTH_PRINCIPAL} / {AUTH_NAMESPACE}: "'},
}
RESULTS = []


def test(name):
    def deco(fn):
        try:
            fn()
            RESULTS.append((name, True, ""))
        except AssertionError as ex:
            RESULTS.append((name, False, str(ex)[:500]))
        except Exception as ex:   # noqa: BLE001
            RESULTS.append((name, False, f"{type(ex).__name__}: {ex}"[:500]))
        return fn
    return deco


def refused(fn, *a, **kw):
    try:
        fn(*a, **kw)
    except BAT.Refused as ex:
        return str(ex)
    raise AssertionError(f"{fn.__name__} was not refused")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def spec(path, runs=((C1, 0), (C2, 0)), drop=(), extra="", **over):
    kv = {"batch": "a6-test", "stage": "5", "protocol": PROTOCOL, "protocol_sha256": sha(os.path.join(NASCTIME, PROTOCOL)),
          "evaluator": "s5n21", "ini": "m2s72s5.ini", "run_bytes": "1000", "run_limit_s": "60"}
    kv.update(over)
    lines = ["# TEST ONLY batch spec (synthetic; never evidence)", "format=" + BAT.BATCH_FORMAT]
    lines += [f"{k}={v}" for k, v in kv.items() if k not in drop]
    lines += [f"run={c} {s}" for c, s in runs]
    open(path, "w").write("\n".join(lines) + "\n" + extra)
    return path


# ------------------------------------------------------------------- signing (TEST ONLY throwaway keys) ---------
def _keypair(d, name="key"):
    k = os.path.join(d, name)
    if not os.path.exists(k):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "TEST ONLY", "-f", k], check=True)
    return k


def _allowed(d, key="key"):
    pub = open(_keypair(d, key) + ".pub").read().split()
    p = os.path.join(d, "allowed_signers")
    open(p, "w").write(f"{BAT.AUTH_PRINCIPAL} {pub[0]} {pub[1]}\n")
    return p


def _sign(path, key, ns):
    if os.path.exists(path + ".sig"):
        os.remove(path + ".sig")
    subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", key, "-n", ns, path], check=True, capture_output=True)
    return path + ".sig"


AV, ED = "TEST ONLY adapter validation reference (not a decision)", "TEST ONLY environment decision"


def decisions(d):
    p = os.path.join(d, "decisions.txt")
    kv = {"S5-2-D1": "not-adopted", "S5-2-D2": "approved", "S5-2-D3": "approved", "S5-2-D4": "approved",
          "S5-2-D5": "not-approved", "S5-2-D6": "approved", "adapter_validated": AV, "env_decision": ED,
          "ac5_record": "TEST ONLY", "ac6_record": "TEST ONLY", "date": "2026-11-30"}
    open(p, "w").write("format=" + BAT.DECISIONS_FORMAT + "\n" + "".join(f"{k}={v}\n" for k, v in kv.items()))
    _sign(p, _keypair(d), BAT.AUTH_NAMESPACE)
    return p


def auth(d, spec_path, ns=BAT.BATCH_NAMESPACE, **over):
    sp = BAT.read_batch_spec(spec_path, M2)
    kv = {"spec_sha256": sp["sha256"], "batch": sp["batch"], "protocol": sp["protocol"],
          "protocol_sha256": sp["protocol_sha256"], "protocol_approval": "TEST ONLY (no approval)", "date": "2026-11-30"}
    kv.update(over)
    p = os.path.join(d, "batch-auth.txt")
    open(p, "w").write("format=" + BAT.BATCH_AUTH_FORMAT + "\n" + "".join(f"{k}={v}\n" for k, v in kv.items() if v is not None))
    return p, _sign(p, _keypair(d), ns)


# ------------------------------------------------------------------------------------------------- stubs ---------
STUB_OPP = r'''#!/bin/bash
# stub opp_run (tests only)
[ "$1" = -v ] && { echo "Version: STUB"; exit 0; }
cfg=""; rd=""
for a in "$@"; do case "$a" in --result-dir=*) rd=${a#--result-dir=} ;; esac; done
while [ $# -gt 0 ]; do [ "$1" = -c ] && cfg=$2; shift; done
mkdir -p "$rd/$cfg"; echo "scalar stub" > "$rd/$cfg/0.sca"; head -c 512 /dev/urandom > "$rd/$cfg/x.pcap"
echo "$cfg" >> "$STUB_SIMS"
[ -n "${STUB_SLEEP:-}" ] && sleep "$STUB_SLEEP"
[ "${STUB_ABORT:-}" = "$cfg" ] && { echo "<!> Error: LteMacEnb::macPduMake(): no free H-ARQ process for the MAC PDU to UE 2049"; exit 1; }
echo "<!> Simulation time limit reached"; exit 0
'''
STUB_EVAL = r'''#!/usr/bin/env python3
# stub per-run evaluator (tests only); never a genuine evaluation
import json, os, sys
mode, runs, cfg, rec = sys.argv[1:5]
open(os.environ["STUB_CALLS"], "a").write(json.dumps({"argv": sys.argv[1:], "isolated": sys.flags.isolated,
    "av": os.environ.get("S5N_ADAPTER_VALIDATED"), "sca": os.path.isfile(os.path.join(runs, cfg, cfg, "0.sca"))}) + "\n")
if os.path.lexists(rec):
    print("REFUSED: records dir exists"); sys.exit(2)
os.mkdir(rec)
rc = json.loads(os.environ.get("STUB_RC", "{}")).get(cfg, 0)
open(os.path.join(rec, cfg + ".digest.json"), "w").write(json.dumps({"config": cfg, "stub": True}))
print(f"{cfg}: stub exit {rc}"); sys.exit(rc)
'''


def _env(d, mode="test", **kw):
    om = os.path.join(d, "omnetpp")
    os.makedirs(os.path.join(om, "bin"), exist_ok=True)
    open(os.path.join(om, "setenv"), "w").write(f'export PATH="{om}/bin:$PATH"\n')
    open(os.path.join(om, "bin", "opp_run"), "w").write(STUB_OPP)
    os.chmod(os.path.join(om, "bin", "opp_run"), 0o755)
    s5 = os.path.join(d, "simu5g")
    os.makedirs(os.path.join(s5, "src"), exist_ok=True)
    open(os.path.join(s5, "Version"), "w").write("1.8.1")
    ev = os.path.join(d, "stub_eval.py")
    open(ev, "w").write(STUB_EVAL)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("S5_", "STUB_", "S5N_"))}
    env.update(OMNETPP_ROOT=om, INET_ROOT=os.path.join(d, "inet"), SIMU5G_ROOT=s5, NASCTIME_RESULTS_ROOT=os.path.join(d, "root"),
               S5_E0VN_MODE=mode, S5_ENV_DECISION=ED, S5N_ADAPTER_VALIDATED=AV, S5_E0VN_DECISIONS=decisions(d),
               S5_E0VN_DECISIONS_SIG=os.path.join(d, "decisions.txt.sig"), S5_E0VN_ALLOWED_SIGNERS=_allowed(d))
    if mode == "test":
        env.update(S5_TEST_SKIP_BUILD="1", S5_TEST_BATCH_EVALUATOR=ev, STUB_CALLS=os.path.join(d, "calls.jsonl"),
                   STUB_SIMS=os.path.join(d, "sims.txt"))
    env.update(kw)
    return {k: v for k, v in env.items() if v is not None}


def _runner(env, *args):
    return subprocess.run([os.path.join(M2, "m2s72s5n.sh")] + list(args), env=env, capture_output=True, text=True)


def _stage(d, name="a6-test", plan=False, test=True):
    return os.path.join(d, "root", "m2", f"M2-S7.2a-batch-{'TEST-' if test else ''}{'plan-' if plan else ''}{name}")


def _batch_dirs(d):
    r = os.path.join(d, "root", "m2")
    return [x for x in os.listdir(r) if x.startswith("M2-S7.2a-batch")] if os.path.isdir(r) else []


def _sims(d):
    p = os.path.join(d, "sims.txt")
    return open(p).read().split() if os.path.exists(p) else []


# ================================================================================ P1: the batch spec (helper) ====
@test("P1 spec: a valid spec is accepted; the evaluator path comes from the allowlist; every run listed in order")
def _():
    d = tempfile.mkdtemp()
    try:
        sp = BAT.read_batch_spec(spec(os.path.join(d, "s")), M2)
        assert sp["batch"] == "a6-test" and sp["runs"] == [(C1, 0), (C2, 0)] and sp["evaluator"] == "s5n21"
        assert sp["evaluator_path"] == os.path.join(M2, "check", "check_m2s72_s5n21.py")
        assert sp["evaluator_sha256"] == BAT.PINS["check/check_m2s72_s5n21.py"]
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "m2s72_e0vn_batch.py"), "batch-spec", os.path.join(d, "s"), M2],
                           capture_output=True, text=True)
        assert r.returncode == 0 and r.stdout.splitlines()[1:] == [f"EVALUATOR\t{sp['evaluator_path']}", f"RUN\t{C1}\t0", f"RUN\t{C2}\t0"], r.stdout
    finally:
        shutil.rmtree(d)


@test("P1 spec: every malformed spec is refused (format, encoding, keys, names, stage, evaluator, ini, bounds, runs)")
def _():
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "s")
        cases = [
            (dict(), "first entry", lambda: open(p, "w").write("batch=x\n")),
            (dict(), "first entry", lambda: open(p, "w").write("format=nasctime-m2-batch/2\n")),
            (dict(), "carriage return", lambda: open(p, "wb").write(b"format=nasctime-m2-batch/1\r\n")),
            (dict(), "NUL", lambda: open(p, "wb").write(b"format=nasctime-m2-batch/1\n\0")),
            (dict(), "not UTF-8", lambda: open(p, "wb").write(b"format=nasctime-m2-batch/1\nbatch=\xff\n")),
            (dict(), "empty", lambda: open(p, "w").write("# nothing\n")),
            (dict(extra="batch=again\n"), "duplicate key batch", None),
            (dict(extra="evaluator_path=/tmp/x.py\n"), "unknown key", None),
            (dict(drop=("ini",)), "missing", None),
            (dict(batch="../x"), "batch", None), (dict(batch=""), "batch", None),
            (dict(stage="6"), "only Stage 5", None),
            (dict(evaluator="/tmp/evil.py"), "allowlist", None), (dict(evaluator="stage6-ar"), "allowlist", None),
            (dict(ini="m2s72.ini"), "evaluates m2s72s5.ini only", None),
            (dict(run_bytes="0"), "run_bytes", None), (dict(run_bytes=str(10 ** 13)), "run_bytes", None),
            (dict(run_limit_s="1.5"), "run_limit_s", None), (dict(run_limit_s="999999"), "run_limit_s", None),
            (dict(runs=()), "no run", None),
            (dict(runs=((C1, 0), (C1, 0))), "duplicate run", None),
            (dict(runs=((C1, 1),)), "seeds [0] only", None),
            (dict(runs=((C1, "01"),)), "plain non-negative integer", None),
            (dict(runs=((C1, "-1"),)), "plain non-negative integer", None),
            (dict(runs=(("M2S72-E1v-q0-idle-n4", 0),)), "not in the E0v-N set", None),
            (dict(runs=(("M2S72-E0v-q0-f1", 0),)), "not in the E0v-N set", None),
            (dict(extra="run=" + C1 + "\n"), "run=<config> <seed>", None),
            (dict(runs=[(C1, 0)] * 0 + [(f"{C1}", 0)], extra="".join(f"run={C2} {k}\n" for k in range(1, 3))), "seeds [0] only", None),
        ]
        for kw, needle, writer in cases:
            if writer:
                writer()
            else:
                spec(p, **kw)
            msg = refused(BAT.read_batch_spec, p, M2)
            assert needle in msg, (kw, needle, msg)
        spec(p, runs=[(C1, 0)], extra="".join(f"run={C1} {k}\n" for k in range(1, 501)))      # 501 runs
        assert f"at most {BAT.BATCH_MAX_RUNS}" in refused(BAT.read_batch_spec, p, M2)
    finally:
        shutil.rmtree(d)


@test("P1 provenance: protocol sha256 mismatch, traversal / absolute / untracked / modified protocol, and an evaluator or "
      "ini that is not the pinned identity are refused")
def _():
    d = tempfile.mkdtemp()
    tmp_proto = os.path.join(M2, "results", "A6-TEST-ONLY-untracked-protocol.md")     # git-ignored, removed below
    try:
        p = os.path.join(d, "s")
        assert "not the declared" in refused(BAT.read_batch_spec, spec(p, protocol_sha256="0" * 64), M2)
        assert "64 lower-case hex" in refused(BAT.read_batch_spec, spec(p, protocol_sha256="ABC"), M2)
        for bad in ("../x.md", "/etc/passwd", "simulations/m2/../m2/x.md", "simulations//x.md"):
            assert "repository-relative" in refused(BAT.read_batch_spec, spec(p, protocol=bad), M2), bad
        assert "not a regular file" in refused(BAT.read_batch_spec, spec(p, protocol="simulations/m2/NOPE.md"), M2)
        open(tmp_proto, "w").write("TEST ONLY\n")
        assert "not tracked" in refused(BAT.read_batch_spec, spec(p, protocol="simulations/m2/results/A6-TEST-ONLY-untracked-protocol.md",
                                                                 protocol_sha256=sha(tmp_proto)), M2)
        saved = dict(BAT.PINS)
        try:
            BAT.PINS["check/check_m2s72_s5n21.py"] = "0" * 64
            assert "accepted identities not as pinned" in refused(BAT.read_batch_spec, spec(p), M2)
        finally:
            BAT.PINS.clear()
            BAT.PINS.update(saved)
        orig = BAT._git
        try:                                                  # a modified working copy of the protocol
            BAT._git = lambda *a: subprocess.CompletedProcess(a, 1 if a[0] == "diff" else 0, "", "")
            assert "differs from the committed" in refused(BAT.read_batch_spec, spec(p), M2)
        finally:
            BAT._git = orig
    finally:
        shutil.rmtree(d)
        if os.path.exists(tmp_proto):
            os.remove(tmp_proto)


@test("P1 authorization: binds the spec sha256, batch and protocol; signed in the batch namespace; any change, a missing "
      "or malformed record, or an AG-1 (namespace-replayed) signature is refused; the batch gate refuses production")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        al = _allowed(d)
        a, sig = auth(d, s)
        sp, kv, st, fp = BAT.batch_authorize(s, a, sig, al, M2)
        assert "Good" in st and kv["spec_sha256"] == sha(s)
        open(s, "a").write("# a later edit\n")                        # the signed spec sha256 no longer matches
        assert "spec_sha256" in refused(BAT.batch_authorize, s, a, sig, al, M2)
        s = spec(os.path.join(d, "s"))
        for over, needle in (({"batch": "other"}, "batch"), ({"protocol_sha256": "1" * 64}, "protocol_sha256"),
                             ({"protocol_approval": ""}, "missing or empty"), ({"date": "30.11.2026"}, "date"),
                             ({"spec_sha256": None}, "missing")):
            a, sig = auth(d, s, **over)
            assert needle in refused(BAT.batch_authorize, s, a, sig, al, M2), over
        a, sig = auth(d, s, ns=BAT.AUTH_NAMESPACE)                   # an AG-1 signature is not a batch authorization
        assert "does not verify" in refused(BAT.batch_authorize, s, a, sig, al, M2)
        a, sig = auth(d, s)
        assert "missing" in refused(BAT.batch_authorize, s, a, os.path.join(d, "nope.sig"), al, M2)
        open(a, "w").write("format=" + BAT.BATCH_AUTH_FORMAT + "\nextra=1\n")
        assert "unknown key" in refused(BAT.read_batch_auth, a)
        assert "refused" in refused(BAT.batch_gate, "production") and BAT.BATCH_GATE_APPROVAL is None
        assert BAT.batch_gate("test").startswith("TEST MODE") and "mode" in refused(BAT.batch_gate, "prod")
    finally:
        shutil.rmtree(d)


# ===================================================================================== P1: the runner (stub) =====
@test("P1 batch-plan: no simulation, no decision needed; exact commands, the allowlisted evaluator, the production "
      "requirements and the gate state; C7-4 layout; never overwritten")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        env = _env(d, S5_E0VN_DECISIONS=None, S5_TEST_BATCH_EVALUATOR=None)
        r = _runner(env, "batch-plan", s)
        assert r.returncode == 0 and "runs: 2" in r.stdout, (r.stdout, r.stderr[-400:])
        out = _stage(d, plan=True)
        assert sorted(os.listdir(out)) == ["manifests", "records", "runs"], os.listdir(out)
        plan = open(os.path.join(out, "records", "plan.txt")).read()
        ev = os.path.join(M2, "check", "check_m2s72_s5n21.py")
        for c in (C1, C2):
            want = "timeout 60 " + " ".join(BAT.sim_argv(NASCTIME, env["SIMU5G_ROOT"], env["INET_ROOT"], c, f"{out}/runs/{c}"))
            assert f"{c}\t0\t{want}\tthen: python3 -I -B {ev} run {out}/runs {c} {out}/records/{c}" in plan, c
        assert f"spec_sha256 {sha(s)}" in plan and "batch gate: REFUSED: production batch execution refused" in plan, plan[:1500]
        assert open(os.path.join(out, "records", "spec.txt")).read() == open(s).read()
        assert _sims(d) == []
        r = _runner(env, "batch-plan", s)
        assert r.returncode == 1 and "never overwritten" in r.stderr, r.stderr
    finally:
        shutil.rmtree(d)


@test("P1 batch (TEST): runs executed in order with the exact commands, evaluated by the stub evaluator in isolated "
      "mode; C7-4 layout; runs.tsv carries config, seed, commit, ini, stack, outcome, tier; manifests verify; TEST labels")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        env = _env(d)
        r = _runner(env, "batch", s)
        assert r.returncode == 0, (r.returncode, r.stdout[-600:], r.stderr[-400:])
        out = _stage(d)
        assert sorted(os.listdir(out)) == ["manifests", "records", "runs"], os.listdir(out)
        assert _sims(d) == [C1, C2]
        calls = [json.loads(x) for x in open(os.path.join(d, "calls.jsonl"))]
        assert [c["argv"] for c in calls] == [["run", f"{out}/runs", c, f"{out}/records/{c}"] for c in (C1, C2)], calls
        assert all(c["isolated"] == 1 and c["sca"] and c["av"] == AV for c in calls)
        tsv = [x.split("\t") for x in open(os.path.join(out, "records", "runs.tsv")).read().splitlines()]
        assert tsv[0] == ["config", "seed", "commit", "ini_sha256", "stack", "outcome", "rc", "wall_s", "raw_bytes", "check",
                          "manifest_sha256", "tier", "detail"], tsv[0]
        head = subprocess.run(["git", "-C", NASCTIME, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        for row, c in zip(tsv[1:], (C1, C2)):
            assert row[0] == c and row[1] == "0" and row[2].startswith(head) and row[3] == BAT.PINS["m2s72s5.ini"], row
            assert row[4].startswith("simu5g 1.8.1") and row[5] == "OK" and row[9] == "PASS" and row[11] == "C", row
            man = os.path.join(out, "manifests", f"{c}-s0.manifest.sha256")
            assert sha(man) == row[10] and LIB.verify_manifest(man) == (True, [])
        envr = open(os.path.join(out, "records", "batch-env.txt")).read()
        assert "TEST MODE: synthetic execution; never evidence" in envr and "is not the allowlisted one" in envr, envr
        assert f"spec sha256: {sha(s)}" in envr and os.path.isfile(os.path.join(out, "records", "stack.txt"))
        assert not os.path.exists(os.path.join(M2, "results", "M2-S7.2a-batch-TEST-a6-test"))
    finally:
        shutil.rmtree(d)


@test("P1 substituted evaluators and inputs: S5_E0VN_EVALUATOR, S5_E0VN_RUN_BYTES / _LIMIT_S and S5_RECORDS_REPO are "
      "refused in batch modes; a test evaluator hook is refused in production; nothing is created")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        for v in ("S5_E0VN_EVALUATOR", "S5_E0VN_RUN_BYTES", "S5_E0VN_RUN_LIMIT_S", "S5_RECORDS_REPO"):
            r = _runner(_env(d, **{v: os.path.join(d, "stub_eval.py")}), "batch", s)
            assert r.returncode == 1 and f"{v} is not used by batch modes" in r.stderr, (v, r.stderr)
        r = _runner(_env(d, mode="production", S5_TEST_BATCH_EVALUATOR=os.path.join(d, "stub_eval.py")), "batch", s)
        assert r.returncode == 1 and "test hook variable(s) set: S5_TEST_BATCH_EVALUATOR" in r.stderr, r.stderr
        assert not _batch_dirs(d) and _sims(d) == [], _batch_dirs(d)
    finally:
        shutil.rmtree(d)


@test("P1 production: refused without a batch authorization, with one for another spec, and (with a valid one) by the "
      "unapproved AG-1 / batch gates; no directory is created and no simulation starts")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        r = _runner(_env(d, mode="production"), "batch", s)
        assert r.returncode == 1 and "batch authorization refused" in r.stderr and "does not exist" in r.stderr, r.stderr
        other = spec(os.path.join(d, "other"), runs=((C1, 0),))
        a, sig = auth(d, other)
        r = _runner(_env(d, mode="production", S5_BATCH_AUTH=a, S5_BATCH_AUTH_SIG=sig), "batch", s)
        assert r.returncode == 1 and "spec_sha256" in r.stderr, r.stderr
        a, sig = auth(d, s)
        r = _runner(_env(d, mode="production", S5_BATCH_AUTH=a, S5_BATCH_AUTH_SIG=sig), "batch", s)
        assert r.returncode == 1 and "AG-1" in r.stderr and "awaiting" in r.stderr, r.stderr
        assert not _batch_dirs(d) and _sims(d) == [], _batch_dirs(d)
    finally:
        shutil.rmtree(d)


@test("P1 production cannot bypass AG-1 or the environment gates: with a VALID batch authorization, a missing decision "
      "record, an AG-1 signature that does not verify, S5N_ADAPTER_VALIDATED / S5_ENV_DECISION disagreement, an untracked "
      "or modified protocol and a later spec edit are each refused before any directory or simulation")
def _():
    d = tempfile.mkdtemp()
    tmp_proto = os.path.join(M2, "results", "A6-TEST-ONLY-untracked-protocol.md")
    try:
        s = spec(os.path.join(d, "s"))
        a, sig = auth(d, s)
        base = dict(S5_BATCH_AUTH=a, S5_BATCH_AUTH_SIG=sig)
        other_sig = os.path.join(d, "other.sig")
        open(other_sig, "w").write(open(sig).read())             # a batch signature offered as the AG-1 signature
        cases = [({"S5_E0VN_DECISIONS": None}, "S5_E0VN_DECISIONS is not set"),
                 ({"S5_E0VN_DECISIONS_SIG": other_sig}, "authorization refused"),
                 ({"S5N_ADAPTER_VALIDATED": None}, "S5N_ADAPTER_VALIDATED"),
                 ({"S5N_ADAPTER_VALIDATED": "other"}, "differs"),
                 ({"S5_ENV_DECISION": "other"}, "S5_ENV_DECISION differs"),
                 ({"S5_ENV_DECISION": None}, "S5_ENV_DECISION"),
                 ({"S5_BATCH_AUTH_SIG": None}, "batch authorization refused")]
        for over, needle in cases:
            env = _env(d, mode="production", **dict(base, **over))
            r = _runner(env, "batch", s)
            assert r.returncode == 1 and needle in r.stderr, (over, r.stderr[-300:])
        open(tmp_proto, "w").write("TEST ONLY\n")              # an untracked protocol: the spec itself is refused
        s2 = spec(os.path.join(d, "s2"), protocol="simulations/m2/results/A6-TEST-ONLY-untracked-protocol.md",
                  protocol_sha256=sha(tmp_proto))
        r = _runner(_env(d, mode="production", **base), "batch", s2)
        assert r.returncode == 1 and "not tracked" in r.stderr, r.stderr
        open(s, "a").write("# edited after signing\n")
        r = _runner(_env(d, mode="production", **base), "batch", s)
        assert r.returncode == 1 and "spec_sha256" in r.stderr, r.stderr
        assert not _batch_dirs(d) and _sims(d) == []
    finally:
        shutil.rmtree(d)
        if os.path.exists(tmp_proto):
            os.remove(tmp_proto)


@test("P1 gates retained in batch: decision record, S5N_ADAPTER_VALIDATED / S5_ENV_DECISION agreement, AG-1 signature, "
      "Simu5G 1.8.1, NASCTIME_RESULTS_ROOT, a stale output directory and an invalid spec are refused before any run")
def _():
    d = tempfile.mkdtemp()
    try:
        s = spec(os.path.join(d, "s"))
        cases = [({"S5_E0VN_DECISIONS": None}, "S5_E0VN_DECISIONS"), ({"S5N_ADAPTER_VALIDATED": "other"}, "differs"),
                 ({"S5_ENV_DECISION": "other"}, "S5_ENV_DECISION differs"), ({"S5_ENV_DECISION": None}, "S5_ENV_DECISION"),
                 ({"S5_E0VN_DECISIONS_SIG": os.path.join(d, "none.sig")}, "authorization refused"),
                 ({"NASCTIME_RESULTS_ROOT": None}, "NASCTIME_RESULTS_ROOT")]
        for over, needle in cases:
            r = _runner(_env(d, **over), "batch", s)
            assert r.returncode == 1 and needle in r.stderr, (over, r.stderr[-300:])
        r = _runner(_env(d), "batch", spec(os.path.join(d, "bad"), stage="7"))
        assert r.returncode == 1 and "batch spec refused" in r.stderr and "only Stage 5" in r.stderr, r.stderr
        r = _runner(_env(d), "batch", os.path.join(d, "missing-spec"))
        assert r.returncode == 1 and "the batch spec file" in r.stderr
        env = _env(d)
        open(os.path.join(d, "simu5g", "Version"), "w").write("1.8.0")
        r = _runner(env, "batch", s)
        assert r.returncode == 1 and "not 1.8.1" in r.stderr
        open(os.path.join(d, "simu5g", "Version"), "w").write("1.8.1")
        assert _sims(d) == []
        os.makedirs(_stage(d))                                       # a stale output directory
        r = _runner(env, "batch", s)
        assert r.returncode == 1 and "never overwritten" in r.stderr and _sims(d) == [], r.stderr
    finally:
        shutil.rmtree(d)


@test("P1 failures: SIM-ABORT and TIMEOUT stop with exit 5 (tier B kept, not evaluated); evaluator rc 1 / 2 / 3 / 4 stop "
      "with exit 6 (tier B); the free-space rule stops with exit 3; no later run starts")
def _():
    for over, rc, needle, n_sims in (({"STUB_ABORT": C1}, 5, "SIM-ABORT", 1),
                                     ({"STUB_SLEEP": "3"}, 5, "TIMEOUT", 1)):
        d = tempfile.mkdtemp()
        try:
            s = spec(os.path.join(d, "s"), run_limit_s="1" if "STUB_SLEEP" in over else "60")
            r = _runner(_env(d, **over), "batch", s)
            assert r.returncode == rc, (over, r.returncode, r.stdout[-500:], r.stderr[-300:])
            rec = os.path.join(_stage(d), "records")
            tsv = open(os.path.join(rec, "runs.tsv")).read().splitlines()
            assert len(tsv) == 2 and f"\t{needle}\t" in tsv[1] and "\tB\t" in tsv[1], tsv
            assert len(_sims(d)) == n_sims and not os.path.exists(os.path.join(d, "calls.jsonl")), "evaluated a failed run"
            assert "tier B (kept)" in open(os.path.join(rec, "ledger.tsv")).read()
            assert os.path.isfile(os.path.join(_stage(d), "runs", C1, C1, "0.sca.gz")), "tier B not kept (gzip -n)"
        finally:
            shutil.rmtree(d)
    for wrc, what in ((1, "FAIL"), (2, "REFUSED / EVALUATION ERROR"), (3, "HELD FOR REVIEW"), (4, "INCOMPLETE")):
        d = tempfile.mkdtemp()
        try:
            r = _runner(_env(d, STUB_RC=json.dumps({C1: wrc})), "batch", spec(os.path.join(d, "s")))
            assert r.returncode == 6, (wrc, r.returncode, r.stdout[-400:])
            assert _sims(d) == [C1]
            assert f"evaluator rc {wrc} ({what})" in open(os.path.join(_stage(d), "records", "runs.tsv")).read()
        finally:
            shutil.rmtree(d)
    d = tempfile.mkdtemp()
    try:
        r = _runner(_env(d), "batch", spec(os.path.join(d, "s"), run_bytes=str(BAT.BATCH_MAX_BYTES)))
        assert r.returncode == 3 and _sims(d) == [], (r.returncode, r.stdout[-300:])
    finally:
        shutil.rmtree(d)


@test("P1 manifest tampering: a changed or missing raw output of a completed batch run is detected by its manifest")
def _():
    d = tempfile.mkdtemp()
    try:
        assert _runner(_env(d), "batch", spec(os.path.join(d, "s"))).returncode == 0
        man = os.path.join(_stage(d), "manifests", f"{C1}-s0.manifest.sha256")
        f = os.path.join(_stage(d), "runs", C1, C1, "x.pcap")
        b = bytearray(open(f, "rb").read())
        b[0] ^= 1
        open(f, "wb").write(bytes(b))
        ok, probs = LIB.verify_manifest(man)
        assert not ok and any("content differs" in p for p in probs), probs
        os.remove(f)
        ok, probs = LIB.verify_manifest(man)
        assert not ok and any("missing" in p for p in probs), probs
    finally:
        shutil.rmtree(d)


# ============================================================================== P2: bundle and rehearsal =====
def _bundle(d, paths=("simulations/m2/results/M2-S7.2a-a5",)):
    b = os.path.join(d, "bundle")
    r = subprocess.run([sys.executable, "-B", CLOSURE, "bundle", "HEAD"] + list(paths) + ["--", b], capture_output=True, text=True)
    return b, r


@test("P2 bundle + rehearse: the bundle verifies, the fresh clone is at the recorded commit, committed records equal "
      "their manifest, the generators regenerate identically, a suite passes; labelled preparation, never acceptance")
def _():
    d = tempfile.mkdtemp()
    try:
        b, r = _bundle(d)
        assert r.returncode == 0 and "PREPARATION ONLY" in r.stdout, r.stdout + r.stderr
        head = subprocess.run(["git", "-C", NASCTIME, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        assert f"commit: {head}" in open(os.path.join(b, "bundle.txt")).read()
        w = os.path.join(d, "work")
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, w, "--expect", head, "--suite",
                            "check/test_m2s72s5_smoke.py"], capture_output=True, text=True)
        assert r.returncode == 0 and "rehearsal: VERIFIED (preparation; not Stage 9 acceptance)" in r.stdout, r.stdout[-1500:]
        txt = open(os.path.join(w, "rehearsal.txt")).read()
        assert txt.startswith(CL.LABEL) and txt.count("PASS | R-5") == 3 and "PASS | R-6 check/test_m2s72s5_smoke.py" in txt
        assert "PASS | R-2b" in txt and "PASS | R-2c" in txt and "not Stage 9 acceptance" in txt.splitlines()[-1]
        assert not re.search(r"\b(ACCEPTED|ACCEPTANCE: PASS|Stage 9 (PASS|ACCEPTED))\b", txt)
        assert "FAIL" not in txt
    finally:
        shutil.rmtree(d)


@test("P2 tampering and refusals: a changed bundle byte, an edited records manifest, an existing work / out directory, an "
      "unknown ref, an uncommitted records path and a non-suite path are each refused or not verified")
def _():
    d = tempfile.mkdtemp()
    try:
        b, r = _bundle(d)
        assert r.returncode == 0
        bf = [os.path.join(b, f) for f in os.listdir(b) if f.endswith(".bundle")][0]
        orig = open(bf, "rb").read()
        open(bf, "wb").write(orig[:-1] + bytes([orig[-1] ^ 1]))
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, os.path.join(d, "w1")], capture_output=True, text=True)
        assert r.returncode == 1 and "FAIL | R-1 bundle manifest" in r.stdout and "R-3" not in r.stdout, r.stdout
        open(bf, "wb").write(orig)
        mf = os.path.join(b, "records.manifest.sha256")
        lines = open(mf).read().splitlines()
        lines[0] = "0" * 64 + lines[0][64:]
        open(mf, "w").write("\n".join(lines) + "\n")
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, os.path.join(d, "w2")], capture_output=True, text=True)
        assert r.returncode == 1 and "FAIL | R-4" in r.stdout and "content differs" in r.stdout, r.stdout[-800:]
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, os.path.join(d, "w2")], capture_output=True, text=True)
        assert r.returncode == 2 and "exists" in r.stdout
        _, r = _bundle(d)
        assert r.returncode == 2 and "exists" in r.stdout
        info = os.path.join(b, "bundle.txt")                    # a recorded commit that is not the bundle's head
        itxt = open(info).read()
        parent = subprocess.run(["git", "-C", NASCTIME, "rev-parse", "HEAD~1"], capture_output=True, text=True).stdout.strip()
        open(info, "w").write(re.sub(r"commit: [0-9a-f]{40}", f"commit: {parent}", itxt))
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, os.path.join(d, "w5")], capture_output=True, text=True)
        assert r.returncode == 1 and "FAIL | R-2b" in r.stdout and "R-3" not in r.stdout, r.stdout
        open(info, "w").write(itxt)
        r = subprocess.run([sys.executable, "-B", CLOSURE, "rehearse", b, os.path.join(d, "w6"), "--expect", parent],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "FAIL | R-2c the recorded commit is the expected commit" in r.stdout, r.stdout
        for args, needle in ((["rehearse", b, os.path.join(d, "w7"), "--expect", "abc"], "40-hex"),
                             (["bundle", "no-such-ref", "simulations/m2", "--", os.path.join(d, "b2")], "unknown ref"),
                             (["bundle", "HEAD", "simulations/m2/NOPE", "--", os.path.join(d, "b3")], "nothing committed"),
                             (["bundle", "HEAD", "../x", "--", os.path.join(d, "b4")], "repository-relative"),
                             (["rehearse", b, os.path.join(d, "w3"), "--suite", "../../evil.py"], "check/test_"),
                             (["rehearse", os.path.join(d, "nobundle"), os.path.join(d, "w4")], "no bundle.txt")):
            r = subprocess.run([sys.executable, "-B", CLOSURE] + args, capture_output=True, text=True)
            assert r.returncode == 2 and needle in r.stdout, (args, r.stdout)
    finally:
        shutil.rmtree(d)


# ============================================================================== P3: template and closure =====
@test("P3 template: every result cell is a placeholder; no verdict word and no measured value; closure refuses it")
def _():
    t = open(TEMPLATE).read()
    body = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    assert not re.search(r"\b(PASS|FAIL|ACCEPTED|VERIFIED)\b", body), "a verdict word in the template body"
    assert not re.search(r"\d+(\.\d+)?\s*(%|ns|µs|us|ps|ms|s)\b", re.sub(r"\{\{[^}]*\}\}", "", body)), "a measured value"
    assert len(CL.PLACEHOLDER.findall(t)) >= 15 and t.count(CL.BEGIN) == 1 and t.count(CL.END) == 1
    r = subprocess.run([sys.executable, "-B", CLOSURE, "closure", TEMPLATE], capture_output=True, text=True)
    assert r.returncode == 1 and "unfilled placeholder" in r.stdout and "NOT CLOSED" in r.stdout, r.stdout


def _doc(d, rows, body="Filled TEST ONLY document.\n"):
    p = os.path.join(d, "doc.md")
    table = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    open(p, "w").write(f"# TEST ONLY\n\n{body}\n{CL.BEGIN}\n| Id | Path | sha256 |\n|---|---|---|\n{table}\n{CL.END}\n")
    return p


@test("P3 closure: committed citations with exact sha256 close; a wrong sha256, an uncommitted or traversing path, a "
      "malformed hash, a duplicate id, a placeholder or a missing table does not")
def _():
    d = tempfile.mkdtemp()
    try:
        rel = "simulations/m2/results/M2-S7.2a-a5/regression.txt"
        h = hashlib.sha256(subprocess.run(["git", "-C", NASCTIME, "show", f"HEAD:{rel}"], capture_output=True).stdout).hexdigest()
        ok, _, n, probs = CL.closure(_doc(d, [("R1", rel, h), ("R2", f"`{PROTOCOL}`", sha(os.path.join(NASCTIME, PROTOCOL)))]))
        assert ok and n == 2 and probs == [], probs
        bad = [([("R1", rel, "0" * 64)], "cited"), ([("R1", "simulations/m2/NOT-COMMITTED.md", h)], "not a committed file"),
               ([("R1", "../etc/passwd", h)], "repository-relative"), ([("R1", rel, "xyz")], "malformed"),
               ([("R1", rel, h), ("R1", rel, h)], "duplicate id"), ([("R1", rel)], "| id | path | sha256 |")]
        for rows, needle in bad:
            ok, _, _, probs = CL.closure(_doc(d, rows))
            assert not ok and any(needle in p for p in probs), (rows, probs)
        ok, _, _, probs = CL.closure(_doc(d, [("R1", rel, h)], body="value {{to fill}}\n"))
        assert not ok and "placeholder" in probs[0]
        p = os.path.join(d, "x.md")
        open(p, "w").write("no table\n")
        ok, _, _, probs = CL.closure(p)
        assert not ok and any("cited-records table" in x for x in probs)
        r = subprocess.run([sys.executable, "-B", CLOSURE, "closure", p, "no-such-ref"], capture_output=True, text=True)
        assert r.returncode == 2 and "unknown ref" in r.stdout
    finally:
        shutil.rmtree(d)


# ======================================================================================== preservation =====
@test(f"preservation: accepted runners (m2s72.sh, m2s72s5.sh), configurations, generators, the lifecycle library, "
      f"checkers, the A5 entry, registry, fixtures, expectations, records, src and .github unchanged since {BASE}")
def _():
    r = subprocess.run(["git", "-C", NASCTIME, "diff", "--name-only", "--diff-filter=MDRTCU", BASE, "--"] + UNCHANGED,
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout


@test("preservation: the two extended files only ADD lines, except exactly the declared replaced lines (C7-6, A6-D2)")
def _():
    for rel, want in A6_REPLACED.items():
        diff = subprocess.run(["git", "-C", NASCTIME, "diff", "-U0", BASE, "--", rel], capture_output=True, text=True).stdout
        removed = {ln[1:] for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---")}
        assert removed == want, (rel, sorted(removed ^ want)[:4])


A6_FILES = {"simulations/m2/m2s72s5n.sh": "M", "simulations/m2/check/m2s72_e0vn_batch.py": "M",
            "simulations/m2/check/test_m2s72_a4a.py": "M",
            "simulations/m2/check/test_m2s72_a4b.py": "M", "simulations/m2/check/test_m2s72_a5.py": "M",
            "docs/migration/document-index.md": "M", "docs/migration/a6-executor-runbook.md": "A",
            "simulations/m2/check/m2s72_closure.py": "A", "simulations/m2/check/test_m2s72_a6.py": "A",
            "simulations/m2/results/templates/M2-S7.2a-stage8-results-template.md": "A",
            "simulations/m2/results/M2-S7.2a-a6-implementation.md": "A",
            # CI-1 (maintainer approval, 1 Dec 2026): the tier-0 workflow and the CI-1 record; the four preservation
            # tests above (A4a, A4b, A5: "M"; A6: "A") carry the CI-1 exception and its controls
            ".github/workflows/tier0-python.yml": "M", "docs/migration/ci-1-tier0-suites.md": "A"}


# The inventory covers the paths that hold what this boundary protects (configurations, inis, sources, experiments,
# verdict and historical records, CI). Release integration outside them (the root build files, bin/, release
# packaging: R2-1 onwards) is not an A6 change and is not inventoried here.
A6_SCOPE = ("src/", "simulations/m1/", "simulations/m2/", "simulations/results/", "simulations/nt_results.sh",
            "docs/migration/", ".github/", "ci/")


def a6_inventory_extra(name_status, untracked):
    """(undeclared or wrongly-typed changes, all changes) within A6_SCOPE, from `git diff --name-status` and
    untracked files; this batch's own regression records (results/M2-S7.2a-a6/) are allowed"""
    got = {ln.split("\t")[-1]: ln.split("\t")[0][0] for ln in name_status.splitlines() if ln}
    for ln in name_status.splitlines():                   # a rename or copy also changes its source path
        w = ln.split("\t")
        if len(w) == 3:
            got.setdefault(w[1], w[0][0])
    got.update({f: "A" for f in untracked.split() if f})
    got = {f: st for f, st in got.items() if not f.startswith("simulations/m2/results/M2-S7.2a-a6/")
           and f.startswith(A6_SCOPE)}
    return {f: st for f, st in got.items() if A6_FILES.get(f) != st}, got


@test("boundaries: A6 adds or modifies exactly the declared files (plus its own regression record): no configuration, "
      "ini, fault (FI), Block F / T experiment, verdict record or historical record is added or changed")
def _():
    r = subprocess.run(["git", "-C", NASCTIME, "diff", "--name-status", BASE], capture_output=True, text=True).stdout
    u = subprocess.run(["git", "-C", NASCTIME, "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True).stdout
    extra, got = a6_inventory_extra(r, u)
    assert not extra, extra
    assert not any(f.endswith(".ini") or "/scfg/" in f for f in got)


@test("boundaries: no new code assigns S5N_ADAPTER_VALIDATED, writes the FGO registry, generates a configuration or "
      "approves a gate; both production gates stay unapproved; the closure tool runs no simulator")
def _():
    assign = re.compile(r"(^|[\s;(])(export\s+)?S5N_ADAPTER_VALIDATED=|environ\[\s*['\"]S5N_ADAPTER_VALIDATED['\"]\s*\]\s*=")
    for rel in ("m2s72s5n.sh", "check/m2s72_e0vn_batch.py", "check/m2s72_closure.py"):
        src = open(os.path.join(M2, rel)).read()
        assert not assign.search(src), rel
        assert not re.search(r"fgo_registry\.json['\"]\s*,\s*['\"][wa]", src), rel
        assert "[Config " not in src.replace(r"^\[Config ([^\]]+)\]", ""), f"{rel} writes configuration sections"
    assert BAT.BATCH_GATE_APPROVAL is None and BAT.AUTH_GATE_APPROVAL is None
    cl = open(CLOSURE).read()
    assert "opp_run" not in cl and "m2s72s5n.sh" not in cl.split('"""', 2)[2]


# CI-1 (maintainer approval, 1 Dec 2026): the only .github path excepted from the pin above is the tier-0 workflow, which
# CI-1 extends with this suite. The control below replays the pin's exact pathspec in a scratch repository.
@test("CI-1 negative controls: the pin excepts only .github/workflows/tier0-python.yml; a modified, deleted or renamed "
      "other .github file and a modified pinned non-.github path are still rejected")
def _():
    d = tempfile.mkdtemp()
    try:
        def g(*a):
            return subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, check=True).stdout
        g("init", "-q")
        g("config", "user.email", "t@t")
        g("config", "user.name", "t")
        files = [".github/workflows/tier0-python.yml", ".github/workflows/tier1-full-stack.yml", ".github/CODEOWNERS", "src/x.cc"]
        for f in files:
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
            open(os.path.join(d, f), "w").write("base\n")
        g("add", "-A")
        g("commit", "-q", "-m", "base")
        pin = lambda: g("diff", "--name-only", "--diff-filter=MDRTCU", "HEAD", "--", *UNCHANGED).split()  # noqa: E731
        for f in files:
            open(os.path.join(d, f), "a").write("changed\n")
            got = pin()
            assert got == ([] if f == ".github/workflows/tier0-python.yml" else [f]), (f, got)
            g("checkout", "-q", "--", f)
        os.remove(os.path.join(d, ".github/CODEOWNERS"))
        assert pin() == [".github/CODEOWNERS"], pin()
        g("checkout", "-q", "--", ".github/CODEOWNERS")
        g("mv", ".github/workflows/tier1-full-stack.yml", ".github/workflows/renamed.yml")
        assert pin() == [".github/workflows/renamed.yml"], pin()          # a rename is reported (by its new name)
        assert ".github" in UNCHANGED and ":(exclude).github/workflows/tier0-python.yml" in UNCHANGED
        assert [u for u in UNCHANGED if u.startswith(":(exclude)")] == [":(exclude).github/workflows/tier0-python.yml"]
    finally:
        shutil.rmtree(d)


@test("CI-1 negative controls: the A6 inventory accepts exactly the declared files (A6 + CI-1) and rejects an undeclared "
      "file, another .github file, a pinned configuration, a wrong change type, a rename source and an untracked file")
def _():
    ok = "\n".join(f"{st}\t{f}" for f, st in A6_FILES.items())
    extra, got = a6_inventory_extra(ok + "\nA\tsimulations/m2/results/M2-S7.2a-a6/regression.txt", "")
    assert extra == {} and ".github/workflows/tier0-python.yml" in got, extra
    for ns, untracked, bad in (("M\t.github/workflows/tier1-full-stack.yml", "", ".github/workflows/tier1-full-stack.yml"),
                               ("D\t.github/CODEOWNERS", "", ".github/CODEOWNERS"),
                               ("M\tsimulations/m2/m2s72s5.ini", "", "simulations/m2/m2s72s5.ini"),
                               ("A\tdocs/migration/undeclared.md", "", "docs/migration/undeclared.md"),
                               ("", "simulations/m2/check/undeclared.py", "simulations/m2/check/undeclared.py"),
                               ("R100\tsimulations/m2/tools/m2s72_gen.py\tsimulations/m2/tools/x.py", "", "simulations/m2/tools/m2s72_gen.py")):
        extra, _ = a6_inventory_extra(ok + "\n" + ns, untracked)
        assert bad in extra, (ns, untracked, extra)
    assert all(f.startswith(A6_SCOPE) for f in A6_FILES), "a declared A6 file outside the inventoried scope"
    extra, got = a6_inventory_extra(ok + "\nM\tMakefile\nM\tbin/nasctime\nA\tbin/nasctime-smoke", "INSTALL.md")
    assert extra == {} and "Makefile" not in got, extra                  # outside the scope: not an A6 change
    extra, _ = a6_inventory_extra(ok + "\nM\tMakefile\nM\tsimulations/m2/omnetpp.ini", "")
    assert extra == {"simulations/m2/omnetpp.ini": "M"}, extra           # inside it: still rejected
    wrong = ok.replace("M\t.github/workflows/tier0-python.yml", "A\t.github/workflows/tier0-python.yml")
    extra, _ = a6_inventory_extra(wrong, "")
    assert extra == {".github/workflows/tier0-python.yml": "A"}, extra


def main():
    for nm, ok, det in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} | {nm}" + ("" if ok else f" | {det}"))
    n = sum(1 for x in RESULTS if x[1])
    print(f"A6 staging tests: {n} / {len(RESULTS)} PASS, {len(RESULTS) - n} FAIL")
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
