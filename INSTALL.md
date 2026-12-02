# Installing nascTime 2.0

nascTime 2.0 needs exactly these versions:

| Component | Version | Source |
|---|---|---|
| OMNeT++ | 6.5.0 | <https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.5.0> |
| INET | 4.7.0 | <https://github.com/inet-framework/inet/releases/tag/v4.7.0> |
| Simu5G | 1.8.1, **unmodified** official release | <https://github.com/Unipisa/Simu5G/releases/tag/v1.8.1> |
| nascTime | 2.0 (this repository, `master`) | this repository |

**Also required:**
- one of the tested platforms:
  - Linux x86_64, tested on Ubuntu 24.04;
  - macOS on Apple Silicon (ARM64), with native ARM64 release builds (see [macOS (Apple Silicon)](#macos-apple-silicon));
- Python 3.8 or later, used by the smoke test and the example summaries;
- `git`;
- about 15 GB of free disk space;
- about 1–2 hours to build the stack on 4 cores.

> **Do not use `opp_env install nasctime`.** `opp_env`'s `nasctime-1.0.1` project is nascTime **1.x**, which depends on a patched Simu5G (`simu5g_nasctime`). nascTime 2.0 is built from this repository on the official Simu5G 1.8.1.

## 1. Install OMNeT++, INET and Simu5G with opp_env (recommended)

[`opp_env`](https://github.com/omnetpp/opp_env) downloads, patches and builds matching versions of OMNeT++, INET and Simu5G in one workspace.

1. Install `opp_env`. Version 0.36 or later lists all three projects; check with `opp_env list`. One way is in a virtual environment:

   ```bash
   python3 -m venv ~/opp_env-venv
   ```

   ```bash
   ~/opp_env-venv/bin/pip install opp_env
   ```

   ```bash
   export PATH="$HOME/opp_env-venv/bin:$PATH"
   ```

2. Create a workspace directory and initialise it. There are **two alternative ways** to initialise the workspace; **run only one of them**.

   ```bash
   mkdir ~/nasctime-ws && cd ~/nasctime-ws
   ```

   **Option A, with Nix (default).** `opp_env` uses [Nix](https://nixos.org/download/) to provide every compiler and library. Install Nix first, then:

   ```bash
   opp_env init
   ```

   **Option B, without Nix (nixless).** Use this instead of option A:

   ```bash
   opp_env init --nixless-workspace
   ```

   A nixless workspace requires the system to provide the prerequisites of OMNeT++ (see the [OMNeT++ 6.5 Installation Guide](https://doc.omnetpp.org/omnetpp/InstallGuide.pdf)) and of INET 4.7. INET 4.7 needs Z3 and the FFmpeg libraries. On Ubuntu 24.04:

   ```bash
   sudo apt-get install build-essential clang lld gdb bison flex perl python3 python3-dev python3-venv \
     libxml2-dev zlib1g-dev pkg-config git curl doxygen graphviz xdg-utils \
     qt6-base-dev qt6-base-dev-tools libqt6svg6-dev qt6-wayland libwebkit2gtk-4.1-0 \
     libz3-dev libavcodec-dev libavformat-dev libavutil-dev libswresample-dev
   ```

   Without Qt, OMNeT++'s configure step stops with "Qtenv cannot find qmake". Without Z3 or FFmpeg, INET's build stops on `z3++.h` or `libavcodec/avcodec.h`.

3. Install and build the three projects (release mode only):

   ```bash
   opp_env install --build-modes release omnetpp-6.5.0 inet-4.7.0 simu5g-1.8.1
   ```

4. Open a shell with the environment of all three projects. Use it for every later step:

   ```bash
   opp_env shell --build-modes release simu5g-1.8.1
   ```

   In that shell, `opp_run` is on the `PATH`, and `INET_ROOT` and `SIMU5G_ROOT` point to the workspace's `inet-4.7.0` and `simu5g-1.8.1`. Check:

   ```bash
   opp_run -v | head -2; echo "$INET_ROOT"; echo "$SIMU5G_ROOT"
   ```

### Alternative: manual installation

Install the three release tarballs from the table above, each per its own instructions:
- the OMNeT++ Installation Guide;
- INET's `INSTALL`;
- Simu5G's `INSTALL`.

Build INET and Simu5G in release mode. Before building or running nascTime, set up the environment in every shell:

```bash
source <omnetpp-6.5.0>/setenv
```

```bash
export INET_ROOT=<path>/inet-4.7.0 SIMU5G_ROOT=<path>/simu5g-1.8.1
```

### macOS (Apple Silicon)

The same three versions (OMNeT++ 6.5.0, INET 4.7.0 and unmodified Simu5G 1.8.1) build natively on Apple Silicon. Build all three in release mode as native ARM64 binaries, not under Rosetta.

**Validated route: manual installation.** The independent macOS validation used a native **manual installation** of the three projects ("Alternative: manual installation" above). The `opp_env` route (step 1) has **not** been validated on macOS.

On macOS, these points differ from the Linux instructions:
- **Prerequisites:**
  - Install the Xcode Command Line Tools (`xcode-select --install`).
  - Install the other OMNeT++ prerequisites as described in the macOS chapter of the [OMNeT++ 6.5 Installation Guide](https://doc.omnetpp.org/omnetpp/InstallGuide.pdf).
  - INET 4.7 also needs Z3 and the FFmpeg libraries, for example from Homebrew.
- **`nproc`:** macOS has no `nproc` command. Wherever these instructions use `-j"$(nproc)"`, use `-j"$(sysctl -n hw.ncpu)"` instead.
- **Library name:** the nascTime library is `src/libnasctime.dylib` instead of `src/libnasctime.so`. `bin/nasctime` finds either.

## 2. Build nascTime 2.0

In the environment from step 1:

```bash
git clone https://github.com/MohamedSeliem/nascTime-5gtsn.git
```

```bash
cd nascTime-5gtsn
```

To build a specific release instead of the latest `master`, check out its tag, for example `git checkout v2.0-rc2`.

```bash
make -j"$(nproc)"
```

On macOS, use `make -j"$(sysctl -n hw.ncpu)"`.

This builds `src/libnasctime.so` (`src/libnasctime.dylib` on macOS), which contains all nascTime 2.0 modules. The legacy v1 sources in the tree are not compiled.

## 3. Check the build: smoke test

```bash
make smoke
```

This takes about a minute. It runs representative scenarios and all example configurations for a short simulated time through `bin/nasctime`. It checks that traffic, time synchronisation, gates and FRER actually worked, not only that the simulator started. The last line must be:

```
nasctime smoke: PASS
```

`make tests` does the same. Run single scenarios with `bin/nasctime-smoke <scenario>`:
- `classes`, `m1-bridge`, `m2-gptp`, `multi-ue`, `tas`;
- `ex-bridge`, `ex-gptp-tc`, `ex-multi-ue`, `ex-tas`, `ex-frer`.

Add `--keep` to keep the outputs.

## 4. Run the examples

```bash
bin/run-examples.sh
```

This runs all five examples (under a minute) and ends with `examples: all 5 as expected`. To run one example, use `examples/<name>/run.sh` (`bridge`, `gptp-tc`, `multi-ue`, `tas`, `frer`). Each example's README explains its scenario and the expected output; see [`examples/README.md`](examples/README.md).

Results are written to `examples/<name>/results/`, which is replaced on every run. To run one configuration by hand, graphically for example, use:

```bash
cd examples/gptp-tc && ../../bin/nasctime -u Qtenv -f omnetpp.ini -c TimeAware
```

`bin/nasctime` (release) and `bin/nasctime_dbg` (debug, after `make MODE=debug` with debug builds of INET and Simu5G) load `libnasctime` and set the NED path (`src`, `simulations`, Simu5G, INET). They also exclude the legacy v1 packages.

## Optional: using the OMNeT++ IDE

The command-line build above does not depend on the IDE or on IDE project names: `make` takes INET and Simu5G from `INET_ROOT` and `SIMU5G_ROOT`. The IDE additionally needs nascTime's **project references** to INET and Simu5G. It derives from them the NED path, the libraries loaded when a simulation is launched from the IDE, and the C++ code navigation.

**Three names can differ for the same project:**

| Name | Example (INET) | Where it comes from |
|---|---|---|
| Directory name | `inet-4.7.0`, `inet4.7` | How the archive was unpacked, or the opp_env workspace layout |
| Declared project name | `inet` | The `<name>` in the project's own `.project` file |
| Workspace project name | `inet`, `inet-4.7.0`, … | The name the project has in your IDE workspace. It is normally the declared name, but differs if the project was renamed, or imported by a tool that names it differently. |

Eclipse resolves project references by **workspace project name** only. There are no aliases or patterns, and a reference to a name that does not exist is silently left unresolved. nascTime's `.project` therefore references the declared upstream names, `inet` (INET 4.7.0) and `simu5G` (Simu5G 1.8.1). If your workspace uses other names, select the references by hand.

1. Start the IDE from the environment of step 1, for example `opp_env shell --build-modes release simu5g-1.8.1` and then `omnetpp`. The IDE's Build runs the top-level `make`, which needs `INET_ROOT` and `SIMU5G_ROOT`.
2. Import INET, Simu5G and nascTime with **File → Import → General → Existing Projects into Workspace**. Leave **Copy projects into workspace** unchecked.
3. Right-click **nascTime → Properties → Project References**, tick your INET 4.7.0 and Simu5G 1.8.1 projects under whatever names they have, and click **Apply and Close**. Untick any entry that is not a project in your workspace.
4. Check that the Simu5G project references your INET project the same way. Simu5G's own `.project` refers to INET as `inet-4.7.0`, and Simu5G's INSTALL asks for this check.
5. Build with **Project → Build All**.

Eclipse saves the ticked references into nascTime's `.project`. That is a local change for your workspace; there is no need to commit it.

## Optional: research regression suites and runners

**Regression suites.** The Python suites under `simulations/m2/check` are the research regression suites that CI runs (tier-0). They need only Python 3 and `git`; most need no simulator. Each suite is run from that directory, for example:

```bash
cd simulations/m2/check && python3 -B test_tsnaf_compile.py
```

**Research runners.** The research runners (`simulations/m2/*.sh`) use a separate library. Build it with:

```bash
make m2lib
```

Never load `libnasctime_m2` and `libnasctime` together.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `INET_ROOT is not set` / `SIMU5G_ROOT is not set` | Not in the environment of step 1 (`opp_env shell …`, or `setenv` + `export`) |
| `unable to find library -lsimu5g` or `-lINET` | INET or Simu5G not built in release mode, or `SIMU5G_ROOT` / `INET_ROOT` points to a source tree that has not been built |
| NED errors mentioning `nasctime.nodes`, `NRUeDsTt` or `ethg` | The legacy v1 packages are on the NED path. Run through `bin/nasctime`, and don't set `NASCTIME_NED_EXCLUDE` to an empty value. |
| A smoke or example check prints `FAIL` | Report it with the output (see the testing checklist in [`docs/release/v2.0-rc1-handover.md`](docs/release/v2.0-rc1-handover.md)) |

## nascTime 1.x

The installation instructions for nascTime 1.x (OMNeT++ 6.4, INET 4.6, Simu5G 1.5.0 and its fork) are in [`docs/legacy/INSTALL-v1.md`](docs/legacy/INSTALL-v1.md).
