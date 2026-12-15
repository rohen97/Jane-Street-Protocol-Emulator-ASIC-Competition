# AS5040 encoder selection on the ASIC and RP2040 PIO

The ASIC used **3 bytes** and the RP2040 PIO implementation used **20 bytes** to select an encoder, detect its reply by a deadline and record the sample number. Both implementations sampled at **40 ns** resolution. Both released chip select **140 ns after the reply** for the two reply phases in the table. The ASIC made the timestamp available one or two clocks earlier in those cases. [Measurements](results.csv) · [GitHub reproduction](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195/job/150545894930)

## The peripheral exchange

Pulling the AS5040 magnetic encoder's chip select (CSn) low activates its data output (DO) high within 100 ns. Returning CSn high ends the selection. I used this initial exchange as a presence probe. The peer starts deselected with DO pulled low, drives DO high after the specified delay from the observed falling CSn edge, and stays silent in the missing-reply case. The serial clock stays idle throughout. Reading the angle and checking its status or parity would require the subsequent clocked transfer. [AS5040 datasheet, SSI timing characteristics and Figure 21](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=14)

## Observed results

Times below start at the falling CSn edge. “Result ready” is the earliest clock edge at which the ASIC has latched its verdict and timestamp, or the PIO RX FIFO has the timestamp and CSn carries the verdict. Host bus access, CPU scheduling and pad propagation are outside these measurements. The last column gives latency from the DO reply itself to CSn release.

| Peer behavior | Timestamp in clocks, both | ASIC result ready | PIO result ready | CSn released, both | DO to CSn release, both |
|---|---:|---:|---:|---:|---:|
| DO high at 20 ns | 3, match | 120 ns | 200 ns | 160 ns | 140 ns |
| DO high at 100 ns, final allowed sample | 5, match | 200 ns | 240 ns | 240 ns | 140 ns |
| DO stays low | 5, timeout | 200 ns | 240 ns | Held low | — |

The released gate netlist matched the RTL exactly on all ten input traces. The seven extra traces exercise the middle sample and both sides of the raw-input capture boundaries. Moving the reply from 119 ns to 121 ns changes the outcome from a match to a timeout on both engines. Those two deliberately late inputs test the digital cutoff. The encoder's own specified maximum is 100 ns. Latency depends on the arrival phase within the clock period. [All 30 observations](results.csv)

## Comparing the two programs

| | Protocol emulator ASIC | RP2040 PIO |
|---|---|---|
| Executed program image | 3 one-byte words out of 16 | 10 two-byte words out of 32 shared instruction slots |
| Input sampling | Actual two-register input path, 25 MHz clock | Modeled two-register GPIO synchronizer, 25 MHz system clock, SM divider 1 |
| Success | DRIVE LOW, bounded WAIT, then HALT returns CSn high | Conditional jumps select the sample number. Side-set releases CSn, and autopush places the number in the FIFO. |
| Timeout | WAIT captures cycle 5 and halts with CSn low | Autopush reports cycle 5 and the state machine holds CSn low in a terminal loop. |

The ASIC image is `00 84 C0`. The middle byte requests five samples. Its hardware records the run clock on either outcome. The PIO program specializes its branches to the three physically reachable success samples, and uses hardware wrap to save a jump. Its FIFO word and stable CSn level together encode the same timestamp and outcome. Both sizes count resident instruction bytes, excluding host setup, test software and result storage. The 17-byte difference measures these two programs on this workload. Other PIO implementations and clock configurations can make different tradeoffs. [ASIC image](probe.hex) · [PIO assembly](probe.pio)

