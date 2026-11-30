#!/usr/bin/env python3
"""M2-S7.2a Stage 5 on Simu5G 1.8.1, work package A4a (plan rev. 1.1 §3 G-1): the E3v generator section.

    python3 tools/m2s72s5e_gen.py write | check            write / compare m2s72s5e.ini
    python3 tools/m2s72s5e_gen.py verify <opp_run args...>  every E3v configuration exact on OMNeT++'s own resolution
                                                           (opp_run -q runconfig; no simulation)
    python3 tools/m2s72s5e_gen.py twins <opp_run args...>   every effective difference of each combined configuration
                                                           from its TT-only twin, classified (the E3 comparison record)

Why a separate output file (append-only layering, as m2s72s5_gen.py over m2s72_gen.py):
  * m2s72s5.ini (sha256 e563c489...) is an ACCEPTED IDENTITY pinned by approved procedures: the A3 E0v-N batch gate
    (m2s72_e0vn_batch.py, protocol P-2), the A2-V1 gate, the M2B-3 configuration check (Q3) and the tier-0 suites.
    m2s72s5_gen.py writes its own sha256 into m2s72s5.ini, so ANY edit to it would change that identity.
  * Therefore tools/m2s72s5_gen.py (S5-1) and tools/m2s72_gen.py (accepted) are imported UNCHANGED; each must first
    regenerate its committed file byte for byte (a difference stops this generator), and neither file is ever written
    here. m2s72s5e.ini starts with "include m2s72s5.ini" and only ADDS sections; a name already defined in m2s72s5.ini
    (or, through it, m2s72.ini) is refused.

E3 (plan §2.2): combined TT-clock and path heterogeneity, before E1. Every E3v configuration is BUILT FROM its declared
single-factor twins, both accepted configurations of m2s72.ini (used by reference, never redefined):
  M2S72-E3v-q0-n<N>       N in {2, 4}: the path-only twin M2S72-H16-q0-Ca-n<N> (Block H load on UE 1 + HARQ16) with
                          the E-all TT-clock mixin M2S72-TT-Eall prepended. Resolved, it must equal the path-only twin
                          plus exactly the E-all entries; its TT-clock entries must equal the TT-only twin
                          M2S72-B-q0-Eall-n<N> (verify).
  M2S72-E3vN-theta1-n4    control NC-theta1-combined: M2S72-E3v-q0-n4 + the accepted mixin M2S72-BNX-theta1 (DS-TT 1
                          theta0 + 1 us; the checker keeps D-13): resolved, exactly one entry differs.
What this module is NOT: a second generator. It contains no translation rule, no flattening and no parameter value of
its own. Every configuration it writes consists of a description and an extends line naming ACCEPTED sections (the
upstream generators' translation, load and mixin machinery is reused through those sections, never re-implemented).
Ownership: from A4a on, THIS module owns every further Stage 5 generator section (A4b: the E1 section, appended to
m2s72s5e.ini). tools/m2s72_gen.py (accepted) and tools/m2s72s5_gen.py (S5-1) stay frozen with their outputs.

No MAC-log mixin is added (plan §2.2 declares none; the twins have none). Nothing here is runnable by the S5-1 runner,
and no E3 run is authorised by this file (E3 needs its protocol, run mode and evaluation: A4a record §5).
"""
import hashlib
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("m2s72s5_gen", os.path.join(HERE, "m2s72s5_gen.py"))
S5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S5)
G = S5.G                      # the accepted m2s72_gen, as loaded (unchanged) by m2s72s5_gen
GenError = G.GenError
M2 = G.M2
OUT5E = os.path.join(M2, "m2s72s5e.ini")

E3V_NS = (2, 4)
E3V_OPT = "q0"                # plan §2.2: Q-0, the option with residence heterogeneity
EALL = "M2S72-TT-Eall"
THETA1_MIXIN = "M2S72-BNX-theta1"
THETA1_N = 4
THETA1_KEY = "*.dsTt[1].eth[1].trafficConditionerLayer.ttClock.theta0"
THETA1_VALUE = "1400ns"


def path_twin(n):
    return f"M2S72-H16-{E3V_OPT}-Ca-n{n}"


