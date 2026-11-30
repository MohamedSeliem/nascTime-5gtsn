#!/usr/bin/env python3
"""M2-S7.2a Stage 5, work package A4b (plan rev. 1.1 §3 G-3, P-9): the per-UE no-stranding row NS-1, the 1.8.1 form
that replaces the 1.8.0 Q0b grant-cut lag replay (plan §0.2 F3: "OT-strand: 0 stranding events").

Definition (unchanged from the ACCEPTED OT-strand row, M2-R181 predictions and Addendum 1; implemented in
simulations/m1/check/check_v181.py otail(), light-load form), applied per UE:
  for the gNB DL DRB-1 RLC UM TX entity of every UE (gnb1.cellularNic.rlc-um-<nodeId>-1.tx), the byte-level NR UM TX
  replay of its SDU arrivals and PDU sends (replay(), a VERBATIM copy of check_v181.replay, pinned by a test) gives the
  residual bytes after every PDU time; a STRANDING EVENT is a residual > 0 after which the entity sends nothing for at
  least 2 slots and its next PDU is not sent before the next SDU arrival. NS-1 PASS iff 0 stranding events for every UE.

Inputs: the run's gNB MAC / RLC log (run-<cfg>.log.gz, the M2S72-MACLOG mixin: the RLC TX entity lines
"RlcUmTxEntity::handleSdu - Received SDU from upper layer, size N" and "NrRlcUmTxEntity::rlcPduMake - send PDU size
N to lower layer", the accepted m2s72_maclog patterns R_RLC_SDU / R_RLC_PDU). Read only; no simulation.

    m2s72_strand.py ns1 <run log .log.gz> <node map> <numUe> <loaded UEs: comma-separated | none> [--mutate]

UE identity (A4b-R1): UE k's gNB DL DRB-1 entity is rlc-um-<n_k>-1.tx, where n_k is UE k's NR MAC node id taken from an
AUTHORITATIVE record, never from which entities happen to appear in the log:
  <node map> = the run's .sca: the line "par M2S72Bridge.ue[k].cellularNic.nrMac macNodeId <n_k>", read with the
               accepted m2s72_runs.pars() (the source Run72.node_id uses); or
               a JSON record {"node_ids": {"k": n_k, ...}, "sources": {"sca": ..., "sca_sha256": ...}} whose node ids
               were extracted from a recorded .sca (the committed fixture metadata, m2s72_a21_fixture.node_ids()).
Refused (exit 2, no verdict): a missing or non-integer node id for any UE 0..numUe-1; duplicate node ids; a node id
recorded for a UE index >= numUe; a JSON record without its .sca provenance; a DL DRB-1 entity in the log whose node
id belongs to no UE of the map. A UE with no entity in the log (no RLC activity) is NOT EVALUATED if gated and INFO if
loaded; it never shifts another UE's identity.

Scope: the ACCEPTED rule's own scope (M2-R181 predictions, Addendum 1). The stranding criterion is evidence only under
light load: with configured load the DRB-1 entity legitimately waits while other connections are served, and with
arrivals every 0.25 ms "idle until the next arrival" holds trivially. Therefore NS-1 GATES only the UEs WITHOUT
configured load (every UE of an idle run; the unloaded UEs of a one0 run). The loaded UEs (declared by the caller from
the configuration's placement) are REPORTED as information, with the composition of each flagged residual (whole
queued SDUs = backlog, or a partially sent head SDU = the #311 tail-cut form). A run with no gated UE (sym) is NOT
APPLICABLE. Observed on the genuine 1.8.1 fixture (A2-V1, one0 N = 2, factor 1): the loaded UE 0 shows 4 such events,
each a backlog of whole 1420-B SDUs with a 2.000 ms service gap, never a partial head; the unloaded UE 1 has 0.
The OT-strand light-load clause "every SDU leaves within 2 slots" is REPORTED (max gNB wait per UE), not a gate of
NS-1: the plan does not carry it into the 1.8.1 row.
Exit 0 PASS, 1 FAIL, 3 NOT EVALUATED (some gated UE without evidence), 4 NOT APPLICABLE (no gated UE), 2 evaluation
error. --mutate: a #311 tail-cut injection on the first GATED UE where it applies (an SDU sent whole in one PDU, its next
PDU at least 2 slots later): the PDU is cut into a first segment carrying half the SDU, and the remainder is sent only
with the next SDU, at that SDU's PDU time -> exactly the stranding pattern, must FAIL. (The accepted OT-strand
mutation, one PDU delayed past the next arrival, was built for the dense O2-s4 traffic; on a sparse entity with one
PDU per SDU it creates no event, as observed on the fixture, so it is not a valid control here.)
"""
import gzip
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m2s72_maclog as ML  # noqa: E402  (accepted patterns R_RLC_SDU / R_RLC_PDU)

