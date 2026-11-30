#!/usr/bin/env python3
"""M2-S7.2a Stage 5, work package A4a (plan rev. 1.1 §3 G-3, core remainder): MG-2, the 1.8.1 MAC-log grammar guard.

STATUS: IMPLEMENTATION COMPLETE; GRAMMAR QUALIFICATION PENDING. No authoritative 1.8.1 grammar has been frozen: the
reference file GRAMMAR_OF_RECORD does not exist until the reviewed private evidence (below) has been processed by the
'freeze' step and committed by a separate reviewed commit. Until then MG-2 cannot PASS any run: 'check' without a
reference grammar is an evaluation error (exit 2), and every grammar form not in a reference grammar is a FAIL
(fail closed).

The E0v protocol (results/M2-S7.2a-e0v-protocol.md §4 MG-1, §9) requires that "the 1.8.1 grammar is frozen from the
first reviewed run, not assumed", by "a separate, reviewed commit before E0v". MG-1 (check_m2s72_s5v.py, accepted,
pinned unchanged) already records the census of every normalised MAC-log line template in each run's digest
("mac_grammar_census": [[class, template, count], ...]; check_m2s72_s5n.py writes the same field for N > 1). This leaf
module adds the missing freeze and its check. It reads digests only; it never reads raw outputs, never simulates and
never changes a row or a verdict of any other checker.

    m2s72_mg2.py freeze <out grammar json> <reviewed digest json> [<reviewed digest json> ...]
        writes a reference grammar, a fixed, versioned specification: schema m2s72-mac-grammar/1, simu5g "1.8.1", the
        declared source, and the union of the (class, template) pairs of the given digests with the provenance of each
        (config and digest sha256). The FIRST digest must be the declared reviewed source (DECLARED_SOURCE_CONFIG);
        further digests are reviewed extensions. Refused (exit 2, nothing written): an existing <out>; another first
        config; a digest without a census; a digest whose correctness gate_failures is not empty (only a clean,
        reviewed run may define the grammar). Freezing is a reviewer's act: the file is committed by a separate,
        reviewed commit.
    m2s72_mg2.py check <grammar json> <digest json>
        MG-2 on one run against a reference specification, never against a grammar inferred from the run itself:
        refused (exit 2) if the grammar is not simu5g "1.8.1" or if the evaluated digest is one of the grammar's own
        sources (a run never certifies its own grammar). PASS iff every (class, template) of the run's census is in the
        reference grammar. An unseen
        template is a FAIL (fail closed): it needs review and, if accepted, a reviewed extension of the grammar (a new
        freeze from the original and the newly reviewed digests). Templates of the grammar absent from the run are
        reported, never a failure. NOT EVALUATED when the digest has no census (no MAC log). Exit 0 PASS, 1 FAIL,
        3 NOT EVALUATED, 2 evaluation error.

Reviewed source of the grammar of record (declared; protocol §4 MG-1 and §9): the per-run digest
M2S72-E0v-q0-f1.digest.json of the E0v N = 1 instrumented smoke (M2S72-E0v-q0-f1, seed 0, independently run on the VM
with check_m2s72_s5v.py, accepted 2026-11-16: 27 rows PASS, controls-q8 11 / 11; status §3.4). That digest is private
evidence (DR-12), so GRAMMAR_OF_RECORD does not exist in this repository yet: freezing it is the maintainer's or the
executor's step, committed by a separate reviewed commit before E0v.
"""
import hashlib
import json
import os
import sys

SCHEMA = "m2s72-mac-grammar/1"
SIMU5G = "1.8.1"
DECLARED_SOURCE_CONFIG = "M2S72-E0v-q0-f1"
DECLARED_SOURCE = ("E0v N = 1 instrumented smoke, M2S72-E0v-q0-f1 seed 0, checked by check_m2s72_s5v.py, "
                   "accepted 2026-11-16 (27 rows PASS, controls-q8 11 / 11)")
GRAMMAR_OF_RECORD = "check/m2s72_mac_grammar_181.json"      # relative to simulations/m2; created only by the freeze


class EvalError(Exception):
    pass


def load_digest(path):
    raw = open(path, "rb").read()
    try:
        d = json.loads(raw)
    except ValueError as ex:
        raise EvalError(f"{path}: not JSON ({ex})")
    if not isinstance(d, dict) or not isinstance(d.get("config"), str):
        raise EvalError(f"{path}: not a per-run digest (no config)")
    return d, hashlib.sha256(raw).hexdigest()