def tt_twin(n):
    return f"M2S72-B-{E3V_OPT}-Eall-n{n}"


def e3v_name(n):
    return f"M2S72-E3v-{E3V_OPT}-n{n}"


THETA1_NAME = f"M2S72-E3vN-theta1-n{THETA1_N}"


def section(text, name):
    m = re.search(rf"^\[Config {re.escape(name)}\]\n(.*?)(?=^\[Config |\Z)", text, re.M | re.S)
    if not m:
        raise GenError(f"{name} not found in the accepted configuration")
    return m.group(1)


def extends(text, name):
    m = re.search(r"^extends = (.+)$", section(text, name), re.M)
    if not m:
        raise GenError(f"{name}: no extends line")
    return [x.strip() for x in m.group(1).split(",")]


def accepted_s5_text():
    """m2s72s5_gen.generate() (which itself first checks m2s72.ini byte for byte) must reproduce the committed
    m2s72s5.ini byte for byte"""
    text, _ = S5.generate()
    cur = open(S5.OUT5).read()
    if text != cur:
        raise GenError("tools/m2s72s5_gen.py does not regenerate the committed m2s72s5.ini byte for byte; m2s72s5e.ini "
                       "is generated only on top of an unchanged m2s72s5.ini")
    return text


def generate():
    s5 = accepted_s5_text()
    base = open(G.OUT).read()                 # m2s72.ini: checked byte for byte inside S5.generate()
    have = set(re.findall(r"^\[Config ([^\]]+)\]", base, re.M)) | set(re.findall(r"^\[Config ([^\]]+)\]", s5, re.M))
    for need in [EALL, THETA1_MIXIN, "M2S72-HARQ16"] + [path_twin(n) for n in E3V_NS] + [tt_twin(n) for n in E3V_NS]:
        if need not in have:
            raise GenError(f"{need} is not an accepted configuration of m2s72.ini")
    if [k.strip() for k in re.findall(r"^([^#\n=]+?)\s*=", section(base, THETA1_MIXIN), re.M) if k.strip() != "description"] != [THETA1_KEY]:
        raise GenError(f"{THETA1_MIXIN}: expected exactly the entry {THETA1_KEY}")
    ext = {}
    for n in E3V_NS:
        pt, tt = extends(base, path_twin(n)), extends(base, tt_twin(n))
        if EALL in pt or "M2S72-HARQ16" not in pt or EALL not in tt:
            raise GenError(f"unexpected twin chains: {path_twin(n)} {pt}; {tt_twin(n)} {tt}")
        ext[e3v_name(n)] = [EALL] + pt
    ext[THETA1_NAME] = [THETA1_MIXIN, e3v_name(THETA1_N)]
    for nm in ext:
        if nm in have:
            raise GenError(f"{nm} already defined in m2s72s5.ini / m2s72.ini")
    closure_ext = dict(ext)
    for nm in list(ext):                     # check_inheritance needs the accepted chains below the new configs
        for p in ext[nm]:
            if p in have and p not in closure_ext:
                try:
                    closure_ext[p] = extends(base, p)
                except GenError:
                    closure_ext[p] = []
    for nm in ext:
        if "M2S72-SL" not in G.closure(closure_ext, nm):
            raise GenError(f"{nm}: does not inherit M2S72-SL")
    gen_hash = hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
    s5gen_hash = hashlib.sha256(open(os.path.join(HERE, "m2s72s5_gen.py"), "rb").read()).hexdigest()
    s5_hash = hashlib.sha256(s5.encode()).hexdigest()
    out = ["# GENERATED by simulations/m2/tools/m2s72s5e_gen.py -- do not edit; regenerate with",
           "#   python3 tools/m2s72s5e_gen.py write     (check: python3 tools/m2s72s5e_gen.py check)",
           "# M2-S7.2a Stage 5 on Simu5G 1.8.1, work package A4a: the E3v section (plan rev. 1.1 §2.2, §3 G-1).",
           "# Adds sections only; m2s72s5.ini (and through it m2s72.ini) is included unchanged. Every E3v configuration is",
           "# built from its two accepted single-factor twins, referenced and never redefined. NOT AUTHORISED TO RUN.",
           f"# generator sha256 {gen_hash}",
           f"# S5-1 generator tools/m2s72s5_gen.py sha256 {s5gen_hash}",
           f"# m2s72s5.ini sha256 {s5_hash}",
           "", "include m2s72s5.ini", "",
           "#" + "-" * 100,
           "# E3v (plan §2.2): combined TT-clock heterogeneity (E-all, D-13) and path heterogeneity (Block H load on UE 1,",
           "# HARQ16 experimental control), Q-0, C-a. Twins (accepted, by reference): path-only M2S72-H16-q0-Ca-n<N>,",
           "# TT-only M2S72-B-q0-Eall-n<N>. Each combined config = the path-only twin's chain with M2S72-TT-Eall prepended."]
    for n in E3V_NS:
        nm = e3v_name(n)
        out += [f"[Config {nm}]",
                f'description = "E3v combined: {path_twin(n)} (Block H load on UE 1, HARQ16) + E-all TT clocks ({EALL}), '
                f'numUe = {n}; twins {path_twin(n)} (path-only), {tt_twin(n)} (TT-only)"',
                f"extends = {', '.join(ext[nm])}", ""]
    out += ["#" + "-" * 100,
            "# E3v control NC-theta1-combined (plan §2.2): DS-TT 1 theta0 + 1 us (the accepted Block B control mixin) on the",
            "# combined N = 4 configuration; the checker keeps D-13, so exactly {M2, M4} are predicted to fail [A].",
            f"[Config {THETA1_NAME}]",
            f'description = "E3v negative control NC-theta1-combined: {e3v_name(THETA1_N)} + {THETA1_MIXIN} (DS-TT 1 theta0 + 1 us)"',
            f"extends = {', '.join(ext[THETA1_NAME])}", ""]
    return "\n".join(out).rstrip("\n") + "\n", ext


