#!/usr/bin/env python3
"""A4a tests (no simulation): the E3v generator section (tools/m2s72s5e_gen.py, m2s72s5e.ini) and MG-2, the frozen 1.8.1
MAC-log grammar (check/m2s72_mg2.py). Record: results/M2-S7.2a-a4a-implementation.md.

    python3 -B check/test_m2s72_a4a.py
"""
import importlib.util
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
TOOLS = os.path.join(M2, "tools")
REC = os.path.join(M2, "results", "M2-S7.2a-a4a")
BASE_COMMIT = "632b45f"                      # m2/continuation at the start of A4a (PR #20 merged)
PINS = {"simulations/m2/m2s72.ini": "dfc8a7f7bb7cd1632c335c169cdbd3535e4e90a14b0d04882bb07b406aaf5505",
        "simulations/m2/m2s72s5.ini": "e563c489852db4cac7ad8562c97373e2379c8bd4029c7f1ebb9d2ace2ff96903"}
# CI-1: .github/workflows/tier0-python.yml is the one authorised workflow change (every other .github path stays pinned)
UNCHANGED = ["simulations/m2/m2s72.ini", "simulations/m2/m2s72s5.ini", "simulations/m2/omnetpp.ini",
             "simulations/m2/tools/m2s72_gen.py", "simulations/m2/tools/m2s72s5_gen.py", "simulations/m2/tools/tsnaf_compile.py",
             "simulations/m2/check/check_m2s72_s5v.py", "simulations/m2/check/check_m2s72_s5n.py",
             "simulations/m2/check/m2s72a2v1_gate.py",
             "simulations/m2/check/check_m2b3_tas_config.py", "simulations/m2/check/test_tsnaf_compile.py",
             "simulations/m2/check/m2s72_fgo_registry.json", "simulations/m2/check/expect", "simulations/m2/check/fixtures",
             "simulations/m2/m2s72s5.sh", "simulations/m2/m2s72.sh", "simulations/m2/scfg",
             "src", ".github",
             ":(exclude).github/workflows/tier0-python.yml"]
