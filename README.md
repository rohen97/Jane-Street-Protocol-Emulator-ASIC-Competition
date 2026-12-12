# Programmable protocol emulator

Jane Street ASIC competition · IHP CMOS5L · Tiny Tapeout 8×4 · 50 MHz timing target

[Run the examples](examples/README.md) · [RTL](src/project.v) · [Instruction set and pins](docs/info.md) · [Verification reports](docs/physical-results.md) · [Download the layout](https://github.com/rohen97/protocol-emulator-asic/releases/tag/prototype-8x4-d241c84)

## When a sensor finally answers, what did we miss?

Imagine a sensor that answers immediately on one board and only on the fourth try on another. Both boards eventually show a green light. If all we save is “success,” the person debugging the second board loses the most useful clue.

We built a chip that can run a small program on its pins, give a peripheral a deadline and try again without asking the host. Then we tried a harder experiment. **Could a host recover both the number of missed requests and the timing of the final reply from one eight-bit timestamp?**

Yes, within a known observation window. We changed one byte of the program already running on our released layout. The host could distinguish all **64 attempts × 3 reply times** in simulation. We also ran the first case that breaks the method. Attempt 65 looks exactly like attempt one. [Routed simulation](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48935394710/job/150517019918) · [Decoder](tools/decode_retry.py)

## What the same layout can do

We tested how far software could take the chip after routing. Each row uses the same gate netlist. The host changes the program bytes and supplies the clock.

| Program | What the test checks | Result |
|---|---|---|
| UART transmitter | Start bit, eight data bits and stop bit for every possible payload | 256 of 256 bytes passed |
| LIN commander header | Break, delimiter, sync byte and identifier with parity at 10 kbit/s | 18 of 60 signal IDs fit in one load. All 60 passed with one timed reload per header |
| AS5040 presence probe | Accept a reply on the last allowed sample, distinguish silence and retry | Three missed requests followed by a successful fourth, with one host start |
| Retry diagnostic | Read the attempt number and winning sample at a fixed time | 192 of 192 combinations decoded correctly |

These are digital simulations. The LIN example ends at the header. The AS5040 example checks whether the encoder responds to selection. Reading an angle would require a subsequent clocked transfer. [Testbench](test/program_matrix.v) · [Host-side checks](test/program_matrix.py) · [Peripheral model](bench/as5040/README.md#the-peripheral-exchange)

## From wires to instructions

A UART receiver recognizes a start bit because a wire goes low and stays low for a known time. The next eight bits carry data. A high stop bit ends the frame. A transmitter therefore needs two basic operations, **hold low** and **hold high**. Consecutive equal bits can share one instruction.

A sensor adds uncertainty. We can schedule exactly when to select it, but the sensor chooses when to answer. Our third operation, **wait for high**, inspects the synchronized input for a specified number of clocks. On the last allowed sample, a high input still wins. The chip records the decision and its time on the same clock edge. The fourth operation, **halt**, raises the output and stops execution.

A host loads up to 16 one-byte instructions. The top two bits select the operation. Six bits encode a duration of one to 64 clocks for a drive or wait. The host also chooses what happens on timeout. A debugger can stop with the pin held at its last level (`0x20`). An unattended probe can release the pin high and restart at address zero (`0x30`). Each wait has a deadline. Persistent silence in retry mode keeps the engine running until reset or deselection. [Programming reference](docs/info.md) · [Assembler](tools/assemble.py)

## Four bytes, four requests

The AS5040 magnetic encoder normally drives its data output high within 100 ns of selection. Our simulated peer counted the falling edges of chip select. It ignored the first three requests, then answered 20 ns after the fourth. A controller that stopped early could never receive that reply. [AS5040 datasheet, SSI timing](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=14)

```text
HIGH 15       # keep the device deselected between requests
LOW 1         # select the device
WAIT_HIGH 5   # accept a synchronized reply through sample five
HALT          # release the device after a match
```

At 25 MHz a clock lasts 40 ns. Both the ASIC and our RP2040 PIO programs selected the device at 0, 840, 1680 and 2520 ns. The reply arrived at 2540 ns. The ASIC recorded a match at 2640 ns. All three programs released the device at 2680 ns.

| Implementation | Resident instructions | Release after a silent request | What gets recorded |
|---|---:|---:|---|
| [ASIC retry](examples/retry.asm) | 4 bytes | 200 ns | Latest verdict and run timestamp |
| [PIO, success only](bench/as5040/success_only.pio) | 18 bytes | 240 ns | Winning sample |
| [PIO, report each attempt](bench/as5040/retry.pio) | 22 bytes | 280 ns | One sample number per attempt in the four-word receive queue |

We added the smaller PIO program because storing every attempt costs instructions. Its delayed jump combines release and retry. It also recovered on request 64 without filling the queue. The measured ASIC advantage is a **14-byte reduction against the smaller program** at the same final release time on this exchange. The ASIC implements the wait, capture and retry policy in hardware. The comparison counts resident program bytes and excludes host setup, result storage and the cost of that hardware. [Comparison, traces and limitations](bench/as5040/README.md#routed-halt-or-retry-comparison)

## Recovering the missing attempts

We first considered adding a hardware counter. Then we noticed that every unanswered request already costs a known amount of time. If we pick the interval carefully, the timestamp can tell us how many times the program ran.

In the [diagnostic program](examples/diagnostic.asm), change `HIGH 15` to `HIGH 14`. A failed attempt now lasts exactly 20 clocks, including the select and five wait samples. This changes the interval between requests to 800 ns. A reply that starts after selection can reach the decision logic on sample 3, 4 or 5 because it passes through two input registers.

```text
timestamp = (14 + 20 × missed requests + winning sample) modulo 256
```

For example, a timestamp of **77** means three misses followed by a match on sample three. The first 14 clocks are the initial high interval. The three misses cost 60 clocks. The remaining three clocks identify the reply.

Why does this still work after the timestamp wraps? Subtract 17 and keep the low eight bits. The remainder on division by four identifies the reply phase because each miss adds a multiple of four. The quotient advances by five for every miss and wraps at 64. Five and 64 have no common factor, so the quotient visits every possible value before repeating. The host can undo that step by multiplying by 13, since 5 × 13 equals 65.

**The host must enforce the window.** At 25 MHz it can check status 1,281 execution clocks after start (51.24 µs). A halted match can then be read safely. A running engine means the window expired. The decoder rejects late observations. A timestamp alone cannot distinguish attempt 65 from attempt one. This technique assumes a quiet input before each selection and a fixed program. It provides a retry count and the last sample, with no record of earlier signal levels. [Worked example and boundary tests](examples/README.md#decode-a-retry)

## A protocol we added after routing

LIN, a serial bus used in vehicles, makes the memory limit visible. Its header begins with 13 low bits, one high delimiter and an alternating sync byte. The protected identifier that follows includes two parity bits. Long runs of identical bits are cheap to encode. Alternating bits use more instructions. [LIN 2.2A, §§2.3.1–2.3.2](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/16-bit/18786/3/LIN_Specification_Package_2.2A.pdf#page=31)

At four clocks per bit, 18 signal identifiers fit directly. For the remaining cases the program finishes the sync field with the line high. The host loads a second program during that idle time and starts the identifier. The longest schedule uses 149 clocks at 40 kHz, or 3.725 ms. The test checks the pin levels, the idle interval while loading and the 4.76 ms header limit at 10 kbit/s. This costs a precisely timed host intervention. The encoder retry example remains autonomous. [Generate a header](examples/README.md#generate-uart-and-lin-programs)

## What the research changed

- **What belongs on the chip?** The Arnold research chip uses an embedded FPGA for flexible sensor interfaces. Talala and colleagues demonstrated a custom optical sensor interface on RP2350 programmable I/O. Both show the value of moving timing-sensitive work close to the pins. Our narrower experiment asks how much a fixed instruction set can express after fabrication. [Arnold](https://arxiv.org/abs/2006.14256) · [Talala et al., IEEE Sensors Letters, 2025](https://doi.org/10.1109/LSENS.2025.3597731)
- **Which work does the host still do?** Hubacz and colleagues compared industrial controller functions implemented with PIO and software. That distinction matters here. We report the LIN reload explicitly and compare PIO implementations with different reporting duties. [Hubacz et al., 2026](https://doi.org/10.14313/par_259/29) · [RP2040 datasheet, chapter 3](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf)
- **How do we reproduce a failure?** Pico de Gallo's loopback examples suggested an independent peer. The Linux I²C fault injector supplied a precedent for deliberate disruption. The CHESS paper offers a useful analogy from software testing. Controlling event order makes a rare failure easier to replay. Our tests control the time of a reply relative to a real select edge. [Pico de Gallo](https://github.com/OpenDevicePartnership/pico-de-gallo/tree/3a6654a88cc5052c2537b4433741f5a1228f7f0e/crates/pyco-de-gallo/examples) · [Linux fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) · [Musuvathi et al., OSDI 2008](https://www.microsoft.com/en-us/research/publication/finding-and-reproducing-heisenbugs-in-concurrent-programs/)
- **Where does simulation stop?** A real input changing near a clock edge can leave a register temporarily unsettled. The two-stage synchronizer reduces that risk. Our digital tests measure the decision after synchronization. A physical experiment would be needed to measure the probability of an ambiguous sample. [Chaney and Molnar, 1973](https://doi.org/10.1109/T-C.1973.223730)

Tiny Tapeout supplied the Verilog template, shuttle interface and build infrastructure. The design record traces how pico-ice, OpenRPDK28 and other open-source work informed the prototype. [Sources and implementation history](docs/provenance.md)

## How verification changed the design

**Startup.** Two early layouts passed physical checks and failed the first UART frame in gate simulation. Uninitialized counter bits propagated to the output. Explicit control-register reset and a reset-during-transmission regression addressed the fault. [Failure history](docs/physical-results.md)

**Reading a result.** An odd timestamp could accidentally release the selected device during a host read. The revised interface dedicates the lower output bits to status and select. The host reads the timestamp in two halves while the test watches for an unintended edge. [Readback test](test/test.py)

**Deadline boundaries.** An independent sweep checked 1,953 matches and 191 timeouts across all 64 deadline encodings. A rollover test confirmed that cycle 268 reads back as 12. A separate seeded replay included bursts of silence and jitter, producing 55 matches and 73 timeouts across 128 independently started trials. [Deadline sweep](test/deadline_sweep.v) · [Rollover](test/timestamp_wrap.v) · [Seeded results](docs/verification/d241c84/stress.csv)

**Clock fanout.** The old layout passed precheck even though one clock buffer drove 16 loads against a limit of eight. We changed the clock buffer spacing and routed the same RTL again. The root now drives two loads and the busiest buffer drives six. All three timing corners reported zero fanout violations. Layout `d241c84` passed all ten prechecks. At 50 MHz its smallest setup and hold margins were +10.688 ns and +0.147 ns. We now check the electrical limits on every build. [Layout and precheck](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48935394710) · [Before and after](docs/physical-results.md) · [Gate tests](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48935394710/job/150517019918)

## Reproduce the results

From the repository root, use Python 3.10 or later, Icarus Verilog and a POSIX shell.

```sh
sh examples/run.sh
python3 -B test/program_matrix.py
```

The first command checks two UART frames, deadline behavior and the fourth reply. The second compiles new programs and exercises the chip through its pins. The GitHub workflow downloads the released netlist, verifies its checksum and repeats the program tests at gate level. [RTL regression](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48935394697) · [Gate and PIO workflow](.github/workflows/handshake.yaml)

## What we would improve next

1. **Make recovery safe for an absent device.** Add a programmable retry limit, an explicit exhausted status and a saturating attempt counter. That would remove the host deadline and distinguish a long outage from a first-try success.
2. **Give software more control over the pins.** The current engine has one timed output and one sampled input. A second output and a shift register would let us clock out the encoder's angle and check parity. A larger program store could remove the LIN reload. Both changes need fresh area, timing and fanout measurements.
3. **Measure real timing uncertainty.** Start with repeatable fault schedules and a fixed seed. Then sweep a physical peer across a clock edge and measure the distribution of captured samples. That is where nondeterminism becomes useful. A saved trace should still reproduce the controller's digital decision.

## AI assistance

Codex assisted with source review, design alternatives, RTL, the assembler, tests, debugging, flow execution and writing. The repository includes the comparison programs, failed iterations, raw measurements and open issues so readers can audit the claims. [Verification archive](docs/verification/d241c84)
