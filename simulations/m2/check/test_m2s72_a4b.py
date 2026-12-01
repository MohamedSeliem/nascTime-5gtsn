#!/usr/bin/env python3
"""A4b tests (no simulation): the E1 generator section of tools/m2s72s5e_gen.py (E1-idle, the E1 group map) and the
per-UE no-stranding row NS-1 (check/m2s72_strand.py). Record: results/M2-S7.2a-a4b-implementation.md.

    python3 -B check/test_m2s72_a4b.py
"""
import ast
import gzip
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
M2 = os.path.dirname(HERE)
NASCTIME = os.path.dirname(os.path.dirname(M2))
TOOLS = os.path.join(M2, "tools")
REC = os.path.join(M2, "results", "M2-S7.2a-a4b")
FIX = os.path.join(HERE, "fixtures", "a2v1-first-chain.log.gz")
BASE_COMMIT = "9b2bbf3"                      # m2/continuation at the start of A4b (PR #21 merged)
PINS = {"simulations/m2/m2s72.ini": "dfc8a7f7bb7cd1632c335c169cdbd3535e4e90a14b0d04882bb07b406aaf5505",
        "simulations/m2/m2s72s5.ini": "e563c489852db4cac7ad8562c97373e2379c8bd4029c7f1ebb9d2ace2ff96903"}
# CI-1: .github/workflows/tier0-python.yml is the one authorised workflow change (every other .github path stays pinned)
UNCHANGED = ["simulations/m2/m2s72.ini", "simulations/m2/m2s72s5.ini", "simulations/m2/omnetpp.ini",
             "simulations/m2/tools/m2s72_gen.py", "simulations/m2/tools/m2s72s5_gen.py", "simulations/m2/tools/tsnaf_compile.py",
             "simulations/m2/check/check_m2s72_s5v.py", "simulations/m2/check/check_m2s72_s5n.py",
             "simulations/m2/check/m2s72_peru.py", "simulations/m2/check/m2s72_peru_adapter.py",
             "simulations/m2/check/m2s72_e1sel.py", "simulations/m2/check/m2s72_maclog.py", "simulations/m2/check/m2s72_mg2.py",
             "simulations/m2/check/m2s72a2v1_gate.py",
             "simulations/m2/check/check_m2b3_tas_config.py", "simulations/m2/check/test_tsnaf_compile.py",
             "simulations/m2/check/m2s72_fgo_registry.json", "simulations/m2/check/expect", "simulations/m2/check/fixtures",
             "simulations/m2/m2s72s5.sh", "simulations/m2/m2s72.sh", "simulations/m2/scfg",
             "simulations/m1/check/check_v181.py", "simulations/m2/check/m2s72_runs.py",
             "simulations/m2/results/M2-S7.2a-a4a", "src", ".github",
             ":(exclude).github/workflows/tier0-python.yml"]
RESULTS = []