NS, MS = 1e-9, 1e-3                  # as check_v181.py
ENTITY = re.compile(r"\.gnb1\.cellularNic\.rlc-um-(\d+)-1\.tx$")


class EvalError(Exception):
    pass


# ---- VERBATIM copy of simulations/m1/check/check_v181.py replay() (accepted, ed89c34); pinned by test_m2s72_a4b.py ----
def replay(sdus, pdus):
    """byte-level NR UM TX replay: returns completed [(arrival, size, t_last)], left [{arr,size,sent}], and per-slot
    residual after each PDU time [(t, bytes left, next arrival or None)]"""
    queue, i, done, after = [], 0, [], []
    k = 0
    while k < len(pdus):
        t = pdus[k][0]
        while i < len(sdus) and sdus[i][0] <= t:
            queue.append({"arr": sdus[i][0], "size": int(sdus[i][1]), "sent": 0})
            i += 1
        while k < len(pdus) and pdus[k][0] == t:
            s = int(pdus[k][1])
            if not queue:
                raise ValueError(f"PDU at {t} with an empty replayed queue")
            h = queue[0]
            pay = (h["size"] if s == h["size"] + 1 else s - 2) if h["sent"] == 0 else s - 4
            h["sent"] += pay
            if h["sent"] >= h["size"]:
                done.append((h["arr"], h["size"], t))
                queue.pop(0)
            k += 1
        left = sum(q["size"] - q["sent"] for q in queue)
        after.append((t, left, sdus[i][0] if i < len(sdus) else None))
    while i < len(sdus):
        queue.append({"arr": sdus[i][0], "size": int(sdus[i][1]), "sent": 0})
        i += 1
    return done, queue, after
# ---- end of the verbatim copy ----


def stranding(after):
    """the accepted OT-strand light-load event rule (check_v181.otail), unchanged"""
    strand = []
    times = [t for t, _, _ in after]
    for j, (t, rem, nxt_arr) in enumerate(after):
        if rem > 0 and j + 1 < len(after):
            t2 = times[j + 1]
            if t2 - t >= 2 * MS - 1e-9 and nxt_arr is not None and t2 >= nxt_arr:
                strand.append((round(t, 6), rem))
    return strand


def residual_composition(sdus, pdus, t):
    """(queued SDUs, head partially sent) of the replayed queue just after the PDU time t (diagnostic only; the same
    byte arithmetic as replay(), which stays verbatim)"""
    q, i, k = [], 0, 0
    while k < len(pdus) and pdus[k][0] <= t + 1e-12:
        tt = pdus[k][0]
        while i < len(sdus) and sdus[i][0] <= tt:
            q.append([int(sdus[i][1]), 0])
            i += 1
        s, h = int(pdus[k][1]), q[0]
        h[1] += (h[0] if s == h[0] + 1 else s - 2) if h[1] == 0 else s - 4
        if h[1] >= h[0]:
            q.pop(0)
        k += 1
    return len(q), bool(q) and q[0][1] > 0