def census_pairs(d, path):
    """the set of (class, template) of a digest's census; None if the digest has no census (no MAC log)"""
    c = d.get("mac_grammar_census")
    if c is None or c == []:
        return None
    if not isinstance(c, list):
        raise EvalError(f"{path}: mac_grammar_census is not a list")
    out = set()
    for e in c:
        if not (isinstance(e, list) and len(e) == 3 and isinstance(e[0], str) and isinstance(e[1], str)
                and isinstance(e[2], int) and not isinstance(e[2], bool) and e[2] > 0):
            raise EvalError(f"{path}: malformed census entry {e!r}")
        out.add((e[0], e[1]))
    return out


def freeze(out, digests):
    if os.path.exists(out):
        raise EvalError(f"{out} exists; a reference grammar is never overwritten (extend by a new, reviewed freeze)")
    if not digests:
        raise EvalError("no digest given")
    pairs, prov = set(), []
    for i, p in enumerate(digests):
        d, sha = load_digest(p)
        if i == 0 and d["config"] != DECLARED_SOURCE_CONFIG:
            raise EvalError(f"{p}: the first digest must be the declared reviewed source {DECLARED_SOURCE_CONFIG}, "
                            f"not {d['config']}")
        gf = (d.get("correctness") or {}).get("gate_failures")
        if gf is None:
            raise EvalError(f"{p}: no correctness.gate_failures; only a checked run can define the grammar")
        if gf:
            raise EvalError(f"{p}: gate failures {gf}; only a clean reviewed run can define the grammar")
        c = census_pairs(d, p)
        if c is None:
            raise EvalError(f"{p}: no MAC-log grammar census")
        pairs |= c
        prov.append({"config": d["config"], "digest_sha256": sha, "templates": len(c)})
    doc = {"schema": SCHEMA, "simu5g": SIMU5G, "declared_source": DECLARED_SOURCE, "sources": prov,
           "templates": sorted([list(x) for x in pairs])}
    tmp = out + ".tmp"
    with open(tmp, "x") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.link(tmp, out)                        # fails if <out> appeared meanwhile: never overwrite
    os.unlink(tmp)
    print(f"froze {len(pairs)} templates from {len(prov)} digest(s) into {out}")
    return 0


def load_grammar(path):
    try:
        g = json.load(open(path))
    except ValueError as ex:
        raise EvalError(f"{path}: not JSON ({ex})")
    if not isinstance(g, dict) or g.get("schema") != SCHEMA or not isinstance(g.get("templates"), list) \
            or not isinstance(g.get("sources"), list) or not g["sources"]:
        raise EvalError(f"{path}: not a reference grammar ({SCHEMA}, with sources)")
    if g.get("simu5g") != SIMU5G:
        raise EvalError(f"{path}: a grammar for Simu5G {g.get('simu5g')!r}, not {SIMU5G}")
    if g["sources"][0].get("config") != DECLARED_SOURCE_CONFIG:
        raise EvalError(f"{path}: first source {g['sources'][0].get('config')!r} is not the declared reviewed source")
    t = set()
    for e in g["templates"]:
        if not (isinstance(e, list) and len(e) == 2 and all(isinstance(x, str) for x in e)):
            raise EvalError(f"{path}: malformed template {e!r}")
        t.add(tuple(e))
    if not t:
        raise EvalError(f"{path}: empty grammar")
    srcs = {x.get("digest_sha256") for x in g["sources"]}
    return t, srcs, hashlib.sha256(open(path, "rb").read()).hexdigest()


def check(grammar, digest):
    frozen, srcs, gsha = load_grammar(grammar)
    d, dsha = load_digest(digest)
    if dsha in srcs:
        raise EvalError(f"{digest} is a source of the grammar {grammar}: a run never certifies its own grammar")
    run = census_pairs(d, digest)
    name = f"{d['config']}-0"
    if run is None:
        print(f"NOT EVALUATED | MG-2 | {name} | no MAC-log grammar census in the digest (no MAC log)")
        return 3
    unseen = sorted(run - frozen)
    absent = len(frozen - run)
    if unseen:
        print(f"FAIL | MG-2 | {name} | {len(unseen)} template(s) not in the reference grammar (sha256 {gsha[:16]}; review required); first: "
              + "; ".join(f"[{c}] {t[:120]}" for c, t in unseen[:3]))
        return 1
    print(f"PASS | MG-2 | {name} | all {len(run)} templates in the reference grammar ({len(frozen)}; sha256 {gsha[:16]}); "
          f"{absent} reference template(s) not seen in this run (information)")
    return 0


def main(argv):
    a = argv[1:]
    try:
        if len(a) >= 3 and a[0] == "freeze":
            return freeze(a[1], a[2:])
        if len(a) == 3 and a[0] == "check":
            return check(a[1], a[2])
    except (EvalError, OSError) as ex:
        print(f"EVALUATION ERROR {type(ex).__name__}: {ex}")
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