# ------------------------------------------------------------------------------------------------ verification -----
def eall_entries():
    """the E-all mixin's own effective entries (key -> value), from the accepted m2s72.ini text"""
    out = {}
    for line in section(open(G.OUT).read(), EALL).split("\n"):
        s = line.split("#", 1)[0].rstrip()
        if not s.strip() or s.startswith("description"):
            continue
        k, v = s.split("=", 1)
        # as OMNeT++ prints it (G.expand, accepted), with the configuration name normalised as S5.norm does
        out.setdefault(k.strip(), G.expand(" ".join(v.split()), "<config>"))
    return out


def compare(comb, twin, added):
    """comb (key -> value, first entry wins) must equal twin with exactly the keys of 'added' set to their values;
    returns the list of problems"""
    probs = []
    for k in sorted(set(comb) | set(twin) | set(added)):
        want = added[k] if k in added else twin.get(k)
        if comb.get(k) != want:
            probs.append(f"{k}: effective {comb.get(k)!r}, expected {want!r} ({'added entry' if k in added else 'twin'})")
    return probs


def classify(k):
    """class of an effective difference between a combined E3v configuration and its TT-only twin"""
    if k.endswith("harqProcesses"):
        return "HARQ16"
    if k.startswith("*.talker[1]."):
        return "UL load of UE 1 (Block H)"
    if k == "*.listener.numApps" or re.fullmatch(r"\*\.listener\.app\[\d+\]\..+", k):
        return "DL load to UE 1 (Block H)"
    return "other"


def tt_diffs(eff, n):
    c, t = eff("m2s72s5e.ini", e3v_name(n)), eff("m2s72.ini", tt_twin(n))
    return [(k, c.get(k), t.get(k), classify(k)) for k in sorted(set(c) | set(t)) if c.get(k) != t.get(k)]


def twins(cmd):
    res = {}

    def eff(ini, nm):
        if (ini, nm) not in res:
            res[(ini, nm)] = S5.first(S5.norm(S5.runconfig(cmd, ini, nm), nm))
        return res[(ini, nm)]
    bad = 0
    for n in E3V_NS:
        d = tt_diffs(eff, n)
        p = eff("m2s72.ini", path_twin(n))
        print(f"== {e3v_name(n)} vs {tt_twin(n)} (TT-only twin): {len(d)} effective entries differ")
        for k, a, b, cls in d:
            print(f"  [{cls}] {k}\n      combined {a!r} | TT-only {b!r} | path-only twin {p.get(k)!r}")
        bad += sum(cls == "other" for *_, cls in d)
    return bad


