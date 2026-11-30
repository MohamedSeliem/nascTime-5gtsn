#!/usr/bin/env python3
"""A5 tests (no simulation): the Stage 6 entry check/check_m2s72_stage6.py: rule AR per slave (the accepted
check_m2s72_b.i5_rows, unchanged), byte-identity outside a declared affected set (m2s72_compare.compare_runs,
unchanged), the checker-only controls, B2 IF-6 row isolation across repeated evaluations in one process, the CLI and
its records. Record: results/M2-S7.2a-a5-implementation.md.

    python3 -B check/test_m2s72_a5.py

The AR inputs are synthetic oracle structures of the form B.RunEval produces (series / E / run.par); the outside
inputs are synthetic run directories. Development level 2; not scientific evidence.
"""
import ast
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction as F
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
M2 = os.path.dirname(HERE)
NASCTIME = os.path.dirname(os.path.dirname(M2))
sys.path.insert(0, HERE)
import check_m2s72_stage6 as S6  # noqa: E402

B, CMP, NET = S6.B, S6.CMP, S6.R.NET
ENTRY = os.path.join(HERE, "check_m2s72_stage6.py")
BASE_COMMIT = "ee18880"                      # m2/continuation at the start of A5 (PR #23 merged)
UNCHANGED = ["simulations/m2/m2s72.ini", "simulations/m2/m2s72s5.ini", "simulations/m2/m2s72s5e.ini",
             "simulations/m2/omnetpp.ini", "simulations/m2/tools", "simulations/m2/scfg",
             "simulations/m2/check/check_m2s72_b.py", "simulations/m2/check/m2s72_compare.py",
             "simulations/m2/check/test_m2s72_compare.py", "simulations/m2/check/m2s72_s6.py",
             "simulations/m2/check/m2s72_runs.py", "simulations/m2/check/check_m2s6.py",
             "simulations/m2/check/check_m2s72_f0.py", "simulations/m2/check/check_m2s72_s5v.py",
             "simulations/m2/check/check_m2s72_s5n.py", "simulations/m2/check/check_m2s72_s5n21.py",
             "simulations/m2/check/m2s72_strand.py", "simulations/m2/check/m2s72_mg2.py",
             "simulations/m2/check/m2s72_fgo_registry.json", "simulations/m2/check/expect",
             "simulations/m2/check/fixtures", "simulations/m2/m2s72.sh", "simulations/m2/m2s72s5.sh",
             "simulations/m2/m2s72s5n.sh", "simulations/m2/m2s72a2v1.sh", "simulations/m1/check/check_v181.py",
             "simulations/m2/results/M2-S7.2a-a4a", "simulations/m2/results/M2-S7.2a-a4b", "src", ".github"]
RESULTS = []


def test(name):
    def deco(fn):
        try:
            fn()
            RESULTS.append((name, True, ""))
        except Exception as ex:                       # noqa: BLE001
            RESULTS.append((name, False, f"{type(ex).__name__}: {ex}"))
        return fn
    return deco


# ------------------------------------------------------------------------------------------- synthetic AR inputs
def series(nfu=6, shift=0):
    terms, fus, samples = {}, {}, {}
    for s in range(1, nfu + 1):
        f = {"s1": 1000 * s, "si": 1000 * s + 10, "j": s, "lup": 0, "cf1": 0, "se": 1000 * s + 500 + shift,
             "rr_out": 7, "s2": 1000 * s + 600, "M": s, "cf2": 0, "old": 10 * s, "new": 10 * s + 1, "o": 0,
             "sF": 1000 * s + 700, "e_s2": 0, "r": F(1)}
        x = {"L.rrin": F(1), "L.mul": F(2), "Rr.carriage": F(3 + shift), "Rr.TT_nw": F(0), "Rr.TT_ds": F(0),
             "D.link": F(4), "qG1": F(0), "qG2": F(0), "lambda": F(1), "rho": F(0)}
        terms[s] = {"x": x, "f": f, "TSi": 5, "TSe": 6 + shift, "TT_split_ok": True}
        fus[s] = f
        samples[1000 * s + 900] = {"m": s, "pred": (7, 8), "meas": (None, None), "step_at_t": False, "delta": F(s)}
    return {"terms": terms, "fus": fus, "samples": samples, "steps": []}


