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
           scalars of every other module) must be identical: no tolerance.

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
Exit codes: 0 PASS, 1 FAIL, 2 error, 3 NOT EVALUATED. With --out: <out>/<cfg>.check.txt and <out>/<cfg>.digest.json
(mode, rows, verdict, provenance); <out> must not exist (fresh output).
"""
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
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

EXIT = {"PASS": 0, "FAIL": 1, "ERROR": 2, "NOT EVALUATED": 3}
CODE = ("check_m2s72_stage6.py", "check_m2s72_b.py", "m2s72_compare.py", "m2s72_s6.py", "m2s72_runs.py")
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
                        ldir=os.path.join(base, "m2log", f"{cfg}-{rep}"))
    for d in (r.pdir, r.ldir, os.path.join(base, cfg)):
        if not os.path.isdir(d):
            raise EvalError(f"missing run directory {d}")
    for x in ("sca", "vec"):
        if not os.path.isfile(os.path.join(base, cfg, f"{rep}.{x}")):
            raise EvalError(f"missing {cfg}/{rep}.{x}")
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


# ------------------------------------------------------------------------------------------------- records
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verdict(rows):
    return "PASS" if rows and all(r[2] == "PASS" for r in rows) else "FAIL"


def write_record(out, cfg, mode, args, rows, v, inputs):
    if os.path.exists(out):
        raise ValueError(f"--out {out} exists (fresh output required)")
    os.makedirs(out)
    prov = {"code": {f: sha256(os.path.join(HERE, f)) for f in CODE},
            "inputs": {p: sha256(p) for p in inputs if os.path.isfile(p)},
            "python": sys.version.split()[0], "level": "development level 2; not scientific evidence"}
    lines = [f"M2-S7.2a Stage 6 entry, mode {mode}: {cfg}", f"arguments: {' '.join(args)}",
             "development level 2; Stage 6 acceptance deferred to the independent execution", ""]
    lines += [f"{r[2]} | {r[0]} | {r[1]} | {r[3]}" for r in rows]
    lines += ["", f"VERDICT {v}"]
    with open(os.path.join(out, f"{cfg}.check.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, f"{cfg}.digest.json"), "w", encoding="utf-8") as fh:
        json.dump({"schema": "m2s72-stage6/1", "mode": mode, "config": cfg, "verdict": v,
                   "rows": [list(r) for r in rows], "provenance": prov}, fh, indent=1, sort_keys=True)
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
            inputs = [ev.run.sca_path, ref.run.sca_path]
            mode = "ar"
        elif a[:1] == ["outside"]:
            canary = _opt(a, "--canary")
            if len(a) != 7:
                raise ValueError("outside <ref runs> <ref cfg> <runs> <cfg> <rep> <affected>")
            _, rruns, rcfg, runs, cfg, rep, aff = a
            affected = [] if aff == "-" else [x for x in aff.split(",") if x]
            affected_pred(affected)
            ref, run = run_dirs(rruns, rcfg, int(rep)), run_dirs(runs, cfg, int(rep))
            d = outside_diffs(ref, run, affected)
            n = getattr(CMP.compare_runs, "nfiles", 0)
            rows = [("OUT", f"{cfg}-{rep} vs {rcfg}-{rep}", "PASS" if not d else "FAIL",
                     f"affected {affected or 'none'}; {n} files compared; " +
                     ("everything outside the affected set identical" if not d else f"{len(d)} differences: {d[:4]}"))]
            if canary:
                rows += outside_canaries(ref, run, affected)
            inputs = [os.path.join(run.base, cfg, f"{rep}.sca"), os.path.join(ref.base, rcfg, f"{rep}.sca")]
            mode = "outside"
        else:
            raise ValueError("mode: ar | outside")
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
        write_record(out, cfg, mode, argv, rows, v, inputs)
    return EXIT[v]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
