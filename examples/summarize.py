#!/usr/bin/env python3
"""Summaries of the nascTime 2.0 examples: what each run actually did, read from its own outputs (scalars, vectors
and the TT logs). Used by examples/*/run.sh and by bin/nasctime-smoke.

    python3 examples/summarize.py <bridge|gptp-tc|multi-ue|tas|frer> <results dir>

Prints a short report and a list of expectation checks; exit 0 when every check holds, 1 otherwise.
The checks describe what the example is meant to show. They are engineering checks of a working build, not a
scientific validation.
"""
import csv
import glob
import os
import statistics
import struct
import sys
from collections import defaultdict


# ------------------------------------------------------------------------------------------------- readers -----
def run_dir(res, cfg):
    return os.path.join(res, cfg)


def scalars(res, cfg):
    s = {}
    for p in glob.glob(os.path.join(glob.escape(run_dir(res, cfg)), cfg, "*.sca")):
        for line in open(p):
            w = line.split()
            if len(w) == 4 and w[0] == "scalar":
                try:
                    s[(w[1].split(".", 1)[1], w[2])] = float(w[3])
                except (ValueError, IndexError):
                    pass
    return s


def vectors(res, cfg, want):
    """{(module, name): [(t, value)]} for the vectors whose 'module name' matches want(module, name)"""
    out, ids = defaultdict(list), {}
    for p in glob.glob(os.path.join(glob.escape(run_dir(res, cfg)), cfg, "*.vec")):
        for line in open(p):
            if line.startswith("vector "):
                w = line.split()
                mod = w[2].split(".", 1)[1]
                if want(mod, w[3]):
                    ids[w[1]] = (mod, w[3])
            elif line[:1].isdigit():
                w = line.split("\t")
                if w[0] in ids:
                    out[ids[w[0]]].append((float(w[2]), float(w[3])))
    return out


def tt_log(res, cfg, module_file):
    p = os.path.join(run_dir(res, cfg), "m2log", f"{cfg}-0", module_file)
    return list(csv.DictReader(open(p))) if os.path.isfile(p) else []


def stats_ms(xs):
    if not xs:
        return "n=0"
    xs = sorted(xs)
    return (f"n={len(xs):5d}  median {statistics.median(xs):8.3f} ms  p95 {xs[int(0.95 * (len(xs) - 1))]:8.3f} ms  "
            f"max {xs[-1]:8.3f} ms")


def residence_by_pcp(rows):
    by = defaultdict(list)
    for r in rows:
        if r.get("residence") and r.get("pcp") not in (None, "", "-1"):
            by[int(r["pcp"])].append(float(r["residence"]) * 1e3)
    return by


def corrections(rows):
    c = [r for r in rows if r.get("event") == "corrected"]
    return c, [int(r["Res"]) / 1e9 for r in c if r.get("Res")]          # Res in ps -> ms


def clock_offsets_us(res, cfg, slave, gm, t_from=0.5):
    """slave clock - GM clock (us) at the common sample times after t_from (both clocks record timeChanged);
    module paths below the network, e.g. 'talker.clock'"""
    v = vectors(res, cfg, lambda m, n: n == "timeChanged:vector" and m in (slave, gm))
    s, g = v.get((slave, "timeChanged:vector"), []), dict(v.get((gm, "timeChanged:vector"), []))
    if len(g) <= 2:                                        # an ideal GM clock records no samples: GM time = sim time
        return [(val - t) * 1e6 for t, val in s if t >= t_from]
    return [(val - g[t]) * 1e6 for t, val in s if t >= t_from and t in g]