def oracle(nfu=6):
    meas = [{"seq": str(s), "t1": s, "t2": s + 1, "t3": s + 2, "t4": s + 3, "nrrQ63": 9, "D": 11} for s in range(1, nfu + 1)]
    ex = [{"seq": s, "t1": s, "t2": s, "t3": s, "t4": s, "g1": 0, "g4": 0, "d": 2, "nrr_e": 1} for s in range(1, nfu + 1)]
    return SimpleNamespace(dec=SimpleNamespace(meas=meas), o5=SimpleNamespace(out={"exchanges": ex}))


def run_ev(cfg="M2S72-SYN-n4", n=4, shift=None):
    shift = shift or {}
    par = {}
    for k in range(n):
        par[(f"{NET}.dsTt[{k}].eth[1].trafficConditionerLayer.ttClock", "theta0")] = f"{100 * k}ns"
        par[(f"{NET}.dsTt[{k}].eth[1].trafficConditionerLayer.ttClock", "logFile")] = f"x{k}.csv"
        par[(f"{NET}.talker[{k}].clock", "driftRate")] = "-100ppm"
    return SimpleNamespace(cfg=cfg, rep=0, series={k: series(shift=shift.get(k, 0)) for k in range(n)},
                           E={k: oracle() for k in range(n)}, run=SimpleNamespace(par=par, n=n))


# ------------------------------------------------------------------------------------------- synthetic run dirs
def vec_text(mods):
    lines = ["version 3", "run x-0-1", "attr configname x"]
    for i, (m, vals) in enumerate(mods):
        lines.append(f"vector {i} {m} v:vector ETV")
    for i, (m, vals) in enumerate(mods):
        for j, v in enumerate(vals):
            lines.append(f"{i}\t{j}\t0.00{j + 1}\t{v}")
    return "\n".join(lines) + "\n"


def mkrun(root, cfg, rep=0, mut=None):
    """A run directory with PCAPs, logs, .sca and .vec for dsTt[0], dsTt[1], dsTt[10], gnb, listener."""
    mut = mut or {}
    base = os.path.join(root, cfg)
    pdir, ldir, res = (os.path.join(base, "pcap", f"{cfg}-{rep}"), os.path.join(base, "m2log", f"{cfg}-{rep}"),
                       os.path.join(base, cfg))
    for d in (pdir, ldir, res):
        os.makedirs(d, exist_ok=True)
    for m in ("dsTt[0]", "dsTt[1]", "dsTt[10]", "listener", "gnb"):
        open(os.path.join(pdir, f"{NET}.{m}.pcapRecorder[0].pcapng"), "wb").write(mut.get(("pcap", m), b"\x0a\x0b" * 64))
        open(os.path.join(ldir, f"{NET}.{m}.eth[1].log.csv"), "w").write(mut.get(("log", m), "a,b\n1,2\n"))
    sca = ["version 3", f"run {cfg}-{rep}-{mut.get('runid', 1)}", f"attr configname {cfg}"]
    for m in ("dsTt[0]", "dsTt[1]", "dsTt[10]", "gnb"):
        sca.append(f"scalar {NET}.{m} s:count {mut.get(('sca', m), 5)}")
    open(os.path.join(res, f"{rep}.sca"), "w").write("\n".join(sca) + "\n")
    open(os.path.join(res, f"{rep}.vec"), "w").write(vec_text([(f"{NET}.{m}", mut.get(("vec", m), ["1", "2"]))
                                                               for m in ("dsTt[0]", "dsTt[1]", "gnb")]))
    open(os.path.join(res, f"{rep + 1}.sca"), "w").write(mut.get("other_rep", "scalar x y 1\n"))
    for rel, data in mut.get("extra", {}).items():
        open(os.path.join(base, rel), "w").write(data)
    return S6.run_dirs(root, cfg, rep)


def pair(mut=None):
    tmp = tempfile.mkdtemp(prefix="a5t-")
    return tmp, mkrun(os.path.join(tmp, "ref"), "CFG-REF"), mkrun(os.path.join(tmp, "ev"), "CFG-EV", mut=mut)


def tree_sha(d):
    h = hashlib.sha256()
    for r, _, fs in sorted(os.walk(d)):
        for f in sorted(fs):
            h.update(os.path.relpath(os.path.join(r, f), d).encode())
            h.update(open(os.path.join(r, f), "rb").read())
    return h.hexdigest()


def cli(*args):
    return subprocess.run([sys.executable, "-B", ENTRY] + list(args), capture_output=True, text=True)


