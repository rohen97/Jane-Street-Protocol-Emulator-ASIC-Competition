# Send me the program that makes it fail

When an engineer discovers a rare hardware failure, I want them to be able to send another engineer a small program that makes the same failure happen again.

**I designed a chip to make that possible.**

[Run a live experiment](bench/v53/README.md) · [Explore the offline replay](bench/v52/results/viewer.html) · [Five successful runs](#how-i-verified-v53) · [Submission guide](docs/submission.md) · [Read my full design journal](V52.md)

## Two readings of 341

I asked a simulated sensor for an angle. It ignored three requests and answered the fourth. I repeated the experiment and got the same angle at the same time. My software accepted the first reading and rejected the second.

![Two fourth replies arrive at the same time and report 341. Only the final bit changes.](docs/figures/v2-fourth.png)

I had changed just the last bit, a check on whether the message arrived intact. An engineer who logged only the angle and the arrival time would see two identical records. I wanted to control the failure and find out what happened on the very next request.

## How I make a failure repeatable

I load two small programs. One engine plays the sensor. The other can mark a deliberate error on a pin so an external instrument knows when to look. A shared clock keeps the two in step. Like a dashcam, the chip keeps a short history around the first fault while the conversation continues.

![V5.2 follows the request from the controller through the sensor, captured history and analyser trigger.](bench/v52/results/architecture.svg)

The most important test for me was whether I could teach the same circuit something new. I froze [V5.2](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.2-frozen-31d6cbe) and kept its hardware and assembler unchanged for this V5.3 submission study.

| What I loaded | What changed on the wires |
|---|---|
| [SPI sensor](bench/v52/sensor.asm) | A command chooses a normal reply, a one-bit fault or an unknown-command response. |
| [I²C programs](docs/i2c.md) | The pins change direction to read a register and wait if the target holds the clock low. |
| [SPI alongside UART](docs/paired.md) | Two conversations run concurrently. |
| [PS/2](bench/v52/ps2.asm) | The receiver checks keyboard framing and parity. |
| [A new variable-length checksum](bench/v53/challenge.md) | The sender chooses when to finish. The receiver returns the parity of the bits so far. |

For the last exercise I had no XOR instruction. I let the program remember the answer by which of two loops it was in. Each one bit switches loops. I tested [the 20-instruction solution](bench/v53/xor.asm) on every one of the 510 possible messages from one to eight bits long. I wrote the specification and solution myself. I'd like another engineer to try it blind.

## What changed my mind

My background in quantitative finance made me suspicious of averages. I wanted to see how the system behaved when the assumptions behind a normal transaction broke down.

- **V1** could retry a missed request. It couldn't independently mark the exact moment I injected an error.
- **V2** added a second engine. **V3** let the sensor respond to the controller's clock and release the line when the controller left.
- **V4** exposed 5,400 failures in 48,000 trials. In half of those failures the answer was correct. The sensor had started talking too early.
- **V5** added six registers so a short interruption between clock ticks could leave a trace. **V5.1** combined command decoding, replies and deliberate errors.
- **V5.2** fixed a selection that ended before the first clock. I also changed how I used the log so a late failure could survive thousands more requests.

[Follow each experiment, diagram and design decision](V52.md) · [Sources](docs/sources.md) · [What I borrowed and how I used AI](docs/provenance.md)

## Did the next request work?

In one scripted simulation I sent 10,000 requests without restarting the chip. I abandoned 2,784 of them. A full read followed an incomplete one on 2,007 occasions. I checked that the sensor stayed quiet during the question and drove the right answer.

| Simulated responder | Clean next reads | Median time to first drive on successful next reads |
|---|---:|---:|
| My design at 50 MHz | **2,007 / 2,007** | 190 ns |
| RP2040 PIO with a helper at 50 MHz | 907 / 2,007 | 130 ns |
| RP2040 PIO with a helper at 125 MHz | 1,341 / 2,007 | **52 ns** |

I gave the PIO programs the reply in advance. These numbers describe [specific programs and simulated timing](bench/v52/README.md). In [a separate emulator check](bench/v53/README.md#where-the-pio-models-disagree), direction agreed but I saw 18 pin-value differences before the next write. I deliberately stressed short gaps. They tell me very little about the frequency of real-world failures.

![Across 207 speed and gap combinations, V5.2 alone passed every case in 51 cells and the faster PIO pair alone did so in 24.](bench/v52/results/boundary.svg)

Across 207 combinations of speed and gap, both designs passed all 30 trials in 102 combinations. Mine alone did so in 51, the faster PIO pair alone in 24 and neither in 30. I would pick PIO for some of the faster clocks.

## Where my design breaks

I varied the clock around the fastest clocked transfers in my original stream. At a nominal 200 ns half-period, just 10 ns separated my typical first drive from the sample. With jitter, only **64 of 100** new three-request episodes passed. At 500 ns all 100 passed. I also found that adaptive search could miss a narrow band of failures. [See the profiles, assumptions and counterexample](bench/v53/README.md).

My sensor uses all 32 slots on A. The 16-event log saves one window. I need the controller log to identify the request number. A selected controller that stops clocking can halt A after 4,096 ticks. B can stop listening after 20.97 ms without a signal.

## Why I want to fabricate it

![Four layers of wiring extracted from the V5 layout, including the regular power grid.](bench/v5/results/metals.png)

The [8×4 CMOS5L layout](docs/verification/d317613/README.md) closed timing at 50 MHz and passed [ten Tiny Tapeout prechecks](docs/verification/d317613/precheck.md). I reused that layout because the RTL and physical configuration stayed unchanged.

Simulation leaves one question I care about. How short an interruption can a real device catch reliably? I'd sweep the gap across a clock edge on [my proposed fixture](bench/v4/fixture/README.md), then measure release and drive times over temperature and voltage. That's how I'd turn a simulated result into a timing range another engineer could trust.

## How I verified V5.3

I froze [V5.3 at 0ff07bf](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.3-frozen-0ff07bf) after all five workflows passed on that exact commit. **26 jobs passed.** Three experiments specific to the V4 branch were skipped.

| GitHub Actions run | What I checked | Jobs passed |
|---|---|---:|
| [RTL and V5.3 experiments](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/51511481211) | Both 10,000-request streams, 513 checksum messages, the recovery proof and the independent PIO comparison | 3 |
| [Full routed comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/51511476798) | 144,180 recovery cases per firmware image across V5, V5.1 and V5.2 | 3 |
| [Standard routed tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/51511485997) | Live commands, interrupted transfers and pin behaviour | 14 |
| [Extended routed tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/51511490713) | Longer sensor messages, clock edges and extra stress cases | 5 |
| [Documentation](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/51511495577) | Tiny Tapeout documentation build | 1 |

My first combined comparison hit GitHub’s six-hour limit. I split it into three parallel jobs, one per firmware image, and kept every case. For the V5.2 sensor program used in V5.3, I downloaded the RTL and routed results and compared all four files. Both result tables and both pin histories matched byte for byte.

I also tested the lab in a browser. At a 100 ns half-period it flagged the expected mismatch. At 500 ns I set the reply to 341, exported the experiment and used the replay link to reproduce the interrupted, faulty and recovered replies.

[Detailed experiments and limits](bench/v53/README.md) · [Earlier V5.2 verification](bench/v52/evidence.md)

## Try it

Run `python3 bench/v53/serve.py` with Icarus Verilog installed and open [the local lab](http://127.0.0.1:8053/). Change the interruption point, run the real RTL and save the program and samples. For a no-install walkthrough, download the [offline replay](bench/v52/results/viewer.html) and step through requests 100–102.

[Architecture and instruction set](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [RTL](src/project.v) · [Tests](test/README.md) · [Submission guide](docs/submission.md)