def pcapng_frames(path):
    """[(interface name, time s, vlan or None, R-TAG sequence number or None)] of every Ethernet frame in a pcapng
    file (INET's PcapRecorder, one interface description per recorded port)"""
    frames, ifs = [], []
    if not os.path.isfile(path):
        return frames
    data = open(path, "rb").read()
    o = 0
    while o + 12 <= len(data):
        btype, blen = struct.unpack_from("<II", data, o)
        body = data[o + 8:o + blen - 4]
        if btype == 1:                                     # interface description: if_name (2), if_tsresol (9)
            name, res, q = "", 1e-6, 8
            while q + 4 <= len(body):
                code, ln = struct.unpack_from("<HH", body, q)
                if code == 0:
                    break
                v = body[q + 4:q + 4 + ln]
                if code == 2:
                    name = v.decode(errors="replace").rstrip("\0")
                elif code == 9:
                    res = 10.0 ** -(v[0] & 0x7f) if not v[0] & 0x80 else 2.0 ** -(v[0] & 0x7f)
                q += 4 + (ln + 3) // 4 * 4
            ifs.append((name, res))
        elif btype == 6:                                   # enhanced packet
            ifid, hi, lo, cap = struct.unpack_from("<IIII", body, 0)
            f = body[20:20 + cap]
            vlan = seq = None
            e, x = struct.unpack_from(">H", f, 12)[0], 14
            if e == 0x8100:
                vlan, e = struct.unpack_from(">H", f, x)[0] & 0x0fff, struct.unpack_from(">H", f, x + 2)[0]
                x += 4
            if e == 0xF1C1:                                # IEEE 802.1CB R-TAG: reserved (2), sequence number (2)
                seq = struct.unpack_from(">H", f, x + 2)[0]
            name, res = ifs[ifid]
            frames.append((name, ((hi << 32) | lo) * res, vlan, seq))
        o += blen
    return frames


# ------------------------------------------------------------------------------------------------ examples -----
def bridge(res):
    """M1Bridge with time-aware TTs: PCP 5 -> QFI 5 -> DRB 2 (LCG 1), PCP 0 -> default DRB 1; idle and loaded"""
    checks, rep = [], []
    med = {}
    for cfg in ("BridgeIdle", "BridgeLoaded"):
        s = scalars(res, cfg)
        rep.append(f"[{cfg}]")
        for d, f in (("downlink (listener -> UE side)", "M1Bridge.dsTt.eth[1].measurementLayer.egress.port.csv"),
                     ("uplink   (UE side -> listener)", "M1Bridge.nwTt.eth[1].measurementLayer.egress.port.csv")):
            by = residence_by_pcp(tt_log(res, cfg, f))
            rep.append(f"  5G bridge transit, {d}:")
            for pcp in sorted(by):
                rep.append(f"    PCP {pcp} ({'DRB 2' if pcp == 5 else 'default DRB 1'}): {stats_ms(by[pcp])}")
                med[(cfg, d[:2], pcp)] = statistics.median(by[pcp])
        rep.append(f"  application packets received: talker {int(s.get(('talker.app[2].io', 'packetReceived:count'), 0))}, "
                   f"listener {int(s.get(('listener.app[2].io', 'packetReceived:count'), 0))}")
        checks.append((f"{cfg}: both classes cross the bridge in both directions",
                       all((cfg, d, p) in med for d in ("do", "up") for p in (0, 5))))
    checks.append(("BridgeLoaded: uplink PCP 5 (own DRB) is faster than PCP 0 (shares the default DRB with the load)",
                   med.get(("BridgeLoaded", "up", 5), 1e9) < med.get(("BridgeLoaded", "up", 0), -1)))
    return rep, checks


