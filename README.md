# A programmable protocol emulator that remembers a missed reply

Jane Street ASIC competition · IHP CMOS5L · Tiny Tapeout 8×4

[Run the demo](#reproduce-the-results) · [RTL](src/project.v) · [Instructions and pins](docs/info.md) · [Assembler](tools/assemble.py) · [Verification](docs/physical-results.md) · [Layout](https://github.com/rohen97/protocol-emulator-asic/releases/tag/prototype-8x4-e951ff3)

## When a sensor finally answers, what did we miss?

Two boards pass the same test. On the first, a sensor answers immediately. On the second, it stays silent three times before answering. The log says **success** twice. Which board would you investigate?

We built a programmable chip that can tell those boards apart. The host starts a four-byte program once. The chip asks the sensor for a reply, gives it a deadline and tries again if it stays silent. When the reply arrives, the host can recover **how many requests the sensor missed and when it answered** from one eight-bit timestamp.

Here is what the [demo](examples/run.sh) prints for those two boards in simulation.

```text
Success, timestamp 17 -> attempt=1 timeouts=0 sample=3
Success, timestamp 77 -> attempt=4 timeouts=3 sample=3
```

The second sensor answered just as quickly as the first on the request that worked. The extra time went into three unanswered requests. That distinction tells an engineer which part of the exchange to investigate.

**Why give this chip a shuttle slot?** A debugging tool earns its place when it can answer a question its designer did not anticipate. We had already finished the layout when we found a way to distinguish 192 combinations of attempt number and reply time. It took one changed program byte and a short calculation on the host. The same circuit also transmitted every UART byte and generated LIN headers. [Reproduce these results](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48944378859)

## From wires to instructions

A protocol is an agreement about which wire changes, when it changes and what the other device should do next. Start with a UART transmitter. It sends a low start bit, eight data bits and a high stop bit. Two instructions suffice to draw that waveform, `LOW` and `HIGH`, each with a duration.

A sensor changes the problem. We choose when to ask, but the sensor chooses when to answer. A fixed waveform cannot react to silence. We added `WAIT_HIGH`, which samples an input for a limited time, and `HALT`, which returns the output high and stops the program.

The key decision was to make **the deadline part of the instruction**. On the last allowed clock edge, a high sample still wins. The circuit records the time and decides what happens next on that same edge. The host can be busy elsewhere.

The entire program store holds 16 bytes. Each instruction uses two bits for the action and six for a duration of one to 64 clocks. The chip reads the next byte directly from the store. There is no extra fetch cycle between actions.

![Host instructions and a synchronized sensor reply feed the sequencer. It drives the output pin, records status and time, and can restart on timeout.](docs/figures/architecture.png)

Follow one request through the [circuit](src/project.v). The host loads the program **in blue** and starts it. The sequencer pulls the **green** select wire low. The sensor answers on the **orange** input, which passes through two clocked registers before the sequencer uses it. The host reads the **purple** status and timestamp outputs without moving the select wire.

The host and sensor use the same input pin at different times. After loading, the host hands the pin to the sensor and allows two idle clocks before starting. [Pin assignments and loading sequence](docs/info.md)

## Four bytes, four requests

Our test models the first exchange with an AS5040 magnetic encoder. Pulling its select wire low asks it to respond. Its data wire should rise within 100 ns. We made the simulated encoder ignore three requests and answer 20 ns after the fourth. [Encoder timing, page 14](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=14)

```text
HIGH 15       # leave the sensor deselected between requests
LOW 1         # ask for a reply
WAIT_HIGH 5   # observe at most five synchronized samples
HALT          # release the sensor after a match
```

In retry mode, silence makes the chip release the wire and start at the first instruction again. In halt mode it stops on the first miss and holds the wire for inspection. At 25 MHz each clock lasts 40 ns. Two input registers bring the external signal into the chip's clock domain, so a new reply can be recognized on sample three, four or five.

We compared the same exchange with programmable I/O (PIO) on an emulated RP2040. All three programs issued requests 840 ns apart and released the fourth at 2,680 ns, measured from the first request.

| Program | Instruction bytes | What the host gets |
|---|---:|---|
| [Our engine](examples/retry.asm) | 4 | Latest verdict and a timestamp measured from program start |
| [PIO, success only](bench/as5040/success_only.pio) | 18 | The winning sample |
| [PIO, every attempt](bench/as5040/retry.pio) | 22 | A sample number for each attempt in a four-word queue |

PIO is useful when the host needs a separate record of every attempt. Our engine spends hardware on the wait, timestamp and retry decision. For this exchange that saves 14 bytes against the smaller PIO program. The comparison counts resident instructions and excludes hardware area and host setup. [Programs and pin traces](bench/as5040/README.md#routed-halt-or-retry-comparison)

### What happens on the fourth request?

![Timing diagram at 25 MHz. ASIC and RP2040 PIO both select four times. The sensor answers only on the fourth request and both release at 2,680 ns.](docs/figures/fourth-reply.png)

Read from left to right. Each downward step on the blue or purple line starts a request. The green line stays low for three requests. Our ASIC releases each silent request after 200 ns. The emulated RP2040 PIO takes 280 ns because its [22-byte program](bench/as5040/retry.pio) also queues a result for each attempt.

Both programs keep the same 840 ns schedule, so the earlier release gives the ASIC more idle time. On request four, the sensor answers at 2,540 ns. The ASIC records the match at 2,640 ns. Both release the sensor at 2,680 ns, **140 ns after the reply**. Neither needs the host to restart it.

[ASIC pin trace](docs/verification/e951ff3/replay.txt) · [PIO emulator trace](docs/verification/d241c84/replay.txt) · [Diagram source](tools/plot_handshake.py)

## Recovering the missing attempts

Our first instinct was to add a retry counter. Then we noticed something about silence. **Every miss takes exactly the same amount of time.** The running clock already counts it.

Change the first instruction to [`HIGH 14`](examples/diagnostic.asm). A missed request now costs 20 clocks, made up of 14 high, one low and five waiting. That explains the two timestamps at the top of the page.

```text
First reply     14 + 0 × 20 + 3 = 17
Fourth reply    14 + 3 × 20 + 3 = 77
```

An eight-bit clock wraps after 256 ticks. Why can we still recover the answer? Each miss adds a multiple of four, so the last two bits distinguish the three possible reply samples. The remaining bits cycle through 64 distinct positions before repeating. The [decoder](tools/decode_retry.py) reverses that arithmetic in a fixed number of operations.

We tested all **64 attempts × 3 samples** at the first successful halt and again at a fixed deadline. On attempt 65, the timestamps repeat. The host must observe a successful halt within 1,281 execution clocks or declare the window expired. This method assumes a quiet input before selection and the exact diagnostic program. [Worked example and limits](examples/README.md#decode-a-retry)

![Repeated timestamps by attempt. The short gap first repeats at 58, the original at 62, and the diagnostic has no repeats through 64.](docs/figures/timestamps.png)

A repeated timestamp means two different histories can look identical. The first repeat comes on request 58 with the short gap and 62 with the original program. Only the green line stays at zero through request 64. These curves use the timestamp formula for each program. The gate tests independently check all 192 diagnostic cases.

## Where we saved 360 ns

If recovery time matters more than decoding the attempt number, we can spend less time between requests. The encoder calls for at least 500 ns deselected. Our original program allowed 640 ns. The timeout edge already raises the wire, so [`HIGH 12`](examples/fast_retry.asm) gives 13 high clocks, or 520 ns. We also shortened the [PIO delay](bench/as5040/fast_retry.pio) to give it the same 520 ns.

| At 25 MHz, three misses then a reply | Original ASIC | Shorter ASIC program | Shorter PIO program |
|---|---:|---:|---:|
| Time between requests | 840 ns | 720 ns | 760 ns |
| First request to final release | 2,680 ns | **2,320 ns** | 2,440 ns |
| Reply to final release | 140 ns | 140 ns | 140 ns |

![Four select pulses per program. Final release occurs at 2,680 ns for the original, 2,560 ns for the diagnostic and 2,320 ns for the short gap.](docs/figures/requests.png)

We saved 120 ns in each of three gaps. The fourth exchange finished **13.4% sooner** on our engine. The response to a valid reply took exactly as long as before. These are digital simulations of specific programs. The 20 ns margin above the minimum high time still needs a board measurement. [All 54 measurements](bench/as5040/latency.csv) · [Comparison method](bench/as5040/README.md#shortening-the-idle-interval)

### Where the ASIC gains 120 ns over optimized PIO

The 360 ns saving above compares two versions of our own program. Now compare the [optimized ASIC program](examples/fast_retry.asm) with the [optimized RP2040 PIO program](bench/as5040/fast_retry.pio). Both leave the sensor idle for exactly 520 ns after each miss.

![Blue ASIC and purple PIO timing traces. Each orange segment marks one extra 40 ns clock on a silent PIO request. The ASIC starts request four 120 ns earlier.](docs/figures/optimized-retry.png)

Follow the orange segments. Our chip releases the sensor on the same clock edge that decides the timeout, 200 ns after selection. This PIO program checks the final sample, then releases the wire on its next jump at 240 ns. That makes each failed attempt **720 ns on the ASIC and 760 ns on PIO**, including the identical idle interval.

After three misses, the ASIC asks again at 2,160 ns and PIO at 2,280 ns. In each simulation the sensor replies 20 ns after that fourth request. Both take another 140 ns to release it. The ASIC finishes at **2,320 ns**, 120 ns ahead of PIO at **2,440 ns**. The entire lead comes from the missed requests.

[Checked simulation results](bench/as5040/latency.csv) · [Pin timing checks](bench/as5040/back_to_back.py) · [Diagram source](tools/plot_optimized_retry.py)

### How the lead grows across 64 attempts

What if the sensor stays silent for longer? We ran 64 separate simulations per implementation. In each run, the sensor ignored all requests before the chosen attempt, then answered 20 ns after selection. The host started each program once.

![Completion time for each possible first reply from attempt 1 to 64. The blue ASIC line reaches 45.52 microseconds and the dashed purple PIO line reaches 48.04. The orange lead grows to 2.52 microseconds.](docs/figures/retry64.png)

Both programs finish in 160 ns when the first request succeeds. Each miss adds 720 ns on the ASIC and 760 ns on the emulated RP2040 PIO. The orange line shows the difference, **40 ns for every unanswered request**. At attempt 64, the sensor has missed 63 requests. The ASIC finishes **2.52 µs earlier**, saving 5.25% of the PIO completion time.

The routed gates and RTL agreed at all 64 positions. The testbench counts requests independently because this faster program uses a different interval from the diagnostic decoder.

[All 192 observations](bench/as5040/retry64.csv) · [GitHub simulation run](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48954471584) · [Plot source](tools/plot_retry64.py)

## A protocol we added after routing

We wanted to know whether the same hardware could handle a protocol we had not built into it. We wrote a [generator](tools/frames.py) for LIN, a serial bus used in vehicles. Its header includes a long low pulse, a synchronization byte and an identifier protected by parity. Long identical runs are cheap. Alternating bits consume the 16 instruction slots quickly.

At four clocks per bit, 18 of 60 signal identifiers fit in one load. We found a natural pause after synchronization, while the wire is high. The host can load the identifier during that pause. All 60 headers passed with a timed reload at 10 kbit/s. The longest took 3.725 ms against a 4.76 ms limit. The cost is one precisely timed host intervention. [Header test](test/program_matrix.v) · [LIN 2.2A, §§2.3.1–2.3.2](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/16-bit/18786/3/LIN_Specification_Package_2.2A.pdf#page=31)

## How the design evolved

**Version 1 · Make time programmable.** Our [first engine](https://github.com/rohen97/protocol-emulator-asic/commit/ecd9460) could send UART and stop at a deadline. Its first physical layout passed precheck. Then gate simulation failed on the first UART frame. A counter had started with unknown bits.

**Version 2 · Fix the failure we could see.** We [cleared the duration counter while idle](https://github.com/rohen97/protocol-emulator-asic/commit/4d55f9b). A two-state equivalence proof passed. Gate simulation failed again, this time in the program counter. The proof could compare zeros and ones. The simulator could also expose an unknown startup value. We needed both.

**Version 3 · Make startup predictable.** We gave the control registers an [explicit reset](https://github.com/rohen97/protocol-emulator-asic/commit/6e6e6f8) and kept program memory separate. We stopped the clock mid-transmission, asserted reset and replayed the loaded program. This time the output returned high before the next clock edge. [Failure record](docs/physical-results.md#first-routed-prototype)

**Version 4 · Observe without disturbing the device.** Reading an odd timestamp accidentally drove the select wire high. We [dedicated the lower four output bits to status and select](https://github.com/rohen97/protocol-emulator-asic/commit/40dde8f) and read the timestamp in two halves. The test now watches the wire throughout both reads.

**Version 5 · Let the sensor set the challenge.** A test that restarted the engine for every trial concealed a real limitation. When we made the peer count requests, the engine stopped after the first timeout. It could never reach the fourth reply. We [made retry selectable](https://github.com/rohen97/protocol-emulator-asic/commit/cb3bf22) and kept the original halt mode for debugging.

**Version 6 · Learn from the layout.** One clock buffer drove 16 loads against a limit of eight, even though precheck passed. Changing the [buffer spacing](https://github.com/rohen97/protocol-emulator-asic/commit/d241c84) brought the root down to two loads and the busiest buffer to six. We added a [separate check](test/check_timing.py) for every timing corner.

**Version 7 · Measure what the user waits for.** We [named the commands and clarified the retry path](https://github.com/rohen97/protocol-emulator-asic/commit/e951ff3), then [recorded each select and release](https://github.com/rohen97/protocol-emulator-asic/commit/d302f72). A single release time could describe the first timeout even when a later attempt succeeded. Tracking both edges on every attempt made the 360 ns saving independently checkable.

## What the research changed

[Pico de Gallo](docs/provenance.md#design-references) inspired an independent peer that responds to pin activity. The [Linux I²C fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) suggested making failures deliberate and repeatable. The [RP2040 comparison](bench/as5040/README.md) pushed us to write a second, smaller PIO program so the cost of keeping a history was visible. [Research papers, source credits and design decisions](docs/provenance.md#research-behind-the-experiments)

## Reproduce the results

From the repository root, with Python 3.10+, Icarus Verilog and a POSIX shell, run

```sh
sh examples/run.sh
python3 -B test/program_matrix.py
```

The first command reproduces the opening story and latency comparison. The second checks all 256 UART payloads, LIN headers, retry decoding and its first failure case. Separate tests cover [2,144 deadline decisions](test/deadline_sweep.v), [rollover and blocked writes](test/timestamp_wrap.v) and [128 seeded trials](docs/verification/d241c84/stress.csv). The [routed design](docs/physical-results.md) passed all ten Tiny Tapeout prechecks and met the 50 MHz target at all three timing corners. Its smallest setup and hold margins were +10.875 ns and +0.127 ns. The [pin traces](docs/verification/e951ff3/replay.txt) come from digital simulation.

To regenerate both charts from the assembly programs and [routed pin trace](docs/verification/e951ff3/replay.txt), run `python3 tools/plot_results.py` with Matplotlib installed.

## What we would improve next

The chip has one timed output and one sampled input. The encoder example detects presence. Reading an angle needs a clocked transfer. LIN stops at the header. A second timed output and a shift register would let us test complete transfers. A programmable retry limit would let the chip report a permanently missing device on its own.

**The first experiment we want to run on silicon** is to move a real reply across the sampling edge. In simulation a reply at 119 ns succeeds and one at 121 ns misses. How wide is that boundary on a board? We would repeat the probe at each delay and count successes and timeouts. That would tell us when a board that eventually passes is already operating close to failure. [Boundary cases](bench/as5040/results.csv)

## AI assistance

Codex assisted with research, RTL, the assembler, test design, debugging, execution and writing. The [implementation history](docs/provenance.md#implementation-record) links the failed experiments and the evidence behind the final choices.
