# Reproduce the protocol emulator checks

## V5 short pulses

[Reproduce the full comparison](../bench/v5/README.md#reproduce-the-study) or run `python3 -B test/v5_edges.py` and `python3 -B test/v5_pulse.py` for 480 independent SPI transfers, 120 repeated streams and three cancellation checks. Both scripts accept a UDP model, cell model and routed Verilog file as positional paths. The [V5 test run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651934297) checks the frozen V4 failure as a negative control and compares all regenerated results with the archive.

[V5 physical checks](../docs/verification/d317613/README.md) include two kinds of SENT replay, the independent V5 controllers and all ten prechecks. The [full V5 regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50663200344) reran the unchanged hardware with the updated test scripts.

To repeat the [complete routed comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495), select the **sweep_only** input of the [pin test workflow](../.github/workflows/v2-gates.yaml) on the V5 branch with layout run `50650929156` while the artifact is available. The [local procedure](../bench/v5/README.md#reproduce-the-study) also works from a saved ZIP. Results are checked against the saved scores and traces.

For V4 I start with [the full discovery study](../bench/v4/README.md#reproduce-the-study). The [first complete campaign](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50644322245) includes the gate replay and live adaptive simulation.

Start at the repository root. The [latest physical results](../docs/physical-results.md) link the routed layout, all three extracted timing reports and the gate simulation log.

## V3 on the same pin harness

- [304 scenarios](v2_resilience.py) include a 20 ns deselection, variable bit timing, history wrap and stalls. [Comparison and data](../bench/v3/README.md)
- [Fine-delay interface](v2_fine.py) checks the programming words. [Independent controller check](../bench/fine/README.md)
- [Formal harness](prove_v2.py) checks lane safety, instant guard inhibition, cut priority, next write position and arbitrary-address readback. Its append rule permits overwriting only the indexed slot when rolling.

## Check V2 at the pins

I run `sh examples/review.sh` with Python 3.10+ and Icarus Verilog from the repository root. For faster debugging run individual commands below. These tests use the chip interface. My reference schedules and bus decoders do not read internal RTL state.

| Run with `python3 -B` | What it checks |
|---|---|
| [test/v2_assembler.py](v2_assembler.py) | Byte stream, labels, encoding, invalid operands and agreement with the sensor generator |
| [test/v2_paired.py](v2_paired.py) | 68 scenarios compared with the [archived pin changes](../docs/verification/v2/paired.txt), including roles, direction, skew and simultaneous protocols |
| [test/v2_guard.py](v2_guard.py) | Edge-driven autonomous responder and mid-frame deselection. [Comparison](../bench/recovery/guard.md) |
| [test/v2_recovery.py](v2_recovery.py) | Periodic fault, parity-driven retry, silence, cancellation and abort. [PIO comparison](../bench/recovery/README.md) |
| [test/v2_presence.py](v2_presence.py) | 1-Wire presence, absence and stuck line |
| [test/v2_reactive.py](v2_reactive.py) | Seven live requests, signal races, deadlines, branches, program loading and bounded retry |
| [test/v2_buffered.py](v2_buffered.py) | Nine records for each of 1,088 complete SENT frames without intermediate host commands |
| [test/v2_i2c.py](v2_i2c.py) | Independent clock and data checks, refusal, timeout and register reads. Add `--csv /tmp/i2c.csv` to compare against [this table](../docs/verification/v2/i2c.csv). |
| [test/v2_stress.py](v2_stress.py) | 128 seeded trials and 16-bit rollover. Change the trials with `--seed 1 --cases 1000`. |
| [test/prove_v2.py](prove_v2.py) | Yosys safety and transition proofs, plus a deliberately broken final-sample control. [Assumptions](../docs/v2-proof.md) |

For the five V2 pin tests, append the IHP UDP model, standard-cell model and routed Verilog netlist in that order. Use the Tiny Tapeout Icarus 13 package. The [V2 replay workflow](../.github/workflows/v2-gates.yaml) checks the physical source against the tested commit before running the simulations. For the routed SENT replay I select `--subset`, covering three sensor periods and all four phases. The full 1,088-frame RTL test runs separately. To compare every frame on routed gates, run the handshake workflow with a V2 layout run ID and the full SENT checkbox selected. This runs the buffered test without the subset argument.

## Replay the dual programs from the archived layout

Use the ZIP from the [V2 release](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d). Keep it in a temporary directory. I use the Tiny Tapeout Icarus 13 build and the IHP models pinned in the [replay workflow](../.github/workflows/v2-gates.yaml). From the repository root with those models installed and `PDK_ROOT` set, the following commands check the archive before simulation. Set `archive` to your downloaded file.

```sh
set -eu
archive=/tmp/tt_submission.zip
printf '%s  %s\n' 05197945f1bd31e905ac4831b2cf565f1eb15c8a188867b79cd37eead52b270d "$archive" | sha256sum -c -
out=$(mktemp -d)
unzip -q "$archive" -d "$out"
layout="$out/tt_submission"
cells="$PDK_ROOT/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog/sg13cmos5l"
python3 -B test/check_timing.py "$layout/stats/metrics.csv"
python3 -B test/clock_loads.py "$layout" "$out/clock-loads.csv"
diff -u docs/verification/174e84d/clock-loads.csv "$out/clock-loads.csv"
for suite in paired reactive stress i2c buffered
do
    python3 -B "test/v2_$suite.py" "${cells}_udp.v" "${cells}_stdcell.v" "$layout/tt_um_rohen_engine.v"
done
```

The last command in the loop runs all 1,088 frames. I use the shorter subset for a quick check. The exact release is tied to layout commit `174e84d`. The [archived outputs](../docs/verification/174e84d/pin-tests.txt) show the netlist hash, job links and results.

## Check electrical limits without rebuilding

The timing check needs only Python 3 and the archived metrics. I start with the revised V2 layout.

```sh
python3 test/check_timing.py docs/verification/174e84d/metrics.csv
```

For a separate count of physical clock loads, run `python3 -B test/clock_loads.py tt_submission /tmp/clock-loads.csv` on the unpacked directory. This follows the clock tree in the routed Verilog and counts register pins, other buffers and dummy loads. The extracted reports determine the electrical verdict.

For a negative control, pass `docs/verification/b55303e/metrics.csv` instead. It should fail on four fanout violations at each corner and three slow transitions at the slow corner. I also keep the earlier V1 failure below. This command should return a nonzero exit status and identify one fanout violation at each of the fast, typical and slow corners.

```sh
python3 test/check_timing.py docs/verification/cb3bf22/metrics.csv
```

To check a new build, extract its `tt_submission.zip` and pass `tt_submission/stats/metrics.csv` to the same script. The [GDS workflow](../.github/workflows/gds.yaml) runs this check independently of Tiny Tapeout precheck.

## Run the functional tests

Use a POSIX shell, Python 3.11, Icarus Verilog, Make and a virtual environment. The [RTL workflow](../.github/workflows/test.yaml) records the CI setup.

```sh
set -e
build=$(mktemp -d)
python3 -m pip install -r test/requirements.txt -r bench/as5040/requirements.txt
sh examples/run.sh
python3 -B test/program_matrix.py
python3 -B test/sent_replay.py
python3 -B test/sent_clock.py
python3 bench/as5040/run.py
for name in deadline_sweep timestamp_wrap
do
    iverilog -g2012 -s "$name" -o "$build/$name.vvp" src/project.v "test/$name.v"
    vvp "$build/$name.vvp"
done
cd test
make -B
python3 -m cocotb_tools.check_results results.xml
```

The [sweep](deadline_sweep.v) checks 2,144 decisions against independently calculated deadlines. The [rollover test](timestamp_wrap.v) covers all 16 addresses and checks that a busy engine rejects program writes. The [cocotb suite](test.py) checks reset, timing, timeout and host readback.

## Repeat on the actual gate netlist

With no V2 run ID supplied, the [handshake workflow](../.github/workflows/handshake.yaml) downloads the pinned release, checks its SHA-256 and the IHP model hashes, then compares RTL, routed gates and emulated PIO. It also checks the generated programs and the 128-case seeded replay. The saved [trace](../docs/verification/e951ff3/replay.txt) includes an independent recording of chip-select edges for the fourth reply.

For local gate tests, set `PDK_ROOT` to the directory containing the matching `ihp-sg13cmos5l` installation. Copy `tt_submission/tt_um_rohen_engine.v` from the archive to `test/gate_level_netlist.v`. From `test/`, run the following commands with Icarus 13.

```sh
make -B GATES=yes
python3 -m cocotb_tools.check_results results.xml
make GATES=yes gate-diagnostics
cells="$PDK_ROOT/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog/sg13cmos5l"
python3 ../bench/as5040/back_to_back.py --retry-gates gate_level_netlist.v "${cells}_udp.v" "${cells}_stdcell.v"
```

Add `--csv /tmp/latency.csv` to the last command to compare the emitted rows with [the recorded measurements](../bench/as5040/latency.csv). These simulations check digital behavior. Use the extracted timing reports to assess setup, hold and electrical limits.

## Replay the programs on the released gates

From the test directory with the cell prefix and netlist above, run

```sh
for name in program_matrix sent_replay sent_clock
do
    python3 -B "$name.py" "${cells}_udp.v" "${cells}_stdcell.v" gate_level_netlist.v
done
```

The [release workflow](../.github/workflows/handshake.yaml) checks SHA-256 digests before simulation. It also passes `--csv` to each script and compares the results with [the pinned observations](../docs/verification/e951ff3). For this cell library I use the Tiny Tapeout Icarus 13 package in that workflow. A simulator that cannot drive the cell models' delayed signals can fail at the first UART bit. These are functional simulations without extracted delays.

## Check the RTL cleanup

From the repository root, run `sh test/prove_refactor.sh` with Git history and Yosys. It compares the original byte engine in the working RTL against `d241c84` under identical inputs. I omit the two constant-zero UIO outputs now owned by the wrapper. Yosys proved all 175 remaining comparison points. This check excludes the dual-mode selector and both new pin engines. The proof maps both program memories to registers, models asynchronous resets at clock edges, and checks that matching state and shared inputs preserve equivalence. Yosys 0.52 proved all 176 comparison points for `e951ff3`. This two-state proof assumes matching initial state. The gate tests separately exercise unknown startup values and reset with the clock stopped.

The separate `python3 test/prove_counter_change.py` command requires Yosys and a checkout with Git history. It checks the historical duration-counter edit between `dd60524` and `4d55f9b`. It does not establish equivalence of a routed netlist.
