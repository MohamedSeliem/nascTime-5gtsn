#!/usr/bin/env python3
"""M2-S7.2a Stage 6 (Checkpoint 3) stage-facing entry (A5; B2 IF-6: one entry per stage, no wrapper over a wrapper).

Development level 2. Not scientific evidence. Stage 6 acceptance stays deferred to the independent execution (Cork).

Public Stage 6 requirement (M2-R181 acceptance record 5.3; status 3.3): FI-1 ... FI-8 at N = 4 on UE 1 / DS-TT 1 /
slave 1; downstream faults FI-1 ... 5 require byte-identity of everything outside the affected set; shared-radio
faults FI-6 ... 8 require the attribution of every difference (rule AR); plus the exact comparator with canaries
CN-1 ... CN-4 and the Block E negative controls. The fault definitions FI-1 ... FI-8, their affected sets, the
canaries CN-1 ... CN-4 and the Block E controls are defined only in the private design 7 / 11 (MD-6). This entry
implements the two independently specified mechanisms, with every per-fault input supplied explicitly:

  ar       rule AR per slave. The accepted rule (check_m2s72_b.i5_rows, "rule AR (design 7.2)": per Follow_Up and
           term family (L, Rr, D, qG, step) every family whose inputs are identical is identical; delta(t) likewise
           per sample; identical DS-TT / slave clock parameters), called UNCHANGED for any slave k by presenting
           slave k of each run under index 0 (the parameters of dsTt[k] / talker[k] relabelled to index 0).
           check_m2s72_s5n.py / Block B apply it to slave 0 at N > 1 vs N = 1 (I-5); here to the listed slaves of
           two runs of the same N (fault run vs its baseline). The oracles are the established ones (B.RunEval:
           M2-S6 O1 / O5 through m2s72_s6.S6View); no probe is added (B2 IF-2).
  outside  byte-identity outside a declared affected set: the exact comparator m2s72_compare.compare_runs, UNCHANGED,
           with the affected module paths excluded (files named by a module path, vectors and scalars of those
           modules) and the result files of other repetitions excluded. Everything else (PCAP, logs, vectors,
           scalars of every other module) must be identical: no tolerance. The excluded and the remaining scope are
           reported, and the comparison is REFUSED (exit 2) unless a meaningful unaffected comparison remains
           (GATE_SPEC S-1 ... S-4: every affected path names something recorded; PCAP, log, vector and scalar content
           remain compared; at least one slave chain ue[k] / dsTt[k] / talker[k] recorded completely (a PCAP of each
           member) in both runs lies outside the set).
           These are generic sufficiency conditions, not fault-specific affected sets.

Scientific boundary: AR here is the accepted I-5 rule, input / term consistency. It is not a complete shared-resource
attribution (design 7.2, private). FI-1 ... FI-8, CN-1 ... CN-4, Block E, NC-ar-swap and the CP3 protocol remain pending
their original specification.

Commands:
  check_m2s72_stage6.py ar <runs> <cfg> <rep> <ref runs> <ref cfg> <ref rep> <slaves> [--clocks ideal|Ca|Eall]
                        [--control] [--out <new dir>]
  check_m2s72_stage6.py outside <ref runs> <ref cfg> <runs> <cfg> <rep> <affected> [--canary] [--out <new dir>]
      <slaves>: comma-separated slave indices (e.g. 0,2,3); <affected>: comma-separated module paths below the
      network (e.g. ue[1],dsTt[1],talker[1]) or "-" for none. --clocks: the clock configuration when the config
      name is not a Block B / H name (m2s72_s6.CONF); never inferred.
      --control (ar): adds the checker-only AR controls on the reference run: PC-ar-self (a copy of the reference
      slave series against itself: PASS) and NC-ar-term (the same copy with one term of one Follow_Up + 1: FAIL).
      --canary (outside): adds the comparator self-checks on a temporary copy of the compared run: CK-out-u (one
      byte changed in an unaffected PCAP: flagged) and CK-out-a (one byte changed in an affected file: not
      flagged; only with a non-empty affected set). These are A5 development self-checks, NOT CN-1 ... CN-4.
Exit codes (B2 C6-7): 0 PASS, 1 FAIL, 2 evaluation error or refusal, 3 NOT EVALUATED.
Records (B2 C6-6, --out, a directory that must not exist): <cfg>.check.txt and <cfg>.digest.json. The digest keeps the
S5-1 / S5-2 keys with their meanings (config, kind, correctness.gate_failures, correctness.rows, performance,
mac_grammar_census), adds the section 'stage6' (mode, rows, verdict, scope, boundary, pending items) and 'provenance'
(commit, ini, generator, stack, node_map, leaf_versions, inputs); what cannot be established is null and listed under
provenance.missing, never fabricated.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_argv = sys.argv
sys.argv = [_argv[0]]
import check_m2s72_b as B  # noqa: E402  (frozen; import class C6-1a: argv shim + module-global B.rows)
sys.argv = _argv
import check_m2s72_f0 as F1  # noqa: E402
import m2s72_compare as CMP  # noqa: E402
import m2s72_runs as R  # noqa: E402
import m2s72_s6 as V  # noqa: E402
import m2s6_runs as RR  # noqa: E402

EXIT = {"PASS": 0, "FAIL": 1, "ERROR": 2, "NOT EVALUATED": 3}
CLOCKS = ("ideal", "Ca", "Eall")


class EvalError(Exception):
    """The comparison cannot be evaluated (NOT EVALUATED, exit 3)."""


# ------------------------------------------------------------------------------------------------- rule AR
def slave_view(ev, k):
    """Slave k of a B.RunEval presented under index 0, as i5_rows reads it (series, E, clock parameters)."""
    if k not in ev.E or ev.E[k] is None or k not in ev.series:
        raise EvalError(f"{ev.cfg}-{ev.rep}: slave {k} has no oracle evaluation")
    pre = {f"{R.NET}.dsTt[{k}].": f"{R.NET}.dsTt[0].", f"{R.NET}.talker[{k}].": f"{R.NET}.talker[0]."}
    par = {}
    for (m, n), v in ev.run.par.items():
        for p, q in pre.items():
            if (m + ".").startswith(p):
                par[(q + m[len(p):]).rstrip("."), n] = v
    return SimpleNamespace(cfg=f"{ev.cfg} slave {k}", rep=ev.rep, series={0: ev.series[k]}, E={0: ev.E[k]},
                           run=SimpleNamespace(par=par))


def ar_rows(ev, ref, slaves):
    """Rule AR (accepted i5_rows, unchanged) for every listed slave; returns [(row, run, status, detail)].
    B.rows is sliced from its start index and restored, whatever happens (no rows leak between evaluations)."""
    out = []
    for k in slaves:
        start = len(B.rows)
        try:
            B.i5_rows(slave_view(ev, k), slave_view(ref, k))
            got = B.rows[start:]
        except EvalError:
            raise
        except Exception as ex:
            raise EvalError(f"rule AR slave {k}: {type(ex).__name__}: {ex}") from ex
        finally:
            del B.rows[start:]
        if len(got) != 1 or got[0][0] != "I-5":
            raise EvalError(f"rule AR slave {k}: unexpected rows {got}")
        out.append(("AR", got[0][1], got[0][2], got[0][3]))
    return out


def mutate_term(series):
    """Copy of a slave series with one term of one Follow_Up + 1 (the middle Follow_Up, its first L. term)."""
    if not series["terms"]:
        raise EvalError("no Follow_Up term to mutate")
    s = sorted(series["terms"])[len(series["terms"]) // 2]
    t = dict(series["terms"][s])
    x = dict(t["x"])
    key = sorted(a for a in x if a.startswith("L."))[0]
    x[key] = x[key] + 1
    t["x"] = x
    terms = dict(series["terms"])
    terms[s] = t
    m = dict(series)
    m["terms"] = terms
    return m, s, key


def ar_controls(ref, slaves):
    """PC-ar-self and NC-ar-term on the reference run (checker-only; nothing is written)."""
    out = []
    for k in slaves:
        a = slave_view(ref, k)
        b = copy.copy(a)
        b.series = {0: copy.copy(a.series[0])}
        r = ar_rows(_as_ev(b), _as_ev(a), [0])[0]
        out.append(("PC-ar-self", f"{a.cfg}", "PASS" if r[2] == "PASS" else "FAIL",
                    f"predicted PASS, AR {r[2]}: {r[3][:160]}"))
        m, s, key = mutate_term(a.series[0])
        b.series = {0: m}
        r = ar_rows(_as_ev(b), _as_ev(a), [0])[0]
        hit = r[2] == "FAIL" and f"Follow_Up {s} family L" in r[3]
        out.append(("NC-ar-term", f"{a.cfg}", "PASS" if hit else "FAIL",
                    f"{key} of Follow_Up {s} + 1; predicted AR FAIL at that Follow_Up, AR {r[2]}: {r[3][-160:]}"))
    return out


def _as_ev(view):
    """A relabelled view is itself a slave-0 view; ar_rows reads it as slave 0."""
    return SimpleNamespace(cfg=view.cfg, rep=view.rep, series=view.series, E=view.E, run=view.run)


def run_eval(runs, cfg, rep, clocks=None):
    """B.RunEval of one run (the established oracles). The clock configuration from the config name (Block B / H),
    or from the explicit --clocks; never inferred otherwise."""
    if clocks is None:
        try:
            V.CONF(cfg, 0, 0)
        except ValueError:
            raise EvalError(f"{cfg}: not a Block B / H name; give --clocks {'|'.join(CLOCKS)}")
        conf_fn = None
    else:
        if clocks not in CLOCKS:
            raise ValueError(f"--clocks {clocks}: one of {CLOCKS}")
        T = F1.t_end(R.Run72(runs, cfg, rep))
        name = f"M2S72-B-q0-{clocks}-n1"
        conf_fn = lambda k: V.CONF(name, k, T)  # noqa: E731
    k6_start = len(B.K6.rows)
    try:
        return B.RunEval(runs, cfg, rep, conf_fn=conf_fn)
    except EvalError:
        raise
    except Exception as ex:
        raise EvalError(f"{cfg}-{rep}: {type(ex).__name__}: {ex}") from ex
    finally:
        del B.K6.rows[k6_start:]


# ------------------------------------------------------------------------------------------------- outside
SLAVE_KINDS = ("ue", "dsTt", "talker")       # the per-slave chain of M2S72Bridge (UE k, DS-TT k, slave k)
GATE_SPEC = ("S-1 every declared affected path names at least one recorded module or file; "
             "S-2 at least one PCAP and one log file compared; S-3 at least one vector and one scalar item compared; "
             "S-4 at least one complete slave chain outside the affected set compared: for one k, ue[k], dsTt[k] and "
             "talker[k] each have a recorded PCAP in BOTH runs and none of them is touched by the affected set")


class Refused(Exception):
    """The evaluation is refused (exit 2): its inputs cannot support the claim."""


def affected_pred(affected):
    """Module-path predicate of a declared affected set (paths below the network, e.g. 'dsTt[1]')."""
    roots = [f"{R.NET}.{a}" for a in affected]
    for a in affected:
        if not re.fullmatch(r"[A-Za-z_]\w*(\[\d+\])?(\.[A-Za-z_]\w*(\[\d+\])?)*", a):
            raise ValueError(f"affected module path {a!r}")
    return lambda m: any(m == r or m.startswith(r + ".") for r in roots)


def run_dirs(runs, cfg, rep):
    base = os.path.join(runs, cfg)
    r = SimpleNamespace(base=base, cfg=cfg, rep=rep, pdir=os.path.join(base, "pcap", f"{cfg}-{rep}"),
                        ldir=os.path.join(base, "m2log", f"{cfg}-{rep}"), runs=runs,
                        sca_path=os.path.join(base, cfg, f"{rep}.sca"), vec_path=os.path.join(base, cfg, f"{rep}.vec"))
    for d in (r.pdir, r.ldir, os.path.join(base, cfg)):
        if not os.path.isdir(d):
            raise EvalError(f"missing run directory {d}")
    for x in (r.sca_path, r.vec_path):
        if not os.path.isfile(x):
            raise EvalError(f"missing {x}")
    return r


def outside_diffs(ref, run, affected):
    """compare_runs (unchanged) with the affected set and other repetitions' result files excluded."""
    inset = affected_pred(affected)

    def excl_file(rel):
        sub, name = rel.split("/", 1)
        if sub == "res":
            return not name.startswith(f"{run.rep}.")
        return file_in(name, inset)
    if ref.rep != run.rep:
        raise ValueError("outside: the two runs must have the same repetition")
    return CMP.compare_runs(ref, run, exclude_files=excl_file, exclude_modules=inset)