def tail_cut(sdus, pdus):
    """the #311 injection (see --mutate); returns (pdus, applied)"""
    done, _, _ = replay(sdus, pdus)
    for (a, size, t_last), (a2, size2, t2) in zip(done, done[1:]):
        one = [p for p in pdus if p[0] == t_last]
        if len(one) != 1 or one[0][1] != size + 1 or t2 - t_last < 2 * MS - 1e-9 or size < 8 or \
                not [p for p in pdus if p[0] == t2] == [(t2, size2 + 1)]:
            continue
        half = size // 2
        out = [p for p in pdus if p[0] not in (t_last, t2)]
        out += [(t_last, half + 2), (t2, size - half + 4), (t2, size2 + 1)]      # first segment; tail with the next SDU
        return sorted(out, key=lambda p: p[0]), True
    return pdus, False


def read_entities(path):
    """{nodeId: (sdus [(t, size)], pdus [(t, size)])} of every gNB DL DRB-1 RLC UM TX entity in the log"""
    ent = {}
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", errors="replace") as fh:
        for line in fh:
            p = line.rstrip("\n").split("|", 2)
            if len(p) < 3 or not p[0][:1].isdigit():
                continue
            m = ENTITY.search(p[1])
            if not m:
                continue
            node = int(m.group(1))
            a = ML.R_RLC_SDU.search(p[2])
            b = None if a else ML.R_RLC_PDU.search(p[2])
            if a or b:
                e = ent.setdefault(node, ([], []))
                (e[0] if a else e[1]).append((float(p[0]), int((a or b).group(1))))
    return ent


UE_PAR = re.compile(r"M2S72Bridge\.ue\[(\d+)\]\.cellularNic\.nrMac$")


def node_map(path, n_ue):
    """{k: MacNodeId} for k = 0 .. n_ue - 1 from an authoritative record (the run's .sca, or a fixture meta JSON with
    .sca provenance); EvalError if it cannot be established exactly"""
    raw = {}
    if path.endswith(".sca"):
        import m2s72_runs as R                       # accepted reader (Run72.node_id uses the same par lines)
        for (mod, par), v in R.pars(path).items():
            m = UE_PAR.fullmatch(mod)
            if m and par == "macNodeId":
                raw[int(m.group(1))] = v.strip()
    elif path.endswith(".json"):
        import json
        try:
            d = json.load(open(path))
        except ValueError as ex:
            raise EvalError(f"{path}: not JSON ({ex})")
        src = d.get("sources") if isinstance(d, dict) else None
        if not isinstance(d, dict) or not isinstance(d.get("node_ids"), dict) or not isinstance(src, dict) \
                or not src.get("sca") or not src.get("sca_sha256"):
            raise EvalError(f"{path}: not a node-id record with .sca provenance (node_ids, sources.sca, sources.sca_sha256)")
        for k, v in d["node_ids"].items():
            if not str(k).isdigit():
                raise EvalError(f"{path}: UE index {k!r} is not an integer")
            raw[int(k)] = str(v)
    else:
        raise EvalError(f"{path}: the node map must be the run's .sca or a .json node-id record")
    extra = sorted(k for k in raw if k >= n_ue)
    if extra:
        raise EvalError(f"{path}: node ids recorded for UE {extra} but numUe is {n_ue} (inconsistent mapping)")
    out = {}
    for k in range(n_ue):
        v = raw.get(k)
        if v is None or not re.fullmatch(r"\d+", v):
            raise EvalError(f"{path}: no integer NR MAC node id for ue[{k}] ({v!r}); the UE mapping cannot be established")
        out[k] = int(v)
    if len(set(out.values())) != n_ue:
        raise EvalError(f"{path}: duplicate NR MAC node ids {out}")
    return out


