# The sensor answered. Can I trust it?

**A programmable protocol emulator for the Jane Street ASIC competition**

[Interactive pin replay](bench/v4/results/viewer.html) · [Run the study](bench/v4/README.md#reproduce-the-study) · [RTL](src/project.v) · [Instruction set](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [Routed design](docs/physical-results.md#v3-recovery-and-capture) · [Sources](docs/sources.md)

I asked a simulated sensor for an angle. It ignored me three times, then replied **341**. I ran the test again. Same delays, same angle. I accepted the first reading and rejected the second.

I’d flipped the last bit. The sensor uses that bit to make the total number of ones even. My software could spot the error because I’d kept the whole reply. If I’d saved only the angle and the time, the two records would have looked identical.

![Three missed requests and two fourth replies with different parity](docs/figures/v2-fourth.png)

That got me thinking about a mistake I try to avoid in quantitative finance. If I measure execution time only for orders that filled, what happened to the orders that never filled? I’d made the same choice with the sensor. I’d decided what counted as success before asking what I was throwing away.

**I built a chip that lets me program a failure, repeat it and watch what happens next.** The biggest surprise came when I turned the test on my own design. I found 2,700 cases where it returned the right word after driving the wire too early.

## Try it in a minute

Download [the offline viewer](bench/v4/results/viewer.html) using GitHub’s **Download raw file** button and open it in a browser. No board or installation is needed.

1. Choose **Hidden failure**. In case 90 the polling program on the simulated Raspberry Pi RP2040 drives the wire while the controller is still asking its question. The final word is correct. A second PIO state machine fixes that case.
2. Choose **Missed pulse**. Now look at my own V3 trace. A short interruption slips between clock edges.
3. Change the gap or phase in the table below the traces. Look for the first clean reply. At the bottom, switch to the 1-Wire test and watch the two engines take turns on one wire.

The viewer contains recorded digital simulations. V4 is the software, test programs and analysis on this branch. I left the [verified V3 hardware](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b) unchanged. I wanted to see how much more I could teach the same chip after the layout was finished.

## V1 — When did the sensor answer?

Two devices agree on who can drive a wire, when a bit should change and when the other end should read it. That agreement is a protocol. To imitate a device I need to control the pins and the timing. To imitate an unreliable one I also need to choose when it stays silent.

I started with a single engine. It could transmit a UART byte, generate a LIN header, wait for a response and decide whether to stop or try again. My first retry test failed because I stopped after the first missed reply. The sensor that was supposed to respond on request four never got the chance.

I made retries predictable. If each miss costs a known number of clocks, one eight-bit timestamp can tell me both the attempt and the sample on which a reply arrived. I checked 192 combinations in the first decoder and [256 in a later program](V1.md#how-i-fit-256-outcomes-in-one-byte). Attempt 65 could look like attempt one, so I bounded the test.

I also thought I’d beaten Raspberry Pi PIO by 120 ns. Then I changed when PIO released the wire and the lead disappeared. In the [matched reporting test](bench/as5040/README.md#give-pio-the-same-diagnostic-job) both retried every 800 ns at 25 MHz. My program took four bytes and PIO took 30. That result applies to this one task.

I could now tell when the answer arrived. I still couldn’t tell which reading of 341 to trust.

## V2 — Can I change the sensor without changing the test?

I wanted to run the controller and the sensor together. With one engine, every extra instruction on the sensor side could change the controller’s timing. If a test failed, I’d struggle to tell which side caused it.

I gave each side its own program and a shared clock. I could keep one program fixed and change just one bit on the other side.

![One engine compared with two independent engines](docs/figures/v1-v2-architecture.png)

Each engine controls four pins, holds 32 instructions and records up to 16 events. The host loads programs through a separate interface. A signal between engines lets one mark the instant the other introduces an error.

![Host interface, two program banks, event logs and pin groups](docs/figures/v2-architecture.png)

In one [experiment](bench/recovery/README.md) I made the first 99 requests ordinary, corrupted the hundredth and watched whether the controller tried again. The next word was valid. When I disconnected the retry in the controller model, the event history showed the timeout.

Then I let the controller change speed and stop in the middle of a reply. V2 released the wire in all 32 interrupted trials. I was pleased until I noticed I’d given it 26 clocks to settle. I hadn’t tried asking again immediately.

## V3 — How soon can I safely ask again?

The controller can interrupt a transfer by raising a signal called chip select. My output has to switch off even if there’s no more serial clock. When the next request begins, I also need to discard the unfinished word.

I kept a direct path that shuts the output off. I added a three-sample wait before it can reopen, a programmable restart point and a rolling log. I can now capture the events around a failure even if it happens on request 100. The program keeps running when the capture freezes.

I gave each responder the same 180 interruptions. I required silence during the next eight command bits and a correct reply, with no host restart. That silence is a rule of my particular sensor fixture. SPI devices can have other rules.

| Simulated responder | Correct next word | Clean handover |
|---|---:|---:|
| V2 with host restart withheld | 0 | 0 |
| V3 with automatic restart | 180 | **180** |
| RP2040 PIO polling | 132 | 68 |
| RP2040 PIO with a second state machine | 132 | 86 |

Checking only the answer would have hidden **64 early drives** in the polling program. I added a second PIO state machine to watch chip select. It recovered 18 more cases. I also found my original PIO checker only inspected half the intended command. I fixed the window, added a deliberately late drive to test it and reproduced the same 180 results.

PIO has real advantages. It launched the faulty bit 60 ns earlier in the [variable-clock experiment](bench/recovery/guard.md). The two-state-machine responder uses 26 instructions of 16 bits. My responder uses 27 instructions of 24 bits and another 11 for the witness. These comparisons describe specific programs and workloads.

## V4 — Where does my own design break?

I’d picked the first interruption times myself. All the gaps were at least one clock long. What if the interruption started just after a clock edge and ended before the next one?

I varied the cut position, stopped clock level, speed, phase, gap and reply independently. I checked the first fragment too. I wanted to know whether a responder could handle the exchange from the beginning.

![48,000-case recovery results and the effect of shifting the phase](bench/v4/results/recovery.png)

| Simulated responder | Clean exchanges out of 48,000 | Share of this grid |
|---|---:|---:|
| V3 hardware running the V4 study | **42,600** | **88.75%** |
| RP2040 PIO with a second state machine | 14,848 | 30.93% |
| RP2040 PIO polling | 11,264 | 23.47% |
| PIO polling with an ideal external select gate | 11,264 | 23.47% |
| V2 with no host restart | 0 | 0% |

My chip passed **all 38,400 cases with gaps of 20 ns or longer**. All 5,400 misses were at 5 or 12.5 ns. The output switched off, but the program could miss the interruption entirely. When the output came back, it could still be sending the previous answer. In half those misses the next word looked right.

At the faster serial speeds some PIO trials also failed before the interruption. I repeated the comparison on the 28,800 cases at speeds where every first fragment passed. V3 recovered cleanly 25,560 times and the two-machine PIO program recovered 11,136 times. At the two longest gaps in that subset they both passed every case.

These fractions describe a deliberately difficult grid. I wouldn’t use them to predict reliability in the field. A 20 ns pulse on a real board is the first thing I’d want to measure.

[All results and controls](bench/v4/README.md#how-i-challenged-the-comparison) · [Raw data](bench/v4/results/cases.csv.gz) · [Simulator](bench/v4/campaign.cpp)

### Could I find the same boundary with fewer experiments?

For each set of conditions, I had ten possible gaps. A clean reply at a particular gap suggested I could try a shorter one. A failure suggested I should try a longer one. As I went along, I gave more weight to boundaries I’d seen before.

The search ran against the simulator one question at a time. It used **9,614 queries** to predict all 48,000 V3 outcomes. I then checked every prediction against the full sweep. The search and the independent audit were separate costs.

![Search costs and distribution of successful completion times](bench/v4/results/search.png)

I tried to beat my own method with a simple rule. Testing just the three shortest gaps also found every V3 boundary in 14,400 queries. But it found only 960 of 4,800 boundaries on either PIO program. The weighted search found all of them in 11,751 queries for polling and 10,434 with the helper.

There’s a catch. This works when a longer gap stays safe once a shorter one passes. A single later failure can break that assumption. I included a counterexample in the [search code](bench/v4/active.py). I’d keep checking occasional gaps away from the estimated boundary on a bench.

## What else can I teach the chip?

I gave the frozen circuit three new jobs. This was my most important test of flexibility.

| New program | What I asked it to do | Instructions A / B |
|---|---|---:|
| [DHT22](examples/v4/dht22.asm) | Start a sensor exchange, read 40 bits and let the host check the checksum | 17 / 0 |
| [NEC infrared](examples/v4/nec.asm) | Read a demodulated remote-control frame and recognise a repeat | 18 / 0 |
| [1-Wire Read ROM](examples/v4/rom-0.asm) | Recognise a command and return a full 64-bit device identity with [engine B](examples/v4/rom-1.asm) | 32 / 18 |

All 20 cases passed on the RTL and the archived routed gates. The ROM test taught me the most. The sensor mistook the end of its own presence pulse for the start of the command. I changed the program to wait until it could see the wire had been released. I used the last available instruction in engine A.

These are specific transactions. The [test guide](bench/v4/README.md#what-i-could-program-without-changing-the-layout) explains what the host does, which bad inputs I tried and where each demonstration ends.

## Why I kept the hardware

I wanted to see what the memory cost before asking for more. I coloured the storage cells using their locations in the routed design.

![Where the instruction, event and control registers ended up](bench/v4/results/floorplan.png)

I explored eight memory sizes, two ways to compare pins and three ways to suggest small placement changes. The alternative comparison used slightly more cell area. The best placement experiment improved a rough wiring estimate by less than 0.002%. Neither result justified replacing a working layout.

![Assembly sizes and storage-area trade-offs](bench/v4/results/capacity.png)

My [V3 layout](docs/physical-results.md#v3-recovery-and-capture) uses **35.76% of the 8×4 core on IHP CMOS5L**. It passed all ten Tiny Tapeout prechecks at a 50 MHz design target. Worst setup and hold margins across three timing corners were +2.675 ns and +0.108 ns. These are design-tool results. I have no fabricated-silicon measurements.

[Physical maps and critical path](bench/v4/README.md#what-the-layout-taught-me) · [Earlier fanout repair](V3.md#solving-timing-and-fanout-violations) · [External delay experiment inspired by CERN](bench/fine/README.md)

## What I’d do with a fabricated chip

I’d use an independent controller, the [passive test board I laid out](bench/v4/fixture/README.md) and a scope to move the select pulse across a real sampling edge. I’d measure when the output actually stops driving and compare those measurements with the simulation.

Then I’d give another engineer a blank program and ask them to bring a device that fails intermittently. The result I want is a small file they can hand to someone else who can reproduce the same fault.

## Check my work

- [Start with the review guide](docs/submission.md) or [run the V4 study](bench/v4/README.md#reproduce-the-study).
- [Read the complete V1–V3 design journal](V3.md), including the original diagrams, decisions and setbacks.
- [Inspect the ISA](docs/isa-v2.md), [example programs](examples/README.md), [verification](test/README.md), [formal checks](test/prove_v2.py) and [sources](docs/sources.md).
- [Download the verified layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) or [return to the V3 fallback](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b).

### How I used AI

I used Codex for research, architecture exploration, RTL, software, simulation, debugging, physical analysis, figures and writing. I’ve kept the programs, raw results, failed ideas and checks in the repository so you can challenge my conclusions.
