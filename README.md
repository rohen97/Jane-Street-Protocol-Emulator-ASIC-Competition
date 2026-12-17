# The sensor answered. Can I trust it?

**A programmable protocol emulator for investigating intermittent failures**

Jane Street ASIC Competition · IHP CMOS5L · Tiny Tapeout 8×4 · V3

**[Sources and evidence](docs/sources.md)** · [Verified V3 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) · [Compare V1 and V2](#v1-and-v2-side-by-side) · [Compare tools](#how-i-compare-with-existing-tools) · [Run the demo](#reproduce-the-results) · [RTL](src/project.v) · [Instructions and pins](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [Verification](test/README.md) · [Review guide](docs/submission.md) · [Frozen V2 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6fd4062)

## V3 · How quickly can I trust the next reply?

I had a green result on every interrupted transfer. Then I realised I had given the controller the same 520 ns break every time. In quantitative research I would ask how sensitive the result was to that one choice. So I shortened the break until only one system clock separated the two requests.

V2 let go of the wire, but an interrupted program needed a restart. In V3 I added a way to forget the unfinished bits, log the interruption and listen again. I also let the log keep rolling until the fault, so I can see what led up to it.

I ran **180 interruptions** in simulation. A clean handover means the sensor stayed quiet for the whole next command and returned the right word. Without a host restart V2 stopped on all 180 cuts. V3 recovered cleanly on all 180. My RP2040 PIO polling program returned 132 correct words, but only 68 were clean handovers. At gaps of 160 ns and 520 ns both passed every case. PIO used fewer program bits.

I then moved a single bit later in 120 more trials. Both programs produced the same 43 parity failures. That gives me a useful control. I can move a reply across a sampling deadline and see where it breaks.

![V3 and PIO recovery by gap and the shared effect of delaying a parity bit](bench/v3/sweeps.png)

[Three-way comparison](bench/v3/README.md#three-way-replay) · [How I tested it](bench/v3/README.md) · [All 300 paired trials](bench/v3/trials.csv) · [Compile a scenario](tools/resilience.py) · [Decode a trace](tools/trace_v3.py)

**Could I go below one clock?** I tried programming four external delay paths using an approach I found in CERN’s instrumentation. I compared 64 latch and data words against CERN’s own simulated controller. All matched. The 10 ps step is a model assumption. I have no physical timing measurements. [Fine-delay experiment](bench/fine/README.md)

## How I got here

**[See the 100th request](#what-if-the-controller-gets-no-warning)** · I sent the same command 101 times. The sensor hid one bad bit in the stream. I checked whether the controller recovered.

**[What if the clock stops?](bench/recovery/guard.md)** I changed the chip so a pause holds the current bit and deselection releases the wire even with no further clock edge. [New RTL and PIO measurements](bench/recovery/guard.csv)

## What does a pass hide?

Imagine I test 10,000 sensors. Every one eventually returns the angle I expect. I save a spreadsheet with 10,000 green ticks. The next morning, someone asks which sensors needed four tries.

**I can’t answer. I threw that information away when I decided what to record.**

That batch is hypothetical. Here is the smaller experiment I actually ran in simulation. My angle sensor ignored three requests. On the fourth, it signalled readiness after 80 ns. I finished recording the answer 32.72 µs after that request. The angle was 341.

I ran it again. Same three misses. Same timing. Same angle. **I accepted the first reading and rejected the second.**

I had flipped the last bit. That bit, called parity, makes the total number of ones in a valid word even. The second word had an odd count. My host software caught it because the chip had saved the entire reply.

I built a programmable chip that can play either side of this exchange. I can make a sensor fail on cue, observe the controller’s response and inspect the evidence afterwards. Here is how I arrived at that design.

![Three timeouts precede two fourth replies. Both encode angle 341. Only the last parity bit changes.](docs/figures/v2-fourth.png)

[Follow the fourth request clock by clock](docs/paired.md) · [Inspect the measured pins and event records](docs/verification/v2/paired.txt)

## Why I changed the design

A protocol is an agreement about who drives each wire, when the other side should look and what the bits mean. To build my first program, I asked which of those decisions I could make in advance.

For a UART transmitter I know the byte and the speed. I can write down every change of level before I start. For a sensor I can choose when to ask, but the sensor chooses when to answer. I needed an instruction that could wait. I also needed a deadline so a silent sensor couldn’t hold the test open forever.

### What the research changed

[RP2040 programmable I/O](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#hardware_pio) gave me a starting point. I could describe protocols as short programs that control pins. [Pico de Gallo](docs/provenance.md#design-references) suggested testing against another device. The [Linux I²C fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) gave me a reason to make that device deliberately uncooperative.

Later, [research on programmable sensor interfaces](docs/provenance.md#research-behind-the-experiments) helped me draw a boundary. I put decisions that must happen on a particular clock inside the chip. I left interpretation, including parity and checksum checks, to software that can run after the exchange.

### V1 · How much could one timestamp tell me?

I pulled one wire low to ask for a reply and waited for another to rise. My first test reset the sensor after every request. Then I let it remember the requests and told it to ignore three. My program stopped at the first miss. It would never see the fourth reply. I added a choice to stop for inspection or retry automatically.

I could still save only the latest timestamp. Could I recover the history from that one number? I made each miss cost exactly 20 clocks. In [one diagnostic](examples/late_probe.asm), the earliest successful reading was 16. Three misses and a fourth reply three samples later than the earliest possible match gave me `16 + 3 × 20 + 3 = 79`.

I checked [64 attempts × four possible sample positions](V1.md#how-i-fit-256-outcomes-in-one-byte). Each produced a different byte. Attempt 65 could look like attempt one, so I had to bound the experiment. And even within that window, both angle readings above would give the same timing result.

**I needed to save what arrived as well as when it arrived.** That explained the need for memory. It left a separate question about who should produce the fault.

### Why I chose two engines

Could I use a single larger engine to play both parts?

I wanted to run **both sides of the experiment at once**. Imagine the instant the controller asks for a reading. The controller starts counting down to its deadline. At the same instant, the simulated sensor has to notice the request, count it and decide whether to stay silent.

With one program, I would have to fit the sensor’s work between the controller’s checks. Every change to the sensor program could change when the controller looked for a reply. That would make the result hard to interpret. Did the sensor answer late, or did my test look late?

I wanted to change one thing at a time. So I gave each side its own program and both sides the same clock.

- **Engine A plays the controller.** It makes a request, waits up to eight samples and tries again on a miss.
- **Engine B plays the sensor.** It counts requests independently. I can tell it to answer immediately or ignore three requests and answer the fourth.

I connected their pins in the simulator. I could now change B’s behaviour while leaving A’s program untouched. On the fourth request, A recorded the same three misses and the same response timing in both runs. The saved words were `0x5560` and `0x5561`. That last bit gave my host software the evidence it needed to reject the second reading.

### V1 and V2 side by side

![V1 waits for an external sensor. In V2 the controller and sensor run independently on one clock. Capturing both words reveals the parity error that timing alone misses.](docs/figures/v1-v2-architecture.png)

I kept the green controller program fixed and changed only the purple sensor’s reply. The second engine let me control the fault. Saving the whole word let me detect it. [Figure source](tools/plot_architecture_comparison.py)

| What I wanted to know | V1 · original engine | V2 · dual mode |
|---|---|---|
| Did the sensor miss a request? | I inferred the attempt from one timestamp and a known retry schedule. | I can read a separate record for each miss while the log has space. |
| Was the fourth answer correct? | My timing probe gave both replies the same verdict. | I captured the 16-bit word and checked parity on the host. |
| Could I play both roles? | I could transmit, then load a receiver and replay a recording. | Two programs run at once. Either engine can play either role. |
| How much could I keep? | 16 program bytes and the latest 8-bit timestamp. | Each engine has 32 instructions and 16 records containing time, a label and data. |
| How quickly must the host respond? | My SENT receiver needed two reads within 1.28 µs. | I recorded all nine edges of a frame before the first host read. |

The trade-off was area. [Core use rose from 1.70% to 34.80%](docs/physical-results.md) within the same 8×4 allocation. Both designs met 50 MHz. I kept the original engine available at reset because a four-byte program still answers the simple timing question well.

[How I divided the eight pins and tested the two engines independently](docs/evolution.md#5-moving-the-host-freed-the-pins)

## From a command to a fault

![The host loads two 32-word programs. Each engine controls four wires and stores 16 events. A signal between engines coordinates the response.](docs/figures/v2-architecture.png)

I tried a harder test. Could an external controller choose which reading goes wrong **after** I had started the chip?

I wrote a small SPI test device. SPI is a clocked connection where the controller sends a command and reads bits back. I chose two commands for this experiment. One asks for a valid word. The other asks for the same word with bad parity. An unknown command gets a separate reply.

| Seven commands, in order | 25 | A4 | A5 | A5 | 25 | E5 | A5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reply in hexadecimal | 5560 | FFFF | **5561** | **5561** | 5560 | FFFF | **5561** |
| Trigger pulse | — | — | Yes | Yes | — | — | Yes |

Engine A reads the command. When it sees `A5`, it changes one bit of the reply and signals B. Both engines record the same timestamp. Two clocks later A starts sending and B raises a trigger for 80 ns. A logic analyser could use that pulse to capture the faulty transfer.

![At clock 10 A begins the faulty SPI reply and B raises an 80 ns trigger. Only the last bit differs between the two words.](docs/figures/v2-trigger.png)

The green trace shows when A starts driving the reply wire. The first bit is zero, so watching the data level alone could hide that moment. I use the purple pulse to mark the start of the transfer, then keep recording through the final parity bit.

I sent two faults back to back, then requested a good reading. I also tried two commands only one bit away from `A5`. Exactly three pulses appeared. The host issued one start and stayed quiet through all seven exchanges. [Programs, measured timing and limits](docs/reactive.md)

The opening angle experiment uses an encoder-style serial interface. This command experiment uses my own SPI test protocol. The real encoder does not understand these commands. Both examples run on the same hardware design.

## What if the controller gets no warning?

My special fault command gave the controller a clue that a real failure would never provide. I wanted to remove it. First I found a problem in my own test equipment. After four ordinary reads, the trigger had already stopped listening. I extended its wait from 4,096 to 1,048,576 clocks and added a test that makes the fifth read fail. The trigger now catches it. [Listening limits](docs/reactive.md)

Then I gave the chip a different program. **Count to 100, flip the parity bit and mark that instant on a wire.** Every request is identical. The chip gets one start. A simulated controller checks what comes back and decides whether to retry.

![The bad bit launches with an 80 ns trigger. Both simulations start the retry after 1.52 microseconds and sample the final clean bit after 25.02 microseconds.](docs/figures/recovery.png)

On request 100 the controller saw bad parity. On request 101 it got the correct word. I also tried a controller that stayed silent. Both engines recorded a timeout, so I could tell the difference between recovery and giving up.

**PIO matched the timing and used half the program bits.** What I gained with V2 was a record of both ends of the retry on the same clock as the fault. My PIO observer measured the start within one tick and returned one interval. The controller determines how quickly it retries. This experiment shows what I can learn about that decision.

That first program needed fixed bit timing and a dedicated reply wire. I kept it as a baseline. [Seven cases, the PIO programs, timing arithmetic and limits](bench/recovery/README.md) · [Reproduce the comparison](bench/recovery/README.md#reproduce)

## What if the clock stops?

I realised that I had made two assumptions. I knew how long each bit would last, and I expected the controller to finish every read. Either assumption can fail on a shared bus.

I gave the chip one counter for requests and another for bits. Now the sensor follows the controller's clock. I also connected chip select directly to the permission to drive the reply wire. If the controller walks away, my chip does not need another clock to let go.

I tested 500 kHz, 1 MHz, 2 MHz and speed changes inside a frame. Both my chip and PIO got all 116 complete replies right. PIO launched the bad bit 60 ns earlier. Then I stopped the clock mid-reply and deselected the sensor. **My chip released the wire before the next system clock in all 32 interruptions.** My PIO program was still driving after 26 clocks. These are digital simulations. Physical release delay still needs measurement.

[How I built it, where it stops working and how to reproduce the comparison](bench/recovery/guard.md)

## Could I reuse the design for another protocol?

I wanted to find out which decisions were general enough to reuse. I changed the device, the clock and which end of the connection my chip played.

**Can I add a protocol after layout?** I loaded a [nine-word 1-Wire program](examples/v2/presence.asm) into the same design. At 5 MHz I pulled the line low for 480 µs, released it, sampled 70 µs later and checked that the line returned high. A disconnected device, a presence pulse and a stuck wire gave three different results. I tested reset and presence only. [Timing reference](https://www.analog.com/en/resources/technical-articles/1wire-communication-through-software.html) · [Pin test](test/v2_presence.v)

**What if the other device controls the clock?** On an I²C bus either end can keep a wire low. I made a high output release the wire and waited until I actually observed it rise. One program selected a sensor register. Only after the sensor accepted it did the other program take over and read the value. When the sensor refused, the read never began. [34 I²C cases, including a one-clock change from success to timeout](docs/i2c.md)

**What if I cannot service the chip in time?** My first SENT sensor receiver needed two host reads in 1.28 µs. A frame contains eight time intervals, which need nine edges to measure. That ruled out an eight-entry log. With 16 entries I captured all nine edges before the host read anything. I replayed the same **1,088 frames** at 17 sender speeds and four starting phases. All **9,792 timestamps** matched the independent schedule on both RTL and [the routed gate model](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49626883113). [One frame worked through by hand](docs/paired.md#why-i-needed-room-for-nine-timestamps)

**What if both ends share the same mistake?** Connecting my two engines together was useful, but they share a clock and a design. I added independent simulated devices. I shifted the SPI clock relative to mine, checked which end drove each wire and tried all four SPI modes. An independent I²C peer exposed a clock period one cycle too short. I allowed an extra clock on the acknowledgement and data paths and ran both speeds again. [Paired and independent tests](docs/paired.md#how-i-challenged-the-model)

## How I compare with existing tools

I wanted to know whether my approach earned its place on a test bench. I ran a matched timing experiment against an emulated RP2040 PIO program. For the other tools I compared documented capabilities. I have no head-to-head performance measurements for them.

| Tool | Where I would use it | What I chose for this chip |
|---|---|---|
| [RP2040 PIO](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) | I can coordinate several state machines and build many kinds of timed I/O. | I combined waiting, recording a timeout and deciding to retry in hardware. |
| [TI programmable real-time units](https://software-dl.ti.com/mcu-plus-sdk/esd/AM263PX/26_01_00_08/exports/docs/api_guide_am263px/DRIVERS_PRUICSS_PAGE.html) | I would consider their firmware and industrial communications support for a network interface. | I kept each engine small. A deadline and a reply fit in a short program, but one I²C read already uses all 32 words. |
| [Glasgow Interface Explorer](https://glasgow-embedded.org/en/use/basic.html) | I can change the FPGA logic and host software together for a custom interface. | I fixed the circuit and tested how far I could get by changing only the programs. |
| [Logic analyser](https://downloads.saleae.com/specs/logic_8_data_sheet.pdf) | I would use it to record and decode the waveform independently. | I can create the faulty reply and supply the pulse that tells the analyser when to capture it. |
| [Dedicated SPI controller](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#hardware_spi) | I would use it for routine transfers with a standard device. | I wanted to choose exactly which request to ignore and which bit to corrupt. |

My first speed comparison gave me a 120 ns lead after three misses. When I let PIO release the sensor during its final pin test, that lead disappeared for the tested reply. So I gave both programs the same reporting job. At 25 MHz both recovered 256 outcomes and retried every 800 ns. The V1 program took **4 bytes** and PIO took **30 bytes**. Those are resident program sizes for that one task. They exclude host setup and say nothing about the relative speed of V2. [Programs, controls and timing graphs](V1.md#what-i-learned-by-trying-to-beat-my-own-result)

What I find most useful in V2 is the combination. I can change the fault without changing the controller, mark the affected transfer on a spare pin and compare the two logs afterwards. That is the experiment I would show a judge.

## How I tested my assumptions

In quantitative research I ask what else could explain a result. Here, a late observation could mean the sensor was slow or my controller looked too late. I treated those as competing explanations.

| Research question | How I tested it |
|---|---|
| What information did I lose? | I found two different words that gave the same angle and response time. |
| Could I isolate the cause? | I held the controller program fixed and changed one bit of the sensor reply. |
| Where does the decision change? | I moved a reply across the deadline one clock at a time and included complete silence. |
| Could I replay a failure? | I fixed the random seed and calculated expected timing from the input schedule. The chip follows deterministic rules. |
| Did the model survive implementation? | I checked the chip pins in the original logic simulation and repeated the experiments on the routed gates. |

The [1,088 sensor frames](docs/paired.md#why-i-needed-room-for-nine-timestamps) form a grid of deliberately chosen cases. Passing them gives me confidence about those combinations. It does not tell me the probability of failure in a fleet of 10,000 sensors.

- **I challenged the deadline rule.** I used randomness in the tests and kept the chip deterministic. In [128 seeded trials](test/v2_stress.py), 31 replies and 25 inter-engine signals arrived on their final allowed sample. I also proved that a match wins on the last sample in one engine and deliberately broke it in a temporary copy. The check caught the change. [Proof and assumptions](docs/v2-proof.md)
- **I challenged the model itself.** My first layout passed precheck and failed its first simulated UART frame. Later I found that reading a timestamp could accidentally release the sensor. Those failures changed how I check reset, timing and pin ownership. [The eight steps through V1](V1.md#how-the-design-evolved) · [How I redesigned the model for V2](docs/evolution.md)
I kept the [failed experiments and revisions](docs/evolution.md) alongside the passing results so someone else can challenge the same assumptions.

## Did it fit?

**V3 fits the 8×4 core at 50 MHz.** It uses 35.76% of the core, up 0.52 percentage points from the guarded V2 layout. Worst setup slack fell from 3.97 ns to 2.68 ns. I accepted that cost after [all three corners](docs/physical-results.md) and [all ten prechecks](docs/verification/80a4909/precheck.md) passed. The [routed replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49886543438) includes all 304 new cases and the fine-delay interface. [Archive and checksum](docs/physical-results.md#v3-recovery-and-capture) · [Build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360)

### Earlier measurements

**Yes. With guarded SPI I used 35.24% of the 8×4 core at 50 MHz.** I spent another 0.44 percentage points to separate frame and bit counting and release the wire on deselection. The new layout passed [all ten prechecks](docs/verification/6fd4062/precheck.md), [timing at three corners](docs/physical-results.md) and [all eight routed pin suites](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734910377). I repeated [the full SENT replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734845695) on the new layout too.

For the earlier V2 release, the two engines and the original byte engine together occupied **34.80% of the 8×4 core** after routing. I kept the 50 MHz target. The [revised layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d) passed [all ten Tiny Tapeout prechecks](docs/verification/174e84d/precheck.md), [timing at three corners](docs/physical-results.md) and [the gate-level tests](docs/verification/174e84d/pin-tests.txt).

My first V2 layout passed Tiny Tapeout precheck. I still rejected it. Four drivers had too many loads after the router added protection diodes. That is a fanout violation. Three pins on another wire changed level too slowly, a slew violation. I split long signal paths into shorter sections. All four failures disappeared, along with three slow transitions. [What I changed, what it cost and the timing margins](docs/physical-results.md)

![Across V1 and the first and revised V2 layouts, core use rose from 1.70% to 32.04% to 34.80%. The revised route cleared four fanout and three slew violations.](docs/figures/design-tradeoffs.png)

I read the two timing rows together. **Setup** tells me how early data arrived before the clock sampled it. **Hold** tells me how much longer it stayed stable than required. Both need margin. I spent another 2.76 percentage points of core area on shorter routes. Setup improved, but hold fell to 0.089 ns. That is the first number I would check after another layout change. [Dashboard source](tools/plot_tradeoffs.py) · [Route lengths and measurements](docs/physical-results.md#what-the-extra-area-bought)

## Reproduce the results

From the repository root, with Python 3.10+, Icarus Verilog and a POSIX shell, run

```sh
sh examples/review.sh
```

Run `python3 -B test/v2_resilience.py` for 304 V3 cases and `python3 -B test/v2_fine.py` for the external delay interface. [V3 reproduction guide](bench/v3/README.md#how-to-rerun-it)

Run `python3 -B test/v2_guard.py` for the clock sweep and interruptions. For the additional fault and presence experiments run `python3 -B test/v2_recovery.py` and `python3 -B test/v2_presence.py`. [RTL and PIO run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49721350770) · [Routed tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49721343824)

The review script runs the original nine demonstrations on RTL without a board. To start with just the seven-command experiment, run `python3 -B test/v2_reactive.py`. The [example guide](examples/README.md) shows how to assemble the programs.

[Passing RTL and formal checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744848) · [V2 physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) · [Results and scope](docs/physical-results.md)

## Where my design fails

| How the experiment can mislead me | What I do about it |
|---|---|
| A seventeenth event arrives. | By default I keep the first 16. With V3 WINDOW I overwrite the oldest until capture freezes. In either case I check for lost history. |
| Two signals reach a busy engine before it consumes the first. | They can merge into one pending signal. I need a queue if every signal must be counted. |
| Two bits flip in the same word. | Parity can still pass. I would use a stronger check where the protocol supports one. |
| A signal changes very close to a sampling edge. | Two input registers reduce the risk of an unsettled signal. I need hardware measurements to quantify the uncertainty. |
| A program needs more work than fits between two edges. | A predictable schedule still has a cost. In my I²C controller I added a guard clock and accepted [396.8 kHz instead of 400 kHz](docs/i2c.md) on ordinary data bits. |

## What I would improve next

Two continuous SENT frames share an edge and need 17 records. I would test a second buffer that the host can empty while the next frame arrives. I would measure the longest host pause it can tolerate before dropping a reading.

On a board I would move a reply across the deadline in small steps and measure how often the decision changes. Digital simulation can show what happens after an input is sampled. It cannot tell me how an actual pin behaves near that edge. **All results here come from design tools and simulation. I have no fabricated-silicon measurements.**

## What I want to build on

I started by imagining a spreadsheet full of green ticks. Today I could go back to the bench and ask a much more precise question. If the sensor ignores three requests and corrupts the fourth answer, will the controller catch it? I can now arrange that experiment in simulation, repeat it and show exactly what crossed the wires.

The part I most want to see after fabrication is someone else’s experiment. They might have a device I have never used and a failure I never thought to test. I designed the chip so they can start by writing a program.

## AI assistance

I used Codex for research, design exploration, RTL, host tools, test development, debugging, workflow execution, figures and editing. I have included the source, the failed experiments and the evidence behind the claims so the work can be checked independently.