def verify(cmd):
    ea = eall_entries()
    bad = 0
    res = {}

    def eff(ini, nm):
        if (ini, nm) not in res:
            res[(ini, nm)] = S5.first(S5.norm(S5.runconfig(cmd, ini, nm), nm))
        return res[(ini, nm)]
    for n in E3V_NS:
        nm = e3v_name(n)
        c = eff("m2s72s5e.ini", nm)
        p = compare(c, eff("m2s72.ini", path_twin(n)), ea)
        print(f"{nm} = {path_twin(n)} (path-only twin) + exactly the {len(ea)} E-all entries: {'yes' if not p else 'NO ' + str(p[:4])}")
        bad += bool(p)
        tt = eff("m2s72.ini", tt_twin(n))
        tp = [k for k in sorted(set(c) | set(tt)) if "ttClock" in k and c.get(k) != tt.get(k)]
        print(f"{nm}: every TT-clock entry equal to {tt_twin(n)} (TT-only twin): {'yes' if not tp else 'NO ' + str(tp[:4])}")
        bad += bool(tp)
        checks = {"numUe": str(n), "gnb1.cellularNic.mac.harqProcesses": "16"}
        checks.update({f"ue[{k}].cellularNic.nrMac.harqProcesses": "16" for k in range(n)})
        ents = S5.runconfig(cmd, "m2s72s5e.ini", nm)
        cp = [f"{path}: {G.first_match(ents, path)[1]!r} expected {v!r}" for path, v in checks.items()
              if G.first_match(ents, path)[1] != v]
        print(f"{nm}: numUe {n}, HARQ16 at the gNB and every UE: {'yes' if not cp else 'NO ' + str(cp)}")
        bad += bool(cp)
        d = tt_diffs(eff, n)
        cls = {x: sum(1 for *_, c_ in d if c_ == x) for x in ("HARQ16", "DL load to UE 1 (Block H)", "UL load of UE 1 (Block H)", "other")}
        other = [k for k, *_, c_ in d if c_ == "other"]
        print(f"{nm} vs {tt_twin(n)} (TT-only twin): {len(d)} differing effective entries, every one HARQ16 or the Block H "
              f"load of UE 1 {cls}: {'yes' if not other else 'NO ' + str(other[:4])}")
        bad += bool(other)
    t = eff("m2s72s5e.ini", THETA1_NAME)
    p = compare(t, eff("m2s72s5e.ini", e3v_name(THETA1_N)), {THETA1_KEY: THETA1_VALUE})
    print(f"{THETA1_NAME} = {e3v_name(THETA1_N)} + exactly {THETA1_KEY} = {THETA1_VALUE}: {'yes' if not p else 'NO ' + str(p[:4])}")
    bad += bool(p)
    return bad


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    try:
        text, _ = generate()
    except GenError as ex:
        print(f"m2s72s5e_gen: ERROR: {ex}", file=sys.stderr)
        return 2
    if mode == "write":
        open(OUT5E, "w").write(text)
        print(f"wrote {OUT5E} sha256 {hashlib.sha256(text.encode()).hexdigest()}")
        return 0
    if mode == "check":
        cur = open(OUT5E).read() if os.path.exists(OUT5E) else None
        same = cur == text
        print(f"regenerated sha256 {hashlib.sha256(text.encode()).hexdigest()}; committed "
              f"{hashlib.sha256(cur.encode()).hexdigest() if cur is not None else 'absent'}: {'IDENTICAL' if same else 'DIFFERENT'}")
        return 0 if same else 1
    if mode == "twins":
        b = twins(sys.argv[2:])
        print(f"TT-only twin differences: {'every one classified (HARQ16 or the Block H load of UE 1)' if not b else str(b) + ' UNCLASSIFIED'}")
        return 1 if b else 0
    if mode == "verify":
        b = verify(sys.argv[2:])
        print(f"m2s72s5e.ini configuration check: {'all as generated' if not b else str(b) + ' DIFFERENT'}")
        return 1 if b else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
