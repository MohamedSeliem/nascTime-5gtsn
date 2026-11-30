#!/usr/bin/env python3
"""M2-S7.2a A6 preparation tooling (P2, P3): delivery bundle, offline fresh-clone rehearsal, results-document closure.

PREPARATION ONLY. Nothing here is Stage 8 or Stage 9 scientific acceptance: a rehearsal shows that a committed tip can
be cloned from a bundle and regenerates / passes development regressions offline; it re-runs no simulation and proves
no result. Execution ownership of Stages 6-9 is deferred until their specifications exist (A6-D1); this tool is not a
runner and has no lifecycle of its own: it uses m2s72s5_lib.py (manifests, verification, durability) unchanged.

    m2s72_closure.py bundle <ref> <records path>... -- <out dir>
        git bundle of <ref> (HEAD, a branch or a tag of this repository; its commit is recorded) and two manifests:
        bundle.manifest.sha256 (the bundle file, m2s72s5_lib.manifest) and records.manifest.sha256 (sha256 of every
        file under the given repository-relative record paths AS COMMITTED at that commit); bundle.txt. <out dir> must
        not exist.
    m2s72_closure.py rehearse <bundle dir> <work dir> [--expect <commit>] [--suite <check/test file>]...
        offline rehearsal in a NEW directory: the bundle verified against its manifest and by git; its single head equal
        to the recorded commit (and to --expect, the commit the executor was told to reproduce, when given); cloned;
        HEAD equal to the recorded commit; every committed record equal to records.manifest.sha256; the three generators'
        `check` modes (m2s72_gen, m2s72s5_gen, m2s72s5e_gen) byte-identical; each --suite run in the clone
        (python3 -B, its last line recorded). Writes <work dir>/rehearsal.txt. No simulation.
    m2s72_closure.py closure <results document> [<ref>]
        integrity of a results document against the commit <ref> (default HEAD): no unfilled placeholder ({{...}});
        a cited-records table (between <!-- closure:records --> and <!-- /closure:records -->, rows
        | <id> | <repository-relative path> | <sha256> |) with at least one row; every cited path a committed file of
        that commit whose content has exactly the cited sha256; no duplicate id. It does not judge the document's
        claims.
Exit codes: 0 OK / closed; 1 not verified (a check failed: tampering, mismatch, placeholders); 2 refused / error
(bad arguments, existing output directory, unknown ref).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
M2 = os.path.dirname(HERE)
NASCTIME = os.path.dirname(os.path.dirname(M2))
sys.path.insert(0, HERE)
import m2s72s5_lib as LIB  # noqa: E402  (the approved lifecycle library, unchanged)

LABEL = "PREPARATION ONLY (A6): not Stage 8 / Stage 9 scientific acceptance; no simulation was run"
GENERATORS = ("tools/m2s72_gen.py", "tools/m2s72s5_gen.py", "tools/m2s72s5e_gen.py")
PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}")
BEGIN, END = "<!-- closure:records -->", "<!-- /closure:records -->"


class Refused(Exception):
    pass


class NotVerified(Exception):
    pass


def git(*args, cwd=NASCTIME, check=True, binary=False):
    r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=not binary)
    if check and r.returncode != 0:
        err = r.stderr if not binary else r.stderr.decode(errors="replace")
        raise Refused(f"git {' '.join(args[:3])}: {err.strip()[:200]}")
    return r


def rel_ok(rel):
    return bool(re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", rel)) and not any(
        c in ("", ".", "..") for c in rel.split("/"))


def fresh(path):
    if os.path.lexists(path):
        raise Refused(f"{path} exists (outputs are never reused)")
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise Refused(f"the parent of {path} does not exist")


def committed_files(commit, paths, cwd=NASCTIME):
    """{path: sha256} of every committed file under the given repository-relative paths at commit"""
    out = {}
    for p in paths:
        if not rel_ok(p):
            raise Refused(f"record path {p!r}: a plain repository-relative path is required")
        ls = git("ls-tree", "-r", "--name-only", commit, "--", p, cwd=cwd).stdout.split("\n")
        ls = [x for x in ls if x]
        if not ls:
            raise Refused(f"record path {p}: nothing committed at {commit[:12]}")
        for f in ls:
            out[f] = hashlib.sha256(git("show", f"{commit}:{f}", cwd=cwd, binary=True).stdout).hexdigest()
    return out


# ------------------------------------------------------------------------------------------------------ bundle --
def bundle(ref, paths, out):
    if not paths:
        raise Refused("bundle: at least one records path")
    fresh(out)
    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    if commit.returncode != 0:
        raise Refused(f"unknown ref {ref!r}")
    commit = commit.stdout.strip()
    rec = committed_files(commit, paths)
    os.makedirs(out)
    bf = os.path.join(out, f"nascTime-{commit[:12]}.bundle")
    git("bundle", "create", bf, ref)
    head = git("bundle", "list-heads", bf).stdout.split()
    if not head or head[0] != commit:
        raise NotVerified(f"the bundle's head {head[:1]} is not {commit}")
    man_sha, n = LIB.manifest(os.path.join(out, "bundle.manifest.sha256"), [bf])
    with open(os.path.join(out, "records.manifest.sha256"), "w") as fh:
        fh.write("".join(f"{h}  {p}\n" for p, h in sorted(rec.items())))
    with open(os.path.join(out, "bundle.txt"), "w") as fh:
        fh.write(f"{LABEL}\ncommit: {commit}\nref: {ref}\nbundle: {os.path.basename(bf)}\n"
                 f"bundle.manifest.sha256: {man_sha}\nrecord paths: {' '.join(paths)}\nrecord files: {len(rec)}\n")
    LIB.durable([os.path.join(out, f) for f in os.listdir(out)])
    return commit, bf, len(rec)


# ---------------------------------------------------------------------------------------------------- rehearse --
def rehearse(bdir, work, suites, expect=None):
    for s in suites:
        if not rel_ok(s) or not s.startswith("check/test_") or not s.endswith(".py"):
            raise Refused(f"--suite {s!r}: a check/test_*.py file of simulations/m2")
    info = {}
    try:
        for line in open(os.path.join(bdir, "bundle.txt")):
            k, _, v = line.partition(": ")
            info[k.strip()] = v.strip()
    except OSError as ex:
        raise Refused(f"{bdir}: no bundle.txt ({ex})")
    if not re.fullmatch(r"[0-9a-f]{40}", info.get("commit", "")) or "bundle" not in info:
        raise Refused(f"{bdir}/bundle.txt: no commit / bundle entry")
    if expect is not None and not re.fullmatch(r"[0-9a-f]{40}", expect):
        raise Refused(f"--expect {expect!r}: a full 40-hex commit id")
    fresh(work)
    os.makedirs(work)
    steps = []

    def step(name, ok, detail):
        steps.append((name, ok, detail))
        return ok
    bf = os.path.join(bdir, info["bundle"])
    probs = []
    try:     # the manifest names the bundle where it was made; a copied bundle directory is checked by file name
        ent = LIB.read_manifest(os.path.join(bdir, "bundle.manifest.sha256"))
    except (OSError, ValueError) as ex:
        ent, probs = [], [f"bundle.manifest.sha256 unreadable: {ex}"]
    if [os.path.basename(p) for _, _, p in ent] != [info["bundle"]]:
        probs.append(f"bundle.manifest.sha256 does not list exactly {info['bundle']}")
    elif not os.path.isfile(bf) or os.path.getsize(bf) != ent[0][1] or LIB.sha256_file(bf) != ent[0][0]:
        probs.append(f"{info['bundle']}: missing or content differs from the manifest")
    step("R-1 bundle manifest", not probs, "; ".join(probs[:3]) or "bundle file equals its manifest")
    repo = os.path.join(work, "nascTime")
    if steps[-1][1]:
        vr = os.path.join(work, "verify-repo")              # an empty repository: the bundle needs no prerequisite
        subprocess.run(["git", "init", "-q", vr], capture_output=True)
        v = subprocess.run(["git", "-C", vr, "bundle", "verify", bf], capture_output=True, text=True)
        step("R-2 git bundle verify", v.returncode == 0, (v.stderr or v.stdout).strip().splitlines()[-1][:160])
        heads = subprocess.run(["git", "-C", vr, "bundle", "list-heads", bf], capture_output=True, text=True).stdout.split()
        step("R-2b the bundle's head is the recorded commit", heads[:1] == [info["commit"]] and len(heads) == 2,
             f"bundle head {heads[:1]}, recorded {info['commit']}")
        if expect is not None:
            step("R-2c the recorded commit is the expected commit", info["commit"] == expect,
                 f"recorded {info['commit']}, expected {expect}")
    if all(x[1] for x in steps):
        c = subprocess.run(["git", "clone", "-q", bf, repo], capture_output=True, text=True)
        ok = c.returncode == 0
        if ok:
            git("checkout", "-q", "--detach", info["commit"], cwd=repo, check=False)
        head = git("rev-parse", "HEAD", cwd=repo, check=False).stdout.strip() if ok else ""
        step("R-3 fresh clone at the recorded commit", ok and head == info["commit"], f"HEAD {head or c.stderr.strip()[:120]}")
    if all(x[1] for x in steps):
        want = {}
        for line in open(os.path.join(bdir, "records.manifest.sha256")):
            h, p = line.rstrip("\n").split("  ", 1)
            want[p] = h
        bad = []
        for p, h in sorted(want.items()):
            fp = os.path.join(repo, p)
            if not os.path.isfile(fp):
                bad.append(f"{p}: missing")
            elif LIB.sha256_file(fp) != h:
                bad.append(f"{p}: content differs")
        step("R-4 committed records equal records.manifest.sha256", not bad and bool(want),
             f"{len(want)} files" + (f"; {len(bad)} differ: {bad[:3]}" if bad else ""))
    if all(x[1] for x in steps):
        m2c = os.path.join(repo, "simulations", "m2")
        for g in GENERATORS:
            r = subprocess.run([sys.executable, "-I", "-B", os.path.join(m2c, g), "check"], capture_output=True, text=True, cwd=m2c)
            step(f"R-5 {g} check", r.returncode == 0, ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1][:160])
        for s in suites:
            r = subprocess.run([sys.executable, "-B", os.path.join(m2c, s)], capture_output=True, text=True, cwd=m2c)
            step(f"R-6 {s}", r.returncode == 0, ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1][:160])
    ok = all(x[1] for x in steps)
    txt = [LABEL, f"bundle: {bf}", f"commit: {info['commit']}", f"work: {work}", ""]
    txt += [f"{'PASS' if o else 'FAIL'} | {n} | {d}" for n, o, d in steps]
    txt += ["", f"rehearsal: {'VERIFIED' if ok else 'NOT VERIFIED'} (preparation; not Stage 9 acceptance)"]
    rp = os.path.join(work, "rehearsal.txt")
    with open(rp, "w") as fh:
        fh.write("\n".join(txt) + "\n")
    LIB.durable([rp])
    return ok, "\n".join(txt)


# ----------------------------------------------------------------------------------------------------- closure --
def closure(doc, ref="HEAD"):
    if not os.path.isfile(doc):
        raise Refused(f"{doc} does not exist")
    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    if commit.returncode != 0:
        raise Refused(f"unknown ref {ref!r}")
    commit = commit.stdout.strip()
    text = open(doc, encoding="utf-8").read()
    probs = []
    ph = sorted(set(PLACEHOLDER.findall(text)))
    if ph:
        probs.append(f"{len(ph)} unfilled placeholder(s), e.g. {ph[:3]}")
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        probs.append(f"exactly one cited-records table ({BEGIN} ... {END}) is required")
        rows = []
    else:
        rows = []
        for line in text[text.index(BEGIN) + len(BEGIN):text.index(END)].splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")] if line.strip().startswith("|") else None
            if not c or set("".join(c)) <= set("-: "):
                continue
            if c[:3] == ["Id", "Path", "sha256"]:
                continue
            rows.append(c)
    ids, n_ok = set(), 0
    for c in rows:
        if len(c) != 3:
            probs.append(f"cited-records row {c}: | id | path | sha256 | required")
            continue
        rid, p, h = c
        p = p.strip("`")
        if rid in ids:
            probs.append(f"duplicate id {rid}")
        ids.add(rid)
        if PLACEHOLDER.search(rid + p + h):
            continue                      # already reported as a placeholder
        if not rel_ok(p):
            probs.append(f"{rid}: {p!r} is not a repository-relative path")
            continue
        if not re.fullmatch(r"[0-9a-f]{64}", h):
            probs.append(f"{rid}: sha256 {h!r} malformed")
            continue
        t = git("cat-file", "-t", f"{commit}:{p}", check=False)
        if t.returncode != 0 or t.stdout.strip() != "blob":
            probs.append(f"{rid}: {p} is not a committed file at {commit[:12]}")
            continue
        got = hashlib.sha256(git("show", f"{commit}:{p}", binary=True).stdout).hexdigest()
        if got != h:
            probs.append(f"{rid}: {p} has sha256 {got}, cited {h}")
            continue
        n_ok += 1
    if not rows:
        probs.append("no cited record")
    return (not probs), commit, n_ok, probs


def main(argv):
    a = list(argv)
    try:
        if a[:1] == ["bundle"] and "--" in a:
            i = a.index("--")
            if len(a) != i + 2 or i < 3:
                raise Refused("bundle <ref> <records path>... -- <out dir>")
            commit, bf, n = bundle(a[1], a[2:i], a[i + 1])
            print(f"bundle: {bf} (commit {commit}; {n} committed record files manifested); {LABEL}")
            return 0
        if a[:1] == ["rehearse"] and len(a) >= 3:
            suites, expect, rest = [], None, a[3:]
            while rest:
                if rest[0] not in ("--suite", "--expect") or len(rest) < 2 or (rest[0] == "--expect" and expect):
                    raise Refused("rehearse <bundle dir> <work dir> [--expect <commit>] [--suite <check/test file>]...")
                if rest[0] == "--suite":
                    suites.append(rest[1])
                else:
                    expect = rest[1]
                rest = rest[2:]
            ok, txt = rehearse(a[1], a[2], suites, expect)
            print(txt)
            return 0 if ok else 1
        if a[:1] == ["closure"] and len(a) in (2, 3):
            ok, commit, n, probs = closure(a[1], a[2] if len(a) == 3 else "HEAD")
            for p in probs:
                print(f"NOT CLOSED: {p}")
            print(f"closure: {'CLOSED' if ok else 'NOT CLOSED'} ({n} cited record(s) verified at {commit[:12]}; "
                  "integrity of citations only, not a judgement of the claims)")
            return 0 if ok else 1
        raise Refused("usage: bundle | rehearse | closure (see the module documentation)")
    except NotVerified as ex:
        print(f"NOT VERIFIED: {ex}")
        return 1
    except Refused as ex:
        print(f"REFUSED: {ex}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
