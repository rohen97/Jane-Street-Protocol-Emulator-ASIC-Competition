# What happened on request 100?

[Interactive replay](results/viewer.html) · [Stream scores](results/summary.csv) · [Speed and gap map](results/boundary.csv) · [Verification record](evidence.md) · [Main story](../../README.md)

I kept the V5 layout fixed. I wanted to know if I could recover from a question that never arrived, keep the evidence of a much later failure and use the same hardware to read a keyboard.

## How I fixed two failures

**No clock.** On V5.1, selecting the sensor for 40 ns with no clock and then waiting 100 µs could leave engine A stopped with timeout tag FE. I had sampled select, branched, then waited for it a second time. The controller could leave between those instructions.

I moved a guarded wait for the first rising clock ahead of frame entry. If select disappears while I’m waiting, the engine goes back to listening. I now check selections lasting one through eight chip clocks at two different loop alignments. I also try 500 abandoned selections in a row. The [tests](../../test/v51.py) ask for a real reply after each scenario.

This is a mode 0 program. Clock must idle low. I still require the first high phase to last long enough for entry and sampling. An arbitrarily short clock glitch can defeat that assumption. Staying selected without a clock for 4,096 chip ticks can still end the run.

**Lost evidence.** Eight ordinary reads filled the old log. I used the spare instruction for `WINDOW 6` and replaced a delay with `TRIP 0xf1`. I pay the same one clock for that instruction and now keep the fault command. A cut, timeout or deliberate fault starts the countdown. Six more recorded events freeze the history while execution continues.

| What I read after the mixed run | Meaning |
|---|---|
| A1 / 11 | Frame entered / completed |
| FD with payload 1704 hex | The engine was at program address 23 with four loop iterations remaining. |
| F1 with low byte A5 | The next command asked for a one-bit fault. |
| Cursor EE hex | Rolling, triggered and frozen. The oldest surviving entry is in slot 14. |
| Flags 90 hex | Sixteen records. The overwrite flag is set as expected in a full rolling log. |

I read the [16 physical records](results/mixed-events.csv.gz) after stopping. I rotated them by the write pointer. Tags A1 and 11 alone do not identify a specific request. I matched the sequence to the controller log. The chip has a 16-bit timer that wraps every 1.31072 ms. The external controller supplies the long timeline and attempt numbers.

[Sensor program](sensor.asm) · [Analyser program](../../examples/v2/trigger.asm) · [Instruction reference](../../docs/isa-v2.md)

## What I asked the controller to do

I generated one schedule with [seed 52027](schedule.py). The opening sequence puts the first cut on request 100 so there’s no doubt the old log would be full. Request 101 asks for the bad word. Request 102 asks for a good one. I force a fault request and a normal read at regular intervals to keep B within its 20.97 ms listening window. I vary the other requests, their speeds and their pauses.

| Attempt type | Count | Check |
|---|---:|---|
| Normal | 4,874 | 5560 hex |
| Read following a long idle | 480 | Normal after 100 µs or 1 ms |
| Fault | 897 | 5561 hex and four high trigger clocks |
| Unknown command | 492 | FFFF hex |
| Lost at the receiver | 473 | Normal pins, then I withhold the word from the software decoder |
| Interrupted reply | 1,451 | First 1–15 data bits |
| Interrupted question | 736 | First 1–7 command bits |
| Selection without a clock | 597 | No reply drive during selection |

One start runs the entire sequence. There is no pause to read or rearm the chip. The controller follows a predetermined script. It does not decide which request comes next based on a response. I simulate receiver loss **after** pin scoring. Those 473 cases exercise how the decoder records absence. They do not test an electrical disconnection or feed an error back into the chip.

I check that the responder stays off the reply wire during the command and drives every expected bit at each rising sample. I check only the available prefix on a cut. The no-clock and partial-command cases have no data to check. A clean attempt can be incomplete. I count the four high trigger samples in a fault request separately from the PIO score.

## How I compared PIO