E3V = ["M2S72-E3v-q0-n2", "M2S72-E3v-q0-n4", "M2S72-E3vN-theta1-n4"]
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
    spec = importlib.util.spec_from_file_location("m2s72s5e_gen_t", os.path.join(TOOLS, "m2s72s5e_gen.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(*args, cwd=M2):
    return subprocess.run([sys.executable, "-B"] + list(args), cwd=cwd, capture_output=True, text=True)


A4A_FILE_SHA = "107e418f4179109bfe29be132c7c90d5b567acb5bbd0e9108bc8555356f5718f"   # m2s72s5e.ini as merged by A4a (PR #21)
SUCCESSOR = {"verify-e3v.txt": "e3v-regression-verify.txt", "e3v-tt-only-differences.txt": "e3v-regression-twins.txt"}


def record_holds(name):
    """the A4a record of record (unchanged historical evidence) holds for the COMMITTED m2s72s5e.ini: either it was
    recorded for the committed file, or (after the append-only A4b extension) it is still the A4a baseline (recorded for
    A4A_FILE_SHA) AND the A4b regression record of the committed file has exactly the same outcome lines. Returns the
    A4a record text; raises AssertionError otherwise."""
    t = open(os.path.join(REC, name)).read()
    cur = sha(os.path.join(M2, "m2s72s5e.ini"))
    if f"m2s72s5e.ini sha256 {cur}" in t:
        return t
    assert f"m2s72s5e.ini sha256 {A4A_FILE_SHA}" in t, f"{name}: neither for the committed file nor the A4a baseline"
    rp = os.path.join(M2, "results", "M2-S7.2a-a4b", SUCCESSOR[name])
    assert os.path.exists(rp), f"{name}: m2s72s5e.ini changed but no regression record {SUCCESSOR[name]}"
    r = open(rp).read()
    assert f"m2s72s5e.ini sha256 {cur}" in r and f"A4a baseline: m2s72s5e.ini sha256 {A4A_FILE_SHA}" in r, f"{rp}: not for the committed file"
    stack = lambda x: next(i for i, l in enumerate(x.splitlines()) if l.startswith("# stack:"))    # noqa: E731
    assert t.splitlines()[stack(t) + 1:] == r.splitlines()[stack(r) + 1:], f"{SUCCESSOR[name]}: outcomes differ from the A4a baseline"
    return t


def sha(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ===================================================================================== preservation / identity ===
@test(f"preservation: no accepted configuration, generator, checker, gate, runner, compiler, registry, fixture, source or "
      f"workflow file is modified, renamed or deleted since {BASE_COMMIT}; the accepted identities hold")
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


@test("byte identity: the accepted m2s72_gen.py and the S5-1 m2s72s5_gen.py regenerate m2s72.ini and m2s72s5.ini "
      "IDENTICAL; m2s72s5e.ini regenerates IDENTICAL")
def _():
    for tool, sh in (("m2s72_gen.py", PINS["simulations/m2/m2s72.ini"]), ("m2s72s5_gen.py", PINS["simulations/m2/m2s72s5.ini"])):
        r = run(os.path.join(TOOLS, tool), "check")
        assert r.returncode == 0 and "IDENTICAL" in r.stdout and sh in r.stdout, (tool, r.stdout[-300:], r.stderr[-300:])
    r = run(os.path.join(TOOLS, "m2s72s5e_gen.py"), "check")
    assert r.returncode == 0 and "IDENTICAL" in r.stdout, (r.stdout[-300:], r.stderr[-300:])


# ===================================================================================================== E3v ===
def sections(path):
    out, cur = {}, None
    for ln in open(path, encoding="utf-8").read().splitlines():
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


@test("E3v section: exactly the plan §2.2 configurations; append-only (include m2s72s5.ini; no name of m2s72s5.ini or "
      "m2s72.ini redefined); each combined config = the path-only twin's chain with M2S72-TT-Eall prepended; the "
      "control = M2S72-BNX-theta1 + M2S72-E3v-q0-n4")
def _():
    p = os.path.join(M2, "m2s72s5e.ini")
    text = open(p).read()
    assert text.count("\ninclude m2s72s5.ini\n") == 1 and "include m2s72.ini" not in text
    sec = sections(p)
    # A4b appends the E1-idle sections after these (the file's single owner, m2s72s5e_gen.py); E3v stays first and exact
    assert [x for x in sec if x.startswith("M2S72-E3v")] == E3V and list(sec)[:3] == E3V, list(sec)
    sec = {k: v for k, v in sec.items() if k in E3V}
    acc = set(re.findall(r"^\[Config ([^\]]+)\]", open(os.path.join(M2, "m2s72.ini")).read() +
                         open(os.path.join(M2, "m2s72s5.ini")).read(), re.M))
    assert not acc & set(sec)
    base = open(os.path.join(M2, "m2s72.ini")).read()
    for n in (2, 4):
        ext = dict(sec[f"M2S72-E3v-q0-n{n}"])["extends"].split(", ")
        m = re.search(rf"^\[Config M2S72-H16-q0-Ca-n{n}\]\n(?:[^\[].*\n)*?extends = (.+)$", base, re.M)
        twin = m.group(1).split(", ")
        assert ext == ["M2S72-TT-Eall"] + twin, (ext, twin)
        assert "M2S72-HARQ16" in ext and "M2S72-SL" in ext and not any("MACLOG" in x for x in ext)
        assert set(dict(sec[f"M2S72-E3v-q0-n{n}"])) == {"description", "extends"}
    assert dict(sec["M2S72-E3vN-theta1-n4"])["extends"] == "M2S72-BNX-theta1, M2S72-E3v-q0-n4"
    assert set(dict(sec["M2S72-E3vN-theta1-n4"])) == {"description", "extends"}


@test("E3v generator negative controls (each refused, nothing written): m2s72s5.ini changed; m2s72.ini changed; the "
      "S5-1 generator's output drifting from the committed m2s72s5.ini; a declared twin or mixin missing; a new name colliding with an accepted one; the theta1 mixin not exactly its one entry")
def _():
    d = tempfile.mkdtemp()
    try:
        for which, rel in (("s5", "m2s72s5.ini"), ("acc", "m2s72.ini")):
            g = load_gen()
            cp = os.path.join(d, rel)
            shutil.copy(os.path.join(M2, rel), cp)
            with open(cp, "a") as fh:
                fh.write("# tampered\n")
            if which == "s5":
                g.S5.OUT5 = cp
            else:
                g.G.OUT = cp
            try:
                g.generate()
                raise AssertionError(f"accepted with {rel} changed")
            except g.GenError as ex:
                assert "byte for byte" in str(ex), str(ex)
        def drift(g):
            f = g.S5.generate

            def gen():
                text, used = f()
                return text + "# drift\n", used
            g.S5.generate = gen
        cases = [(drift,
                  "does not regenerate the committed m2s72s5.ini"),
                 (lambda g: setattr(g, "EALL", "M2S72-TT-Missing"), "not an accepted configuration"),
                 (lambda g: setattr(g, "path_twin", lambda n: f"M2S72-H16-q0-Ca-n{n}x"), "not an accepted configuration"),
                 (lambda g: setattr(g, "e3v_name", lambda n: f"M2S72-B-q0-Eall-n{n}"), "already defined"),
                 (lambda g: setattr(g, "THETA1_NAME", "M2S72-BN-theta1"), "already defined"),
                 (lambda g: setattr(g, "THETA1_KEY", "*.dsTt[2].eth[1].trafficConditionerLayer.ttClock.theta0"), "expected exactly the entry")]
        for mut, needle in cases:
            g = load_gen()
            mut(g)
            try:
                g.generate()
                raise AssertionError(f"accepted: {needle}")
            except g.GenError as ex:
                assert needle in str(ex), (needle, str(ex))
        assert sha(os.path.join(M2, "m2s72s5.ini")) == PINS["simulations/m2/m2s72s5.ini"]
    finally:
        shutil.rmtree(d)


@test("E3v comparators: the difference classifier names HARQ16, the UE 1 DL / UL load and 'other' as declared; the "
      "resolution comparator is exact on synthetic resolutions, and refuses an extra key, a changed twin value, a "
      "missing or changed added entry, and an added entry shadowed by the twin")
def _():
    g = load_gen()
    assert g.classify("*.gnb1.cellularNic.mac.harqProcesses") == "HARQ16" and g.classify("*.ue[*].cellularNic.nrMac.harqProcesses") == "HARQ16"
    assert g.classify("*.talker[1].app[3].source.packetLength") == "UL load of UE 1 (Block H)"
    assert g.classify("*.listener.app[5].tagger.pcp") == "DL load to UE 1 (Block H)" and g.classify("*.listener.numApps") == "DL load to UE 1 (Block H)"
    for k in ("*.talker[0].app[3].source.packetLength", "*.dsTt[1].eth[1].trafficConditionerLayer.ttClock.theta0", "*.listener.eth[0].address"):
        assert g.classify(k) == "other", k
    twin = {"a": "1", "b": "2"}
    added = {"c": "3", "b": "9"}
    assert g.compare({"a": "1", "b": "9", "c": "3"}, twin, added) == []
    for comb in ({"a": "1", "b": "9", "c": "3", "x": "0"}, {"a": "7", "b": "9", "c": "3"}, {"a": "1", "b": "9"},
                 {"a": "1", "b": "9", "c": "4"}, {"a": "1", "b": "2", "c": "3"}):
        assert g.compare(comb, twin, added), comb


@test("E3v recorded resolution (OMNeT++ 6.5.0 opp_run -q runconfig on the pinned stack): every check 'yes'; "
      "'all as generated'; recorded for the committed m2s72s5e.ini; no local path")
def _():
    t = open(os.path.join(REC, "verify-e3v.txt")).read()
    assert "Version: 6.5.0" in t and "INET 4.7.0" in t and "Simu5G 1.8.1" in t
    assert record_holds("verify-e3v.txt") == t, "record not for the committed file"
    lines = [l for l in t.splitlines() if l and not l.startswith("#")]
    checks = [l for l in lines if ": yes" in l or ": NO" in l]
    assert len(checks) == 9 and all(l.endswith(": yes") for l in checks), checks
    tw = open(os.path.join(REC, "e3v-tt-only-differences.txt")).read()
    assert record_holds("e3v-tt-only-differences.txt") == tw, "twin record not for the committed file"
    for n in (2, 4):
        assert f"== M2S72-E3v-q0-n{n} vs M2S72-B-q0-Eall-n{n} (TT-only twin): 20 effective entries differ" in tw, n
    assert tw.count("[HARQ16]") == 4 and tw.count("[DL load to UE 1 (Block H)]") == 12 and tw.count("[UL load of UE 1 (Block H)]") == 24
    assert "[other]" not in tw and tw.rstrip().endswith("every one classified (HARQ16 or the Block H load of UE 1)")
    assert "/tmp/" not in tw and "/home/" not in tw and "/root" not in tw
    assert lines[-1] == "m2s72s5e.ini configuration check: all as generated"
    for nm in E3V:
        assert nm in t, nm
    assert "/tmp/" not in t and "/home/" not in t and "/root" not in t


# ====================================================================================================== MG-2 ===
def digest(cfg="M2S72-E0v-q0-f1", census=(("gnb-mac", "tmpl A N"), ("ue-mac", "tmpl B N")), gf=(), corr=True):
    d = {"config": cfg, "mac_grammar_census": [[c, t, 3] for c, t in census]}
    if corr:
        d["correctness"] = {"gate_failures": list(gf), "rows": 27}
    return d


def mg2(*args):
    return run(os.path.join(HERE, "m2s72_mg2.py"), *args, cwd=HERE)


def write(d, name, obj):
    p = os.path.join(d, name)
    with open(p, "w") as fh:
        json.dump(obj, fh) if not isinstance(obj, str) else fh.write(obj)
    return p


@test("MG-2: freeze from a clean reviewed digest (provenance: config and digest sha256); check PASS on a run within the "
      "grammar (fewer templates allowed); FAIL on an unseen template; NOT EVALUATED without a census; the s5n (N > 1) "
      "digest form is read the same way")
def _():
    d = tempfile.mkdtemp()
    try:
        src = write(d, "smoke.digest.json", digest())
        gram = os.path.join(d, "grammar.json")
        r = mg2("freeze", gram, src)
        assert r.returncode == 0 and "froze 2 templates from 1 digest" in r.stdout, r.stdout
        g = json.load(open(gram))
        assert g["schema"] == "m2s72-mac-grammar/1" and g["sources"][0]["config"] == "M2S72-E0v-q0-f1"
        assert g["sources"][0]["digest_sha256"] == sha(src) and len(g["templates"]) == 2
        r = mg2("check", gram, write(d, "a.json", digest(census=(("gnb-mac", "tmpl A N"),))))
        assert r.returncode == 0 and r.stdout.startswith("PASS | MG-2 | M2S72-E0v-q0-f1-0") and "1 reference template(s) not seen" in r.stdout, r.stdout
        r = mg2("check", gram, write(d, "b.json", digest(census=(("gnb-mac", "tmpl A N"), ("gnb-mac", "grant is not used N")))))
        assert r.returncode == 1 and r.stdout.startswith("FAIL | MG-2") and "grant is not used" in r.stdout, r.stdout
        r = mg2("check", gram, write(d, "c.json", digest(census=())))
        assert r.returncode == 3 and r.stdout.startswith("NOT EVALUATED | MG-2"), r.stdout
        n2 = digest(cfg="M2S72-E0vN-q0-one0-n2-f1")
        n2["correctness"]["per_ue_not_evaluated"] = []
        r = mg2("check", gram, write(d, "n2.json", n2))
        assert r.returncode == 0 and "M2S72-E0vN-q0-one0-n2-f1-0" in r.stdout, r.stdout
        r = mg2("check", gram, write(d, "b2.json", digest(census=(("other", "tmpl A N"),))))
        assert r.returncode == 1, "a template under another class must not match"
    finally:
        shutil.rmtree(d)


@test("MG-2 negative controls: freeze refuses (exit 2, nothing written) an existing output, a digest with gate failures, "
      "without a correctness record, without a census, malformed census entries and non-digests; check refuses a "
      "malformed or empty grammar and a non-digest")
def _():
    d = tempfile.mkdtemp()
    try:
        good = write(d, "good.json", digest())
        exists = write(d, "exists.json", "{}")
        r = mg2("freeze", exists, good)
        assert r.returncode == 2 and "never overwritten" in r.stdout and open(exists).read() == "{}", r.stdout
        bad = [(digest(gf=("SG-403",)), "gate failures"), (digest(corr=False), "only a checked run"),
               (digest(census=()), "no MAC-log grammar census"),
               ({"config": "x", "correctness": {"gate_failures": []}, "mac_grammar_census": [["a", "b", 0]]}, "malformed census"),
               ({"config": "x", "correctness": {"gate_failures": []}, "mac_grammar_census": [["a", "b", True]]}, "malformed census"),
               ({"config": "x", "correctness": {"gate_failures": []}, "mac_grammar_census": "nope"}, "not a list"),
               ([1, 2], "not a per-run digest")]
        for i, (obj, needle) in enumerate(bad):
            out = os.path.join(d, f"g{i}.json")
            r = mg2("freeze", out, good, write(d, f"bad{i}.json", obj))
            assert r.returncode == 2 and needle in r.stdout and not os.path.exists(out), (needle, r.stdout)
        r = mg2("freeze", os.path.join(d, "gx.json"), write(d, "notjson.json", "{"))
        assert r.returncode == 2 and "not JSON" in r.stdout
        for i, g in enumerate(({"schema": "other", "sources": [{}], "templates": [["a", "b"]]},
                               {"schema": "m2s72-mac-grammar/1", "sources": [], "templates": [["a", "b"]]},
                               {"schema": "m2s72-mac-grammar/1", "sources": [{}], "templates": []},
                               {"schema": "m2s72-mac-grammar/1", "sources": [{}], "templates": [["a"]]})):
            r = mg2("check", write(d, f"gram{i}.json", g), good)
            assert r.returncode == 2 and "EVALUATION ERROR" in r.stdout, (g, r.stdout)
        gram = os.path.join(d, "ok.json")
        assert mg2("freeze", gram, good).returncode == 0
        r = mg2("check", gram, write(d, "nd.json", {"no": "config"}))
        assert r.returncode == 2 and "not a per-run digest" in r.stdout
    finally:
        shutil.rmtree(d)


@test("MG-2 is a fixed, versioned specification: the grammar records simu5g 1.8.1 and the declared reviewed source; "
      "freeze refuses a first digest that is not the declared source; check refuses a grammar of another Simu5G version "
      "or with another first source, and refuses to evaluate a digest that is one of the grammar's own sources")
def _():
    d = tempfile.mkdtemp()
    try:
        src = write(d, "src.json", digest())
        gram = os.path.join(d, "g.json")
        assert mg2("freeze", gram, src).returncode == 0
        g = json.load(open(gram))
        assert g["simu5g"] == "1.8.1" and "M2S72-E0v-q0-f1" in g["declared_source"] and "2026-11-16" in g["declared_source"]
        r = mg2("freeze", os.path.join(d, "x.json"), write(d, "other.json", digest(cfg="M2S72-E0v-qdu-f1")))
        assert r.returncode == 2 and "declared reviewed source" in r.stdout and not os.path.exists(os.path.join(d, "x.json")), r.stdout
        r = mg2("freeze", os.path.join(d, "ext.json"), src, write(d, "ext-src.json", digest(cfg="M2S72-E0v-qdu-f1")))
        assert r.returncode == 0 and "from 2 digest" in r.stdout, "a reviewed extension after the declared source is allowed"
        r = mg2("check", gram, src)
        assert r.returncode == 2 and "never certifies its own grammar" in r.stdout, r.stdout
        same_content_other_run = write(d, "rerun.json", dict(digest(), rerun=True))
        r = mg2("check", gram, same_content_other_run)
        assert r.returncode == 0 and r.stdout.startswith("PASS"), r.stdout
        for i, mut in enumerate((lambda g: g.update(simu5g="1.8.0"), lambda g: g.pop("simu5g"),
                                 lambda g: g["sources"][0].update(config="M2S72-E0v-qdu-f1"))):
            g2 = json.load(open(gram))
            mut(g2)
            r = mg2("check", write(d, f"g{i}.json", g2), same_content_other_run)
            assert r.returncode == 2 and "EVALUATION ERROR" in r.stdout, r.stdout
    finally:
        shutil.rmtree(d)


def s5v():
    _argv = sys.argv
    sys.argv = [_argv[0]]
    sys.path.insert(0, HERE)
    import check_m2s72_s5v as S5V
    sys.argv = _argv
    return S5V


def mac_log(path, lines):
    import gzip
    with gzip.open(path, "wt") as fh:
        for t, mod, msg in lines:
            fh.write(f"{t}|M2S72Bridge.{mod}|{msg}\n")


GNB, UE0, UE1 = "gnb1.cellularNic.mac", "ue[0].cellularNic.nrMac", "ue[1].cellularNic.nrMac"
KNOWN = [("0.001", GNB, "H-ARQ TX: new pdu (id 12 ) inserted into process 3 codeword id: 0 for node with id 1025"),
         ("0.002", GNB, "H-ARQ TX: feedback received for process 3 codeword 0 result is ACK"),
         ("0.003", UE0, "no free H-ARQ process for the grant on carrier [ 2 ], the grant is not used")]


@test("MG-2 end to end through the ACCEPTED census function (check_m2s72_s5v.grammar, unchanged) on synthetic MAC logs: "
      "the known 1.8.1 line forms with other numbers, other times and another UE PASS; unexpected forms FAIL: a new gNB "
      "MAC text, the 1.8.0-only deletion text, an unclassified UE MAC loss-like line, a known text under another module "
      "class, a reworded known line")
def _():
    S5V = s5v()
    d = tempfile.mkdtemp()
    try:
        def dig(name, lines, cfg):
            p = os.path.join(d, name + ".log.gz")
            mac_log(p, lines)
            census, removed, _, _ = S5V.grammar(p)
            return write(d, name + ".json", {"config": cfg, "correctness": {"gate_failures": []},
                                              "mac_grammar_census": [[c, t, v] for (c, t), v in sorted(census.items())]})
        gram = os.path.join(d, "grammar.json")
        assert mg2("freeze", gram, dig("smoke", KNOWN, "M2S72-E0v-q0-f1")).returncode == 0
        ok = [("1.250", GNB, "H-ARQ TX: new pdu (id 98765 ) inserted into process 15 codeword id: 0 for node with id 1026"),
              ("1.251", GNB, "H-ARQ TX: feedback received for process 15 codeword 0 result is ACK"),
              ("1.252", UE1, "no free H-ARQ process for the grant on carrier [ 0 ], the grant is not used")]
        r = mg2("check", gram, dig("ok", ok, "M2S72-E0v-q0-f2"))
        assert r.returncode == 0 and r.stdout.startswith("PASS | MG-2 | M2S72-E0v-q0-f2-0"), r.stdout
        bad = {"new gNB MAC text": ("2.0", GNB, "H-ARQ TX: process 3 marked for retransmission"),
               "1.8.0-only deletion text": ("2.0", GNB, "no available process for this MAC PDU"),
               "UE MAC loss-like": ("2.0", UE0, "pdu dropped: no grant"),
               "known text, other class": ("2.0", "gnb1.cellularNic.rlc-um-1.tx", KNOWN[1][2]),
               "reworded known line": ("2.0", GNB, "H-ARQ TX: feedback received for process 3 codeword 0 result is NACK!")}
        for i, (what, line) in enumerate(bad.items()):
            r = mg2("check", gram, dig(f"bad{i}", ok + [line], "M2S72-E0v-q0-f2"))
            assert r.returncode == 1 and r.stdout.startswith("FAIL | MG-2"), (what, r.stdout)
    finally:
        shutil.rmtree(d)


@test("MG-2 status: implementation complete, grammar qualification pending. The authoritative reference grammar is "
      "not in the repository; without a reference grammar no run can PASS (exit 2, never a PASS row); the module and "
      "the record state the pending qualification and never call the authoritative grammar frozen")
def _():
    import importlib.util as U
    spec = U.spec_from_file_location("mg2_t", os.path.join(HERE, "m2s72_mg2.py"))
    m = U.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert not os.path.exists(os.path.join(M2, m.GRAMMAR_OF_RECORD)), "a grammar of record appeared: update the status"
    d = tempfile.mkdtemp()
    try:
        r = mg2("check", os.path.join(M2, m.GRAMMAR_OF_RECORD), write(d, "run.json", digest(cfg="M2S72-E0v-q0-f2")))
        assert r.returncode == 2 and "EVALUATION ERROR" in r.stdout and "PASS" not in r.stdout, r.stdout
    finally:
        shutil.rmtree(d)
    assert "IMPLEMENTATION COMPLETE; GRAMMAR QUALIFICATION PENDING" in open(os.path.join(HERE, "m2s72_mg2.py")).read()
    rec = open(os.path.join(M2, "results", "M2-S7.2a-a4a-implementation.md")).read()
    assert "implementation complete, grammar qualification pending" in rec.lower()
    assert "frozen 1.8.1 mac-log grammar" not in rec.lower()


@test("MG-2 reads the census exactly as the accepted per-run checkers write it (check_m2s72_s5v.py / check_m2s72_s5n.py "
      "digest fields mac_grammar_census and correctness.gate_failures)")
def _():
    for f in ("check_m2s72_s5v.py", "check_m2s72_s5n.py"):
        t = open(os.path.join(HERE, f)).read()
        assert '"mac_grammar_census": [[c, t, v] for (c, t), v in sorted(census.items())]' in t, f
        assert '"correctness": {"gate_failures": gate_fail' in t, f


# =================================================================================================== bounds ===
@test("boundaries: m2s72s5e_gen.py re-implements no generator machinery and writes only description / extends keys; the "
      "A4a files never write m2s72.ini or m2s72s5.ini, never call the simulator except opp_run -q "
      "runconfig (generator verify), never assign S5N_ADAPTER_VALIDATED, never write the FGO registry or expectations")
def _():
    gen = open(os.path.join(TOOLS, "m2s72s5e_gen.py")).read()
    mg = open(os.path.join(HERE, "m2s72_mg2.py")).read()
    # not a second generator: no translation / flattening / load / mixin machinery of its own, and every key it writes
    # is a description or an extends line (configuration content comes only from accepted sections)
    for fn in ("translate(", "flatten(", "load_mixin(", "mixin_n(", "mixin_d4(", "load_spec(", "qde_sections("):
        assert f"G.{fn}" not in gen and f"S5.{fn}" not in gen, fn
    keys = {k.strip() for k in re.findall(r"^([^#\[\n][^=\n]*?)\s*=", open(os.path.join(M2, "m2s72s5e.ini")).read(), re.M)}
    assert keys == {"description", "extends"}, keys
    assert "open(OUT5E, \"w\")" in gen and not re.search(r"open\((S5\.OUT5|G\.OUT|OUT5)\s*,\s*['\"][wa]", gen)
    assert "subprocess" not in gen and "opp_run" not in mg and "subprocess" not in mg
    for t in (gen, mg):
        assert "S5N_ADAPTER_VALIDATED" not in t and "fgo_registry" not in t and "expect/" not in t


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
    print(f"A4a tests: {n} / {len(RESULTS)} PASS, {len(RESULTS) - n} FAIL")
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
