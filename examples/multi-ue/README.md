# Example: several UEs and TSN endpoints behind one 5G-TSN bridge, and UE-to-UE synchronisation

```
                                            ┌─ UE[0] ── DS-TT[0] ── talker[0]
listener ── NW-TT ── UPF ── gNB ~~ 5G NR ~~─┼─ UE[1] ── DS-TT[1] ── talker[1]
                                            ├─ UE[2] ── DS-TT[2] ── talker[2]
                                            └─ UE[3] ── DS-TT[3] ── talker[3]
```

**Network:** `nasctime.simulations.m2.M2S72Bridge`, `numUe = 4`, one gNB.

**Configuration** (`MultiUe`, tested `M2S72-B-q0-Ca-n4`):
- **Traffic:** every `talker[k]` sends a PCP 5 and a PCP 0 flow to the listener every 20 ms, and the listener sends two flows to every `talker[k]`.
- **gPTP:** the listener is the grandmaster and every `talker[k]` is a slave behind its own DS-TT.
- **Clocks:** the grandmaster runs at +100 ppm and the slaves at −100 ppm, so each slave must track a drifting master.

## Run

```bash
examples/multi-ue/run.sh
```

## What it shows

Output of the reference build, 2 s:

| UE | Downlink received | Uplink sent | Syncs corrected by its DS-TT | Largest endpoint clock error vs the grandmaster (t ≥ 0.5 s) |
|---|---|---|---|---|
| 0–3 (each) | 170 (of 171 sent; 1 in flight) | 191 | 15 | 0.413 µs |

The listener receives 755 uplink packets; the rest are still in flight when the run stops.

Every UE carries traffic in both directions through its own DS-TT. Each DS-TT corrects the Syncs to its endpoint, and every endpoint stays within half a microsecond of the drifting grandmaster.

## UE-to-UE synchronisation (`UeToUe`)

The same network with `numUe = 2` (tested `M2S72-B-q0-Ca-n2`), the same traffic and drifting clocks, and the grandmaster moved to the UE side:

| Station | gPTP role | TT port role |
|---|---|---|
| `talker[0]`, behind DS-TT 0 | grandmaster | DS-TT 0: Sync ingress, peer-delay requester toward the grandmaster |
| `talker[1]`, behind DS-TT 1 | slave | DS-TT 1: Sync egress |
| `listener`, behind the NW-TT | slave | NW-TT: Sync egress |

The Sync reaches the other UE through the UPF's Ethernet session bridge, which forwards between the two PDU sessions, and reaches the listener through N6. This is configuration only.

Output of the reference build, 2 s:

| Slave | Syncs corrected (residence median) | Largest clock error, t ≥ 0.5 s | After convergence, t ≥ 1.5 s |
|---|---|---|---|
| `talker[1]` (DS-TT 1) | 15 of 15 (24.9 ms) | 4.4 µs | **0.001 µs** |
| `listener` (NW-TT) | 15 of 15 (19.9 ms) | 3.9 µs | **0.002 µs** |

The microsecond error before convergence is the slaves' clock servo settling on the drifting grandmaster; once settled, both slaves track it to within a few nanoseconds.