I reused the [polling program](../v3/poll.pio) and [helper](../v4/helper.pio), both assembled by adafruit_pioasm. I used the existing [small interpreter](../v4/pio.hpp) with two input synchronisation stages. I changed the supply of data. Every pull can obtain the correct bit-reversed word for the current request, even if the program lost its place earlier. The FIFO never stalls. I never reset the PIO program counters between attempts.

That gives PIO ideal data availability. It does not model a real DMA system, GPIO delays or an instruction sequence to decode A5. I therefore ran a second 10,000-attempt control with identical timings, all commands set to 25 hex and the same reply on every pull. The helper only affects output direction. Engine B can time out on the fixed run because there are no fault notifications. I score engine A in that control.

The [scores](results/summary.csv) include three different views.

- **Clean** requires quiet command pins and correct data. Early and incorrect counts can overlap. Hidden failures are complete requests with correct data but early drive.
- **Next clean** counts only full reads immediately following an incomplete attempt. Consecutive incomplete attempts create just one such opportunity at the end of the sequence.
- **Latency** measures time from the final command falling edge to first observed drive for clean next reads only. It excludes failed recoveries. I report the minimum, median, nearest-rank 95th percentile and maximum in ns.

For each simulated clock I apply coincident controller changes before the device samples. The controller itself reads the preceding output before applying a new edge. These deterministic tie rules cannot model metastability.

## Where each design worked

I ran **6,210 independent pairs** outside the continuous stream. Each cell combines ten starting offsets (1 through 19 ns in steps of two) with three interruption positions (after 1, 8 or 15 bits). I used 23 SPI half-periods from 80 through 520 ns and nine deselection gaps from 5 through 1,000 ns. I sent the same read command twice. Both command windows, the first prefix and the next word count.

![Measured timing regions](results/boundary.svg)

The ASIC passed all 30 trials in 153 cells. The 125 MHz PIO pair did so in 126. Of 207 cells, 102 worked for both, 51 only for the ASIC, 24 only for the PIO pair and 30 for neither. A failing cell can contain individual passes. I tested discrete points. I cannot interpolate a guaranteed maximum clock frequency from this picture.

## What I taught the frozen chip about PS/2

I took the device-to-host frame format from [Adam Chapweske’s PS/2 description](https://www.burtonsys.com/ps2_chapweske.htm). I set the chip clock to 1 MHz and assigned A0 to clock and A1 to data. The [receiver](ps2.asm) waits for each falling edge. It checks the start bit, eight low-bit-first data bits, odd parity and the stop bit.

I had no parity instruction. I used two loops called `even` and `odd`. Every one switches loops and every zero stays in the current loop. After nine bits the address of the running instruction tells me whether I counted an odd number of ones. That leaves the captured data intact. The chip records 51 hex for an accepted frame or EE for rejection. The host reverses the captured byte for display.

I tried each byte with a good frame, a bad start, a bad parity bit and a bad stop. I varied high and low times from 30 to 50 µs. All [1,024 classifications](results/ps2.csv.gz) matched. I also used [engine B](keyboard.asm) to send scan code 1C over two simulated open-drain connections with ideal pull-ups. I checked the 11 transmitted bits, direction and A’s accepted value. I haven’t implemented host-to-keyboard commands, arbitration or a complete keyboard stack.

## Reproduce it

I use a full clone, a POSIX shell, Python 3.11 or newer, Icarus, Verilator, Yosys and a C++17 compiler. From the repository root I run

```sh
python3 -m pip install -r bench/as5040/requirements.txt
python3 -B test/v51.py --v52
work=$(mktemp -d)
sh bench/v52/run.sh "$work/live"
python3 -B bench/v52/report.py "$work/live" "$work/check"
cmp "$work/check/viewer.html" bench/v52/results/viewer.html
sh bench/v5/run.sh "$work/rtl"
python3 -B bench/v51/grid.py "$work/rtl" v52
```

I can regenerate the viewer straight from the archive with `python3 -B bench/v52/report.py bench/v52/results bench/v52/results`. The [drawing script](figures.py) regenerates the two SVGs. The [verification record](evidence.md) explains the routed replay and its assumptions.
