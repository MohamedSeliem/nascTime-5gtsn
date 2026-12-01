# Example: gPTP across the 5G system, with and without transparent-clock correction

```
listener (gPTP grandmaster) ── NW-TT ── UPF ── gNB ~~ 5G NR ~~ UE ── DS-TT ── talker (gPTP slave)
```

**Network:** `nasctime.simulations.m1.M1Bridge`. Both stations run INET's gPTP with ideal clocks, so any clock error at the slave comes from the bridge.

| Configuration | TTs | What happens |
|---|---|---|
| `NotTimeAware` (tested `S4`) | plain 802.1Q bridges | Sync / Follow_Up cross the 5G system unchanged and `correctionField` stays 0. The slave cannot tell the 5G transit from clock error. |
| `TimeAware` (tested `M2S5`) | time-aware | The NW-TT timestamps each Sync on ingress and carries the time in-band. The DS-TT adds the residence time through the 5G system to the Follow_Up's `correctionField` on egress. The TT ports terminate the peer-delay protocol. |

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

- **Without correction**, the slave's clock is off by the variable, asymmetric 5G transit: milliseconds.
- **With correction**, the 5G system behaves as a transparent clock, and the slave follows the grandmaster exactly. With ideal clocks the remaining error is 0. With drifting clocks it stays below a microsecond (see `multi-ue`).