def gptp_tc(res):
    """gPTP across the 5G system: without (NotTimeAware) and with (TimeAware) the time-aware TTs"""
    checks, rep = [], []
    for cfg in ("NotTimeAware", "TimeAware"):
        off = clock_offsets_us(res, cfg, "talker.clock", "listener.clock")
        rep.append(f"[{cfg}]")
        if off:
            rep.append(f"  slave (talker) clock - grandmaster (listener) clock, t >= 0.5 s: "
                       f"{len(off)} samples, max |offset| {max(abs(x) for x in off):.3f} us, last {off[-1]:.3f} us")
        c, res_ms = corrections(tt_log(res, cfg, "M1Bridge.dsTt.eth[1].trafficConditionerLayer.syncOut.sync.csv"))
        pd = [r for r in tt_log(res, cfg, "M1Bridge.nwTt.eth[1].trafficConditionerLayer.engine.pdelay.csv")
              if r.get("event") == "measure"]
        if c:
            rep.append(f"  DS-TT: {len(c)} Syncs corrected; residence through the 5G system {stats_ms(res_ms)}")
            rep.append(f"         first Sync: residence {int(c[0]['Res']) / 1e6:.3f} us, correctionField out "
                       f"{int(c[0]['cfOut']) / 1e6:.3f} us")
        else:
            rep.append("  DS-TT: no correction (the TTs are plain bridges; correctionField stays 0)")
        if pd:
            rep.append(f"  NW-TT: {len(pd)} peer-delay measurements on its 5G-side port")
        if cfg == "TimeAware":
            checks.append(("TimeAware: the DS-TT corrects every Sync (residence > 0)", len(c) >= 5 and all(x > 0 for x in res_ms)))
            checks.append(("TimeAware: slave within 1 us of the grandmaster", bool(off) and max(abs(x) for x in off) < 1.0))
        else:
            checks.append(("NotTimeAware: no correction, slave offset reflects the 5G path (> 100 us)",
                           not c and bool(off) and max(abs(x) for x in off) > 100.0))
    for cfg in ("UplinkNoCorrection", "UplinkTimeAware"):        # grandmaster talker (UE side), slave listener
        off = clock_offsets_us(res, cfg, "listener.clock", "talker.clock")
        rep.append(f"[{cfg}] uplink: grandmaster talker (behind the DS-TT), slave listener (behind the NW-TT)")
        if off:
            rep.append(f"  slave (listener) clock - grandmaster (talker) clock, t >= 0.5 s: "
                       f"{len(off)} samples, max |offset| {max(abs(x) for x in off):.3f} us, last {off[-1]:.3f} us")
        ing = [r for r in tt_log(res, cfg, "M1Bridge.dsTt.eth[1].trafficConditionerLayer.syncIn.sync.csv")
               if r.get("event") == "corrected"]
        c, res_ms = corrections(tt_log(res, cfg, "M1Bridge.nwTt.eth[1].trafficConditionerLayer.syncOut.sync.csv"))
        if c:
            rep.append(f"  DS-TT: {len(ing)} Syncs timestamped on ingress (Follow_Up + link delay to the grandmaster)")
            rep.append(f"  NW-TT: {len(c)} Syncs corrected; uplink residence through the 5G system {stats_ms(res_ms)}")
        else:
            rep.append("  TTs: no Sync correction (correctionField carries no 5G residence)")
        if cfg == "UplinkTimeAware":
            checks.append(("UplinkTimeAware: Syncs timestamped at the DS-TT and corrected at the NW-TT (residence > 0)",
                           len(c) >= 5 and len(ing) >= len(c) and all(x > 0 for x in res_ms)))
            checks.append(("UplinkTimeAware: network-side slave within 1 us of the UE-side grandmaster",
                           bool(off) and max(abs(x) for x in off) < 1.0))
        else:
            checks.append(("UplinkNoCorrection: no correction, slave offset reflects the uplink 5G path (> 100 us)",
                           not c and bool(off) and max(abs(x) for x in off) > 100.0))
    return rep, checks


def multi_ue(res):
    rep, checks = multi_ue_base(res)
    r2, c2 = ue_to_ue(res)
    return rep + r2, checks + c2


def ue_to_ue(res, cfg="UeToUe", converged=1.5):
    """M2S72Bridge N = 2: grandmaster talker[0] behind DS-TT 0; slaves talker[1] (DS-TT 1) and listener (NW-TT)"""
    rep, checks = [f"[{cfg}] grandmaster talker[0] behind DS-TT 0; slaves talker[1] behind DS-TT 1 and listener behind the NW-TT"], []
    ing = [r for r in tt_log(res, cfg, "M2S72Bridge.dsTt[0].eth[1].trafficConditionerLayer.syncIn.sync.csv")
           if r.get("event") == "corrected"]
    rep.append(f"  DS-TT 0: {len(ing)} Syncs timestamped on ingress")
    for who, tt, f in (("talker[1]", "DS-TT 1", "M2S72Bridge.dsTt[1].eth[1].trafficConditionerLayer.syncOut.sync.csv"),
                       ("listener", "NW-TT", "M2S72Bridge.nwTt.eth[1].trafficConditionerLayer.syncOut.sync.csv")):
        c, res_ms = corrections(tt_log(res, cfg, f))
        off_all = clock_offsets_us(res, cfg, f"{who}.clock", "talker[0].clock", t_from=0.5)
        off = clock_offsets_us(res, cfg, f"{who}.clock", "talker[0].clock", t_from=converged)
        rep.append(f"  {tt}: {len(c)} Syncs corrected; residence {stats_ms(res_ms)}")
        rep.append(f"  {who} clock - grandmaster clock: max |offset| t >= 0.5 s "
                   + (f"{max(abs(x) for x in off_all):.3f} us" if off_all else "-") + f"; t >= {converged} s (converged) "
                   + (f"{max(abs(x) for x in off):.3f} us" if off else "-"))
        checks.append((f"{cfg}: {tt} corrects every Sync from DS-TT 0 (residence > 0)",
                       len(c) >= 5 and len(ing) >= len(c) and all(x > 0 for x in res_ms)))
        checks.append((f"{cfg}: {who} within 1 us of the grandmaster after convergence (t >= {converged} s)",
                       bool(off) and max(abs(x) for x in off) < 1.0))
    return rep, checks


