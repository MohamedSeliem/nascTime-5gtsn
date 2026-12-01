# Example: gPTP across the 5G system, with and without transparent-clock correction, in both directions

```
listener (gPTP grandmaster) ── NW-TT ── UPF ── gNB ~~ 5G NR ~~ UE ── DS-TT ── talker (gPTP slave)
```

**Network:** `nasctime.simulations.m1.M1Bridge`. Both stations run INET's gPTP with ideal clocks, so any clock error at the slave comes from the bridge.

| Configuration | TTs | What happens |
|---|---|---|
| `NotTimeAware` (tested `S4`) | plain 802.1Q bridges | Sync / Follow_Up cross the 5G system unchanged and `correctionField` stays 0. The slave cannot tell the 5G transit from clock error. |
| `TimeAware` (tested `M2S5`) | time-aware | The NW-TT timestamps each Sync on ingress and carries the time in-band. The DS-TT adds the residence time through the 5G system to the Follow_Up's `correctionField` on egress. The TT ports terminate the peer-delay protocol. |

**Uplink.** The same network with the roles reversed: the talker (UE side) is the grandmaster and the listener (network side) the slave.

| Configuration | TTs | What happens |
|---|---|---|
| `UplinkNoCorrection` (`M2S5-passive`, roles reversed) | time-aware ports, Sync correction off | Sync / Follow_Up cross the 5G system uplink without correction. |
| `UplinkTimeAware` | DS-TT port: Sync ingress and peer-delay requester toward the grandmaster. NW-TT port: Sync egress. | The DS-TT timestamps each Sync on ingress. The NW-TT adds the uplink residence time to the Follow_Up on egress. |

These are configuration only, on the same TT modules (`TtPtpPort` roles).

## Run

```bash
examples/gptp-tc/run.sh
```

## What it shows

Output of the reference build, 3 s, slave clock minus grandmaster clock from t = 0.5 s:

| | Largest slave clock error | Syncs corrected by the DS-TT |
|---|---|---|
| `NotTimeAware` | **4261 µs** | none |
| `TimeAware` | **0.000 µs** | 23 of 23; residence median 5.0 ms (for example 5000.576 µs, giving `correctionField` 5000.626 µs) |
| `UplinkNoCorrection` | **46004 µs** | none |
| `UplinkTimeAware` | **0.000 µs** | 23 of 23 timestamped at the DS-TT and corrected at the NW-TT; uplink residence median 20 ms, max 33 ms |

- **Without correction**, the slave's clock is off by the variable, asymmetric 5G transit: milliseconds. Uplink is worse, because the uplink transit includes the scheduling-request / grant cycle.
- **With correction**, the 5G system behaves as a transparent clock, and the slave follows the grandmaster exactly. With ideal clocks the remaining error is 0. With drifting clocks it stays below a microsecond (see `multi-ue`).
- **Uplink with correction**, the network-side slave follows the UE-side grandmaster exactly, although the uplink residence varies between Syncs.
