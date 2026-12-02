<p align='center'>
  <img width="430" height="146" alt="upscaled_logo-removebg-preview" src="https://github.com/user-attachments/assets/76eb2f68-5924-402b-936e-5ec78fc352d0" />
</p>

# nascTime 2.0 — a 5G-TSN bridge for OMNeT++

nascTime models the 5G system as a TSN bridge (3GPP TS 23.501 §5.27–5.28) in OMNeT++. It sits between a network-side TSN segment and one or more device-side TSN segments.
- **TSN translators.** A NW-TT sits at the UPF and a DS-TT behind each UE.
- **5G transport.** The 5G system carries Ethernet frames in Ethernet PDU sessions.
- **Time synchronisation.** The TTs act as an IEEE 802.1AS transparent clock across the 5G system.

**Status:** release candidate **2.0-rc2**. See the [2.0-rc2 release notes](docs/release/v2.0-rc2.md); the [2.0-rc1 release notes](docs/release/v2.0-rc1.md) contain the full capability, compatibility and limitation tables.

**Tested platforms:** Linux x86_64 (Ubuntu 24.04) and macOS on Apple Silicon (native ARM64, manual installation; the `opp_env` route is not yet validated on macOS).

**Software stack:**
- OMNeT++ 6.5.0;
- INET 4.7.0;
- **unmodified** Simu5G 1.8.1. No fork or patch is needed.

Installation: [INSTALL.md](INSTALL.md). The recommended way is `opp_env`.

## Architecture

```
                                                   ┌─ UE[0] ── DS-TT[0] ── TSN device
TSN device ── NW-TT ── UPF ── gNB ~~ 5G NR ~~──────┤
                                                   └─ UE[k] ── DS-TT[k] ── TSN device
```

**5G transport.** Simu5G 1.8.1 provides native Ethernet PDU sessions:
- UEs in Ethernet bridge mode;
- the UPF's Ethernet session bridge on N6;
- GTP-U on N3.

**QoS.** Simu5G's QoS rules map VLAN PCP → QFI → DRB in both directions.

**The TTs.** `nasctime.tt.PassThroughTt` is an INET `TsnSwitch`. nascTime adds time awareness through per-port layers (`nasctime.m2`):

| Layer | Function |
|---|---|
| `TtPtpPort` | Peer delay (`TtPdelayEngine`), and Sync ingress timestamping and Follow_Up correction (`TtSyncIngress`, `TtSyncEgress`), the transparent-clock function |
| `TtClock` | TT clocks |
| `TtGateClock`, `TtEpochGate` | Gate clocks for IEEE 802.1Qbv |
| `TtTimestampProcessor` | Per-frame residence observation |

**Standard TSN functions** come from INET 4.7, configured rather than re-implemented: 802.1Q bridging and VLANs, 802.1Qbv time-aware shaping, and 802.1CB FRER.

## Capabilities

| Capability | How | Example |
|---|---|---|
| Ethernet through the 5G system, both directions | Native Ethernet PDU sessions; TTs as 802.1Q bridges | [`bridge`](examples/bridge/README.md) |
| PCP → QFI → DRB QoS mapping | Simu5G QoS rules and SDAP | [`bridge`](examples/bridge/README.md) |
| gPTP transparent clock, downlink (grandmaster on the network side) | NW-TT Sync ingress, DS-TT Follow_Up correction | [`gptp-tc`](examples/gptp-tc/README.md) |
| gPTP transparent clock, uplink (grandmaster on the UE side) | DS-TT Sync ingress, NW-TT correction | [`gptp-tc`](examples/gptp-tc/README.md) |
| UE-to-UE synchronisation | DS-TT ingress, DS-TT and NW-TT correction | [`multi-ue`](examples/multi-ue/README.md) |
| Several UEs, one DS-TT and TSN endpoint each | Parameterised network (`numUe`) | [`multi-ue`](examples/multi-ue/README.md) |
| IEEE 802.1Qbv gates at the TT ports | INET time-aware shaper, driven by the TT gate clocks; schedules from the offline TSN AF compiler | [`tas`](examples/tas/README.md) |
| IEEE 802.1CB FRER over two disjoint 5G paths, downlink and uplink | INET stream redundancy; two UEs, gNBs and UPFs; one DS-TT per UE | [`frer`](examples/frer/README.md) |