# A6 (decision A6-D2, B2 C7-6): m2s72s5n.sh and m2s72_e0vn_batch.py are extended by A6. They must be unchanged up to the
# A6 base, and A6 may only ADD lines apart from exactly these replaced ones (the A3 suite keeps every existing mode green).
A6_BASE = "78eb48c"
A6_EXTENDED = {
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


def a6_extension_problems(base, files):
    """[] iff every file is byte-identical between base and A6_BASE, and A6_BASE -> working tree removes exactly the
    declared lines (everything else that existed is kept; only additions)"""
    probs = []
    for rel in files:
        d = subprocess.run(["git", "-C", NASCTIME, "diff", "--name-only", base, A6_BASE, "--", rel], capture_output=True, text=True)
        if d.returncode != 0 or d.stdout.strip():
            probs.append(f"{rel} changed between {base} and {A6_BASE}")
        diff = subprocess.run(["git", "-C", NASCTIME, "diff", "-U0", A6_BASE, "--", rel], capture_output=True, text=True).stdout
        removed = {ln[1:] for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---")}
        if removed != A6_EXTENDED[rel]:
            probs.append(f"{rel}: lines removed or changed beyond the declared A6 replacements: {sorted(removed ^ A6_EXTENDED[rel])[:3]}")
    return probs


def test(name):
    def deco(fn):
        try:
            fn()
            RESULTS.append((name, True, ""))
        except Exception as ex:                       # noqa: BLE001
            RESULTS.append((name, False, f"{type(ex).__name__}: {ex}"))
        return fn
    return deco


def load_gen():
    spec = importlib.util.spec_from_file_location("m2s72s5e_gen_b", os.path.join(TOOLS, "m2s72s5e_gen.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(*args, cwd=M2):
    return subprocess.run([sys.executable, "-B"] + list(args), cwd=cwd, capture_output=True, text=True)


def sha(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def sections(text):
    out, cur = {}, None
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("include "):
            continue
        m = re.fullmatch(r"\[Config ([^\]]+)\]", s)
        if m:
            cur = m.group(1)
            out[cur] = []
            continue
        k, v = s.split("=", 1)
        out[cur].append((k.strip(), v.strip()))
    return out


IDLE = [f"M2S72-E1v-{o}-idle-n{n}" for o in ("q0", "qdu") for n in (1, 2, 4, 8)]


# ===================================================================================== preservation / identity ===
@test(f"preservation: no accepted configuration, generator, checker, adapter, selector, gate, runner, compiler, registry, "
      f"fixture, M1 row, source or workflow file is modified, renamed or deleted since {BASE_COMMIT}; accepted identities hold")
def _():
    r = subprocess.run(["git", "-C", NASCTIME, "cat-file", "-e", BASE_COMMIT + "^{commit}"], capture_output=True)
    assert r.returncode == 0, f"{BASE_COMMIT} not in this clone"
    r = subprocess.run(["git", "-C", NASCTIME, "diff", "--name-only", "--diff-filter=MDRTCU", BASE_COMMIT, "--"] + UNCHANGED,
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout
    probs = a6_extension_problems(BASE_COMMIT, ['simulations/m2/m2s72s5n.sh', 'simulations/m2/check/m2s72_e0vn_batch.py'])
    assert not probs, probs
    for rel, want in PINS.items():
        assert sha(os.path.join(NASCTIME, rel)) == want, rel


@test("byte identity: m2s72.ini, m2s72s5.ini and m2s72s5e.ini regenerate IDENTICAL; the E3v sections of m2s72s5e.ini are "
      f"byte-identical to the merged A4a file ({BASE_COMMIT}); A4b only appends")
def _():
    for tool in ("m2s72_gen.py", "m2s72s5_gen.py", "m2s72s5e_gen.py"):
        r = run(os.path.join(TOOLS, tool), "check")
        assert r.returncode == 0 and "IDENTICAL" in r.stdout, (tool, r.stdout[-300:], r.stderr[-300:])
    old = subprocess.run(["git", "-C", NASCTIME, "show", f"{BASE_COMMIT}:simulations/m2/m2s72s5e.ini"],
                         capture_output=True, text=True).stdout
    new = open(os.path.join(M2, "m2s72s5e.ini")).read()
    body = lambda t: t[t.index("\ninclude m2s72s5.ini\n"):]          # noqa: E731  (after the header with its hashes)
    assert old and body(new).startswith(body(old).rstrip("\n") + "\n"), "the A4a sections changed"


# ======================================================================================================= E1 ===
@test("E1-idle: exactly 8 sections (N = 1, 2, 4, 8 x Q-0, Q-d) appended after E3v; each extends the accepted E0v-N chain "
      "of (option, one0, N, HARQ16, MAC logs) without its load mixin; only description / extends; every parent accepted")
def _():
    g = load_gen()
    text = open(os.path.join(M2, "m2s72s5e.ini")).read()
    sec = sections(text)
    assert list(sec)[3:] == IDLE, list(sec)
    s5 = open(os.path.join(M2, "m2s72s5.ini")).read()
    acc = set(re.findall(r"^\[Config ([^\]]+)\]", open(os.path.join(M2, "m2s72.ini")).read() + s5, re.M))
    for o in ("q0", "qdu"):
        for n in (1, 2, 4, 8):
            nm = f"M2S72-E1v-{o}-idle-n{n}"
            d = dict(sec[nm])
            assert set(d) == {"description", "extends"}, nm
            ext = d["extends"].split(", ")
            ld = g.extends(s5, g.S5.e0vn_name(o, "one0", n, 1, False))
            assert [x for x in ld if not x.startswith("M2S72LD-")] == ext and len(ld) == len(ext) + 1, (nm, ext, ld)
            assert "M2S72-HARQ16" in ext and "M2S72-MACLOG" in ext and "M2S72S5-MACLOG-UE" in ext and set(ext) <= acc, ext


@test("E1 group map (e1-groups): 50 groups at every ladder factor (8 idle, 28 loaded HARQ16 = 7 x {Q-0, Q-0p, Q-d, Q-de}, "
      "14 loaded HARQ5 = 7 x {Q-0, Q-d}); every loaded group is the accepted E0v-N configuration at that factor; "
      "non-ladder factors refused; no f_E1 is written into any file")
def _():
    g = load_gen()
    have = set(re.findall(r"^\[Config ([^\]]+)\]", open(os.path.join(M2, "m2s72s5.ini")).read(), re.M))
    for f in (0.5, 0.8, 1, 1.25, 1.6, 2):
        gr = g.e1_groups(f)
        assert len(gr) == 50 and len({c for _, c in gr}) == 50, f
        idle = [c for _, c in gr if "-idle-" in c]
        loaded = [c for _, c in gr if "-idle-" not in c]
        assert idle == IDLE and all(c in have for c in loaded), f
        assert sum("HARQ16" in x for x, _ in gr) == 28 and sum("HARQ5" in x for x, _ in gr) == 14
        assert all(c.endswith("-f" + g.G.flabel(f)) for c in loaded)
    for bad in ("1.3", "0", "-1", "x", "3"):
        try:
            g.e1_groups(bad)
            raise AssertionError(f"accepted f_E1 {bad}")
        except (g.GenError, ValueError, ArithmeticError):
            pass
    r = run(os.path.join(TOOLS, "m2s72s5e_gen.py"), "e1-groups", "1.6")
    assert r.returncode == 0 and "E1 groups at f_E1 = 1.6: 50; every configuration generated: yes" in r.stdout, r.stdout[-300:]
    r = run(os.path.join(TOOLS, "m2s72s5e_gen.py"), "e1-groups", "0.9")
    assert r.returncode == 2 and "not a ladder factor" in r.stderr
    sec = sections(open(os.path.join(M2, "m2s72s5e.ini")).read())
    assert not any("E0vN" in k or k.startswith("M2S72-E1v") and "-idle-" not in k for k in sec), "a loaded E1 config was generated"
    assert not any("M2S72LD-" in dict(v).get("extends", "") for k, v in sec.items() if k.startswith("M2S72-E1v")), "load in E1-idle"


@test("E1 generator negative controls (each refused): an E1-idle name colliding with an accepted one; a chain parent that "
      "is not accepted; an E0v-N chain without exactly one load-mixin position")
def _():
    cases = [(lambda g: setattr(g, "e1_idle_name", lambda o, n: f"M2S72-E0vN-{o}-one0-n{n}-f1"), "already defined"),
             (lambda g: setattr(g, "e1_idle_chain", lambda o, n: ["M2S72-Missing"]), "is not an accepted configuration"),
             (lambda g: setattr(g, "E1_LD", "M2S72-SL"), "unexpected E0v-N chain")]     # placeholder not unique
    for mut, needle in cases:
        g = load_gen()
        mut(g)
        try:
            g.generate()
            raise AssertionError(f"accepted: {needle}")
        except g.GenError as ex:
            assert needle in str(ex), (needle, str(ex))


@test("E1-idle recorded resolution (OMNeT++ 6.5.0 opp_run -q runconfig): every idle config = its E0v-N counterpart minus "
      "exactly the load-mixin entries, numUe / HARQ16 / scheduler / MAC logs / no load app; recorded for the committed file")
def _():
    t = open(os.path.join(REC, "verify-e1.txt")).read()
    assert "Version: 6.5.0" in t and f"m2s72s5e.ini sha256 {sha(os.path.join(M2, 'm2s72s5e.ini'))}" in t, "record not for the committed file"
    checks = [l for l in t.splitlines() if l.endswith(": yes") or ": NO" in l]
    assert len(checks) == 16 and all(l.endswith(": yes") for l in checks), checks
    assert t.rstrip().endswith("E1-idle configuration check: all as generated")
    assert "/tmp/" not in t and "/home/" not in t and "/root" not in t


# ===================================================================================================== NS-1 ===
def S():
    sys.path.insert(0, HERE)
    import m2s72_strand as T
    return T


def fn_source(path, name):
    tree = ast.parse(open(path).read())
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(open(path).read(), node)


@test("NS-1 reuses the ACCEPTED OT-strand logic: replay() is a verbatim copy of simulations/m1/check/check_v181.py "
      "replay(); the stranding rule is the accepted otail() light-load condition; the slot is the same 1 ms")
def _():
    acc = os.path.join(NASCTIME, "simulations", "m1", "check", "check_v181.py")
    assert fn_source(acc, "replay") == fn_source(os.path.join(HERE, "m2s72_strand.py"), "replay")
    a = open(acc).read()
    for frag in ("if rem > 0 and j + 1 < len(after):", "t2 = times[j + 1]",
                 "if t2 - t >= 2 * MS - 1e-9 and nxt_arr is not None and t2 >= nxt_arr:",
                 "strand.append((round(t, 6), rem))"):
        assert frag in a and frag in fn_source(os.path.join(HERE, "m2s72_strand.py"), "stranding"), frag
    assert "NS, MS = 1e-9, 1e-3" in a and S().MS == 1e-3


def log(path, lines):
    with gzip.open(path, "wt") as fh:
        for t, node, msg in lines:
            fh.write(f"{t:.6f}|M2S72Bridge.gnb1.cellularNic.rlc-um-{node}-1.tx|{t:.6f} {msg}\n")


def sdu(t, node, n):
    return (t, node, f"RlcUmTxEntity::handleSdu - Received SDU from upper layer, size {n}")


def pdu(t, node, n):
    return (t, node, f"NrRlcUmTxEntity::rlcPduMake - send PDU size {n} to lower layer")


def sca(path, nodes):
    """a .sca with the accepted par-line form of the UE NR MAC node ids ({k: node}; values may be any text)"""
    with open(path, "w") as fh:
        fh.write("version 3\nrun M2S72-test-0\n")
        for k, v in nodes.items():
            fh.write(f"par M2S72Bridge.ue[{k}].cellularNic.nrMac macNodeId {v}\n")
        fh.write("par M2S72Bridge.gnb1.cellularNic.mac macNodeId 1\n")


def ns1(lines, n, loaded="none", *extra, nodes=None, mapfile=None):
    """NS-1 on a synthetic log; node map: a .sca from 'nodes' (default ue[k] -> 2049 + k), or the given map file"""
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "run.log.gz")
        log(p, lines)
        if mapfile is None:
            mapfile = os.path.join(d, "0.sca")
            sca(mapfile, {k: 2049 + k for k in range(n)} if nodes is None else nodes)
        return run(os.path.join(HERE, "m2s72_strand.py"), "ns1", p, mapfile, str(n), loaded, *extra, cwd=HERE)
    finally:
        shutil.rmtree(d)


def cut(node):
    return [sdu(0.100, node, 100), pdu(0.101, node, 52), sdu(0.120, node, 100), pdu(0.121, node, 54), pdu(0.121, node, 101)]


def clean(node):
    return [sdu(0.100, node, 100), pdu(0.101, node, 101), sdu(0.120, node, 100), pdu(0.121, node, 101)]


@test("NS-1 synthetic: light whole-SDU traffic PASS; the #311 tail cut (remainder sent only with the next SDU) FAIL with "
      "a partially sent head; a short (< 2 slot) gap PASS; a residual at the end of the run PASS (no next arrival)")
def _():
    r = ns1(clean(2049), 1)
    assert r.returncode == 0 and "PASS | NS-1 UE 0 (node 2049) | stranding events 0" in r.stdout, r.stdout
    r = ns1(cut(2049), 1)
    assert r.returncode == 1 and "stranding events 1" in r.stdout and "1 partially sent head" in r.stdout, r.stdout
    short = [sdu(0.100, 2049, 100), pdu(0.101, 2049, 52), sdu(0.1015, 2049, 100), pdu(0.102, 2049, 54), pdu(0.102, 2049, 101)]
    assert ns1(short, 1).returncode == 0
    r = ns1([sdu(0.100, 2049, 100), pdu(0.101, 2049, 52)], 1)
    assert r.returncode == 0 and "1 left at the end" in r.stdout, r.stdout


@test("NS-1 UE identity is the AUTHORITATIVE node map (.sca par macNodeId, the accepted m2s72_runs.pars), never the "
      "order of logged entities: UE 0 absent while UE 1 present keeps UE 1's identity (UE 0 NOT EVALUATED); a missing "
      "unloaded UE is NOT EVALUATED; non-ascending node ids map correctly")
def _():
    r = ns1(cut(2050), 2)                                 # only UE 1 logs: it must stay UE 1 (a sorted-order map made it UE 0)
    assert r.returncode == 1 and "NOT EVALUATED | NS-1 UE 0 (node 2049)" in r.stdout and "FAIL | NS-1 UE 1 (node 2050)" in r.stdout, r.stdout
    r = ns1(clean(2050), 2)
    assert r.returncode == 3 and "NOT EVALUATED | NS-1 UE 0 (node 2049)" in r.stdout and "PASS | NS-1 UE 1 (node 2050)" in r.stdout, r.stdout
    r = ns1(clean(2049), 3)                               # UE 1 and UE 2 (unloaded) silent
    assert r.returncode == 3 and r.stdout.count("NOT EVALUATED | NS-1 UE") == 2, r.stdout
    r = ns1(cut(2049) + clean(2077), 2, nodes={0: 2077, 1: 2049})
    assert r.returncode == 1 and "PASS | NS-1 UE 0 (node 2077)" in r.stdout and "FAIL | NS-1 UE 1 (node 2049)" in r.stdout, r.stdout


@test("NS-1 loaded / unloaded classification follows the UE index despite sparse logs: loaded UE 0 silent -> INFO and "
      "UE 1 gated; loaded UE 0 with backlog-like events -> INFO while gated UE 1 PASS; a cut on the loaded UE never gates; "
      "a sym run (every UE loaded) NOT APPLICABLE (exit 4)")
def _():
    r = ns1(cut(2050), 2, "0")                            # UE 0 loaded and silent; UE 1 unloaded with a cut
    assert r.returncode == 1 and "INFO | NS-1 UE 0 (node 2049, loaded)" in r.stdout and "FAIL | NS-1 UE 1 (node 2050)" in r.stdout, r.stdout
    r = ns1(cut(2049) + clean(2050), 2, "0")
    assert r.returncode == 0 and "INFO | NS-1 UE 0 (node 2049, loaded: reported, not gated)" in r.stdout and "PASS | NS-1 UE 1" in r.stdout, r.stdout
    r = ns1(clean(2049), 2, "1")                           # loaded UE 1 silent: INFO, never NOT EVALUATED
    assert r.returncode == 0 and "INFO | NS-1 UE 1 (node 2050, loaded)" in r.stdout, r.stdout
    r = ns1(cut(2049), 2, "0,1")
    assert r.returncode == 4 and "NOT APPLICABLE" in r.stdout, r.stdout


@test("NS-1 refuses (exit 2, no verdict) a missing or inconsistent node map: UE without a node id; non-integer id; duplicate "
      "ids; an id recorded for a UE index >= numUe; a logged entity of no mapped UE; a JSON record without .sca provenance; "
      "a map file of another kind; even when the run would be NOT APPLICABLE")
def _():
    bad = [({0: 2049}, 2, "no integer NR MAC node id for ue[1]"), ({0: 2049, 1: "x"}, 2, "no integer NR MAC node id for ue[1]"),
           ({0: 2049, 1: 2049}, 2, "duplicate NR MAC node ids"), ({0: 2049, 1: 2050, 2: 2051}, 2, "inconsistent mapping")]
    for nodes, n, needle in bad:
        r = ns1(clean(2049), n, nodes=nodes)
        assert r.returncode == 2 and needle in r.stdout and "NS-1 per-UE" not in r.stdout, (nodes, r.stdout)
    r = ns1(clean(2049) + clean(2099), 2)
    assert r.returncode == 2 and "belong to no UE of the node map" in r.stdout, r.stdout
    r = ns1(clean(2049), 2, "0,1", nodes={0: 2049})
    assert r.returncode == 2 and "NOT APPLICABLE" not in r.stdout, r.stdout
    d = tempfile.mkdtemp()
    try:
        import json
        for i, (obj, needle) in enumerate((({"node_ids": {"0": 2049}}, "with .sca provenance"),
                                           ({"node_ids": {"0": 2049}, "sources": {"sca": "x"}}, "with .sca provenance"),
                                           ({"node_ids": {"a": 2049}, "sources": {"sca": "x", "sca_sha256": "y"}}, "not an integer"))):
            mp = os.path.join(d, f"m{i}.json")
            json.dump(obj, open(mp, "w"))
            r = ns1(clean(2049), 1, mapfile=mp)
            assert r.returncode == 2 and needle in r.stdout, (obj, r.stdout)
        other = os.path.join(d, "map.txt")
        open(other, "w").write("0 2049\n")
        r = ns1(clean(2049), 1, mapfile=other)
        assert r.returncode == 2 and "must be the run's .sca" in r.stdout, r.stdout
    finally:
        shutil.rmtree(d)


@test("NS-1 negative controls: the #311 injection (--mutate) turns a passing run into a FAIL on a gated UE; refusals "
      "(exit 2): a PDU with no SDU to send, a loaded UE outside 0..N-1, malformed arguments")
def _():
    assert ns1(clean(2049), 1).returncode == 0
    r = ns1(clean(2049), 1, "none", "--mutate")
    assert r.returncode == 1 and "partially sent head" in r.stdout and "(mutated)" in r.stdout, r.stdout
    r = ns1([pdu(0.101, 2049, 101)], 1)
    assert r.returncode == 2 and "empty replayed queue" in r.stdout, r.stdout
    r = ns1(clean(2049), 1, "3")
    assert r.returncode == 2 and "outside" in r.stdout, r.stdout
    for args in (("ns1",), ("ns1", "x.log.gz", "x.sca", "0", "none"), ("ns1", "x.log.gz", "x.sca", "1", "0;1"),
                 ("ns1", "x.log.gz", "1", "none"), ("other", "x", "y", "1", "none")):
        assert run(os.path.join(HERE, "m2s72_strand.py"), *args, cwd=HERE).returncode == 2, args


@test("NS-1 on the committed GENUINE 1.8.1 log (fixture a2v1-first-chain, one0 N = 2, UE 0 loaded; not an E1 run), with "
      "the node map from the fixture's committed metadata (node_ids extracted from the run's .sca): the unloaded UE 1 PASS "
      "with 0 events; the loaded UE 0 reported (4 events, all whole-SDU backlog); the #311 injection FAILs UE 1; recorded")
def _():
    meta = os.path.join(HERE, "fixtures", "a2v1-first-chain.meta.json")
    r = run(os.path.join(HERE, "m2s72_strand.py"), "ns1", FIX, meta, "2", "0", cwd=HERE)
    assert r.returncode == 0 and "PASS | NS-1 UE 1 (node 2050) | stranding events 0" in r.stdout, r.stdout
    assert "INFO | NS-1 UE 0 (node 2049, loaded" in r.stdout and "4 whole-SDU backlog, 0 partially sent head" in r.stdout
    r = run(os.path.join(HERE, "m2s72_strand.py"), "ns1", FIX, meta, "2", "0", "--mutate", cwd=HERE)
    assert r.returncode == 1 and "FAIL | NS-1 UE 1 (node 2050) | stranding events 1" in r.stdout, r.stdout
    t = open(os.path.join(REC, "ns1-fixture.txt")).read()
    assert t.count("NS-1 per-UE no-stranding: PASS\n") == 1 and "NS-1 per-UE no-stranding: FAIL (mutated)" in t
    assert "a2v1-first-chain.meta.json" in t and "/tmp/" not in t and "/home/" not in t and "/root" not in t


@test(f"A4a evidence preserved: the A4a records are byte-identical to the merged A4a ({BASE_COMMIT}); the A4b E3v "
      "regression records are for the committed m2s72s5e.ini, cite the A4a baseline, and repeat its outcome lines exactly")
def _():
    a4a = os.path.join(M2, "results", "M2-S7.2a-a4a")
    for name, reg in (("verify-e3v.txt", "e3v-regression-verify.txt"), ("e3v-tt-only-differences.txt", "e3v-regression-twins.txt")):
        old = subprocess.run(["git", "-C", NASCTIME, "show", f"{BASE_COMMIT}:simulations/m2/results/M2-S7.2a-a4a/{name}"],
                             capture_output=True, text=True).stdout
        cur = open(os.path.join(a4a, name)).read()
        assert old and cur == old, f"{name} differs from the merged A4a record"
        r = open(os.path.join(REC, reg)).read()
        assert f"m2s72s5e.ini sha256 {sha(os.path.join(M2, 'm2s72s5e.ini'))}" in r and f"results/M2-S7.2a-a4a/{name}" in r
        assert "A4a baseline: m2s72s5e.ini sha256 107e418f4179109bfe29be132c7c90d5b567acb5bbd0e9108bc8555356f5718f" in r
        cut_ = lambda x: x.splitlines()[next(i for i, l in enumerate(x.splitlines()) if l.startswith("# stack:")) + 1:]   # noqa: E731
        assert cut_(cur) == cut_(r) and cut_(r), reg


@test("boundaries: the A4b code writes no accepted file, runs no simulator except opp_run -q runconfig (generator "
      "verify), adds no generator machinery to m2s72s5e_gen.py, never assigns S5N_ADAPTER_VALIDATED or writes the registry")
def _():
    gen = open(os.path.join(TOOLS, "m2s72s5e_gen.py")).read()
    st = open(os.path.join(HERE, "m2s72_strand.py")).read()
    for fn in ("translate(", "flatten(", "load_mixin(", "mixin_n(", "mixin_d4(", "load_spec(", "qde_sections("):
        assert f"G.{fn}" not in gen and f"S5.{fn}" not in gen, fn
    assert "subprocess" not in st and not re.search(r"""open\([^)]*['"][wax]""", st), "m2s72_strand.py must only read"
    for t in (gen, st):
        assert "S5N_ADAPTER_VALIDATED" not in t and "fgo_registry" not in t and "expect/" not in t
    keys = {k.strip() for k in re.findall(r"^([^#\[\n][^=\n]*?)\s*=", open(os.path.join(M2, "m2s72s5e.ini")).read(), re.M)}
    assert keys == {"description", "extends"}, keys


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


def main():
    for nm, ok, det in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} | {nm}" + ("" if ok else f" | {det}"))
    n = sum(1 for x in RESULTS if x[1])
    print(f"A4b tests: {n} / {len(RESULTS)} PASS, {len(RESULTS) - n} FAIL")
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