def file_in(name, inset):
    """A PCAP / log file named by a module path (M2S72Bridge.<module>...) belongs to the affected set when a
    dot-prefix of its name is an affected module path."""
    return any(inset(name[:i]) for i in range(len(name) + 1) if i == len(name) or name[i] == ".")


def outside_scope(ref, run, affected):
    """What the affected set excludes and what remains compared (union of both runs); refuses (Refused) a comparison
    that the remaining scope cannot support (GATE_SPEC S-1 ... S-4). Generic: no fault-specific set is assumed."""
    inset = affected_pred(affected)
    files = {}
    per_run = {}
    for sub in ("pcap", "m2log"):
        d_ref, d_run = (ref.pdir, run.pdir) if sub == "pcap" else (ref.ldir, run.ldir)
        per_run[sub] = (set(os.listdir(d_ref)), set(os.listdir(d_run)))
        files[sub] = sorted(per_run[sub][0] | per_run[sub][1])
    vec_mods = sorted({m for p in (ref.vec_path, run.vec_path) for (m, _) in RR.read_vectors(p)})
    nvec = {}
    for p in (ref.vec_path, run.vec_path):
        for (m, n) in RR.read_vectors(p):
            nvec[(m, n)] = m
    sca_mods = sorted({it[1] for p in (ref.sca_path, run.sca_path) for it in CMP.read_sca(p) if it[0] in ("scalar", "statistic")})
    nsca = Counter(it[1] for it in CMP.read_sca(run.sca_path) if it[0] in ("scalar", "statistic"))
    unknown = []
    for a in affected:
        one = affected_pred([a])
        if not (any(file_in(f, one) for fs in files.values() for f in fs) or any(one(m) for m in vec_mods + sca_mods)):
            unknown.append(a)
    sc = {"affected": list(affected), "gate": GATE_SPEC,
          "pcap": {"compared": [f for f in files["pcap"] if not file_in(f, inset)],
                   "excluded": [f for f in files["pcap"] if file_in(f, inset)]},
          "m2log": {"compared": sum(1 for f in files["m2log"] if not file_in(f, inset)),
                    "excluded": [f for f in files["m2log"] if file_in(f, inset)]},
          "vectors": {"compared": sum(1 for m in nvec.values() if not inset(m)), "excluded": sum(1 for m in nvec.values() if inset(m))},
          "scalar_modules": {"compared": sum(1 for m in nsca if not inset(m)), "excluded": sorted(m for m in nsca if inset(m))},
          "scalar_items": {"compared": sum(v for m, v in nsca.items() if not inset(m)), "excluded": sum(v for m, v in nsca.items() if inset(m))}}
    idx = sorted({int(m.group(2)) for f in files["pcap"] for m in [re.match(rf"{re.escape(R.NET)}\.({'|'.join(SLAVE_KINDS)})\[(\d+)\]\.", f)] if m})
    roots = [f"{R.NET}.{a}" for a in affected]

    def chain_touched(k):
        cr = [f"{R.NET}.{kind}[{k}]" for kind in SLAVE_KINDS]
        return any(a == r or a.startswith(r + ".") or r.startswith(a + ".") for a in roots for r in cr)
    def chain_gaps(k):
        """the members of chain k without a recorded PCAP in each run ([] = recorded completely in both runs)"""
        gaps = []
        for side, names in zip(("reference", "compared"), per_run["pcap"]):
            for kind in SLAVE_KINDS:
                if not any(f.startswith(f"{R.NET}.{kind}[{k}].") and f.endswith(".pcapng") for f in names):
                    gaps.append(f"{kind}[{k}] ({side})")
        return gaps
    gaps = {k: chain_gaps(k) for k in idx}
    sc["slave_chains"] = {"present": idx,
                          "complete_in_both": [k for k in idx if not gaps[k]],
                          "incomplete": {str(k): g for k, g in gaps.items() if g},
                          "touched": [k for k in idx if chain_touched(k)],
                          "unaffected_compared": [k for k in idx if not gaps[k] and not chain_touched(k)]}
    why = []
    if unknown:
        why.append(f"S-1: affected path(s) {unknown} name no recorded module or file")
    if not sc["pcap"]["compared"] or not sc["m2log"]["compared"]:
        why.append(f"S-2: {len(sc['pcap']['compared'])} PCAP and {sc['m2log']['compared']} log files remain compared")
    if not sc["vectors"]["compared"] or not sc["scalar_items"]["compared"]:
        why.append(f"S-3: {sc['vectors']['compared']} vectors and {sc['scalar_items']['compared']} scalar items remain compared")
    if not sc["slave_chains"]["unaffected_compared"]:
        why.append(f"S-4: no complete slave chain outside the affected set (indices present {idx}; complete in both "
                   f"runs {sc['slave_chains']['complete_in_both']}; touched {sc['slave_chains']['touched']}; "
                   f"incomplete {sc['slave_chains']['incomplete']})")
    sc["sufficient"] = not why
    sc["refusal"] = why
    if why:
        raise Refused("insufficient unaffected comparison: " + "; ".join(why))
    return sc


