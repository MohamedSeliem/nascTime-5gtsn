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

    m2s72_strand.py ns1 <run log .log.gz> <numUe> <loaded UEs: comma-separated | none> [--mutate]

UE mapping: UE k = the k-th DL DRB-1 TX entity in ascending MacNodeId (Simu5G assigns UE ids in module order; checked
on the 1.8.1 fixture). An expected UE without such an entity is NOT EVALUATED for that UE (no traffic seen), never a
PASS of the row.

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


def ns1(path, n_ue, loaded=(), mutate=False):
    if any(not 0 <= k < n_ue for k in loaded):
        raise EvalError(f"loaded UEs {sorted(loaded)} outside 0..{n_ue - 1}")
    ent = read_entities(path)
    nodes = sorted(ent)
    if len(nodes) > n_ue:
        raise EvalError(f"{len(nodes)} DL DRB-1 entities {nodes} for numUe {n_ue}")
    rows, bad, ne = [], 0, 0
    mutated = False
    for k in range(n_ue):
        gated = k not in loaded
        if k >= len(nodes):
            rows.append(f"{'NOT EVALUATED' if gated else 'INFO'} | NS-1 UE {k} | no DL DRB-1 RLC TX entity in the log")
            ne += gated
            continue
        sdus, pdus = (sorted(x) for x in ent[nodes[k]])
        if not pdus:
            rows.append(f"{'NOT EVALUATED' if gated else 'INFO'} | NS-1 UE {k} (node {nodes[k]}) | {len(sdus)} SDUs, no PDU sent")
            ne += gated
            continue
        if mutate and gated and not mutated:
            pdus, mutated = tail_cut(sdus, pdus)
        try:
            done, left, after = replay(sdus, pdus)
        except ValueError as ex:
            raise EvalError(f"UE {k} (node {nodes[k]}): {ex}")
        st = stranding(after)
        waits = [t_last - a for a, _, t_last in done]
        wmax = max(waits) if waits else 0.0
        comp = [residual_composition(sdus, pdus, t) for t, _ in st]
        partial = sum(1 for _, p in comp if p)
        st_text = (f"stranding events {len(st)}" + (f" {st[:3]}" if st else "")
                   + (f" (residuals: {len(st) - partial} whole-SDU backlog, {partial} partially sent head)" if st else ""))
        verdict = ("PASS" if not st else "FAIL") if gated else "INFO"
        rows.append(f"{verdict} | NS-1 UE {k} (node {nodes[k]}{'' if gated else ', loaded: reported, not gated'}) | {st_text}; "
                    f"{len(sdus)} SDUs, {len(pdus)} PDUs, {len(done)} completed, {len(left)} left at the end; max gNB wait "
                    f"{wmax * 1e3:.3f} ms (reported, not a gate)")
        bad += bool(st) and gated
    return rows, bad, ne


def main(argv):
    a = argv[1:]
    mutate = "--mutate" in a
    a = [x for x in a if x != "--mutate"]
    if len(a) != 4 or a[0] != "ns1" or not a[2].isdigit() or int(a[2]) < 1 or \
            not re.fullmatch(r"none|\d+(,\d+)*", a[3]):
        print(__doc__)
        return 2
    loaded = set() if a[3] == "none" else {int(x) for x in a[3].split(",")}
    if any(not 0 <= k < int(a[2]) for k in loaded):
        print(f"EVALUATION ERROR EvalError: loaded UEs {sorted(loaded)} outside 0..{int(a[2]) - 1}")
        return 2
    if len(loaded) >= int(a[2]):
        print(f"NS-1 per-UE no-stranding: NOT APPLICABLE (every UE carries load: {sorted(loaded)}; Addendum 1 scope)")
        return 4
    try:
        rows, bad, ne = ns1(a[1], int(a[2]), loaded, mutate)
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
