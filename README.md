# A programmable protocol emulator that reveals missed replies

Jane Street Protocol Emulator ASIC Competition · IHP CMOS5L · Tiny Tapeout 8×4

[Run my demo](#reproduce-the-results) · [RTL](src/project.v) · [Instructions and pins](docs/info.md) · [Assembler](tools/assemble.py) · [GDS and precheck](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195) · [Review guide](docs/submission.md)

## What does a pass hide?

Two boards pass the same sensor test. On one, the sensor replies immediately. On the other, it ignores three requests and answers the fourth. If the test only records the final result, both boards go in the same box.

I want to know which board to put back on the bench. I built a chip that can retry on its own and still tell me **how many requests went unanswered and when the reply arrived**. I give it a four-byte program. When it stops, I read a status code and one byte of time.

Here is what my [first diagnostic](examples/diagnostic.asm) saw in simulation.

| Board | Final result | Timestamp | What I could recover |
|---|---|---:|---|
| A | Pass | 17 | First request, sample 3 |
| B | Pass | 77 | Fourth request, sample 3 |

Both sensors were equally quick on the request that worked. On board B, I would investigate why three requests went unanswered before looking at response speed.

**I want the chip to stay useful when a different sensor lands on my bench.** So I froze the layout and tried two things I had never designed a dedicated circuit for. I recovered 256 distinct outcomes from that one timestamp, then used the same chip to transmit a sensor reading and capture a corrupted copy.

I verified both experiments on the released gate netlist in simulation. I have not measured fabricated silicon.

## From wires to instructions

I started with a question. Who decides when a wire changes?

For a UART byte, I decide every transition in advance. I need only `LOW` and `HIGH` with a duration. For a sensor reply, the other device chooses the time. I added `WAIT_HIGH` with a deadline. If the input is high on the last allowed sample, the reply wins. On that same clock edge I record the time and decide whether to continue, stop or retry. A fourth instruction, `HALT`, releases the output high and stops.

![A blue host loads the program. An orange reply passes through two registers. The sequencer controls the green output and stores a purple timestamp.](docs/figures/architecture.png)

I used two bits for the action and six for a duration of 1 to 64 clocks. The next action starts without a spare fetch clock. The host can change any of the **16 program bytes** while the chip is stopped. It can also choose whether a timeout should freeze the pins for inspection or release the device and try again. [Circuit](src/project.v) · [Loading and readback](examples/README.md#load-another-waveform-or-deadline)

## How I fit 256 outcomes in one byte

I modeled the first exchange with an AS5040 magnetic encoder. Pulling select low asks it to respond. I tested whether its data line rises. Reading the angle would need a separate clocked transfer. [Encoder timing, page 14](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=14)

My first diagnostic waited five samples. With a 25 MHz clock and two input registers, a fresh reply could first appear on sample 3, 4 or 5. A reply at 119 ns just made it. A reply at 121 ns looked like silence. I wanted to preserve that difference.

I moved one clock from idle time into the wait. The [new program](examples/late_probe.asm) still makes one request every 800 ns after a miss.

```text
HIGH 13       # keep the sensor deselected between requests
LOW 1         # ask it to reply
WAIT_HIGH 6   # include one sample beyond the original window
HALT          # release after a match
```

| Simulated reply after selection | 119 ns | 121 ns | 159 ns | 161 ns | Silence |
|---|---:|---:|---:|---:|---:|
| Original diagnostic | 5 | Miss | Miss | Miss | Miss |
| New diagnostic | 5 | **6** | **6** | Miss | Miss |

Sample six tells me a reply fell outside my old digital window. It cannot tell me whether every sensor met the datasheet's 100 ns limit. A reply after the new window still looks like a miss.

The useful insight was that **every miss costs exactly 20 clocks**. I can recover the number of misses from the timestamp if I choose the interval carefully. In this program the first possible stamp is 16. Each miss adds 20. Each later sample adds one.

```text
Fourth request, sample 6
16 + (3 missed requests × 20) + (6 − 3) = 79
```

Why does this survive an eight-bit counter wrapping? Subtract 16 modulo 256. Dividing by four leaves a remainder from zero to three that identifies the sample. Each miss advances the quotient by five modulo 64. Stepping by five visits all 64 positions before repeating. My [decoder](tools/decode_retry.py) reverses the step by multiplying by 13, since 5 × 13 is 65.

I turned that observation into a [program generator](tools/plan_probe.py). It searches the legal idle times and rejects any schedule that confuses two outcomes. One clock faster, attempt 1 sample 4 and attempt 28 sample 3 both produce 16. At 20 clocks, I measured [all 256 byte values exactly once](docs/verification/e951ff3/late_probe.csv).

**Where it breaks.** All 256 codes are in use, so the byte alone cannot flag a bad read. I need the correct program, a quiet input before selection and a successful halt by execution edge 1,281. Attempt 65 looks like attempt 1. The host must enforce that deadline. [Worked example and decoder assumptions](examples/README.md#plan-a-diagnostic-from-timing-constraints)

## Could I emulate the sensor too?

A reply can arrive on time and carry the wrong value. I wanted to test that failure on the layout I already had.

I chose [SENT](docs/sent.md), a sensor protocol that encodes each digit in the time between falling edges. First I made the chip transmit `0x12345`. I recorded its output, reset the same instance, loaded a receiver program and replayed the trace through an inverted input. Each program fills 16 bytes. The chip times the edges. My host software turns the gaps into digits and checks the checksum.

![A SENT reading encodes 0x12345. Extending the first data interval from 13 to 14 ticks changes the reading to 0x22345 and fails the original checksum.](docs/figures/sent.png)

I lengthened the first data interval by one tick. Every digit was still legal. The checksum caught the error, and I read the next frame correctly without restarting the receiver. When I changed only the status digit, the checksum passed. It covers the data alone. [All 21 two-frame tests](docs/verification/e951ff3/sent.csv)

Then I gave the simulated sensor its own clock. I estimated its tick length from the first pulse while keeping the chip clock fixed. I swept 17 sensor speeds from 3.2 to 4.8 µs per tick, four starting phases and 16 readings. **All 1,088 frames decoded correctly.** I checked every one of the [9,792 timestamps](docs/verification/e951ff3/sent_clock.csv) against the sender's edge times before decoding.

This is a five-data-digit fast-channel demonstration. I assume an aligned start and a steady tick within each frame. The host must service the faster program's two reads in 1.28 µs. I still need to test that on a board. [Receiver arithmetic, external interface and limits](docs/sent.md#what-happens-if-the-sender-runs-at-a-different-speed)

## What I learned by trying to beat my own result

I originally measured a 120 ns lead over an RP2040 programmable I/O (PIO) program after three misses. Then I changed the PIO code to release select during its final pin test. **The lead disappeared** for a reply 20 ns after selection. On a final-sample match PIO could even release one clock earlier. That changes how long it holds the device selected. [Alternative program and timing](bench/as5040/README.md#could-pio-remove-the-time-difference)

So I gave PIO the harder job too. Could it tell me both the attempt and the sample without a host restart?

| Same diagnostic task at 25 MHz | [My ASIC program](examples/late_probe.asm) | [My RP2040 PIO program](bench/as5040/diagnostic.pio) |
|---|---:|---:|
| Distinct successful outcomes | 256 | 256 |
| Time between requests after a miss | 800 ns | 800 ns |
| Resident program size | **4 bytes** | **30 bytes** |
| How I recover the result | Decode one timestamp | Read one packed FIFO word |

Both work. PIO explicitly counts misses and packs the result. I use the timing of the program itself to carry that information. I can express it in four bytes because I put the wait, timestamp and retry decision in hardware. PIO offers broader control flow. These sizes describe the programs I tested and exclude host code, register setup and chip area. [Method and pin checks](bench/as5040/README.md#give-pio-the-same-diagnostic-job)

<details>
<summary><strong>See the fourth reply, the original speed comparison and all 64 timing positions</strong></summary>

### Four bytes, four requests

In my original 840 ns schedule, the [ASIC](examples/retry.asm) used four bytes. The [success-only PIO](bench/as5040/success_only.pio) used 18. The [22-byte PIO](bench/as5040/retry.pio) also queued a report for each attempt. All three released the sensor at 2,680 ns after it ignored three requests and answered 20 ns into the fourth.

![Both engines release on the fourth request at 2,680 ns. The PIO program also reports each timeout.](docs/figures/fourth-reply.png)

I shortened the high interval from 640 ns to 520 ns, above the specified 500 ns minimum. The fourth reply finished 360 ns sooner on the ASIC. That saving came entirely from three shorter gaps. I still need to measure the 20 ns margin on hardware. [54 runs](bench/as5040/latency.csv)

![At 25 MHz the original, first diagnostic and short-gap programs release at 2,680, 2,560 and 2,320 ns.](docs/figures/requests.png)

My first [short-gap PIO](bench/as5040/fast_retry.pio) held select low through the last test. It took 760 ns per miss against 720 ns for the [short-gap ASIC](examples/fast_retry.asm). This is the specific comparison behind the next two figures.

![One 40 ns clock on each missed request explains the 120 ns difference after three misses.](docs/figures/optimized-retry.png)

![The hold-through-test PIO program takes 48.04 µs at attempt 64. The ASIC takes 45.52 µs.](docs/figures/retry64.png)

The [64-position sweep](bench/as5040/retry64.csv) shows a 2.52 µs difference after 63 misses. With [early release](bench/as5040/early_release.pio) the PIO program also takes 45.52 µs for this 20 ns reply. I tested that alternative at all 64 positions with three reply delays.

There is a cost to shortening the interval. Here are the first repeated timestamps for my three original five-sample programs. The green line stays at zero through 64 attempts. The later six-sample probe keeps its 20-clock period and uses the remaining 64 codes.

![Computed collisions for three five-sample programs. The short gap repeats at 58, the original at 62 and the diagnostic stays distinct through 64.](docs/figures/timestamps.png)

[Trace archive](docs/verification/e951ff3/replay.txt) · [Timing checks](bench/as5040/back_to_back.py) · [Figure sources](tools)

</details>

## What else fits in 16 bytes?

I transmitted every UART byte and generated LIN headers. A LIN header starts with a long low pulse, a synchronization byte and a protected identifier. A long constant level costs little. Alternating bits consume slots quickly.

Only 18 of 60 signal identifiers fit in one load at four clocks per bit. I used the high interval after synchronization to let the host replace the program. All 60 headers passed at 10 kbit/s. The longest took 3.725 ms against a 4.76 ms limit. The price is one precisely timed reload. This covers the header only. [Generator](tools/frames.py) · [LIN test and specification](examples/README.md#generate-uart-and-lin-programs)

## How the design evolved

1. **Make time programmable.** My [first layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/ecd9460) passed precheck. Then gate simulation failed on the first UART frame because a counter started with unknown bits.
2. **Test my explanation.** I [cleared the duration counter while idle](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/4d55f9b). An equivalence proof passed, but the next gate test exposed another unknown in the program counter. I learned why a proof over zeros and ones and a startup simulation answer different questions.
3. **Fix startup.** I [reset the control registers explicitly](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/6e6e6f8) and kept the program store separate. I stopped the clock mid-frame, asserted reset and replayed the loaded program. [Failure record](docs/physical-results.md#first-routed-prototype)
4. **Observe without interfering.** Reading an odd timestamp once raised chip select. I [separated live status from timestamp reads](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/40dde8f) and started monitoring select during both reads.
5. **Give the peer control.** Restarting the test for every trial had hidden a failure. With a sensor that counted requests, my chip stopped after the first miss. I [made retry selectable](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/cb3bf22) and kept the freeze option for debugging.
6. **Check the physical limits.** One clock buffer drove 16 loads against a limit of eight. I [changed the clock buffer spacing](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d241c84), brought the busiest buffer down to six loads and [automated the check](test/check_timing.py) across three timing corners.
7. **Measure the whole transaction.** I [simplified the control logic](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/e951ff3) and [recorded every select and release](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d302f72). I could finally separate time spent retrying from time spent handling the successful reply.
8. **Freeze the circuit and change the question.** I [searched for unambiguous schedules and replayed SENT](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/84622dd). Then I [changed the sender's clock](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/60e6fa0). These experiments required no edits to my RTL or layout.

## What the research changed

[Pico de Gallo](docs/provenance.md#design-references) gave me a model for testing against an independent peer. The [Linux I²C fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) suggested deliberately breaking an exchange. Research on [programmable sensor interfaces](docs/provenance.md#research-behind-the-experiments) made me specify which tasks run on the host. [Microchip's SENT reference](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/ReferenceManuals/70005145b.pdf#page=8) gave me a timing target and a separate way to check the CRC.

Timed I/O, fault injection and timestamps all have precedents. My contribution here is the way I choose a program's timing to preserve information, then test where that information becomes ambiguous. [Papers, open-source credits and implementation record](docs/provenance.md)

## Reproduce the results

From the repository root with Python 3.10+, Icarus Verilog and a POSIX shell, run

```sh
sh examples/review.sh
```

This runs the opening example, the diagnostic search, UART and LIN generation, and both SENT demonstrations on RTL. No board or Python packages are needed for this command.

| Evidence | What I verified |
|---|---|
| [RTL regression](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49575524789) | Program loading, reset, pin behavior, timestamp rollover and 2,144 deadline cases |
| [Released gates and PIO](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49575510630) | I checked the archive and cell model hashes, reran the programs, compared the recorded CSVs and replayed 128 seeded timing and silence cases. |
| [Routed layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3) · [Reports](docs/physical-results.md) | All ten prechecks passed. At 50 MHz the smallest setup and hold margins across three corners were +10.875 ns and +0.127 ns. |

I use functional gate simulation for behavior and extracted timing reports for physical margins. Verilator still flags the mixed use of reset for asynchronous control and synchronous write inhibition. [Full verification instructions](test/README.md)

## What I would improve next

My first experiment on silicon would sweep the reply across the 120 ns sampling boundary, repeat each delay and plot how often each verdict occurs. My digital model makes a clean decision there. Real input timing can vary.

I have one timed output, one sampled input and space for the latest result. The layout reports 1.704% standard-cell utilization. I would use some of that space for a small timestamp queue so a slow host could survive a burst. I would measure dropped readings under deliberate host stalls before adding more instructions. A second timed output and a shift register would let me read the encoder angle.

## AI assistance

I used Codex to research prior work, explore the architecture, write and review RTL and host tools, design tests, debug failures, run simulations and workflows, and prepare the figures and this write-up. The [history and evidence](docs/provenance.md#implementation-record) include failed experiments and the limits of each result.
