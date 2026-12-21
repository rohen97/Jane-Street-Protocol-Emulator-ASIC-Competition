# The sensor answered. Can I trust it?

I interrupted a simulated sensor halfway through a reply. When I asked again, it returned exactly what I expected. My test passed.

Then I looked at the wire. **The sensor had started talking while I was still asking the question.** On a shared bus that can put two devices in control of the same wire. Checking the answer alone had hidden the problem.

I built a programmable chip for the Jane Street protocol emulator competition so I could make failures like this happen on demand, see when they happened and test the next transaction without restarting the experiment.

[Try the interactive replay](bench/v51/viewer.html) · [Read the full V1–V5 story](V5.md) · [Inspect the RTL](src/project.v) · [See the physical checks](docs/physical-results.md)

## Try it in a minute

Download the [single HTML file](bench/v51/viewer.html) with GitHub’s **Download raw file** button and open it offline. Start with case 1365. Both versions of my sensor return zero. Look at the **Quiet** column, then change the gap from 5 to 520 ns. I recorded 160 examples for this viewer. The [original explorer](bench/v4/results/viewer.html) lets you vary more of the test conditions.

![A correct reply hides a drive error in V4](bench/v5/results/handover.png)

## How I got here

**V1.** I started with a deadline. If a sensor ignored three requests and answered the fourth, I wanted to know exactly which attempt worked and how late the answer was. I moved retry into the chip so the computer running the test couldn’t change that timing.

**V2.** I wanted to change one bit of a reply and trigger a logic analyser at a known time. I gave each job its own small program and a shared clock. One engine could now play the sensor while the other marked the fault.

![Two programs, one clock and separate pin groups](docs/figures/v2-architecture.png)

**V3.** I stopped the controller mid-reply. I needed the sensor to release the wire, discard the partial reply and listen again on its own. I added automatic recovery. It passed all 180 cases I had chosen.

**V4.** I questioned how I’d chosen those cases. I varied the clock, interruption point, reply and time between requests. I found 5,400 failures in 48,000 tests. Half still returned the right word.

**V5.** At 50 MHz my chip looks at the inputs every 20 ns. A short interruption can begin and end between two looks. I added six registers across the two engines to remember the release and delay permission to drive again. [Here’s where they landed](bench/v5/results/placement.png).

## V5.1 — Can I do it all in one program?

My recovery benchmark already knew the reply. A real sensor has to listen first. I also found that my old program could time out after 81.92 microseconds of silence. A quiet bus is normal. A controller that stops partway through a transfer is a different problem.

I changed the **program** and kept the V5 layout. Now I check for selection in a loop and apply deadlines inside the transaction. I can send these three commands without reloading the program.

| I send | The sensor returns | What I check |
|---|---|---|
| `25` | `5560` | Normal read |
| `A5` | `5561` | I flip one bit and ask the second engine for an 80 ns trigger |
| Any other byte | `FFFF` | A defined error reply without a trigger |

All values are hexadecimal. [Engine A](bench/v51/sensor.asm) uses 30 of 32 instructions. [Engine B](examples/v2/trigger.asm) uses seven. Its trigger wait still expires after about 20.97 ms without a notification. I’d arm it close to the experiment. The sensor can keep listening independently.

## Did it work?

I checked three things. Did I get the right bits before the interruption? Did the sensor stay quiet throughout the next command? Did I get the right answer afterwards?

| Clean exchanges at 50 MHz | Original 48,000 | Extended 96,000 |
|---|---:|---:|
| V5.1 with command decoding | **48,000** | **96,000** |
| V5 with a preset reply | 48,000 | 96,000 |
| V4 | 42,600 | 59,400 |
| RP2040 PIO with a helper | 14,848 | 3,136 |
| RP2040 PIO polling | 11,264 | 3,136 |

I repeated all **144,180 cases** on the [routed design](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733162590). Both results tables and both sets of saved pin traces matched my RTL simulation byte for byte. All [13 standard](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733169730) and [five extended](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733176168) routed checks passed too.

I kept the same read command and four test words in both sweeps. I also replayed 180 original controls. **V5.1 matched V5 while doing more work.** These counts describe the cases I chose. They don’t predict failure rates in the field.

I tested the new behaviour separately in [277 sessions](test/v51.py), including every command byte, interrupted commands, changes of speed and repeated 1 ms pauses. In one test I cut a normal reply short, waited 5 ns, requested the faulty word and then asked for an unknown register. I got the fault, four trigger clocks and the error reply without a host restart.

### Where PIO caught up

I gave both PIO programs the reply in advance. I also let them run at 125 MHz while my chip stayed at 50 MHz. In a [separate fixed-speed experiment](bench/v51/idle.csv), both faster programs recovered at a 40 ns gap where both 50 MHz versions failed. At 5 and 20 ns both faster programs still missed the handover. All three designs handled the 100 microsecond and 1 millisecond pauses. I’d happily use PIO where those longer gaps are normal.

My case for fabrication is the combination of **programmable replies, controlled faults and recovery on the next request**. The full [comparison and assumptions](bench/v51/README.md) explain where that claim ends.

## What else can I teach the chip?

| Program | What I changed in software |
|---|---|
| [SPI](docs/paired.md) | Generate transfers or play the responding sensor |
| [I²C](docs/i2c.md) | Read a register, change direction and handle refusal |
| [DHT22](examples/v4/dht22.asm) and [NEC infrared](examples/v4/nec.asm) | Decode information from pulse widths |
| [1-Wire](examples/v4/rom-0.asm) | Split a 64-bit identity across two programs |

I load a different program for each job. The [instruction set](docs/isa-v2.md), [assembler](tools/assemble_v2.py) and [examples](examples/README.md) show how to try another protocol.

## Inside the V5 layout

![Four metal layers from the actual routed design](bench/v5/results/metals.png)

My 8×4 IHP CMOS5L layout passed [ten prechecks](docs/verification/d317613/precheck.md). At 50 MHz the smallest setup and hold margins across three corners were +3.455 ns and +0.107 ns. I kept [V5 frozen](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5-frozen-c11cc5b) so you can compare the exact hardware.

### How I used AI

I took one idea from [OpenAI’s chip design work](https://openai.com/index/advancing-chip-design-with-our-models/). Decide what counts as better before trying alternatives. Codex helped me research, write RTL and programs, test them, draw figures and explain the results. I used the same pin checks to judge each version. [My longer account](V5.md#how-i-used-ai) includes the ideas I dropped and [my sources](docs/sources.md).

## What I’d do with a fabricated chip

I’d sweep the shortest deselection pulses across clock phases, temperature and supply voltage, and measure when the output actually releases. A 5 ns pulse working in functional simulation gives me a test to run on silicon. I can’t promise a physical minimum yet.

[Review guide](docs/submission.md) · [Verification](test/README.md) · [V5.1 reproduction steps](bench/v51/README.md) · [All earlier figures and references](V5.md)
