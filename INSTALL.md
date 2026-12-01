# INSTALLATION INSTRUCTIONS

## nascTime 2.0 (development line): build and run

**Stack:** OMNeT++ 6.5.0, INET 4.7.0 and **unmodified** Simu5G 1.8.1. INET and Simu5G must be built (release mode).

1. Source the environment of each project:

   ```bash
   source <omnetpp-6.5.0>/setenv
   ```

   ```bash
   export INET_ROOT=<inet-4.7.0> SIMU5G_ROOT=<simu5g-1.8.1>
   ```

   Sourcing INET's and Simu5G's own `setenv` sets the same variables.

2. Build `src/libnasctime.so`, which contains every v2 module (`nasctime.tt`, `nasctime.m2`), from the nascTime root:

   ```bash
   make -j"$(nproc)"
   ```

3. Check the build. This runs representative scenarios through the launcher for a short simulated time:
   - the 5G Ethernet bridge, with traffic in both directions;
   - time-aware TTs with gPTP correction;
   - two UEs;
   - Qbv gates at the TT ports.
   
   It checks that traffic and synchronisation actually crossed the bridge (about 15 s):

   ```bash
   make smoke
   ```

   `make tests` does the same.

4. Run a scenario with the launcher, from the scenario's directory:

   ```bash
   cd simulations/m2 && ../../bin/nasctime -u Cmdenv -f omnetpp.ini -c M2S5
   ```

   `bin/nasctime` (release) and `bin/nasctime_dbg` (debug, after `make MODE=debug`) load `libnasctime` and set the NED path (`src`, `simulations`, Simu5G, INET).

5. Run the examples (`examples/README.md`): the bridge with QoS, gPTP transparent-clock correction, four UEs, 802.1Qbv gates, and 802.1CB FRER over two 5G paths. Each prints what it demonstrated:

   ```bash
   bin/run-examples.sh
   ```

**Legacy v1 code.** The legacy v1 implementation (`src/nasctime/nodes`, `tests/`, `simulations/demos`) is kept in the tree but is not part of 2.0. It targets Simu5G 1.5 and a Simu5G fork, and its NED does not load on Simu5G 1.8.1. It is excluded from the build and, by the launcher, from the NED search. The released v1 state is the `v1.0` tag; the instructions below this section describe it.

**Research runners.** The M2 research runners (`simulations/m2/*.sh`) use their own library, `src/nasctime/m2/libnasctime_m2.so`. Build it with:

```bash
make m2lib
```

Never load it together with `libnasctime`.

---

## nascTime 1.0 (legacy: OMNeT++ 6.4, INET 4.6, Simu5G 1.5.0)

nascTime can be built on any platform supported by the Simu5G and INET frameworks.

## Prerequisites

You should have:

