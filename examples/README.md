# nascTime 2.0 examples

Five runnable 5G–TSN scenarios on OMNeT++ 6.5.0, INET 4.7.0 and unmodified Simu5G 1.8.1. Each one runs in under a minute and prints what it demonstrated, read from the run's own outputs.

| Example | Shows |
|---|---|
| [`bridge`](bridge/README.md) | Ethernet through the 5G bridge (Ethernet PDU session); PCP → QFI → DRB mapping; per-class transit time, idle and under load |
| [`gptp-tc`](gptp-tc/README.md) | gPTP across the 5G system: the slave's clock error with plain TTs vs time-aware TTs (transparent-clock correction), downlink and uplink (grandmaster on the UE side) |
| [`multi-ue`](multi-ue/README.md) | Four UEs, each with a DS-TT and a TSN endpoint; bidirectional flows; gPTP to every endpoint; UE-to-UE synchronisation (grandmaster behind one UE) |
| [`tas`](tas/README.md) | IEEE 802.1Qbv gates at the TT ports, driven by the TT clocks: frames leave only inside their scheduled windows |
| [`frer`](frer/README.md) | IEEE 802.1CB FRER over two disjoint 5G paths (two UPFs, two gNBs, two UEs): replication in the NW-TT, one DS-TT per UE, elimination in an external TSN switch, delivery through a path outage; the same in the uplink (replication in the UE-side switch, elimination in the NW-TT) |

## Run

Build nascTime first; see [`INSTALL.md`](../INSTALL.md). Then, with the OMNeT++ environment, `INET_ROOT` and `SIMU5G_ROOT` set:

```bash
examples/bridge/run.sh
```

Run all five with:

```bash
bin/run-examples.sh
```

Each `run.sh` runs its configurations through `bin/nasctime`, writes to `examples/<name>/results/` (replaced on every run; per-config logs in `results/<config>.log`), and prints a summary followed by the expectations it checked (`OK` / `FAIL`).

To run one configuration by hand, from the example's directory:

```bash
../../bin/nasctime -u Cmdenv -f omnetpp.ini -c TimeAware
```

Add `-u Qtenv` to watch it graphically.

## How the examples are built

Each `omnetpp.ini` includes the tested research configuration files (`simulations/m1`, `simulations/m2`) unchanged, and defines a few short configurations that extend tested ones. `frer` has its own network (`simulations/frer/FrerBridge.ned`) and reuses the M1 settings. The comments at the top of each file describe the topology and traffic. `summarize.py` produces the summaries; `bin/nasctime-smoke` runs the same checks (`make smoke`).

The expectations are engineering checks of a working build. They are not a scientific validation of the model.