def multi_ue_base(res, cfg="MultiUe"):
    """M2S72Bridge, N UEs / DS-TTs / TSN endpoints, base flows both ways, gPTP to every endpoint"""
    s = scalars(res, cfg)
    n = 0
    while ("talker[%d].app[2].io" % n, "packetReceived:count") in s:
        n += 1
    rep, checks = [f"[{cfg}] {n} UEs, each with a DS-TT and a TSN endpoint (talker[k]); one TSN endpoint behind the NW-TT (listener)"], []
    for k in range(n):
        ul_sent = int(sum(s.get((f"talker[{k}].app[{a}].io", "packetSent:count"), 0) for a in (0, 1)))
        dl_rx = int(s.get((f"talker[{k}].app[2].io", "packetReceived:count"), 0))
        c, res_ms = corrections(tt_log(res, cfg, f"M2S72Bridge.dsTt[{k}].eth[1].trafficConditionerLayer.syncOut.sync.csv"))
        off = clock_offsets_us(res, cfg, f"talker[{k}].clock", "listener.clock")
        rep.append(f"  UE {k}: downlink received {dl_rx}; uplink sent {ul_sent}")
        rep.append(f"        DS-TT {k}: {len(c)} Syncs corrected; endpoint clock - GM clock (t >= 0.5 s): "
                   + (f"max |offset| {max(abs(x) for x in off):.3f} us" if off else "no samples"))
        checks.append((f"UE {k}: traffic both ways and its DS-TT corrects Syncs", dl_rx > 0 and ul_sent > 0 and len(c) > 0))
    ul_rx = int(s.get(("listener.app[2].io", "packetReceived:count"), 0))
    rep.append(f"  listener (behind the NW-TT): uplink received {ul_rx}")
    checks.append(("at least 2 UEs, and the listener receives uplink traffic", n >= 2 and ul_rx > 0))
    return rep, checks


def tas(res):
    """M2S72Bridge N = 2, IEEE 802.1Qbv at the TT ports (schedule from the TSN AF compiler); gates open vs scheduled"""
    rep, checks = [], []
    windows = {1: (5.0, 10.0), 5: (0.0, 2.0)}               # DS-TT TSN-side port, 10 ms cycle (TC1 = PCP 0, TC5 = PCP 5)
    eps = 0.01                                               # ms: TT clock offset of the DS-TT gate clock

    def inside(ph, w):
        return w[0] - eps <= ph < w[1] + eps or (w[0] == 0.0 and ph > 10.0 - eps)
    for cfg in ("TasOpen", "TasGated"):
        v = vectors(res, cfg, lambda m, n: n == "queueingTime:vector" and m.startswith("dsTt[0].eth[1].macLayer.queue.queue["))
        g = vectors(res, cfg, lambda m, n: n == "gateState:vector")
        s = scalars(res, cfg)
        rep.append(f"[{cfg}]")
        for tc in (5, 1):
            xs = v.get((f"dsTt[0].eth[1].macLayer.queue.queue[{tc}]", "queueingTime:vector"), [])
            ph = [(t % 0.010) * 1e3 for t, _ in xs]
            bins = [0] * 10
            for p in ph:                       # 10 us rounding: the gate clock (TT time) is a few us off simulation time
                bins[int(round(p, 2)) % 10] += 1
            n_in = sum(inside(p, windows[tc]) for p in ph)
            rep.append(f"  DS-TT 0, TSN-side port, traffic class {tc} (PCP {5 if tc == 5 else 0}): {len(ph)} frames; "
                       f"leaving inside the scheduled window {windows[tc][0]:.0f}-{windows[tc][1]:.0f} ms: {n_in}")
            rep.append(f"    frames per 1 ms slot of the 10 ms cycle (slot 0 = 0-1 ms): {bins}")
            if cfg == "TasGated":
                checks.append((f"TasGated: every TC{tc} frame leaves inside its gate window", ph and n_in == len(ph)))
            else:
                checks.append((f"TasOpen: TC{tc} frames also leave outside that window (no schedule)", ph and n_in < len(ph)))
        changes = sum(len(x) for (m, _), x in g.items() if m.startswith(("nwTt", "dsTt")))
        rep.append(f"  gate state changes recorded at the TTs: {changes}")
        rx = [int(s.get((f"talker[{k}].app[2].io", "packetReceived:count"), 0)) for k in (0, 1)]
        rep.append(f"  downlink packets received by the two UE-side endpoints: {rx}")
        checks.append((f"{cfg}: traffic reaches both UE-side endpoints", all(x > 0 for x in rx)))
    return rep, checks