def scope_text(sc):
    return (f"excluded: PCAP {len(sc['pcap']['excluded'])}, logs {len(sc['m2log']['excluded'])}, vectors {sc['vectors']['excluded']}, "
            f"scalar items {sc['scalar_items']['excluded']} ({len(sc['scalar_modules']['excluded'])} modules); compared: PCAP "
            f"{len(sc['pcap']['compared'])}, logs {sc['m2log']['compared']}, vectors {sc['vectors']['compared']}, scalar items "
            f"{sc['scalar_items']['compared']}; unaffected slave chains compared {sc['slave_chains']['unaffected_compared']}")


def _pick(d, pred):
    fs = sorted(f for f in os.listdir(d) if pred(f))
    return os.path.join(d, fs[0]) if fs else None


def outside_canaries(ref, run, affected):
    """CK-out-u / CK-out-a on a temporary copy of the compared run (the run itself is never written)."""
    inset = affected_pred(affected)
    out = []
    tmp = tempfile.mkdtemp(prefix="m2s72s6-")
    try:
        dst = os.path.join(tmp, run.cfg)
        shutil.copytree(run.base, dst)
        cp = SimpleNamespace(base=dst, cfg=run.cfg, rep=run.rep, pdir=os.path.join(dst, "pcap", f"{run.cfg}-{run.rep}"),
                             ldir=os.path.join(dst, "m2log", f"{run.cfg}-{run.rep}"))
        base_diffs = set(outside_diffs(ref, cp, affected))
        cases = [("CK-out-u", lambda f: f.endswith(".pcapng") and not file_in(f, inset), True)]
        if affected:
            cases.append(("CK-out-a", lambda f: file_in(f, inset), False))
        for name, pred, flagged in cases:
            p = _pick(cp.pdir, pred) or _pick(cp.ldir, pred)
            if p is None:
                out.append((name, run.cfg, "FAIL", "no file of that class to mutate"))
                continue
            orig = open(p, "rb").read()
            b = bytearray(orig)
            b[len(b) // 2] ^= 0x01
            open(p, "wb").write(bytes(b))
            new = set(outside_diffs(ref, cp, affected)) - base_diffs
            open(p, "wb").write(orig)
            ok = bool(new) == flagged
            out.append((name, run.cfg, "PASS" if ok else "FAIL",
                        f"one byte of {os.path.basename(p)} changed; predicted {'flagged' if flagged else 'not flagged'}; "
                        f"new differences {sorted(new)[:2]}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


# ------------------------------------------------------------------------------------------------- records (B2 C6-6)
NASCTIME = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
M2DIR = os.path.dirname(HERE)
GENERATOR = {"m2s72.ini": "tools/m2s72_gen.py", "m2s72s5.ini": "tools/m2s72s5_gen.py", "m2s72s5e.ini": "tools/m2s72s5e_gen.py"}
LEAVES = {"ar": ("check_m2s72_b.py", "check_m2s6.py", "check_m2s72_f0.py", "m2s72_s6.py", "m2s72_runs.py"),
          "outside": ("m2s72_compare.py", "m2s6_runs.py")}
BOUNDARY = ("AR here is the accepted I-5 rule: input / term consistency per Follow_Up and term family (every family with "
            "identical listed inputs is identical; delta(t) likewise). It is NOT a complete shared-resource attribution: "
            "which changed inputs count as shared resources, and how each difference is traced to one, are defined by the "
            "private design 7.2 and are not implemented.")
PENDING = ["FI-1 ... FI-8 and their affected sets", "CN-1 ... CN-4", "Block E negative controls", "NC-ar-swap",
           "shared-resource attribution of AR", "CP3 protocol"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verdict(rows):
    return "PASS" if rows and all(r[2] == "PASS" for r in rows) else "FAIL"


def _git(*args):
    try:
        r = subprocess.run(["git", "-C", NASCTIME] + list(args), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _sca_attr(path, key):
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith(f"attr {key} "):
                return line.split(" ", 2)[2].strip()
            if line.startswith(("scalar ", "statistic ", "par ")):
                break
    return None


def _stack(runs):
    """The run's stack record (nt_stack_record: stack.txt in the stage directory) where one exists; never guessed."""
    for d in (runs, os.path.dirname(os.path.abspath(runs))):
        p = os.path.join(d, "stack.txt")
        if os.path.isfile(p):
            rec = {}
            for line in open(p, errors="replace"):
                k, _, v = line.partition(":")
                if k.strip():
                    rec[k.strip()] = v.strip()
            return {"file": os.path.abspath(p), "sha256": sha256(p), "record": rec}
    return None


def provenance(mode, runs):
    """C6-6 provenance: commit, ini, generator, stack, node_map, leaf_versions; every item that cannot be established
    is null and listed under 'missing' (never fabricated). runs: [(role, runs dir, cfg, sca path, vec path)]."""
    missing = []
    head = _git("rev-parse", "HEAD")
    dirty = _git("status", "--porcelain", "--", "simulations/m2", "src/nasctime", ":!simulations/m2/results")
    if head is None:
        missing.append("commit: no git checkout readable")
    ini, gen, stack, node_map, inputs = {}, {}, {}, {}, {}
    for role, rdir, cfg, sca, vec in runs:
        inputs[role] = {"config": cfg, "sca": os.path.abspath(sca), "sca_sha256": sha256(sca),
                        "vec": os.path.abspath(vec), "vec_sha256": sha256(vec)}
        node_map[role] = {"sca": os.path.abspath(sca), "sha256": sha256(sca)}
        name = _sca_attr(sca, "inifile")
        path = None if name is None else (name if os.path.isabs(name) else os.path.join(M2DIR, name))
        if name is None:
            missing.append(f"ini ({role}): the .sca records no inifile")
        elif not os.path.isfile(path):
            missing.append(f"ini ({role}): {name} not found")
        else:
            ini[name] = {"path": os.path.abspath(path), "sha256": sha256(path)}
            g = GENERATOR.get(os.path.basename(path))
            gp = None if g is None else os.path.join(os.path.dirname(path), g)
            if gp and os.path.isfile(gp):
                gen[os.path.abspath(gp)] = sha256(gp)
            else:
                missing.append(f"generator ({role}): none found for {name}")
        st = _stack(rdir)
        stack[role] = st
        if st is None:
            missing.append(f"stack ({role}): no stack.txt with the runs")
    return {"commit": head, "commit_dirty": None if dirty is None else bool(dirty),
            "ini": ini or None, "ini_note": "the file named by the run's .sca (attr inifile; relative names resolve in this "
                                            "checkout) and its generator beside it, hashed at evaluation time: the .sca "
                                            "records the name, not the content",
            "generator": gen or None, "stack": stack, "node_map": node_map,
            "leaf_versions": {f: sha256(os.path.join(HERE, f)) for f in ("check_m2s72_stage6.py",) + LEAVES[mode]},
            "inputs": inputs, "python": sys.version.split()[0], "missing": missing}


def digest_of(cfg, mode, rows, v, stage6, prov):
    """The S5-1 / S5-2 keys with their meanings (C6-6), the additive 'stage6' section and 'provenance'."""
    return {"config": cfg, "kind": f"stage6-{mode}",
            "correctness": {"gate_failures": sorted({r[0] for r in rows if r[2] == "FAIL"}), "rows": len(rows),
                            "row_status": dict(Counter(r[2] for r in rows))},
            "performance": {},
            "mac_grammar_census": None,
            "stage6": dict(stage6, mode=mode, verdict=v, rows=[list(r) for r in rows],
                           level="development level 2; not scientific evidence; Stage 6 acceptance deferred",
                           scientific_boundary=BOUNDARY, pending_original_specification=PENDING,
                           notes={"performance": "no Stage 6 measurement is defined in the public specification",
                                  "mac_grammar_census": "not applicable: Stage 6 reads no MAC log"}),
            "provenance": prov}


def write_record(out, cfg, digest, args):
    if os.path.lexists(out):
        raise ValueError(f"--out {out} exists (fresh output required)")
    os.makedirs(out)
    rows, s6 = digest["stage6"]["rows"], digest["stage6"]
    gf = digest["correctness"]["gate_failures"]
    lines = [f"M2-S7.2a Stage 6 entry, mode {s6['mode']}, of {cfg} (development level 2; not scientific evidence)",
             f"arguments: {' '.join(args)}", "", "CORRECTNESS (gates)"]
    lines += [f"  {r[2]:<15} | {r[0]} | {r[1]} | {r[3]}" for r in rows]
    lines += ["", f"per-run verdict: {'PASS' if not gf else 'FAIL ' + ' '.join(gf)}", "",
              "PERFORMANCE (measurements, never gates): none defined for Stage 6", ""]
    if "scope" in s6:
        lines += ["SCOPE (outside the affected set)", f"  affected: {s6['scope']['affected'] or 'none'}",
                  f"  {scope_text(s6['scope'])}", f"  gate: {s6['scope']['gate']}", ""]
    lines += ["SCIENTIFIC BOUNDARY", f"  {BOUNDARY}", f"  pending their original specification: {', '.join(PENDING)}", "",
              f"PROVENANCE: commit {digest['provenance']['commit']}; missing: {digest['provenance']['missing'] or 'none'}"]
    with open(os.path.join(out, f"{cfg}.check.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, f"{cfg}.digest.json"), "w", encoding="utf-8") as fh:
        json.dump(digest, fh, indent=1, sort_keys=True)
        fh.write("\n")


# ------------------------------------------------------------------------------------------------- CLI
def _opt(a, name, has_value=False):
    if name not in a:
        return None
    i = a.index(name)
    if has_value:
        if i + 1 >= len(a):
            raise ValueError(f"{name} needs a value")
        v = a[i + 1]
        del a[i:i + 2]
        return v
    del a[i]
    return True


def main(argv):
    a = list(argv)
    try:
        out = _opt(a, "--out", True)
        if out is not None and os.path.exists(out):
            raise ValueError(f"--out {out} exists (fresh output required)")
        if a[:1] == ["ar"]:
            clocks = _opt(a, "--clocks", True)
            control = _opt(a, "--control")
            if len(a) != 8:
                raise ValueError("ar <runs> <cfg> <rep> <ref runs> <ref cfg> <ref rep> <slaves>")
            _, runs, cfg, rep, rruns, rcfg, rrep, sl = a
            slaves = sorted({int(x) for x in sl.split(",")})
            ev = run_eval(runs, cfg, int(rep), clocks)
            ref = run_eval(rruns, rcfg, int(rrep), clocks)
            if ev.run.n != ref.run.n:
                raise EvalError(f"N differs: {ev.run.n} vs {ref.run.n}")
            if any(k < 0 or k >= ev.run.n for k in slaves):
                raise ValueError(f"slaves {slaves} outside 0..{ev.run.n - 1}")
            rows = ar_rows(ev, ref, slaves)
            if control:
                rows += ar_controls(ref, slaves)
            mode = "ar"
            stage6 = {"reference": f"{rcfg}-{rrep}", "compared": f"{cfg}-{rep}", "slaves": slaves}
            sources = [("compared", runs, cfg, ev.run.sca_path, ev.run.vec_path),
                       ("reference", rruns, rcfg, ref.run.sca_path, ref.run.vec_path)]
        elif a[:1] == ["outside"]:
            canary = _opt(a, "--canary")
            if len(a) != 7:
                raise ValueError("outside <ref runs> <ref cfg> <runs> <cfg> <rep> <affected>")
            _, rruns, rcfg, runs, cfg, rep, aff = a
            affected = [] if aff == "-" else [x for x in aff.split(",") if x]
            affected_pred(affected)
            ref, run = run_dirs(rruns, rcfg, int(rep)), run_dirs(runs, cfg, int(rep))
            sc = outside_scope(ref, run, affected)
            d = outside_diffs(ref, run, affected)
            n = getattr(CMP.compare_runs, "nfiles", 0)
            rows = [("OUT", f"{cfg}-{rep} vs {rcfg}-{rep}", "PASS" if not d else "FAIL",
                     f"affected {affected or 'none'}; {n} files compared; {scope_text(sc)}; " +
                     ("everything outside the affected set identical" if not d else f"{len(d)} differences: {d[:4]}"))]
            if canary:
                rows += outside_canaries(ref, run, affected)
            mode = "outside"
            stage6 = {"reference": f"{rcfg}-{rep}", "compared": f"{cfg}-{rep}", "scope": sc}
            sources = [("compared", runs, cfg, run.sca_path, run.vec_path),
                       ("reference", rruns, rcfg, ref.sca_path, ref.vec_path)]
        else:
            raise ValueError("mode: ar | outside")
    except Refused as ex:
        print(f"REFUSED: {ex}")
        return EXIT["ERROR"]
    except EvalError as ex:
        print(f"NOT EVALUATED: {ex}")
        return EXIT["NOT EVALUATED"]
    except (ValueError, IndexError, OSError) as ex:
        print(f"ERROR: {ex}", file=sys.stderr)
        return EXIT["ERROR"]
    v = verdict(rows)
    for r in rows:
        print(f"{r[2]} | {r[0]} | {r[1]} | {r[3]}")
    print(f"VERDICT {v}")
    if out is not None:
        write_record(out, cfg, digest_of(cfg, mode, rows, v, stage6, provenance(mode, sources)), argv)
    return EXIT[v]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