def ns1(path, n_ue, loaded=(), mutate=False, nodes_of=None):
    if any(not 0 <= k < n_ue for k in loaded):
        raise EvalError(f"loaded UEs {sorted(loaded)} outside 0..{n_ue - 1}")
    if nodes_of is None or sorted(nodes_of) != list(range(n_ue)):
        raise EvalError("no authoritative UE -> node map for every UE 0..numUe-1")
    ent = read_entities(path)
    stray = sorted(set(ent) - set(nodes_of.values()))
    if stray:
        raise EvalError(f"DL DRB-1 entities of nodes {stray} belong to no UE of the node map {nodes_of}")
    rows, bad, ne = [], 0, 0
    mutated = False
    for k in range(n_ue):
        gated = k not in loaded
        node = nodes_of[k]
        if node not in ent:
            rows.append(f"{'NOT EVALUATED' if gated else 'INFO'} | NS-1 UE {k} (node {node}{'' if gated else ', loaded'}) | "
                        f"no DL DRB-1 RLC TX activity in the log")
            ne += gated
            continue
        sdus, pdus = (sorted(x) for x in ent[node])
        if not pdus:
            rows.append(f"{'NOT EVALUATED' if gated else 'INFO'} | NS-1 UE {k} (node {node}) | {len(sdus)} SDUs, no PDU sent")
            ne += gated
            continue
        if mutate and gated and not mutated:
            pdus, mutated = tail_cut(sdus, pdus)
        try:
            done, left, after = replay(sdus, pdus)
        except ValueError as ex:
            raise EvalError(f"UE {k} (node {node}): {ex}")
        st = stranding(after)
        waits = [t_last - a for a, _, t_last in done]
        wmax = max(waits) if waits else 0.0
        comp = [residual_composition(sdus, pdus, t) for t, _ in st]
        partial = sum(1 for _, p in comp if p)
        st_text = (f"stranding events {len(st)}" + (f" {st[:3]}" if st else "")
                   + (f" (residuals: {len(st) - partial} whole-SDU backlog, {partial} partially sent head)" if st else ""))
        verdict = ("PASS" if not st else "FAIL") if gated else "INFO"
        rows.append(f"{verdict} | NS-1 UE {k} (node {node}{'' if gated else ', loaded: reported, not gated'}) | {st_text}; "
                    f"{len(sdus)} SDUs, {len(pdus)} PDUs, {len(done)} completed, {len(left)} left at the end; max gNB wait "
                    f"{wmax * 1e3:.3f} ms (reported, not a gate)")
        bad += bool(st) and gated
    return rows, bad, ne


def main(argv):
    a = argv[1:]
    mutate = "--mutate" in a
    a = [x for x in a if x != "--mutate"]
    if len(a) != 5 or a[0] != "ns1" or not a[3].isdigit() or int(a[3]) < 1 or \
            not re.fullmatch(r"none|\d+(,\d+)*", a[4]):
        print(__doc__)
        return 2
    n = int(a[3])
    loaded = set() if a[4] == "none" else {int(x) for x in a[4].split(",")}
    if any(not 0 <= k < n for k in loaded):
        print(f"EVALUATION ERROR EvalError: loaded UEs {sorted(loaded)} outside 0..{n - 1}")
        return 2
    try:
        nodes_of = node_map(a[2], n)            # refused before any verdict, NOT APPLICABLE included
    except (EvalError, OSError) as ex:
        print(f"EVALUATION ERROR {type(ex).__name__}: {ex}")
        return 2
    if len(loaded) >= n:
        print(f"NS-1 per-UE no-stranding: NOT APPLICABLE (every UE carries load: {sorted(loaded)}; Addendum 1 scope)")
        return 4
    try:
        rows, bad, ne = ns1(a[1], n, loaded, mutate, nodes_of)
    except (EvalError, OSError) as ex:
        print(f"EVALUATION ERROR {type(ex).__name__}: {ex}")
        return 2
    for r in rows:
        print(r)
    verdict = "FAIL" if bad else "NOT EVALUATED" if ne else "PASS"
    print(f"NS-1 per-UE no-stranding: {verdict}{' (mutated)' if mutate else ''}")
    return 1 if bad else 3 if ne else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
