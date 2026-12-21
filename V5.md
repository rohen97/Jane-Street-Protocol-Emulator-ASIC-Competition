# The sensor answered. Can I trust it?

**A programmable protocol emulator for the Jane Street ASIC competition**

[V5 results](bench/v5/README.md) · [Inside the chip](#inside-the-v5-layout) · [How I used AI](#how-i-used-ai) · [RTL](src/project.v) · [Instruction set](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [Physical checks](docs/physical-results.md) · [Sources](docs/sources.md)

I asked a simulated sensor for an angle. It ignored me three times, then replied **341**. I ran the test again. Same delays, same angle. I accepted the first reading and rejected the second.

I’d flipped the last bit. The sensor uses that bit to make the total number of ones even. My software could spot the error because I’d kept the whole reply. If I’d saved only the angle and the time, the two records would have looked identical.

![Three missed requests and two fourth replies with different parity](docs/figures/v2-fourth.png)

That got me thinking about a mistake I try to avoid in quantitative finance. If I measure execution time only for orders that filled, what happened to the orders that never filled? I’d made the same choice with the sensor. I’d decided what counted as success before asking what I was throwing away.

**I built a chip that lets me program a failure, repeat it and watch what happens next.** The biggest surprise came when I turned the test on my own design. I found 2,700 cases where it returned the right word after driving the wire too early.

I fixed that in V5 by giving each engine three extra bits of memory. I kept the same sensor program and the same clock. **V5 passed all 48,000 original and 96,000 extended tests** in simulation. I then [repeated the tests on a model of the final layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495) and got the same results.

![Four metal layers taken from the actual V5 layout file, with dense signal wiring on the left and the regular grid extending across the block](bench/v5/results/metals.png)

*I coloured the top-level wiring in the [V5 layout file](docs/verification/d317613/README.md#how-i-made-the-layout-views) by metal layer. This is a design view before fabrication. The 8×4 circuit passed [all ten Tiny Tapeout prechecks](docs/verification/d317613/precheck.md).*

## Try it in a minute

Download [the offline viewer](bench/v4/results/viewer.html) using GitHub’s **Download raw file** button and open it in a browser. No board or installation is needed.

1. Choose **Hidden failure**. In case 90 the polling program on the simulated Raspberry Pi RP2040 drives the wire while the controller is still asking its question. The final word is correct. A second PIO state machine fixes that case.
2. Choose **Missed pulse**. Now look at my own V3 trace. A short interruption slips between clock edges.
3. Change the gap or phase in the table below the traces. Look for the first clean reply. At the bottom, switch to the 1-Wire test and watch the two engines take turns on one wire.

The viewer replays the V4 experiment on the [original V3 hardware](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b). I kept that failure visible so you can compare it with [the V5 fix](#v5--what-if-the-chip-could-remember-the-interruption).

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

To test whether I could teach the chip a new protocol after fabrication, I froze the V3 circuit and gave it three new jobs by changing only the programs. I later ran the same programs [on the V5 gates](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664881).

| New program | What I asked it to do | Instructions A / B |
|---|---|---:|
| [DHT22](examples/v4/dht22.asm) | Start a sensor exchange, read 40 bits and let the host check the checksum | 17 / 0 |
| [NEC infrared](examples/v4/nec.asm) | Read a demodulated remote-control frame and recognise a repeat | 18 / 0 |
| [1-Wire Read ROM](examples/v4/rom-0.asm) | Recognise a command and return a full 64-bit device identity with [engine B](examples/v4/rom-1.asm) | 32 / 18 |

All 20 cases passed on both versions in simulation, including the routed gates. The ROM test taught me the most. The sensor mistook the end of its own presence pulse for the start of the command. I changed the program to wait until it could see the wire had been released. I used the last available instruction in engine A.

These are specific transactions. The [test guide](bench/v4/README.md#what-i-could-program-without-changing-the-layout) explains what the host does, which bad inputs I tried and where each demonstration ends.

## Why I kept the V3 hardware for V4

Once I found those failures, I had a choice. I could make the program more efficient, move the logic around or change what the hardware could remember. I wanted a test that could tell me when an attractive idea was a waste of time.

### How I used AI

What stuck with me from [OpenAI’s chip design work](https://openai.com/index/advancing-chip-design-with-our-models/) was how they judged the suggestions. I could let a model propose lots of changes, but I had to decide what counted as an improvement before seeing the results. I kept the workload fixed, checked behaviour first and measured what each change cost. I used Codex to help generate alternatives, write tests and analyse the results. I used Yosys, Icarus and Verilator to check the designs and Tiny Tapeout to build the layout.

**Could I make a wait instruction cheaper?** The engine has to ignore pins the program doesn’t care about. I tried two ways to do that. One compares the pins first and ignores any differences outside the mask. The other masks both inputs before comparing them.

I used [a formal check on the frozen design](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/blob/v4-frozen-3d2522c/bench/v4/variants.py) to prove that the two expressions agree for every binary input. Both passed the protocol tests. The rewrite used [about 104 µm² more cell area](bench/v4/results/mapping.csv) in synthesis and had the same logic depth. I kept the original. Being correct was only the first hurdle.

**Could I move the storage closer to where I needed it?** Reading about [AlphaChip](https://deepmind.google/blog/how-alphachip-transformed-computer-chip-design/) and [VeoPlace](https://kempnerinstitute.harvard.edu/news/rethinking-chip-design-with-ai-that-can-see/) made me want to see where the bits had actually landed. My design had no large memory blocks to rearrange. I plotted the individual registers instead.

![V3 placement used for the V4 investigation, with storage and control registers identified by their signal names](bench/v4/results/floorplan.png)

I tried [three ways to choose swaps between identical cells](bench/v4/results/placement.csv), 600 proposals each. The best reduced a rough wiring estimate by less than 0.002%. I left the layout alone. I also compared [four program sizes and four log sizes](bench/v4/results/banks.csv). That gave me [16 combinations](bench/v4/results/capacity.csv) to weigh up before spending more area on memory.

![Assembly sizes and storage-area trade-offs](bench/v4/results/capacity.png)

The decisive clue was much simpler. V4 passed every gap at least one clock long. Only the shorter gaps failed. Moving memory cells could shorten wires, but it couldn’t tell the program about an event it had never observed.

[V4 study on the frozen hardware](bench/v4/README.md#what-the-layout-taught-me) · [Earlier timing and fanout repair](V3.md#solving-timing-and-fanout-violations) · [External timing experiment inspired by CERN](bench/fine/README.md) · [Research and tools](docs/sources.md)

## V5 — What if the chip could remember the interruption?

I went back to case 1,365. The controller stopped talking to the sensor for 5 ns, then asked a new question. The sensor replied zero. That was the right number. It had also started sending the old answer while the controller was still asking the question.

![A 5 ns gap followed by stale drive in V4 and silence in V5](bench/v5/results/handover.png)

My clock ticks every 20 ns. A 5 ns interruption can fit entirely between ticks. The switch that disconnects the output could see it. My program could miss it. I could write a longer program and still never know it had happened.

So I made the switch leave a record. When the controller lets go, the switch disconnects the output and clears a bit. That bit stays cleared long enough for the clocked circuit to see it. The engine can then throw away a half-finished reply, or finish a valid one. I also make the output wait one extra clock before it can reopen. The sensor program, pins and clock speed stayed the same.

I rebuilt [the frozen V4 design](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c) alongside V5 and ran both against the same simulated Raspberry Pi RP2040 PIO programs. To pass, each responder had to get the first fragment right, stay quiet through the new command and send the full next word correctly.

| Clean exchanges at 50 MHz | Original 48,000 | Extended 96,000 |
|---|---:|---:|
| V5 | **48,000** | **96,000** |
| V4 | 42,600 | 59,400 |
| RP2040 PIO with a second state machine | 14,848 | 3,136 |
| RP2040 PIO polling | 11,264 | 3,136 |

![Clean recovery by time between requests for both designs and both PIO programs](bench/v5/results/recovery.png)

V5 recovered all **5,400** cases I lost in V4 and kept every earlier pass. I then changed the speed between requests and moved the cut close to a clock edge. I deliberately gave the extended test lots of short gaps. Nineteen of its twenty gaps were 40 ns or shorter.

I also checked whether the fastest settings had unfairly penalised PIO. At speeds where everyone got the first fragment right, V5 passed 28,800 of the original cases, V4 passed 25,560 and the PIO helper passed 11,136. At the two longest gaps they tied. PIO remains the quicker choice for the earlier [fault-launch experiment](bench/recovery/guard.md).

The most useful part of this project is that I can hand someone the original program, the failing trace and a test that catches my old mistake. They can change the program and try to break my fix. That's what I want from a chip built to test other devices.

[Read the experiment and reproduce the results](bench/v5/README.md) · [See every gap](bench/v5/results/summary.csv) · [Review the tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651934297) · [Check the V5 layout run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156)

## Inside the V5 layout

I wanted to know whether the change that fixed the simulations was worth paying for in silicon. I compared the final layout with the one V4 used. Each engine gained two registers that remember the release and one that delays permission to drive again. You can see those [six cells](bench/v5/results/capture.csv) in the two enlarged views.

![The V5 placement with program and event storage highlighted and the three new registers in each engine enlarged](bench/v5/results/placement.png)

| What I measured | V4 fallback | V5 |
|---|---:|---:|
| Clean handovers on the original 48,000 tests | 42,600 | **48,000** |
| Storage registers | 3,311 | 3,317 |
| Core area used | 35.76% | 35.91% |
| Smallest setup margin at 50 MHz | +2.675 ns | +3.455 ns |
| Smallest hold margin at 50 MHz | +0.108 ns | +0.107 ns |

Core use rose by 0.1572 percentage points. That’s [1,900 µm² of additional cell area](docs/verification/d317613/README.md#how-much-did-the-change-cost). My next concern was whether remembering an interruption would slow the chip down.

![The slowest V5 setup path starts at the event index and ends at output bit zero](bench/v5/results/readback.png)

At 50 MHz I have 20 ns between ticks. The tightest setup check was in the path that lets the host read the event log. The signal arrived **3.455 ns before its deadline** at the slow corner. All three timing corners passed. Placement changed too, so I can’t attribute the better setup margin to the six registers alone.

### How I tried to prove myself wrong

I could prove the two pin comparisons were equivalent. With V5 I wanted the behaviour on short interruptions to change. Requiring it to match V4 there would have preserved the bug. I needed a test that failed for the right reason. I ran a separate controller against frozen V4 first. It caught the old answer coming back on its very first trial. V5 then passed [480 interrupted transfers](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664828) and [120 streams with three interruptions followed by two normal endings](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664580). I also deliberately broke the capture and output logic. The [formal checks](test/prove_v2.py) found both mistakes.

Finally I replaced my V5 design code in the experiment with the circuit from the layout. I left V4, PIO, the inputs and the scoring rules alone. The [full replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495) agreed on all 144,000 cases and 180 earlier controls. The [scores and saved pin traces](docs/verification/d317613/comparison.csv) matched byte for byte.

The result I trust most is that the old chip fails and the new one passes the same test. That’s a useful property for a device whose job is to help someone else find a bug.

[See the layout evidence](docs/verification/d317613/README.md) · [Inspect every timing corner](docs/physical-results.md#v5-short-pulse-capture) · [Reproduce the comparison](bench/v5/README.md#reproduce-the-study)

## What I’d do with a fabricated chip

I placed pulses as short as 1 ns in a digital simulation. That model leaves out physical delays. The [cell timing tables](docs/verification/d317613/README.md#why-i-still-need-a-board) show that how fast the input changes matters too. I still need to measure the shortest pulse a real chip can reliably capture. I’d use an independent controller, the [passive test board I laid out](bench/v4/fixture/README.md) and a scope to move the select pulse across a real sampling edge. I’d measure when the output actually stops driving and compare those measurements with the simulation.

Then I’d give another engineer a blank program and ask them to bring a device that fails intermittently. The result I want is a small file they can hand to someone else who can reproduce the same fault.

## Check my work

- [Start with the review guide](docs/submission.md) or [run the V5 study](bench/v5/README.md#reproduce-the-study).
- [Read the complete V1–V3 design journal](V3.md), including the original diagrams, decisions and setbacks.
- [Inspect the ISA](docs/isa-v2.md), [example programs](examples/README.md), [verification](test/README.md), [formal checks](test/prove_v2.py) and [sources](docs/sources.md).
- [Return to frozen V4](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c) · [Download the verified V3 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) or [return to the V3 fallback](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b).

Codex also helped with research, RTL, software, debugging, figures and writing. I’ve kept the [raw results](bench/v5/results/summary.csv), rejected ideas and [checks on the main branch](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50729195551) so you can challenge my conclusions.