# ------------------------------------------------------------------------------------------- rule AR
@test("AR: identical runs -> PASS for every listed slave; one AR row per slave, named after the slave")
def _():
    a, b = run_ev(), run_ev()
    rows = S6.ar_rows(a, b, [0, 1, 3])
    assert [r[0] for r in rows] == ["AR"] * 3 and all(r[2] == "PASS" for r in rows), rows
    assert [r[1].split(" vs ")[0] for r in rows] == [f"M2S72-SYN-n4 slave {k}-0" for k in (0, 1, 3)], rows


@test("AR: a term that changes together with a listed input is attributed -> PASS (the accepted rule's semantics)")
def _():
    a, b = run_ev(shift={1: 3}), run_ev()          # slave 1: se / TSe and Rr.carriage differ in every Follow_Up
    r = S6.ar_rows(a, b, [1])[0]
    assert r[2] == "PASS" and "changed (inputs changed)" in r[3], r


@test("AR: identical inputs, one term changed -> FAIL naming the Follow_Up and family (checker-only mutation)")
def _():
    a, b = run_ev(), run_ev()
    m, s, key = S6.mutate_term(a.series[2])
    a.series[2] = m
    r0, r2 = S6.ar_rows(a, b, [0, 2])
    assert r0[2] == "PASS" and r2[2] == "FAIL" and f"Follow_Up {s} family L" in r2[3], (r0, r2)


@test("AR: identical delta inputs, delta(t) changed -> FAIL")
def _():
    a, b = run_ev(), run_ev()
    t = sorted(a.series[1]["samples"])[0]
    a.series[1]["samples"][t]["delta"] += 1
    r = S6.ar_rows(a, b, [1])[0]
    assert r[2] == "FAIL" and f"sample {t}" in r[3], r


@test("AR: slave relabelling isolates slave k's clock parameters (dsTt[k], talker[k]); dsTt[1] is not dsTt[10]")
def _():
    a, b = run_ev(n=11), run_ev(n=11)
    a.run.par[(f"{NET}.dsTt[1].eth[1].trafficConditionerLayer.ttClock", "theta0")] = "1us"
    a.run.par[(f"{NET}.talker[10].clock", "driftRate")] = "+1ppm"
    a.run.par[(f"{NET}.dsTt[1].eth[1].trafficConditionerLayer.ttClock", "logFile")] = "other.csv"   # dropped as in I-5
    r = {k: S6.ar_rows(a, b, [k])[0] for k in (0, 1, 10, 2)}
    assert r[0][2] == "PASS" and r[2][2] == "PASS", r
    assert r[1][2] == "FAIL" and "clock parameters differ" in r[1][3], r[1]
    assert r[10][2] == "FAIL" and "clock parameters differ" in r[10][3], r[10]
    v = S6.slave_view(a, 1)
    assert all(m.startswith((f"{NET}.dsTt[0].", f"{NET}.talker[0].")) for m, _ in v.run.par), v.run.par


@test("AR: a slave without an oracle evaluation -> NOT EVALUATED (EvalError), never PASS")
def _():
    a, b = run_ev(), run_ev()
    a.E[3] = None
    try:
        S6.ar_rows(a, b, [3])
        raise AssertionError("no EvalError")
    except S6.EvalError:
        pass


@test("IF-6: repeated AR evaluations in one process give identical rows; check_m2s72_b.rows (module-global) holds "
      "exactly its earlier content after every evaluation, including one that raises")
def _():
    sentinel = ("SENTINEL", "x", "PASS", "kept")
    saved = list(B.rows)
    B.rows.append(sentinel)
    k6 = len(B.K6.rows)
    try:
        a, b = run_ev(), run_ev()
        a.series[2] = S6.mutate_term(a.series[2])[0]
        outs = []
        for _ in range(3):
            outs.append(S6.ar_rows(a, b, [0, 1, 2, 3]))
            assert B.rows == saved + [sentinel], B.rows[-3:]
            outs.append(S6.ar_rows(b, b, [0, 1]))
            assert B.rows == saved + [sentinel]
        assert outs[0] == outs[2] == outs[4] and outs[1] == outs[3] == outs[5], "rows differ between evaluations"
        assert [r[2] for r in outs[0]] == ["PASS", "PASS", "FAIL", "PASS"] and len(outs[1]) == 2
        bad = run_ev()
        del bad.series[1]["terms"][3]["f"]                 # the accepted rule raises inside i5_rows
        try:
            S6.ar_rows(bad, b, [0, 1])
            raise AssertionError("no EvalError")
        except S6.EvalError:
            pass
        assert B.rows == saved + [sentinel] and len(B.K6.rows) == k6, B.rows[-3:]
        assert S6.ar_rows(a, b, [0, 1, 2, 3]) == outs[0]
    finally:
        B.rows[:] = saved


