# Example: IEEE 802.1CB FRER over two disjoint 5G paths, downlink and uplink

```
                 +-- eth0 -- upf  -- gnb1 ~~ ue[0] -- DS-TT[0] -- eth0 --+
listener -- NW-TT                                                        sw -- talker
                 +-- eth1 -- upf2 -- gnb2 ~~ ue[1] -- DS-TT[1] -- eth1 --+
```

**Network:** `nasctime.simulations.frer.FrerBridge` (`simulations/frer/FrerBridge.ned`). The setup is:
- unmodified Simu5G 1.8.1, with the TTs being nascTime's `PassThroughTt`;
- each UE has its own Ethernet PDU session, anchored at the gateway UPF of its gNB, and its own DS-TT;
- path A is `upf → gnb1 → ue[0] → DS-TT[0]` and path B is `upf2 → gnb2 → ue[1] → DS-TT[1]`. They share no 5G node;
- `sw` is an external TSN switch (INET `TsnSwitch`) on the device side, where the two paths converge in front of the talker.

**Protected stream (downlink).** The listener sends 100 B frames every 20 ms to the talker, on VLAN 42 with PCP 5.

**FRER.** These are INET 4.7's native IEEE 802.1CB functions (`hasStreamRedundancy`); no nascTime C++ is involved.

| Where | What |
|---|---|
| NW-TT | **Identification:** the stream is identified by destination MAC, VLAN and PCP (a packet filter on the frame's MAC, VLAN and PCP tags; no packet-name matching).<br>**Sequence numbers:** the NW-TT adds them (R-TAG).<br>**Replication:** into member stream A (VLAN 1, port `eth0`) and member stream B (VLAN 2, port `eth1`), with static forwarding entries. |
| DS-TT[0], DS-TT[1] | **No FRER function.** Each forwards its own member stream, R-TAG included and unchanged, from its UE to the switch. |
| `sw` | **Decoding:** member A by port `eth0` and VLAN 1; member B by `eth1` and VLAN 2.<br>**Elimination:** duplicates are eliminated by sequence number.<br>**Delivery:** one copy per frame goes to the talker on VLAN 42, without the R-TAG. |

**Configurations:**
- `FrerTwoPaths`: both paths up.
- `FrerPathFailure`: path B is interrupted from 0.4 s to 0.7 s (its N6 link, NW-TT `eth1` ↔ `upf2`, is cut).
- `FrerOff`: no replication. The stream uses path B only, with the same interruption.

## Run

```bash
examples/frer/run.sh
```

## What it shows

The evidence is the per-port captures of both DS-TTs and the switch (`results/<config>/pcap/{dsTt0,dsTt1,sw}.pcapng`, readable in Wireshark) and the module counters. Output of the reference build (46 frames sent; the last one is sent at the end of the run):

| | Path A (`sw` `eth0`, from DS-TT[0]) | Path B (`sw` `eth1`, from DS-TT[1]) | Eliminated by `sw` | To the talker (`sw` `eth2`) | Delivered 0.41–0.70 s |
|---|---|---|---|---|---|
| `FrerTwoPaths` | 45, VLAN 1, R-TAG seq 0..44 | 45, VLAN 2, R-TAG seq 0..44 | 45 | **45**, VLAN 42, no R-TAG | 14 |
| `FrerPathFailure` | 45, VLAN 1, seq 0..44 | 30, VLAN 2 (none during the outage) | 30 | **45** | **14** |
| `FrerOff` | 0 | 30, VLAN 42 | 0 | **30** | **0** |

- **The R-TAG crosses the 5G system.** The sequence numbers added by the NW-TT arrive through both Ethernet PDU sessions.
- **One DS-TT per path, no elimination there.** Each DS-TT sends to the switch exactly the frames it receives from its UE, with the same VLAN and R-TAG.
- **No flooding.** Each path carries only its own member stream (path A only VLAN 1, path B only VLAN 2).
- **Elimination at the switch.** The talker receives exactly one frame per sequence number, without the R-TAG.
- **Path failure.** With FRER, path A carries the stream through path B's outage and nothing is lost. Without FRER, the 15 frames sent during the outage are lost.

## Uplink

The same network with the direction reversed. The talker sends the protected stream (100 B, VLAN 42, PCP 5, every 20 ms) to the listener.

| Where | What |
|---|---|
| `sw` | **Identification** (destination MAC, VLAN, PCP), **sequence numbers** (R-TAG) and **replication** into member stream A (VLAN 1, to DS-TT[0]) and member stream B (VLAN 2, to DS-TT[1]) |
| DS-TT[0], DS-TT[1] | No FRER function; each forwards its member stream unchanged to its UE |
| NW-TT | **Decoding** (`eth0` VLAN 1, `eth1` VLAN 2), **elimination**, and **delivery** to the listener on VLAN 42 without the R-TAG. It uses the same INET settings as `sw` in the downlink. |

**Configurations:** `UplinkFrerTwoPaths`, `UplinkFrerPathFailure` (path B's N6 link, `upf2` → NW-TT `eth1`, cut 0.4–0.7 s), `UplinkFrerOff` (path B only, the same cut). The NW-TT's capture is `results/<config>/pcap/nwTt.pcapng`.

Output of the reference build (46 frames sent):

| | Path A (NW-TT `eth0`) | Path B (NW-TT `eth1`) | Eliminated by the NW-TT | To the listener | Delivered 0.41–0.70 s |
|---|---|---|---|---|---|
| `UplinkFrerTwoPaths` | 45, VLAN 1, R-TAG seq 0..44 | 45, VLAN 2, R-TAG seq 0..44 | 45 | **45**, VLAN 42, no R-TAG | 15 |
| `UplinkFrerPathFailure` | 45 | 30 (none during the outage) | 30 | **45** | **15** |
| `UplinkFrerOff` | 0 | 30, VLAN 42 | 0 | **30** | **0** |

Each DS-TT sends to its UE exactly the frames it receives from the switch. With FRER, nothing is lost during the outage; without it, 15 frames are lost.

## Notes

- **Two INET settings at the switch.**
  - **Merger mapped to `""`.** The merger maps both member streams to `""` (end of stream). With a named output, INET's stream encoder would insert a new R-TAG.
  - **R-TAG excluded at the direction reverser.** `excludeEncapsulationProtocols = ["ieee8021rtag"]`, so that the received R-TAG is not copied onto the forwarded frame.

  The surviving copy keeps its member VLAN through the relay. INET's VLAN policy layer translates it back to VLAN 42 at the talker port.
- **The DS-TTs** need only a VLAN filter that admits the member VLANs and one static forwarding entry each.
- **The switch is not time-aware.** The example uses no gPTP; combining it with gPTP would need gPTP configured on the switch.
- **One protected stream per switch.** INET keeps one sequence-number history per merger output, and this configuration uses the single output `""`. Several protected streams would need named outputs, and with INET 4.7 the delivered frames would then carry an R-TAG.
- **One direction per run.** Downlink and uplink FRER are separate configurations, never combined in one run. The example uses neither a single-UPF variant nor NR-DC.
