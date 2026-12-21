# How I checked V5 after routing

[V5 design](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d3176133ea423bf03b1fdfdefc96d42a20b71e51) · [Tiny Tapeout run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156) · [Timing job](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418134) · [Raw metrics](metrics.csv) · [Archive digest](SHA256SUMS)

I used the official `ttihp27a` workflow with [LibreLane and the IHP CMOS5L process](pdk.json). The [build manifest](commit_id.json) identifies the physical source. Later documentation and verification changes leave `src` and `info.yaml` unchanged. The frozen V4 fallback uses the [earlier V3 layout](../80a4909/commit_id.json).

## How much did the change cost?

| Measurement | V4 fallback | V5 |
|---|---:|---:|
| Clock period | 20 ns | 20 ns |
| Core area in µm² | 1,208,170 | 1,208,170 |
| Standard-cell area in µm² | 432,012 | 433,912 |
| Core utilisation | 35.7575% | 35.9147% |
| Sequential cells | 3,311 | 3,317 |
| Worst setup slack | +2.6751 ns | +3.4548 ns |
| Worst hold slack | +0.1075 ns | +0.1074 ns |

I added six storage bits across the two lanes. Standard-cell area grew by 1,900 µm², about 0.44% of the previous cell area. Core use rose by 0.1572 percentage points. I wouldn't attribute the improvement in setup slack to the new logic alone. Placement and routing changed too.

| Extracted V5 corner | Setup slack | Hold slack | Fanout / slew / capacitance / setup / hold violations |
|---|---:|---:|---|
| Fast, 1.32 V, −40 °C | +8.8064 ns | +0.1074 ns | 0 / 0 / 0 / 0 / 0 |
| Typical, 1.20 V, 25 °C | +7.1763 ns | +0.2852 ns | 0 / 0 / 0 / 0 / 0 |
| Slow, 1.08 V, 125 °C | +3.4548 ns | +0.6038 ns | 0 / 0 / 0 / 0 / 0 |

The [timing checker](../../../test/check_timing.py) rejects missing or negative margins and any of the five violation counts above zero. The final route also reports zero routing design-rule errors, zero Magic design-rule errors and zero layout-versus-schematic errors. I downloaded the separate [Tiny Tapeout report](precheck.md) and verified all ten checks passed, including the KLayout CMOS5L design-rule check.

## Did the layout change the results?

I ran the same [comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495/job/156325454210) with the routed V5 netlist in place of V5 RTL. I kept the V4 reference and PIO code unchanged. The netlist's SHA-256 was `51df48dd1318008d0a934b9832bc5a5677049a8ec8c42da7ffa62d1263f6c1e6`, the same as in the original layout ZIP.

I used Yosys to read the [typical IHP library](https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib) and Verilator to simulate the functional netlist. The [model builder](../../../bench/v5/models.py) extracted 39 functional cell types and represented the four unconnected filler and decoupling types as empty modules. I used the existing physical netlist directly. This two-state model has no propagation delays.

V5 passed all **48,000 original cases**, **96,000 extended cases** and **180 earlier controls**. I extracted the result files from the [RTL run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651281819) and the routed run and compared them with the repository archive. The complete scores, sampled pin traces and summary matched byte for byte. [File comparisons](comparison.csv) · [Confirmed runs and source revisions](runs.csv) · [Reproduction steps](../../../bench/v5/README.md#reproduce-the-study)

## What the gate simulations tested

| Check | Verified outcome |
|---|---|
| [Standard gate diagnostics](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418154) | All three top-level tests, 1,953 matches and 191 timeouts, all 256 UART values, 18 of 60 LIN headers in one load and 60 with a timed reload, all 1,088 calibrated SENT frames |
| [Recovery](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418440) | 304 scenarios including interrupted transfers, timing variation, log wrap and a stopped clock |
| [Independent controller](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664828) | 480 interrupted SPI transfers, spanning all 30 gap settings across the two grids |
| [Repeated interruptions](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664580) | 120 continuous streams, then abort, reset and disable with a pending interruption |
| [New protocol programs](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664881) | Seven DHT22, seven NEC and six 1-Wire cases matched the archived traces |
| [Random lane interactions](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664919) | 512 trials at seed 271828, including 118 replies and 78 peer triggers on the final sample |
| [Buffered SENT](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664843) | 1,088 complete frames and 9,792 correct timestamps without in-frame host commands |

I used the IHP functional models in Icarus for these tests. Each [additional gate job](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901) verified the layout's source, settings and pin assignment before using the downloaded netlist. The 480 cases come from an independent controller. I keep this additional check separate from the full comparison above.

## Why I still need a board

The hardest part to verify is what happens when select changes very close to a clock edge. The flow's lint report flags both `uio_in` and `rst_n` as signals used synchronously and asynchronously. In particular, I use select directly to stop drive and through clocked registers to decide what the program does next.

I checked the [48 recovery and removal results](async-paths.csv) individually. There are two checks on four permission registers in each lane, at three corners. All passed, with at least **15.267498 ns recovery slack** and **3.021775 ns removal slack**. These checks assume a 20 ns clock and a **fixed 4 ns input delay**. They tell me about that particular timing relationship. An external controller can choose a different phase.

I matched the eight permission bits to `sg13cmos5l_dfrbpq_1` in the routed netlist, then [looked up the clear-pin constraints](cells.csv) in the same PDK revision used by the build. At the slow corner the minimum low pulse at RESET_B is about 0.166 ns for a 0.0186 ns falling transition and 4.138 ns for a 2.5074 ns transition. The [IHP timing table](https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_slow_1p08V_125C.lib) specifies the cell pin. The external signal has to pass through pads and routed wires first.

This is why I report the 1 ns result as a digital test. A guarantee would need a defined board, edge rates, voltage, temperature and a measured phase sweep. I would monitor when MISO becomes high impedance, whether it stays that way through the command and whether the log contains exactly one expected event. Multiple short pulses can merge. A genuine glitch can cancel a frame.

## How I would check the archive

Download `tt_submission` and, for the path audit, `GDS_logs` as the original ZIP files from the [build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156). These attachments have a retention period. The checked reports and digest are saved in this directory. The check compares the physical source to the current checkout, so use the V5 branch.

```sh
python3 -B bench/v5/verify_layout.py tt_submission.zip
```

For the extra timing audit, put the three matching Liberty files in one folder. The [cell reader](../../../bench/v5/cells.py) checks their SHA-256 digests. The [path reader](../../../bench/v5/async_paths.py) checks which inputs drove each register and extracts the constraints and slack from the post-route reports.

```sh
libs=$(mktemp -d)
base=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib
for corner in fast_1p32V_m40C typ_1p20V_25C slow_1p08V_125C
do
  file="sg13cmos5l_stdcell_$corner.lib"
  curl -fsSL "$base/$file" -o "$libs/$file"
done
python3 -B bench/v5/verify_layout.py tt_submission.zip --logs GDS_logs.zip --libdir "$libs"
```