* a working OMNeT++ v6.4.0 (or later) installation. (Download from http://omnetpp.org)
* a working INET Framework (v4.6.0) installation. (Download from http://inet.omnetpp.org)
* a working Simu5G (v1.5.0) installation, built against the above INET version. (Download from http://simu5g.org)

**Which Simu5G:** vanilla v1.5.0 covers everything except IEEE 802.1CB FRER. The FRER scenarios under `simulations/demos/frer_test/` — and therefore a complete `make tests` run — require [nascTime's Simu5G fork](https://github.com/MohamedSeliem/Simu5G/tree/nasctime-v1.0) at tag `nasctime-v1.0`, which adds the transport-diversity support vanilla Simu5G lacks. The fork is a strict superset of v1.5.0, so if you are unsure which scenarios you will run, use the fork and avoid rebuilding later. See "Which Simu5G do I need?" in the README for the exact split.

Make sure your OMNeT++ installation works OK (e.g. try running the samples) and is on your `PATH` (to test, try the command `which nedtool`). Confirm Simu5G's own examples run correctly before continuing — this rules out most environment issues before adding nascTime on top.

## Installing nascTime using opp_env (recommended)

`opp_env` is the supported way to set up a working nascTime environment — it installs and pins the exact OMNeT++/INET/Simu5G versions nascTime is developed against, avoiding version-mismatch issues.

1. Make sure [opp_env](https://github.com/omnetpp/opp_env) is correctly installed on your machine (macOS and Linux; Windows users can run it inside WSL2).
2. Create an opp_env workspace in an empty directory with `opp_env init`.
3. Install Simu5G and its dependencies (including OMNeT++ and INET) with `opp_env install simu5g-1.5.0`. If you need FRER, replace the installed `simu5g-1.5.0` working copy with a checkout of the fork at tag `nasctime-v1.0` and rebuild it in place — `opp_env` only knows about the released Simu5G versions.
4. Clone nascTime into the same workspace directory, alongside the `inet-*`/`simu5g-*`/`omnetpp-*` directories `opp_env` created:
   ```
   git clone <nascTime repo URL> nascTime
   ```
5. Open a development shell scoped to this workspace with:
   ```
   opp_env shell
   ```
   Do this from within the workspace directory. This activates the correct OMNeT++/INET/Simu5G versions for the current shell session — **required** before building or running nascTime; a plain `. setenv` from an old or unrelated OMNeT++ installation will not work and will fail with an "opp_env shell" error from `Makefile.inc`.
6. From inside that shell, either start the IDE, or continue from the command line as described below.

## Building nascTime from the command line

1. From within an `opp_env shell` (step 5 above), change into the `nascTime` directory.
2. Type `make`. This regenerates `src/Makefile` automatically (via `make makefiles`, run as part of `make`'s dependency chain) and then builds `src/libnasctime.so`. nascTime builds as a shared library, not a standalone executable.
   * nascTime's top-level `Makefile` locates INET and Simu5G through the `INET_ROOT` and `SIMU5G_ROOT` environment variables, exactly as Simu5G consumes `INET_ROOT`. There is no sibling-directory fallback. An `opp_env shell` exports both for you; otherwise source each project's own `setenv`, or override explicitly:
     ```
     make INET_ROOT=/path/to/inet SIMU5G_ROOT=/path/to/simu5g
     ```
     The build stops with a diagnostic if either variable is unset or does not point at a tree containing `src/`.
3. Use `make MODE=debug` to build the debug version alongside the release build — both can coexist; make sure whichever one you actually run (via Qtenv or the command line) has been rebuilt after any source change, since only the mode you built is updated.
4. Source nascTime's own `setenv` from the project root to put `bin/` on your `PATH`, then run examples from the `simulations/demos/` (user-facing scenarios) or `tests/` (validation/regression scenarios) directories, e.g.:
   ```
   . setenv
   cd simulations/demos/frer_test
   nasctime -f frer_dualconn.ini
   ```
   (adjust the `.ini` filename to the scenario you want to run). The `nasctime` launcher wraps `opp_run` with the right `-l` and NED paths; use `nasctime_dbg` for the debug library. Note that `frer_dualconn.ini` is a FRER scenario and needs the Simu5G fork.
5. Run the fingerprint regression suite with `make tests` from the project root. See `tests/fingerprint/README` for what a failure means and how to re-record baselines.

## Building nascTime from the IDE

1. Make sure INET and Simu5G projects are both open and correctly built in your workspace.
2. Import nascTime using `File | Import | General | Existing Projects into Workspace`. Select the workspace directory as the root, and do **not** check "Copy projects into workspace". Click Finish.
3. Right-click the nascTime project, `Properties | Project References`, and tick both `inet` and `simu5g` (or whatever their exact project names are in your workspace). Click "Apply and Close".
4. Build with Ctrl-B (`Project | Build All`).
5. To run an example from the IDE, select a simulation folder under `simulations/demos/` or `tests/`, and click Run on the toolbar.

## Cleaning up

* `make clean` — removes build outputs for the current mode.
* `make cleanall` — removes build outputs for both release and debug modes, and removes the generated `src/Makefile`.

---

Mohamed Seliem
