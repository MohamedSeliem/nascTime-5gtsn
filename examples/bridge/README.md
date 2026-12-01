# Example: Ethernet through the 5G-TSN bridge, with differentiated QoS

```
talker ── DS-TT ── UE ~~ 5G NR ~~ gNB ── UPF ── NW-TT ── listener
```

**Network:** `nasctime.simulations.m1.M1Bridge`.

**The bridge.** The UE and the UPF are Ethernet bridges joined by an Ethernet PDU session; this is native Simu5G 1.8.1. DS-TT and NW-TT are nascTime's translators. Their timestamp layers carry each frame's bridge-ingress time in-band, so the egress TT logs every frame's **5G bridge transit time**.

**QoS mapping** (the `BridgeQos` section of `omnetpp.ini`):

| Frames | QoS flow | DRB |
|---|---|---|
| VLAN PCP 5 | QFI 5 | DRB 2 (logical channel group 1, RLC UM) |
| everything else (here PCP 0) | default | DRB 1 (LCG 3) |

The rules apply in both directions (`ulQfiRules` / `dlQfiRules`).

**Traffic:** talker and listener each send a PCP 5 and a PCP 0 flow (100 B every 20 ms). `BridgeLoaded` adds a saturating PCP 0 background flow in both directions (1400 B every 0.25 ms) and uses 16 HARQ processes.

## Run

```bash
examples/bridge/run.sh
```

## What it shows

Per-class 5G bridge transit times over 2 s (median / p95 / max). Output of the reference build:

| | Downlink PCP 5 | Downlink PCP 0 | Uplink PCP 5 | Uplink PCP 0 |
|---|---|---|---|---|
| `BridgeIdle` | 5.0 / 5.0 / 6.0 ms | 5.0 / 5.0 / 5.0 ms | 11.0 / 20.0 / 20.0 ms | 18.0 / 47.0 / 47.0 ms |
| `BridgeLoaded` | 5.0 / 9.0 / 12.0 ms | 4.8 / 5.5 / 6.0 ms | **5.1 / 18.0 / 21.0 ms** | **96.0 / 110.5 / 113.3 ms** |

- **Uplink under load:** PCP 5 keeps its own DRB and stays at a few milliseconds. PCP 0 shares the default DRB with the background flow and queues for about 100 ms. This is the QoS differentiation the example checks.
- **Uplink scheduling:** uplink transit is longer and more variable than downlink because of Simu5G's buffer-status / grant cycle.
- **Downlink:** this configuration does not separate the classes in the downlink.
- **Delivery:** both classes cross the bridge in both directions. The application sinks receive every packet except those still in flight when the run stops.

Built from the tested configurations `M2S5` and `M2S5-load-harq16` (`simulations/m2/omnetpp.ini`). Their outputs are identical to this example's.
