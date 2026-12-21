# Physical verification of the protocol emulator

## V5 short pulse capture

I routed [d317613](verification/d317613/commit_id.json) on 8×4 IHP CMOS5L tiles at 50 MHz. The new circuit uses **35.9147%** of the core. All three extracted corners passed with zero fanout, slew, capacitance, setup and hold violations. The smallest setup margin was **+3.4548 ns**. The smallest hold margin was **+0.1074 ns**.

[All ten V5 prechecks](verification/d317613/precheck.md) · [V5 layout, register placement and slowest path](verification/d317613/README.md#how-i-made-the-layout-views) · [Physical comparison with V4](verification/d317613/README.md) · [Raw metrics](verification/d317613/metrics.csv) · [Timing job](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418134) · [Full workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156) · [Archive SHA-256](verification/d317613/SHA256SUMS)

I reran the [entire comparison on the routed circuit](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495). All 144,180 decisions, including 180 controls, agreed with RTL. I compared the [uncompressed scores and saved traces](verification/d317613/comparison.csv) byte for byte. This exercise checks digital function without propagation delays.

I used the IHP functional models on the routed netlist to replay [480 independently generated transfers](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664828), [120 repeated streams and three stops](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664580), [304 recovery scenarios](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418440), [20 protocol cases](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664881) and [512 seeded lane trials](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664919). All passed.

The [standard gate job](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156/job/156323418154) also passed the 256 UART payloads, 60 LIN headers with one timed reload per header, 2,144 deadline decisions and all 1,088 calibrated SENT frames. In a [separate buffered replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664843), I checked all 9,792 SENT timestamps without sending host commands during a frame. The [ten Tiny Tapeout prechecks](verification/d317613/precheck.md) all passed.

I checked the [48 recovery and removal paths](verification/d317613/async-paths.csv) under the flow’s fixed 4 ns input assumption. A real sensor can change phase. The [clear-pin constraints](verification/d317613/cells.csv) also depend on transition time. I will only specify a minimum external pulse width after measurement.

## V3 recovery and capture

I built [80a4909](verification/80a4909/commit_id.json) on IHP CMOS5L, with 8×4 tiles and a 20 ns clock. Standard cells occupy 432,012 µm² of the 1,208,170 µm² core. Compared with the last V2 route, core use rose from 35.2385% to 35.7575%. The slow-corner setup margin fell by about 1.30 ns. All three corners passed the [same checks](../test/check_timing.py).

| Extracted corner | Setup slack | Hold slack | Fanout, slew, capacitance and timing violations |
|---|---:|---:|---:|
| Fast | 8.715 ns | 0.108 ns | 0 |
| Typical | 7.068 ns | 0.285 ns | 0 |
| Slow | 2.675 ns | 0.604 ns | 0 |

[Raw metrics](verification/80a4909/metrics.csv) · [All ten prechecks](verification/80a4909/precheck.md) · [Full workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360) · [Gate regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360/job/153734897178) · [Private prerelease ZIP](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) · [SHA-256](verification/80a4909/SHA256SUMS)

The layout workflow started before I finished writing the V3 tests. I replayed the exact artifact with a check that the RTL, physical configuration and pin description were identical. The [ten pin suites](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49886543438) include [304 V3 cases](verification/80a4909/resilience.txt) and [16 external model vectors](verification/80a4909/fine.txt). The [1,088-frame replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49886554775) ran separately. The workflow filenames retain V2 names for compatibility. Each link identifies the V3 branch and layout. The optional public viewer was skipped.

I used functional cell models for the pin tests and extracted static timing for internal digital paths. Neither establishes pin delays, metastability margins or the precision of off-chip components. [Sources and evidence](sources.md)

## Guarded SPI · 16 December 2026

I built [6fd4062](verification/6fd4062/commit_id.json) on the same 8×4 CMOS5L floorplan. Core use increased from 34.797% to 35.2385%. The [physical workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49722794799) passed [all ten prechecks](verification/6fd4062/precheck.md), timing and gate-level regression. I checked the RTL, pinout and flow settings against the layout source before [all eight routed suites](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734910377). [Guarded test observations](verification/6fd4062/guard.txt) · [Extended SENT replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734845695)

| Corner | Setup slack | Hold slack | Fanout, slew and capacitance violations |
|---|---:|---:|---:|
| Fast | 9.224 ns | 0.098 ns | 0 |
| Typical | 7.850 ns | 0.280 ns | 0 |
| Slow | 3.974 ns | 0.599 ns | 0 |

[Raw metrics](verification/6fd4062/metrics.csv) · [Layout archive](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6fd4062) · [SHA-256](verification/6fd4062/SHA256SUMS)

I checked release between clocks using functional cell models. The table gives setup and hold margins at 50 MHz. It does not measure pad release time. The following sections describe earlier layouts.

## V2 revised route · 16 December 2026

[Layout source](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/174e84d) · [Physical workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) · [Raw metrics](verification/174e84d/metrics.csv) · [Clock tree](verification/174e84d/clock-loads.csv)

**The revised layout passed [all ten Tiny Tapeout prechecks](verification/174e84d/precheck.md), [the electrical checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699540), [the original gate regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699367) and the V2 pin tests.** The optional public viewer stayed off. I archived the original [Tiny Tapeout ZIP](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d) and [its SHA-256](verification/174e84d/SHA256SUMS). The archive identifies [174e84d](verification/174e84d/commit_id.json) as its layout source. Later changes add documentation, evidence and a longer gate replay. The RTL, physical settings and pinout are identical.

I routed the **same V2 logic** again with shorter signal paths. It fits the 8×4 IHP CMOS5L floorplan at a 20 ns clock period (50 MHz). Standard cells occupy 420,407 µm² of the 1,208,170 µm² core, or **34.797%**. This is the final routed figure. The earlier 22.1% estimate came from local synthesis, before the physical flow added and resized cells.

| Extracted corner | Setup slack | Hold slack | Fanout, slew and capacitance violations |
|---|---:|---:|---:|
| [Fast, 1.32 V, −40 °C](verification/174e84d/fast-corner-checks.rpt) | +9.058 ns | +0.089 ns | 0 |
| [Typical, 1.20 V, 25 °C](verification/174e84d/typ-corner-checks.rpt) | +7.590 ns | +0.266 ns | 0 |
| [Slow, 1.08 V, 125 °C](verification/174e84d/slow-corner-checks.rpt) | +4.160 ns | +0.578 ns | 0 |

Setup slack tells me how much earlier the data arrived than required. Hold slack tells me how long the old data remained valid beyond its required minimum. Both need to stay positive. I checked all three sets of operating conditions. The smallest hold margin fell from +0.119 ns to +0.089 ns. I would keep watching it after any further change to placement or clock distribution.

The [gate regression XML](verification/174e84d/gate-level-tests.xml) covers the three cocotb checks for the original engine. The workflow log also includes the deadline sweep, retry experiments, generated programs and seeded tests. The routed metrics report zero setup and hold violations, zero routing design-rule errors, zero layout-versus-schematic errors and zero nets violating the antenna rules. All 3,253 register clock inputs are nine buffer stages from the clock. The 536 clock buffers have at most eight loads each. The reports list 24 unannotated outputs. These are unconnected outputs on the dummy clock loads, with no signal wire to annotate.

### Did the programs still work on the routed design?

I checked the SHA-256 of the Verilog netlist in all six [pin-test logs](verification/174e84d/pin-tests.txt). Each used the same layout. I used functional simulation to check clock-by-clock behaviour and the extracted reports above to assess physical margins. No delay file was applied to the simulated pins.

| Experiment | What I checked at the pins |
|---|---|
| [Live SPI commands](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699806) | Seven commands after one start, three aligned fault pulses, branches, retry limits, loader faults and safe mode changes |
| [Paired devices](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699908) | 68 cases including both fourth replies, all four SPI modes, simultaneous UART and SPI, and pin handover |
| [I²C](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836700002) | 34 cases. I compared the bus timing and flags with the [RTL measurements](verification/v2/i2c.csv). The additional 40 stretch positions ran on RTL only. |
| [Seeded trials](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699836) | 128 trials, 91,803 checked clocks including counter wrap, 31 last-sample replies and 25 last-sample triggers |
| [Short SENT replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961/job/152836699966) and [full replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49626883113) | The first 12-frame check covered the period endpoints and midpoint. I then checked all 1,088 frames and 9,792 timestamps without host commands during any frame. The short cases are included in the total. |

### What the extra area bought

A long wire can burden a small driver. A buffer takes the incoming signal and drives a shorter section of the route. I let the tools add buffers before and after global routing. That cost **2.76 percentage points** of core area. The count of routes longer than 300 µm dropped from **903 to 12**. The final netlist needed no antenna diodes, compared with 39 in the first route. The antenna checks remained enabled.

![The revised layout has 12 nets over 300 micrometres, down from 903. Each line counts all nets longer than the length on the horizontal axis.](figures/v2-routing.png)

I counted all nets from the two flow wire-length reports, including the clock. Splitting a connection produces several new nets, so the totals changed from 19,957 to 23,690. The display begins at 150 µm to show the long connections. [Counts at each threshold](verification/v2/route-lengths.csv) · [Recreate the graph](../tools/plot_routing.py)

## V2 first route · 16 December 2026

I held back [b55303e](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49585105050) because a successful GDS build still left electrical violations. The 8×4 layout used **32.0399%** of the core, with 387,097 µm² of standard cells. It met 50 MHz setup and hold timing in all three corners. My independent [electrical check](../test/check_timing.py) rejected it.

| Extracted corner | Setup slack | Hold slack | Fanout violations | Slew violations |
|---|---:|---:|---:|---:|
| [Fast](verification/b55303e/fast-corner-checks.rpt) | +8.512 ns | +0.119 ns | 4 | 0 |
| [Typical](verification/b55303e/typ-corner-checks.rpt) | +6.627 ns | +0.314 ns | 4 | 0 |
| [Slow](verification/b55303e/slow-corner-checks.rpt) | +3.417 ns | +0.646 ns | 4 | 3 |

All [ten Tiny Tapeout prechecks](verification/b55303e/precheck.md) and the [original gate regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49585105050/job/152769114995) passed. The [five V2 gate simulations](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608058799) passed on that first netlist. They covered 68 paired cases, the live SPI sequence, the I²C cases, the seeded stress and rollover cases and a 12-frame SENT subset. A functional model can give the right answer even when a physical wire has too many loads.

### Why the first route failed

I had seen a fanout error in V1. That time one clock buffer drove too many registers. I checked that explanation first. This time the [536 clock buffers](verification/b55303e/clock-loads.csv) drove 3,253 register clock pins through nine stages. No individual clock buffer drove more than eight loads.

I traced each flagged output to its connections in the final Verilog. All four were ordinary signals. Each already drove eight loads when the router added protection diodes. These diodes help prevent damage during fabrication. They also count as electrical loads. One net gained four. The final extracted check counted 12 against a limit of eight.

| Driver | Total routed length | Signal loads | Diodes | Total |
|---|---:|---:|---:|---:|
| `fanout328` | 1,069.64 µm | 8 | 1 | 9 |
| `fanout829` | 709.44 µm | 8 | 1 | 9 |
| `fanout877` | 689.765 µm | 8 | 1 | 9 |
| `fanout919` | 820.01 µm | 8 | 4 | 12 |

The three slow-transition reports were three pins on **one more signal**, `_06231_`. A driver and its two receivers shared a 799.33 µm route. At the slow corner the worst transition was 2.640347 ns against a 2.507400 ns limit. [Affected nets and diode instances](verification/b55303e/affected-nets.csv) · [Raw metrics](verification/b55303e/metrics.csv)

I changed [the physical configuration](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/174e84d) to ask the tools to break long paths into shorter sections at placement and again after global routing. I chose a 150 µm wire-length target for the repair tool and added slew margin. This targets individual connections. The sum of all branches of a net can still exceed 150 µm. I retained the original 20 ns clock, fanout and electrical limits, antenna checks, interface and program logic. [LibreLane repair settings](https://librelane.readthedocs.io/en/latest/reference/step_config_vars.html) · [OpenROAD repair design](https://openroad.readthedocs.io/en/latest/main/openroad/rsz/README.html#repair-design)

For a negative control, `python3 test/check_timing.py docs/verification/b55303e/metrics.csv` must return a failure. The earlier V1 results below belong to the byte engine alone.

## New programs on the released layout · 15 December 2026

I tested [revision 60e6fa0](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/60e6fa0) on the [released e951ff3 netlist](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3). The sequencer, configuration and tile allocation are unchanged. The tests use the project pins. I used the existing routed design and its static timing reports for this experiment.

| Pin experiment | Observation |
|---|---|
| [Four-phase probe](verification/e951ff3/late_probe.csv) | Attempts 1 through 64 gave every possible byte once. All four samples on attempt 65 repeated attempt 1. My host decoder rejected all 448 premature observations across both programs. |
| [Recorded SENT signal](verification/e951ff3/sent.csv) | 21 two-frame replays including four deliberate changes. The host decoded the second frame after each change. |
| [Independent sender clock](verification/e951ff3/sent_clock.csv) | 1,088 frames and 9,792 captured stamps. The RTL and gate CSVs were identical. |
| [PIO controls](../bench/as5040/README.md#give-pio-the-same-diagnostic-job) | The 30-byte PIO diagnostic also returned 256 distinct reports. A separate 18-byte PIO program matched the shortest ASIC request interval by releasing on its last pin test. |

The [RTL workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49575524789) ran the review demo and regression. The [released-gate workflow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49575510630) verified the archive and cell models by SHA-256, reproduced the CSVs, ran the PIO controls and checked the seeded regression. Locally I also checked the extracted Verilog netlist SHA-256, `18a942975f4a8ff5fb23e268ceb52205df83ce800e8489fa3124ba251f4ab531`. These are functional simulations without pad delays. [Receiver assumptions](sent.md#what-a-physical-setup-still-needs)

## Sequencer cleanup and recovery latency · 12 December 2026

The [released layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195) uses the [RTL at e951ff3](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/e951ff396796958f014c2f7a3ca92918fca00a03). The refactor named the host commands and made the timeout decision explicit. The lower latency comes from the [program change](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d302f72), which also worked on the earlier layout. The two changes answer different questions.

### Did reorganizing the RTL change its behavior?

[Yosys 0.52](../test/prove_refactor.sh) compared the current sequencer with the source of `d241c84`. With matching state and common inputs, all 176 comparison points passed. As a control, I tested a temporary version that ignored a reply until the deadline. That version left 14 points unproven and failed the check. The proof covers two-state clocked behavior. The [three cocotb tests](verification/e951ff3/gate-level-tests.xml) also exercised startup, stopped-clock reset and readback on the actual gates.

The [gate-level job](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195/job/150545894930) passed all 2,144 deadline cases, counter rollover, loader lockout, 256 UART payloads, both LIN schedules and the 128-case seeded replay. The [later tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d302f72) then ran on the same downloaded netlist with Icarus 13 and the matching IHP models. They checked the first possible successful status observation and the fixed deadline for each of 192 outcomes. All 192 observations one clock too early were rejected. [Replay log and pin edges](verification/e951ff3/replay.txt)

### How much of the improvement came from software?

All three rows use the same hardware and one start at 25 MHz. The peer misses three requests and answers 20 ns after request four. Times start at the first selection.

| Four-byte program | Fourth select | Match captured | Final release | Timestamp |
|---|---:|---:|---:|---:|
| [Original](../examples/retry.asm) | 2,520 ns | 2,640 ns | 2,680 ns | 81 |
| [Diagnostic](../examples/diagnostic.asm) | 2,400 ns | 2,520 ns | 2,560 ns | 77 |
| [Shorter gap](../examples/fast_retry.asm) | 2,160 ns | 2,280 ns | 2,320 ns | 69 |

The 360 ns saving is three shorter intervals between requests. The successful response still takes 140 ns from reply to release. Of these three images, only the diagnostic supports the original 64-attempt decoder. In the log, `EDGE` reports a time and the resulting pin level. The last `EDGE` gives final release. The last field of `OBS` is the **first** release. [PIO controls and limitations](../bench/as5040/README.md#shortening-the-idle-interval) · [All 54 comparison rows](../bench/as5040/latency.csv)

### Physical results at 50 MHz

| Extracted corner | Worst setup slack | Worst hold slack | Fanout / slew / capacitance violations |
|---|---:|---:|---:|
| [Fast, 1.32 V, −40 °C](verification/e951ff3/fast-corner-checks.rpt) | +11.388 ns | +0.127 ns | 0 / 0 / 0 |
| [Typical, 1.20 V, 25 °C](verification/e951ff3/typ-corner-checks.rpt) | +11.196 ns | +0.323 ns | 0 / 0 / 0 |
| [Slow, 1.08 V, 125 °C](verification/e951ff3/slow-corner-checks.rpt) | +10.875 ns | +0.669 ns | 0 / 0 / 0 |

Compared with `d241c84`, the smallest setup margin increased by 0.187 ns and the smallest hold margin decreased by 0.021 ns, using unrounded values. Standard-cell area rose from 20,141.7 to 20,588.0 µm² (+2.2%). Reported utilization is 1.704% within the same 1,724.160 × 710.640 µm footprint. Clock routing uses 55 buffers, with five stages to all 161 registers. The root drives two loads. The maximum is six. The unconnected output of the single balancing inverter accounts for the unannotated `clkload0/Y` driver. [Clock connections](verification/e951ff3/clock-loads.csv) · [Metrics](verification/e951ff3/metrics.csv)

Setup and hold violations, total negative slack, final routing DRC, LVS, antenna and power-grid violations were zero. [All ten Tiny Tapeout prechecks](verification/e951ff3/precheck.md) passed. Verilator still reports the existing mixed use of `rst_n` for asynchronous control reset and synchronous write inhibition. These are simulation and extracted timing results. Pin timing on fabricated silicon remains unmeasured.

The [downloadable package](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3) preserves the main-branch artifact from LibreLane 3.1.0rc1 on IHP SG13CMOS5L PDK `e73adb4045731ddec21634146d536380057f6a26`.

- Archive SHA-256 `321f666111abf6120a8523abb5ec683cffea8ff3cc5f8187e70691fa306e1f47`
- GDS SHA-256 `89272251fc6646f81d9e3b8a8066ad406d99d4674b08393f7d6d5de72e4411f5`

## Clock fanout fixed · 12 December 2026

The previous layout passed timing and all ten Tiny Tapeout prechecks, yet one clock buffer drove twice its permitted load. In revision [`d241c84`](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d241c844093398f813483114b919e2b435b98076), the clock root drives **two branches**. Even the busiest clock buffer drives only **six loads**. The [full 8×4 Tiny Tapeout build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48935394710) passed, including [all ten prechecks](verification/d241c84/precheck.md), [extracted timing](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48935394710/job/150517019952) and [gate-level diagnostics](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48935394710/job/150517019918).

### Why the change worked

The clock has to reach 161 registers. Each input attached directly to a buffer adds a load. In the [old report](verification/cb3bf22/fast-corner-checks.rpt), `clkbuf_0_clk/X` fed 16 other buffers against a reported limit of eight. I set [`CTS_DISTANCE_BETWEEN_BUFFERS`](../src/config.json) to 40 µm to have OpenROAD place repeaters along the clock tree. The new tree splits the load across more stages. I kept the RTL, 20 ns period, cell library and fanout constraints unchanged. [OpenROAD clock tree synthesis](https://openroad.readthedocs.io/en/latest/main/openroad/cts/README.html) · [LibreLane CTS script](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/scripts/openroad/cts.tcl)

| Direct count from routed Verilog | Previous `cb3bf22` | Revised `d241c84` |
|---|---:|---:|
| Loads on the root buffer | 16 | 2 |
| Most loads on any clock buffer | 16 | 6 |
| Buffer stages to each register | 3 | 5 |
| Clock buffers in the tree | 49 | 47 |
| Register clock inputs reached | 161 | 161 |

The [per-driver counts](verification/d241c84/clock-loads.csv) include downstream buffers, register clock pins and balancing loads. Three inverters in the new tree act solely as loads. Their outputs are unconnected, which accounts for the three unannotated `clkload*/Y` drivers in the reports. The extracted checks below evaluate the actual library and timing limits.

### Timing after routing

| Nominal interconnect at 50 MHz | Worst setup slack | Worst hold slack | Fanout / slew / capacitance violations |
|---|---:|---:|---:|
| [Fast, 1.32 V, −40 °C](verification/d241c84/fast-corner-checks.rpt) | +11.313 ns | +0.147 ns | 0 / 0 / 0 |
| [Typical, 1.20 V, 25 °C](verification/d241c84/typ-corner-checks.rpt) | +11.080 ns | +0.349 ns | 0 / 0 / 0 |
| [Slow, 1.08 V, 125 °C](verification/d241c84/slow-corner-checks.rpt) | +10.688 ns | +0.705 ns | 0 / 0 / 0 |

The smallest setup margin fell by 0.014 ns while the smallest hold margin grew by 0.023 ns. Both stayed positive, with zero setup and hold violations and zero total negative slack. Final detailed-route DRC, LVS, antenna and power-grid violation counts were zero. Standard cells occupied 20,141.7 µm² (1.667% utilization) in the 1,724.160 × 710.640 µm macro. [Extracted metrics](verification/d241c84/metrics.csv)

One existing Verilator warning remains. `SYNCASYNCNET` flags `rst_n` because it clears control registers asynchronously and also inhibits writes to the clocked program store. The reset test confirms that the output returns high with the clock stopped and the loaded program survives reset. Digital simulation cannot characterize analog reset release. [RTL](../src/project.v) · [Reset test](../test/test.py)

### Did protocol behavior change?

The [RTL suite](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48935394697) and [routed simulations](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48935394710/job/150517019918) reproduced the expected results. Gate simulation used functional IHP cell models. The timing margins above come from extracted static timing analysis.

| Diagnostic | Result on the revised layout |
|---|---|
| [Cocotb](verification/d241c84/gate-level-tests.xml) | 3 of 3 passed, including reset during a drive and reading a timeout while selected |
| [Deadline sweep](../test/deadline_sweep.v) and [rollover](../test/timestamp_wrap.v) | 1,953 matches and 191 timeouts across all 64 encodings. Cycle 268 read back as 12. The final address and loader lockout passed |
| [Generated programs](../test/program_matrix.py) | 256 UART payloads, 18 single-load LIN headers, all 60 headers with timed reload, 192 retry decodes and the attempt-65 ambiguity checks passed |
| [Encoder comparison](../bench/as5040/results.csv) | Ten traces agreed with the recorded RTL, gate and emulated PIO results. The 18-byte PIO control passed all nine cases |
| [Fourth reply](verification/d241c84/replay.txt) | At 25 MHz, three timeouts followed by a match at 2,640 ns and release at 2,680 ns with one host start. Halt mode stopped after the first timeout |
| [Seeded replay](verification/d241c84/stress.csv) | All 128 trials matched the earlier CSV exactly, including 55 matches and 73 timeouts for the gate model |

The [GDS workflow](../.github/workflows/gds.yaml) now fails on missing or invalid timing data, negative slack or any fanout, slew, capacitance, setup or hold violation at the required corners. The [same diagnostic](../test/check_timing.py) rejected the previous build at all three corners. [Reproduction instructions](../test/README.md)

### Verified download

The [release package](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-d241c84) preserves the original `tt_submission.zip` from the main-branch build. LibreLane 3.1.0rc1 used IHP SG13CMOS5L PDK revision `e73adb4045731ddec21634146d536380057f6a26`.

- Archive SHA-256 `46e4ed5e884c482c62030f8e5e369d4f7620a1a382ee97e0d49e9a98a229b97b`
- GDS SHA-256 `f720ca5963caf34d8a92b250f0e36d1498f04b105b9ebd8a758a93e535479413`

## Post-route programming experiments

The programs at `0ecddc8` were tested against the released `cb3bf22` gate netlist and the same cell models. The workflow verifies the SHA-256 of each input archive or model. No new routing was needed for these software changes. [RTL run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48933496351) · [Gate and PIO run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48933496390)

| Test | Observed result |
|---|---|
| UART 8N1 | All 256 byte values passed at four clocks per bit |
| LIN header output | 18 of 60 signal IDs fit in one image. All 60 passed with a timed reload at 10 kbit/s |
| Retry diagnostic | 64 attempts × three decision phases decoded correctly. The next attempt repeated the first three timestamps. Silence left the engine running |
| PIO success-only control | 18 bytes, one queued result per successful run. All nine combinations of attempt 1, 4 or 64 and sample 3, 4 or 5 passed in emulation |

## Routed programmable timeout recovery

The 8×4 CMOS5L layout at `cb3bf22` measures 1,724.160 × 710.640 µm. Standard cells occupy 20,874.7 µm² (1.728% utilization). Detailed routing, LVS and antenna checks each reported zero errors. [Tiny Tapeout build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48329202111) · [Extracted metrics](verification/cb3bf22/metrics.csv)

| Extracted timing at 50 MHz | Worst setup slack (ns) | Worst hold slack (ns) |
|---|---:|---:|
| Fast, 1.32 V, −40 °C | +11.318 | +0.124 |
| Typical, 1.20 V, 25 °C | +11.089 | +0.315 |
| Slow, 1.08 V, 125 °C | +10.702 | +0.666 |

Setup and hold violations were zero across all three corners. One maximum fanout violation was present at each corner. The fast-corner report identifies clock buffer `clkbuf_0_clk/X` driving 16 loads against a limit of 8. Maximum slew and capacitance checks passed. [Fast-corner report](verification/cb3bf22/fast-corner-checks.rpt)

At 25 MHz the routed gate netlist recovered from three consecutive timeouts without a second host start. The peripheral replied at 2540 ns, the ASIC recorded the match at 2640 ns, and both the ASIC and emulated RP2040 PIO released chip select at 2680 ns. With halt selected, both engines stopped after one request. [Experiment and pin trace](../bench/as5040/README.md#routed-halt-or-retry-comparison) · [Gate regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48329202111/job/148428991487)

All ten Tiny Tapeout precheck items passed. The independently rearmed 128-case jitter and silence replay also passed, with 55 matches and 73 timeouts on the routed model. [Precheck](verification/cb3bf22/precheck.md) · [Seeded replay results](verification/cb3bf22/stress.csv) · [Verified layout download](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-cb3bf22)

## Routed timestamp readback fix · 9 December 2026

Revision `40dde8f` keeps TX/chip select on `uo[0]` throughout host reads. The dedicated low output nibble carries live status. Hosts read the captured timestamp through the high output nibble with two commands. [Host interface](info.md) · [Physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48268508339)

The routed 8×4 design uses 20,310.4 µm² of standard cells (1.681% utilization). At 50 MHz, the smallest setup margin was +10.902 ns and the smallest hold margin was +0.127 ns. Setup, hold, detailed-route DRC and LVS error counts were zero. The clock root drove 16 loads against its limit of 8. [Metrics](verification/40dde8f/metrics.csv) · [Clock fanout report](verification/40dde8f/fast-corner-checks.rpt)

An odd timeout timestamp released chip select in the previous implementation. The same regression failed on the old RTL and passed on the revised RTL and routed gates. The gate-level tests also read `0x85` repeatedly with chip select held low. All ten encoder scenarios reproduced the recorded verdict, timestamp and response timing with monitoring through the host read. [Gate-level diagnostics](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48268508339/job/148216780725) · [Cocotb results](verification/40dde8f/gate-level-tests.xml)

All ten Tiny Tapeout precheck items passed. The release archive SHA-256 is `e01bab1dd4a1c98883c9a77904b0c7f0b20d6832537732c6dc132f48db5b6927`. [Precheck results](verification/40dde8f/precheck.md) · [Verified layout download](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-40dde8f)

## Previous verified build · 9 December 2026

Revision `6e6e6f8` fits the 8×4 allocation, meets the 50 MHz timing constraint and passes all 10 Tiny Tapeout precheck items. The UART and bounded wait–capture–response programs passed on the routed netlist. LibreLane 3.1.0rc1 used IHP SG13CMOS5L PDK revision `e73adb4045731ddec21634146d536380057f6a26`. [Successful build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48241314828) · [Verified layout download](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6e6e6f8)

| Physical measurement | Final result |
|---|---:|
| LEF macro footprint | 1,724.160 × 710.640 µm |
| Standard cells | 1,014 |
| Standard-cell area | 20,540.8 µm² |
| Flow-reported utilization | 1.700% |
| Detailed-route DRC errors / LVS errors / antenna violations | 0 / 0 / 0 |
| Setup / hold violations | 0 / 0 |
| Maximum slew / capacitance violations | 0 / 0 |

| Nominal interconnect corner | Worst setup slack (ns) | Worst hold slack (ns) |
|---|---:|---:|
| Fast, 1.32 V, −40 °C | +11.400 | +0.130 |
| Typical, 1.20 V, 25 °C | +11.215 | +0.336 |
| Slow, 1.08 V, 125 °C | +10.908 | +0.692 |

**Clock fanout in this revision.** The clock-tree root `clkbuf_0_clk/X` drove 16 loads against a fanout limit of 8. Revision `d241c84` resolved this issue. The Pages viewer was skipped for the private repository. The GDS is included in the downloadable package. [Raw metrics](verification/6e6e6f8/metrics.csv) · [Fast-corner report](verification/6e6e6f8/fast-corner-checks.rpt) · [Precheck results](verification/6e6e6f8/precheck.md)

**Routed functional diagnostics.** Both cocotb tests passed at a 20 ns clock. They verify UART output at two bit periods, match and timeout behavior, timestamp readback, assertion of reset with the clock stopped, and replay after reset. The standalone gate tests also passed all 1,953 match and 191 timeout cases across the 64 deadline encodings. A full 16-word image captured cycle 268 as timestamp 12, rejected a write while busy and halted at address 15. These tests use functional cell models. Timing margins above come from extracted static timing analysis. [Gate-level job and sweep output](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48241314828/job/148109794134) · [Cocotb results](verification/6e6e6f8/gate-level-tests.xml)

The release preserves the original `tt_submission.zip` from this run. Its SHA-256 is `e66d7e9637fba215c1e000fc936e67b767e370d970e4de7afef8be7757104161`. The enclosed GDS SHA-256 is `0d8fbb65073f5127333f16fe79881ed4e658fc9cd5dba4b36e7a8eed35b85c0f`.

## First routed prototype

Tiny Tapeout routed the 16-byte program engine on IHP SG13CMOS5L with LibreLane 3.1.0rc1. At revision `dd60524`, the 8×4 layout passed physical precheck and static timing at 50 MHz. Gate-level simulation exposed a startup failure. [Build, reports and failing waveform](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48220818493)

| Measurement | Result |
|---|---:|
| LEF width × height | 1,724.160 × 710.640 µm |
| Standard-cell area | 20,874.7 µm² |
| Reported instance utilization | 1.728% |
| Detailed-route DRC errors / LVS errors / antenna violations | 0 / 0 / 0 |
| Tiny Tapeout precheck | All 10 reported checks passed |
| Maximum fanout violations | One clock-tree driver at each corner. The fast-corner report lists 16 loads on `clkbuf_0_clk/X` against a limit of 8. |

### Extracted timing at a 20 ns clock period

| Nominal interconnect corner | Worst setup slack (ns) | Worst hold slack (ns) |
|---|---:|---:|
| Fast, 1.32 V, −40 °C | +11.407 | +0.148 |
| Typical, 1.20 V, 25 °C | +11.223 | +0.349 |
| Slow, 1.08 V, 125 °C | +10.926 | +0.705 |

Setup and hold violation counts and total negative slack were zero. The maximum slew and load capacitance checks also reported zero violations. The utilization figure excludes filler cells. The host loader and the two-stage trigger synchronizer have different input timing assumptions. The digital simulation tests clock-sampled trigger arrival, and does not measure analog metastability or silicon performance.

### Failure and reproduction

The RTL regression passed. On the routed netlist, the duration counter read `0xx0x0` after reset in the first UART test. Unknown bits propagated to the program counter and then to TX at 185 ns. A local replay using the submitted netlist, the PDK revision recorded in `tt_submission/pdk.json` and Tiny Tapeout's Icarus 13.0 reproduced the failure. Eight reset clocks also reproduced it. Both original gate-level tests failed. The separate viewer job received a GitHub Pages 404 while deploying the viewer.

Revision `4d55f9b` clears the duration counter on idle clocks, including the start edge, and increments it only while an instruction continues. The reset still acts on the rising clock edge. The cocotb test clock now matches the 20 ns physical constraint. [Change](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/4d55f9b8f8e23f3a8d5fab54d71fc72c3e6b3223) · [New physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48235697388)

### RTL diagnostics

The tests exercise two UART bytes at different bit periods, early and last-sample matches, timeout, timestamp readback and reset during a 64-cycle drive followed by replay. A separate sweep covers every 6-bit deadline encoding and each trigger position through one cycle past the deadline. Its independent cycle-count calculation includes the two synchronizer stages. All 1,953 match and 191 timeout cases passed on the revised RTL. [Diagnostic source](../test/deadline_sweep.v) · [RTL test run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48235697359)

A second image reaches all 16 addresses. It attempts to overwrite its final HALT during execution, crosses the 8-bit counter rollover, and matches on the final allowed sample at cycle 268. It returned timestamp 12 and halted at address 15. [Test source](../test/timestamp_wrap.v) · [RTL test run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48236190216)

A two-state Yosys proof compared the RTL before and after the counter change. Starting with identical arbitrary program memory, one reset edge establishes equal observable state. An induction step proves every subsequent common input preserves that equality. Both checks passed with Yosys 0.52. The model allows the private counter to differ while idle. Four-state startup in the physical netlist is checked separately by gate-level simulation. Reproduce the proof from a checkout with history using `python test/prove_counter_change.py`. [Proof](../test/prove_counter_change.py)

## Second routed prototype

At revision `4d55f9b`, the duration counter cleared to `000000` on reset, but the four-bit program counter read `00x0` and TX became unknown on the first drive instruction. Both official gate-level tests failed. A local Icarus 13.0 replay of the submitted gate netlist reproduced the UART failure. The two-state equivalence proof above and the four-state gate test answer different questions. [Second build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48235697388)

This layout fit the same footprint, used 21,023.5 µm² of standard cells and reported 1.740% utilization. At 50 MHz its minimum setup slack was +10.920 ns and minimum hold slack was +0.147 ns. Detailed routing and LVS reported zero errors, and all 10 precheck items passed. The clock root still drove 16 loads against the fanout limit of 8.

Revision `6e6e6f8` gives all control registers a dedicated asynchronous reset and keeps the program store clocked and writable only while halted. Its reset regression checks that TX returns high before another clock edge and then replays the loaded image. The local technology-mapped smoke test, deadline sweep and rollover diagnostic passed before routing. [Reset change](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/6e6e6f8684b0ed6e4826fdde2a66bd7724bb7d06) · [RTL run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48241314925) · [Physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48241314828)