def frer(res):
    """FrerBridge: IEEE 802.1CB FRER over path A (upf, gnb1, UE 0, DS-TT 0, VLAN 1) and path B (upf2, gnb2, UE 1,
    DS-TT 1, VLAN 2). Downlink: the NW-TT numbers and replicates, the external TSN switch sw eliminates. Uplink: sw
    numbers and replicates, the NW-TT eliminates. Each DS-TT forwards its member stream unchanged.
    Evidence: the per-port captures (pcapng) of both DS-TTs, the switch and (uplink) the NW-TT, and the counters."""
    rep, checks = frer_direction(res, "")
    r2, c2 = frer_direction(res, "Uplink")
    return rep + r2, checks + c2


def frer_direction(res, prefix):
    up = prefix == "Uplink"
    sender, receiver = ("talker", "listener") if up else ("listener", "talker")
    elim = "nwTt" if up else "sw"                            # eliminating node: member A on eth0, B on eth1, out eth2
    ds_in, ds_out = ("eth1", "eth0") if up else ("eth0", "eth1")     # DS-TT k: from the switch / from its UE
    dirname = "uplink" if up else "downlink"
    rep, checks = [], []
    outage = (0.41, 0.70)                    # path B is cut 0.4-0.7 s; frames already past the cut arrive within ~10 ms
    in_outage = {}
    names = [prefix + n for n in ("FrerTwoPaths", "FrerPathFailure", "FrerOff")]
    for cfg in names:
        s = scalars(res, cfg)
        pc = lambda n: pcapng_frames(os.path.join(run_dir(res, cfg), "pcap", n + ".pcapng"))  # noqa: E731
        el, sw, dt = pc(elim), pc("sw"), (pc("dsTt0"), pc("dsTt1"))
        port = lambda fr, p: [f for f in fr if f[0] == p]  # noqa: E731
        sent = int(s.get((f"{sender}.app[0].io", "packetSent:count"), 0))
        rx = int(s.get((f"{receiver}.app[0].io", "packetReceived:count"), 0))
        dup = int(s.get((f"{elim}.bridging.streamRelay.merger", "droppedPackets:count"), 0))
        rep.append(f"[{cfg}] {dirname}: {sender} sent {sent}, {receiver} received {rx}")
        if up:
            for p, path in (("eth0", "A, to DS-TT 0"), ("eth1", "B, to DS-TT 1")):
                f_ = port(sw, p)
                rep.append(f"  switch {p} (replicated, path {path}): {len(f_)} frames, VLANs "
                           f"{sorted({f[2] for f in f_}, key=str)}, R-TAG on {sum(f[3] is not None for f in f_)}")
        dsok = True
        for k, path in ((0, "A: upf, gnb1, UE 0"), (1, "B: upf2, gnb2, UE 1")):
            i_, o_ = port(dt[k], ds_in), port(dt[k], ds_out)
            same = [(f[2], f[3]) for f in i_] == [(f[2], f[3]) for f in o_]
            dsok = dsok and same
            rep.append(f"  DS-TT {k} (path {path}): {'from the switch' if up else 'from UE'} {len(i_)} frames, "
                       f"{'to UE' if up else 'to the switch'} {len(o_)} frames; {'identical VLANs and R-TAGs' if same else 'NOT identical'}")
        lbl = "NW-TT" if up else "switch"
        for p, path in (("eth0", "A, from upf" if up else "A, from DS-TT 0"), ("eth1", "B, from upf2" if up else "B, from DS-TT 1")):
            f_ = port(el, p)
            sq = [f[3] for f in f_ if f[3] is not None]
            rep.append(f"  {lbl} {p} (path {path}): {len(f_)} frames, VLANs {sorted({f[2] for f in f_}, key=str)}, R-TAG on "
                       f"{len(sq)}, sequence numbers " + (f"{min(sq)}..{max(sq)} ({len(set(sq))} distinct)" if sq else "-"))
        seqs = {f[3] for p in ("eth0", "eth1") for f in port(el, p) if f[3] is not None}
        out = port(el, "eth2")
        n_in = sum(outage[0] <= f[1] < outage[1] for f in out)
        in_outage[cfg] = n_in
        rep.append(f"  {lbl} eth2 (to the {receiver}): {len(out)} frames, VLANs {sorted({f[2] for f in out}, key=str)}, "
                   f"R-TAG on {sum(f[3] is not None for f in out)}; delivered during the path B outage: {n_in}")
        ga, gb = ("upf", "upf2") if up else ("gnb1", "gnb2")      # GTP-U receivers of path A / B
        rep.append(f"  {lbl} eliminated {dup} duplicates; GTP-U packets per path: {ga} "
                   f"{int(s.get((ga + '.udp', 'packetReceived:count'), 0))}, {gb} {int(s.get((gb + '.udp', 'packetReceived:count'), 0))}")
        if cfg.endswith("FrerOff"):
            b = port(el, "eth1")
            checks.append((f"{cfg}: no replication (no R-TAG), path B only (nothing on path A)",
                           not port(el, "eth0") and not dt[0] and b and all(f[3] is None and f[2] == 42 for f in b)))
            continue
        a, b = ([f[3] for f in port(el, p)] for p in ("eth0", "eth1"))
        checks.append((f"{cfg}: each DS-TT forwards its member stream unchanged (same frames, VLAN and R-TAG in and out)",
                       dsok and all(dt)))
        checks.append((f"{cfg}: each path carries only its member stream, R-tagged (A: VLAN 1, B: VLAN 2; no flooding)",
                       a and b and {f[2] for f in port(el, "eth0")} == {1} and {f[2] for f in port(el, "eth1")} == {2}
                       and None not in a and None not in b))
        checks.append((f"{cfg}: sequence numbers are consecutive from 0 on path A", a == list(range(len(a)))))
        checks.append((f"{cfg}: the {lbl} delivers one frame per sequence number, VLAN 42 without R-TAG; the rest eliminated",
                       len(out) == len(seqs) == rx and dup == len(a) + len(b) - len(seqs)
                       and all(f[2] == 42 and f[3] is None for f in out)))
        checks.append((f"{cfg}: the {receiver} receives every frame sent (the last one, sent at the end, may be in flight)",
                       rx >= sent - 1))
        if cfg.endswith("FrerPathFailure"):
            checks.append((f"{cfg}: path B is silent during its outage",
                           not any(outage[0] <= f[1] < outage[1] for f in port(el, "eth1"))))
    t, f, o = names
    checks.append((f"{f} delivers through the outage as {t} does; {o} delivers nothing then",
                   in_outage[t] > 0 and in_outage[f] == in_outage[t] and in_outage[o] == 0))
    return rep, checks


EXAMPLES = {"bridge": bridge, "gptp-tc": gptp_tc, "multi-ue": multi_ue, "tas": tas, "frer": frer}


def main(argv):
    if len(argv) != 2 or argv[0] not in EXAMPLES:
        print(__doc__)
        return 2
    rep, checks = EXAMPLES[argv[0]](argv[1])
    print("\n".join(rep))
    print()
    for what, ok in checks:
        print(f"  {'OK  ' if ok else 'FAIL'} {what}")
    bad = sum(1 for _, ok in checks if not ok)
    print(f"{argv[0]}: {'as expected' if not bad else f'{bad} expectation(s) not met'}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