The [2.0-rc1 release notes](docs/release/v2.0-rc1.md) list the limitations and compare 2.0 with v1; the [2.0-rc2 release notes](docs/release/v2.0-rc2.md) list the changes since rc1.

## Examples

Five runnable examples, each with its own README:

| Example | Shows |
|---|---|
| [`bridge`](examples/bridge/README.md) | Ethernet through the 5G bridge; PCP → QFI → DRB; per-class transit time, idle and under load |
| [`gptp-tc`](examples/gptp-tc/README.md) | gPTP across the 5G system without and with transparent-clock correction, downlink and uplink |
| [`multi-ue`](examples/multi-ue/README.md) | Four UEs with their own DS-TTs and endpoints; bidirectional flows; gPTP to every endpoint; UE-to-UE synchronisation |
| [`tas`](examples/tas/README.md) | 802.1Qbv gates at the TT ports, driven by the TT clocks |
| [`frer`](examples/frer/README.md) | 802.1CB FRER over two disjoint 5G paths with a path failure, downlink and uplink, and a FRER-off comparison |

Run one with `examples/<name>/run.sh`, or all five with:

```bash
bin/run-examples.sh
```

Each run prints a summary and the expectations it checked (`OK` / `FAIL`). These are engineering checks of a working build, not a scientific validation. See [`examples/README.md`](examples/README.md).

## Repository layout

| Path | Content |
|---|---|
| `src/nasctime/tt`, `src/nasctime/m2` | nascTime 2.0 modules, built into `src/libnasctime.so` |
| `simulations/m1`, `simulations/m2`, `simulations/frer` | Networks and the tested research configurations; the examples include these |
| `examples/` | The five user examples, `run-example.sh` and `summarize.py` |
| `bin/nasctime`, `bin/nasctime_dbg` | Launchers. They load `libnasctime` and set the NED path. |
| `bin/nasctime-smoke`, `bin/run-examples.sh` | Smoke test (`make smoke`); run all examples |
| `simulations/m2/tools/tsnaf_compile.py` | Offline TSN AF compiler (stream configuration → gate schedules) |
| `simulations/m2/check` | Research checkers and regression suites; CI (`.github/workflows/tier0-python.yml`) runs those that need no simulator |
| `.github/workflows/release-full-stack.yml`, `ci/tier1/` | CI: builds the pinned OMNeT++ / INET / Simu5G stack with `opp_env` and Nix, builds nascTime, validates binaries and linkage (no simulation) |
| `docs/release/` | Release notes and per-increment records |
| `docs/migration/` | Design records of the M2B features: TAS, gate clocks, common epoch, and the S-CFG input format of the TSN AF compiler |
| `src/nasctime/nodes`, `tests/`, `simulations/demos`, `bin/nasctime-run.sh`, `bin/run_matrix.sh`, `bin/smoke_test.sh` | **Legacy v1.** Kept in the tree but not built or loaded by 2.0. |

## Development history

The complete development history of 2.0 is kept on the branch `m2/continuation`: the migration documents, the increment records, and the ongoing research evaluation (M2 S7.2a stage 5 onwards).

## nascTime 1.x

nascTime 1.x used its own DS-TT/NW-TT translator modules on Simu5G 1.5.0, and FRER needed a Simu5G fork. Those modules don't load on Simu5G 1.8.1 and are not part of 2.0:
- **Released state:** the tags `v1.0` and `v1.0.1`. `opp_env`'s `nasctime-1.0.1` installs v1, not 2.0.
- **Documentation:** the v1 README is in [`docs/legacy/README-v1.md`](docs/legacy/README-v1.md), and the v1 installation guide in [`docs/legacy/INSTALL-v1.md`](docs/legacy/INSTALL-v1.md).

## License

GNU Lesser General Public License v3.0 (LGPL-3.0); see [LICENSE.txt](LICENSE.txt).

## Citation

If you use nascTime in your research, please cite:

```bibtex
@article{nasctime2026,
  title   = {nascTime: A Full-Stack 5G-TSN Bridge Simulation Framework with SDAP-Based QoS Mapping and IEEE 802.1AS Transparent Clock},
  author  = {Mohamed Seliem, Utz Roedig, Cormac Sreenan, Dirk Pesch},
  journal = {arXiv preprint arXiv:2604.04616},
  year    = {2026}
}
```

Paper: [arXiv:2604.04616](https://arxiv.org/abs/2604.04616). It describes the 1.x design; 2.0 re-implements the bridge on native Simu5G and INET functions.