@test("AR controls: PC-ar-self PASS and NC-ar-term detected on every listed slave; the reference is not modified")
def _():
    ref = run_ev()
    before = copy.deepcopy(ref.series)
    rows = S6.ar_controls(ref, [0, 3])
    assert [r[0] for r in rows] == ["PC-ar-self", "NC-ar-term"] * 2 and all(r[2] == "PASS" for r in rows), rows
    assert ref.series == before


@test("AR reuse: the entry calls the accepted check_m2s72_b.i5_rows and re-implements no term-family comparison")
def _():
    src = open(ENTRY).read()
    tree = ast.parse(src)
    calls = {f"{n.func.value.id}.{n.func.attr}" for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)}
    assert {"B.i5_rows", "B.RunEval", "CMP.compare_runs"} <= calls, calls
    assert "fam_keys" not in src and "def inputs" not in src
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.bases
                and not (isinstance(n.bases[0], ast.Name) and n.bases[0].id == "Exception")], "no wrapper class hierarchy"


# ------------------------------------------------------------------------------------------- outside
@test("outside: identical runs (different config names and run ids) -> no difference; other repetitions ignored")
def _():
    tmp, ref, ev = pair({"runid": 99, "other_rep": "scalar x y 2\n"})
    try:
        assert S6.outside_diffs(ref, ev, []) == []
        assert S6.outside_diffs(ref, ev, ["dsTt[1]"]) == []
    finally:
        shutil.rmtree(tmp)


@test("outside: a difference in the affected set (PCAP, log, vector, scalar, file only in one run) is not flagged; "
      "the same difference outside it is")
def _():
    for kind in ("pcap", "log", "vec", "sca"):
        val = {"pcap": b"\x00" * 7, "log": "a,b\n1,3\n", "vec": ["1", "3"], "sca": 6}[kind]
        for m, flagged in (("dsTt[1]", False), ("dsTt[0]", True), ("gnb", True)):
            if kind == "vec" and m not in ("dsTt[0]", "dsTt[1]", "gnb"):
                continue
            tmp, ref, ev = pair({(kind, m): val})
            try:
                d = S6.outside_diffs(ref, ev, ["dsTt[1]", "ue[1]", "talker[1]"])
                assert bool(d) == flagged, (kind, m, d)
            finally:
                shutil.rmtree(tmp)
    tmp, ref, ev = pair()
    try:
        open(os.path.join(ev.pdir, f"{NET}.ue[1].pcapRecorder[0].pcapng"), "wb").write(b"1")
        assert S6.outside_diffs(ref, ev, ["ue[1]"]) == []
        assert S6.outside_diffs(ref, ev, ["dsTt[1]"]) != []
    finally:
        shutil.rmtree(tmp)


@test("outside: module-path boundaries (dsTt[1] does not cover dsTt[10]); malformed affected paths are refused")
def _():
    tmp, ref, ev = pair({("pcap", "dsTt[10]"): b"\x01", ("sca", "dsTt[10]"): 9})
    try:
        d = S6.outside_diffs(ref, ev, ["dsTt[1]"])
        assert any("dsTt[10]" in x for x in d), d
        for bad in ("dsTt[1", "*", "dsTt[1].", "../x", ""):
            try:
                S6.affected_pred([bad])
                raise AssertionError(f"accepted {bad!r}")
            except ValueError:
                pass
    finally:
        shutil.rmtree(tmp)


@test("outside canaries: CK-out-u flagged, CK-out-a not flagged; the compared run is unchanged afterwards")
def _():
    tmp, ref, ev = pair()
    try:
        h = tree_sha(ev.base)
        rows = S6.outside_canaries(ref, ev, ["dsTt[1]"])
        assert [r[0] for r in rows] == ["CK-out-u", "CK-out-a"] and all(r[2] == "PASS" for r in rows), rows
        assert [r[0] for r in S6.outside_canaries(ref, ev, [])] == ["CK-out-u"]
        assert tree_sha(ev.base) == h
    finally:
        shutil.rmtree(tmp)