The first ASIC drive and the first PIO side-set occur at time zero. The possible raw-input sampling edges are at 40, 80 and 120 ns. The synchronized values reach the decision logic at 120, 160 and 200 ns. A high on the final decision edge wins. In the PIO emulator, the input callback supplies the pin level from two system clocks earlier. Side-set and FIFO observations are associated with the edge executing the instruction. The PIO model starts with an empty RX FIFO and CSn high. [RP2040 datasheet, §§3.5.4–3.5.6](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) · [Emulator](https://pypi.org/project/rp2040-pio-emulator/0.88.0/)

**Reading a timeout with the encoder selected.** A timeout holds CSn low until the host intervenes. Revision `40dde8f` dedicates `uo[0]` to TX/CSn. The host reads the timestamp through `uo[7:4]` in two accesses. The probe monitors every CSn transition while the host selects both halves of the timestamp, clocks the engine, and returns to status. An odd timeout timestamp made the original layout release CSn during this sequence. The regression checks both the selected state after timeout and the deselected state after success. Measurements on a physical encoder, RP2040 board and fabricated ASIC remain open. [Host read sequence](../../docs/info.md)

## Reproduction

From the repository root, these commands run the ASIC RTL in Icarus Verilog and the assembled PIO program in the pinned emulator. The runner checks each observed verdict, timestamp and response edge against the expected handshake.

```sh
python -m pip install -r bench/as5040/requirements.txt
python bench/as5040/run.py
```

The GitHub workflow adds the released gate netlist from revision `e951ff3`, verifies the archive and PDK model checksums, and compares its output with the committed CSV. A local full run uses the same command with `--netlist PATH --models UDP_VERILOG STDCELL_VERILOG`. The gate simulation uses Icarus 13.0 with functional cells. The separate 50 MHz static-timing report characterizes the routed design. [Workflow](../../.github/workflows/handshake.yaml) · [Verified layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3) · [Physical results](../../docs/physical-results.md)

## Original halt-on-timeout comparison

At 25 MHz the peer ignored the first three chip-select assertions and was configured to respond 20 ns after the fourth. Each engine started once with the clock running. A control trial with a first-request reply confirmed that the original ASIC and PIO programs both released chip select at 160 ns.

| Implementation | Select assertions (ns) | Outcome |
|---|---|---|
| ASIC RTL and released gate netlist | 0 | Timeout recorded at 200 ns. Chip select stayed low throughout the 4 µs observation. |
| Original one-shot RP2040 PIO program | 0 | One timeout. The state machine stayed in its terminal loop with chip select low. |
| RP2040 PIO retry program | 0, 840, 1680, 2520 | Three timeouts, then a match. Fourth reply at 2540 ns, chip select released at 2680 ns. |

The original ASIC configuration halts on timeout, so the peripheral never receives a second request. The PIO comparison uses the same hardware model with a different timeout handler that releases chip select, waits, and branches back. The run used all four RX FIFO slots. Longer unattended bursts would need a result-draining or overflow policy. These are digital simulation results. [Executable test](back_to_back.py) · [Retry program](retry.pio) · [Verified run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48327830622)

## Routed halt-or-retry comparison

Revision `cb3bf22` introduced a timeout policy selected at start. I repeated the experiment on the revised clock tree in `d241c84` and the cleaned-up sequencer in `e951ff3`. The same 25 MHz simulated encoder ignored three requests and drove its reply high 20 ns after the fourth select. Time zero is the first falling chip-select edge. There was one host start and no intervening host commands.

| Program | Select times (ns) | Release times (ns) | Result |
|---|---|---|---|
| Routed ASIC, halt mode | 0 | None in observation window | Stopped at its first deadline, 200 ns |
| One-shot PIO | 0 | None in observation window | One timeout |
| Routed ASIC, retry mode | 0, 840, 1680, 2520 | 200, 1040, 1880, 2680 | Three timeouts, then match at 2640 ns |
| PIO retry | 0, 840, 1680, 2520 | 280, 1120, 1960, 2680 | Three FIFO timeout reports followed by a match on sample three |

Both retry programs therefore released the final transaction 140 ns after the peripheral asserted its reply. On the first three transactions the ASIC released the line 80 ns earlier. Its timestamp register held the latest verdict (81 clocks from program start). PIO retained all four reports. The ASIC ran four instruction bytes, and the PIO retry program occupied 11 16-bit instruction words. These latency figures come from functional simulation with 40 ns clocks. The layout's 20 ns clock constraint was checked separately with extracted static timing.

[Reproduction script](back_to_back.py) · [Routed regression log](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195/job/150545894930) · [Captured pin trace](../../docs/verification/e951ff3/replay.txt)

## Shortening the idle interval

The original comparison held the request period at 840 ns. For a second experiment I held the **time deselected after a miss** at 520 ns on both engines. The [AS5040 timing table](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=14) requires at least 500 ns high. At 25 MHz the smallest whole number of clock periods above that minimum is 13. The [ASIC program](../../examples/fast_retry.asm) drives high for 12 clocks after the release edge. The [PIO program](fast_retry.pio) spends one cycle on its jump and 12 on its delay. Both spend 13 clock periods high. The test rejects an intentionally invalid 480 ns gap.

| Program | Miss releases at | Request interval | Fourth select | Fourth reply | Final release |
|---|---:|---:|---:|---:|---:|
| ASIC, original | 200 ns | 840 ns | 2,520 ns | 2,540 ns | 2,680 ns |
| PIO, success only | 240 ns | 840 ns | 2,520 ns | 2,540 ns | 2,680 ns |
| ASIC, shorter gap | 200 ns | 720 ns | 2,160 ns | 2,180 ns | 2,320 ns |
| PIO, shorter gap | 240 ns | 760 ns | 2,280 ns | 2,300 ns | 2,440 ns |

The first column of times is relative to each silent request. The final three columns start at the first select. The peer answers 20 ns after the fourth select. In the equal-gap trial this ASIC program releases each miss one clock earlier, saving 120 ns over three misses compared with this PIO program. The valid reply takes 140 ns to release on both. This comparison applies to these implementations and phases. Pad delays, board skew and physical clock tolerance are outside the simulation.

The [benchmark](back_to_back.py) records both falling and rising CSn edges. It tests requests 1, 4 and 64, with delays of 20, 60 and 100 ns, on RTL, functional gates and emulated PIO, for both schedules. All 54 rows appear in [latency.csv](latency.csv). The `asic_capture_ns` column is specific to the ASIC's internal verdict and is empty for PIO. The CSV records final release separately from the first release in the legacy `OBS` line. [GitHub replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48944378859)

## Success-only PIO control

The 22-byte PIO program spends an instruction pushing a result even on a miss. A second version combines release and retry in one delayed jump and only pushes after a match. The assembled image occupies nine words (18 bytes). In emulation I checked request numbers 1, 4 and 64 with replies at 20, 60 and 100 ns. All nine cases returned the correct winning sample, released 140 ns after the reply and used one FIFO word. Misses released select after 240 ns. Requests remained 840 ns apart. [Program](success_only.pio) · [Reproduction](back_to_back.py) · [Verified run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195/job/150545894930)

In the original FIFO program the testbench observes the select pin at the instant each report arrives. The FIFO stores the sample number alone. A timeout and a match on the fifth sample both store 5. In the retry program a terminal success can be inferred from the transaction sequence. Neither program size is claimed to be a minimum. The [diagnostic ASIC image](../../examples/diagnostic.asm) uses a different request interval and is excluded from the 840 ns comparison.

## Could PIO remove the time difference?

I changed the [PIO program](early_release.pio) so the last pin test also raises chip select. The side-set action happens for either branch outcome. The model samples the input through two clock stages, so it can still recognize a reply on that test. This version uses nine words. I shortened the following jump delay to keep exactly 520 ns high on a miss.

| Reply after selection | ASIC short-gap release on request 4 | PIO with hold | PIO with early release |
|---|---:|---:|---:|
| 20 ns | 2,320 ns | 2,440 ns | 2,320 ns |
| 60 ns | 2,360 ns | 2,480 ns | 2,360 ns |
| 100 ns | 2,400 ns | 2,520 ns | 2,360 ns |

I measured from the first falling edge to the last release. The new PIO program has the same 720 ns request interval as the short ASIC program. It also releases 40 ns earlier on a final-sample success. That changes the behavior a device sees. If a host needs the original one-clock hold after every match, that substitution changes the test. If early release is acceptable, I would use the faster PIO program. The chart for [the original 64 runs](retry64.csv) applies to the hold version only.

## Give PIO the same diagnostic job

I wrote a separate [PIO diagnostic](diagnostic.pio) to report both the attempt and the reply sample in a single FIFO word. The program initializes X to all ones and decrements it after each miss. It puts the low six bits of X and a two-bit sample code from Y into an eight-bit value. Configure left shifting and auto-push after eight bits. The host recovers `attempt = 64 − (word >> 2)` and `sample = 3 + (word & 3)`.

| 25 MHz, 64 attempts, four phases | [ASIC late probe](../../examples/late_probe.asm) | [RP2040 PIO](diagnostic.pio) |
|---|---:|---:|
| Resident instructions | 4 × 8 bits | 15 × 16 bits |
| Time from first select to next after a miss | 800 ns | 800 ns |
| Selected / deselected on a miss | 240 / 560 ns | 280 / 520 ns |
| Successful release after selection, samples 3 through 6 | 160 / 200 / 240 / 280 ns | 160 / 200 / 240 / 280 ns |
| What the host reads | Byte timestamp and success status | One FIFO word with an eight-bit report |

I tested each position with replies at 20, 60, 100 and 140 ns. The last is deliberately late for the encoder. The ASIC [pin test](../../test/program_matrix.v) drives at the half-cycle before the chosen input edge. The [PIO emulator](back_to_back.py) samples the modeled device with the same two clocks of latency. Both yield 256 distinct outcomes. I compare select edges, successful release, and the information delivered. The time to read the result, host setup, FIFO depth, energy and silicon area are outside this comparison. Neither implementation claims a minimum program size. PIO can handle much more general programs.

Reproduce both controls with `--sweep` on the [recovery test](back_to_back.py) using the netlist and cell models from the [pinned workflow](../../.github/workflows/handshake.yaml). The existing 192-row CSV retains its original three series. The two new controls check every edge and report separately in the job log.