# ------------------------------------------------------------------------------------------- CLI and records
@test("CLI: exit 0 PASS / 1 FAIL / 2 error / 3 NOT EVALUATED; --out writes <cfg>.check.txt and <cfg>.digest.json "
      "with provenance and refuses an existing directory")
def _():
    tmp, ref, ev = pair()
    try:
        R0, R1 = os.path.join(tmp, "ref"), os.path.join(tmp, "ev")
        out = os.path.join(tmp, "rec")
        r = cli("outside", R0, "CFG-REF", R1, "CFG-EV", "0", "dsTt[1]", "--canary", "--out", out)
        assert r.returncode == 0 and "VERDICT PASS" in r.stdout, r.stdout + r.stderr
        txt = open(os.path.join(out, "CFG-EV.check.txt")).read()
        dig = json.load(open(os.path.join(out, "CFG-EV.digest.json")))
        assert "VERDICT PASS" in txt and "development level 2" in txt
        assert dig["mode"] == "outside" and dig["verdict"] == "PASS" and len(dig["rows"]) == 3
        assert set(dig["provenance"]["code"]) == set(S6.CODE) and len(dig["provenance"]["inputs"]) == 2
        r = cli("outside", R0, "CFG-REF", R1, "CFG-EV", "0", "dsTt[1]", "--out", out)
        assert r.returncode == 2 and "exists" in r.stderr, r.stderr
        open(os.path.join(ev.pdir, f"{NET}.gnb.pcapRecorder[0].pcapng"), "wb").write(b"z")
        assert cli("outside", R0, "CFG-REF", R1, "CFG-EV", "0", "dsTt[1]").returncode == 1
        assert cli("outside", R0, "CFG-REF", R1, "CFG-EV", "0", "gnb").returncode == 0
        assert cli("outside", R0, "CFG-REF", R1, "CFG-EV", "1", "-").returncode == 3
        assert cli("outside", R0, "CFG-REF", R1, "CFG-EV", "0").returncode == 2
        assert cli("bogus").returncode == 2
        r = cli("ar", R1, "CFG-EV", "0", R0, "CFG-REF", "0", "1")
        assert r.returncode == 3 and "--clocks" in r.stdout, r.stdout     # not a Block B / H name: never inferred
        assert cli("ar", R1, "CFG-EV", "0", R0, "CFG-REF", "0", "1", "--clocks", "fast").returncode == 2
    finally:
        shutil.rmtree(tmp)


# ------------------------------------------------------------------------------------------- boundaries
@test(f"boundaries: no accepted configuration, generator, checker, fixture, expectation, registry, runner, record, "
      f"source or workflow file is modified since {BASE_COMMIT}")
def _():
    r = subprocess.run(["git", "-C", NASCTIME, "cat-file", "-e", BASE_COMMIT + "^{commit}"], capture_output=True)
    assert r.returncode == 0, f"{BASE_COMMIT} not in this clone"
    r = subprocess.run(["git", "-C", NASCTIME, "diff", "--name-only", "--diff-filter=MDRTCU", BASE_COMMIT, "--"] + UNCHANGED,
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout


@test("boundaries: the entry starts no process, writes only its fresh --out directory and temporary copies, generates "
      "no configuration (no FI / CN / Block D / E definitions), never assigns S5N_ADAPTER_VALIDATED or the registry")
def _():
    src = open(ENTRY).read()
    assert "subprocess" not in src and "os.system" not in src
    writes = [ln.strip() for ln in src.splitlines() if re.search(r"""open\(.*['"][wax]b?['"]""", ln)]
    assert len(writes) == 4, writes                     # two canary writes (temporary copy: write, restore); two records
    assert sum("open(p, \"wb\")" in w for w in writes) == 2 and sum("os.path.join(out" in w for w in writes) == 2, writes
    assert "S5N_ADAPTER_VALIDATED" not in src and "fgo_registry" not in src and "expect/" not in src
    assert ".ini" not in src and not re.search(r"\b(FI|CN)-\d\s*[:=]", src)


def main():
    for nm, ok, det in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} | {nm}" + ("" if ok else f" | {det}"))
    n = sum(1 for x in RESULTS if x[1])
    print(f"A5 Stage 6 tests: {n} / {len(RESULTS)} PASS, {len(RESULTS) - n} FAIL")
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
