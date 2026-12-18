# The sensor answered. Can I trust it?

**A programmable protocol emulator for investigating intermittent failures**

Jane Street ASIC Competition · IHP CMOS5L · Tiny Tapeout 8×4 · V3

**[Sources and evidence](docs/sources.md)** · [Verified V3 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) · [Compare V1 and V2](#how-the-architecture-changed) · [Compare tools](#how-existing-tools-approach-the-problem) · [Run the demo](#15-reproducing-my-results) · [RTL](src/project.v) · [Instructions and pins](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [Verification](test/README.md) · [Review guide](docs/submission.md) · [Frozen V2 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6fd4062)

## 1. The problem

### What does a successful response actually tell us?

I asked a simulated angle sensor for a reading. It ignored me three times. On the fourth try it said it was ready after 80 ns. I finished reading the reply 32.72 µs after that request. The angle was 341.

I ran the experiment again. Same three misses, same timing, same angle. **I trusted the first reading and threw the second one away.**

### What information are we throwing away?

I’d changed just the last bit. It’s a parity bit, which makes the total number of ones even. The second reply had an odd count. If I’d kept only the angle and the time, I’d have lost the one clue that something had gone wrong.

![Three timeouts precede two fourth replies. Both encode angle 341. Only the last parity bit changes.](docs/figures/v2-fourth.png)

[Follow the fourth request clock by clock](docs/paired.md) · [Inspect the measured pins and event records](docs/verification/v2/paired.txt)

### Why rare failures matter

Imagine a spreadsheet with 10,000 successful readings. How many took four attempts? Did the same sensor struggle every time? I can repeat the test tomorrow, but those answers are already gone.

### A lesson from quantitative finance

In quant finance, I’d be wary of a backtest that measured execution time only for orders that filled. The missing orders might be the most interesting ones. I’d made much the same mistake with the sensor.

That gave me a concrete goal for the Jane Street competition. **I wanted to create a failure on demand and keep enough evidence to tell whether the next exchange really went well.** In my final simulation, checking the returned word alone would have hidden 64 problems.

## 2. Breaking the problem down from first principles

### How do electronic devices communicate?

Picture two devices connected by a few wires. One asks a question by changing the voltage on a wire. The other answers with a sequence of highs and lows. A protocol tells them whose turn it is to drive each wire and when to read it.

### What happens when communication breaks down?

Suppose the controller stops halfway through a reply and immediately asks another question. The sensor has two jobs. It has to stop sending the old answer, and it has to recognise the new question. I eventually learnt to test those separately.

### What would the ideal testing instrument do?

I wanted to be able to say “ignore the first three requests, answer the fourth, then try that again with one bit wrong”. I wanted the controller to see ordinary traffic and the person running the test to know exactly when I changed it.

### Defining the design objectives and constraints

I had an 8×4 Tiny Tapeout allocation, eight bidirectional pins and a 50 MHz target. At that speed I get 20 ns per clock. I needed predictable timing, a record of missed replies and a way to teach the chip new protocols after fabrication. That last requirement steered me towards small programs that control the pins directly.

## 3. Researching existing solutions

### How existing tools approach the problem

I started by asking what I’d reach for on a workbench. Sending a normal request, inventing an awkward reply and independently checking the result are three different jobs.

| Tool | Where I would use it | What I chose for this chip |
|---|---|---|
| [RP2040 PIO](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) | I can coordinate several state machines and build many kinds of timed I/O. | I combined waiting, recording a timeout and deciding to retry in hardware. |
| [TI programmable real-time units](https://software-dl.ti.com/mcu-plus-sdk/esd/AM263PX/26_01_00_08/exports/docs/api_guide_am263px/DRIVERS_PRUICSS_PAGE.html) | I would consider their firmware and industrial communications support for a network interface. | I kept each engine small. A deadline and a reply fit in a short program, but one I²C read already uses all 32 words. |
| [Glasgow Interface Explorer](https://glasgow-embedded.org/en/use/basic.html) | I can change the FPGA logic and host software together for a custom interface. | I fixed the circuit and tested how far I could get by changing only the programs. |
| [Logic analyser](https://downloads.saleae.com/specs/logic_8_data_sheet.pdf) | I would use it to record and decode the waveform independently. | I can create the faulty reply and supply the pulse that tells the analyser when to capture it. |
| [Dedicated SPI controller](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#hardware_spi) | I would use it for routine transfers with a standard device. | I wanted to choose exactly which request to ignore and which bit to corrupt. |

### What I learnt from Raspberry Pi PIO and other architectures

[RP2040 programmable I/O](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#hardware_pio) gave me a starting point. I could describe protocols as short programs that control pins. [Pico de Gallo](docs/provenance.md#design-references) suggested testing against another device. The [Linux I²C fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) gave me a reason to make that device deliberately uncooperative.

### What I learnt from academic research and open-source hardware

Later, [research on programmable sensor interfaces](docs/provenance.md#research-behind-the-experiments) helped me draw a boundary. I put decisions that must happen on a particular clock inside the chip. I left interpretation, including parity and checksum checks, to software that can run after the exchange.

I revisited that split after the physical build. The research helped me decide what to test next and how to compare the designs. I’ve recorded [when each source influenced the project](docs/provenance.md).

### Where I saw an opportunity to do something differently

A logic analyser can show me the exact point where a transfer went wrong, provided I capture it. What if the program that introduced the fault could trigger the analyser on that very clock and keep a record of the retry?

## 4. V1 — Can I measure a failure?

### Designing my first programmable engine

I started with a UART transmitter. I knew the byte and the baud rate, so I could work out every transition in advance. A LIN header gave me another waveform to generate. Then I tried a request where I had no idea when the answer would come.

I pulled one wire low to ask for a reply and waited for another to rise. My first test reset the sensor after every request. Then I let it remember the requests and told it to ignore three. My program stopped at the first miss. It would never see the fourth reply. I added a choice to stop for inspection or retry automatically.

### Making time a measurable quantity

I could still save only the latest timestamp. Could I recover the history from that one number? I made each miss cost exactly 20 clocks. In [one diagnostic](examples/late_probe.asm), the earliest successful reading was 16. Three misses and a fourth reply three samples later than the earliest possible match gave me `16 + 3 × 20 + 3 = 79`.

### Distinguishing 192 outcomes with eight bits

In my [original decoder test](test/program_matrix.py) I tried 64 possible attempts and three sample positions. That’s 192 combinations. The useful trick was to make retries regular enough that I could work backwards from the time.

In the separate 20-clock diagnostic I could go further. After subtracting 16, the remainder on division by four tells me the sample position. Each miss advances the remaining count by five. Counting in fives around 64 positions visits every position before repeating.

I checked [64 attempts × four possible sample positions](V1.md#how-i-fit-256-outcomes-in-one-byte). Each produced a different byte. Attempt 65 could look like attempt one, so I had to bound the experiment. And even within that window, both angle readings above would give the same timing result.

### Testing against Raspberry Pi PIO

My first speed comparison gave me a 120 ns lead after three misses. When I let PIO release the sensor during its final pin test, that lead disappeared for the tested reply. So I gave both programs the same reporting job. At 25 MHz both recovered 256 outcomes and retried every 800 ns. The V1 program took **4 bytes** and PIO took **30 bytes**. Those are resident program sizes for that one task. They exclude host setup and say nothing about the relative speed of V2. [Programs, controls and timing graphs](V1.md#what-i-learned-by-trying-to-beat-my-own-result)

### What worked and where V1 fell short

I could tell you exactly when the fourth reply arrived. I still couldn’t tell you which of my two angle readings to trust. I needed the actual bits. I also wanted to change the sensor’s behaviour without changing the timing of the controller I was testing.

## 5. V2 — Can I create and observe a failure simultaneously?

### Why I moved from one engine to two

My first instinct was to give the engine more memory. Then I tried to schedule both sides of the conversation. Every extra instruction I gave the sensor would take a clock away from the controller. If the result changed, how would I know which side caused it?

![V1 waits for an external sensor. In V2 the controller and sensor run independently on one clock. Capturing both words reveals the parity error that timing alone misses.](docs/figures/v1-v2-architecture.png)

I kept the green controller program fixed and changed only the purple sensor’s reply. The second engine let me control the fault. Saving the whole word let me detect it. [Figure source](tools/plot_architecture_comparison.py)

### Designing the dual-engine architecture

I gave each side its own 32-word program, four pins and space for 16 events. They share a clock, so I can line up their records without guessing how far apart two timers started.

![The host loads two 32-word programs. Each engine controls four wires and stores 16 events. A signal between engines coordinates the response.](docs/figures/v2-architecture.png)

- **Engine A plays the controller.** It makes a request, waits up to eight samples and tries again on a miss.
- **Engine B plays the sensor.** It counts requests independently. I can tell it to answer immediately or ignore three requests and answer the fourth.

I connected their pins in the simulator. I could now change B’s behaviour while leaving A’s program untouched. On the fourth request, A recorded the same three misses and the same response timing in both runs. The saved words were `0x5560` and `0x5561`. That last bit gave my host software the evidence it needed to reject the second reading.

[How I divided the eight pins and tested the two engines independently](docs/evolution.md#5-moving-the-host-freed-the-pins)

### Introducing autonomous fault injection

I then changed the roles. A would play a sensor and B would mark the fault for a logic analyser. I used SPI, where the controller supplies the clock, and invented a small command set for the experiment. These commands are separate from the angle sensor’s protocol.

| Seven commands, in order | 25 | A4 | A5 | A5 | 25 | E5 | A5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reply in hexadecimal | 5560 | FFFF | **5561** | **5561** | 5560 | FFFF | **5561** |
| Trigger pulse | — | — | Yes | Yes | — | — | Yes |

Engine A reads the command. When it sees `A5`, it changes one bit of the reply and signals B. Both engines record the same timestamp. Two clocks later A starts sending and B raises a trigger for 80 ns. A logic analyser could use that pulse to capture the faulty transfer.

![At clock 10 A begins the faulty SPI reply and B raises an 80 ns trigger. Only the last bit differs between the two words.](docs/figures/v2-trigger.png)

The green trace shows when A starts driving the reply wire. The first bit is zero, so watching the data level alone could hide that moment. I use the purple pulse to mark the start of the transfer, then keep recording through the final parity bit.

I sent two faults back to back, then requested a good reading. I also tried two commands only one bit away from `A5`. Exactly three pulses appeared. The host issued one start and stayed quiet through all seven exchanges. [Programs, measured timing and limits](docs/reactive.md)

#### What if the controller gets no warning?

My special fault command gave the controller a clue that a real failure would never provide. I wanted to remove it. First I found a problem in my own test equipment. After four ordinary reads, the trigger had already stopped listening. I extended its wait from 4,096 to 1,048,576 clocks and added a test that makes the fifth read fail. The trigger now catches it. [Listening limits](docs/reactive.md)

Then I gave the chip a different program. **Count to 100, flip the parity bit and mark that instant on a wire.** Every request is identical. The chip gets one start. A simulated controller checks what comes back and decides whether to retry.

![The bad bit launches with an 80 ns trigger. Both simulations start the retry after 1.52 microseconds and sample the final clean bit after 25.02 microseconds.](docs/figures/recovery.png)

On request 100 the controller saw bad parity. On request 101 it got the correct word. I also tried a controller that stayed silent. Both engines recorded a timeout, so I could tell the difference between recovery and giving up.

**PIO matched the timing and used half the program bits.** What I gained with V2 was a record of both ends of the retry on the same clock as the fault. My PIO observer measured the start within one tick and returned one interval. The controller determines how quickly it retries. This experiment shows what I can learn about that decision.

That first program needed fixed bit timing and a dedicated reply wire. I kept it as a baseline. [Seven cases, the PIO programs, timing arithmetic and limits](bench/recovery/README.md) · [Reproduce the comparison](bench/recovery/README.md#reproduce)

### Solving the variable clock problem

I’d quietly assumed I knew the time between bits. A controller can slow down halfway through a word. I separated the request count from the bit count and made the responder follow the external clock. If the clock pauses while the sensor is selected, the current bit can stay put until the timeout.

### Protecting the communication line

If the controller deselects the sensor, waiting for another clock could leave the wire occupied indefinitely. I wired the select signal directly into the permission to drive the output.

I tested 500 kHz, 1 MHz, 2 MHz and speed changes inside a frame. Both my chip and PIO got all 116 complete replies right. PIO launched the bad bit 60 ns earlier. Then I stopped the clock mid-reply and deselected the sensor. **My chip released the wire before the next system clock in all 32 interruptions.** My PIO program was still driving after 26 clocks. These are digital simulations. Physical release delay still needs measurement.

**[What if the clock stops?](bench/recovery/guard.md)** I changed the chip so a pause holds the current bit and deselection releases the wire even with no further clock edge. [New RTL and PIO measurements](bench/recovery/guard.csv)

### What worked and where V2 fell short

I was pleased with 32 out of 32. Then I looked at my test. I’d given the sensor **26 clocks** before checking what happened next. What if I gave it just one?

## 6. V3 — Can I discover when a system becomes unreliable?

### Rethinking the problem as a stress-testing exercise

I shortened the gap. At 20 ns and 40 ns, the old reply could briefly come back onto the wire when the controller selected the sensor again. Even with a longer gap, V2 stopped and waited for the host to restart it. My original test had checked whether the sensor let go. I also needed to check when it was safe to come back.

### Designing autonomous recovery

I kept V2’s immediate shutoff. In `AUTO` mode, the output needs three consecutive selected samples before it can drive again. That buys time to discard the unfinished reply. When the engine sees the interruption, it records where it stopped, clears the partial transfer and jumps to a recovery instruction. The program, request count and event history survive.

### Capturing events before and after a failure

If I’m waiting for request 100, a log full of the first 16 events won’t help. In `WINDOW` mode I reuse those slots in a circle. A trigger marks the event I care about. I can keep zero to 15 later events before the log freezes. The program keeps running.

### Introducing programmable timing disruptions

Instead of flipping the parity bit, I sent the right bit progressively later. Eventually the controller would sample the previous value. Now I could ask how much delay it took to turn a good reply into a bad reading.

### Measuring resilience statistically

I varied the interruption point, the gap before the next request and, in a separate test, the sampling time. I counted every attempt and reported completion times for successful transfers alongside the failures. Otherwise a responder could look faster simply by dropping the hard cases.

### What I learnt from V3

The best question turned out to be “how soon can I safely ask again?” It gave me a measurable trade-off and a reason to watch what happened **between** replies.

## 7. V1, V2 and V3 — The evolution of the design

### How the architecture changed

I kept the original byte engine available at reset. V2 added two independent programs. V3 changed what those programs can do when a transfer breaks off, and which events the same memory can retain.

| What I wanted to know | V1 · original engine | V2 · dual mode |
|---|---|---|
| Did the sensor miss a request? | I inferred the attempt from one timestamp and a known retry schedule. | I can read a separate record for each miss while the log has space. |
| Was the fourth answer correct? | My timing probe gave both replies the same verdict. | I captured the 16-bit word and checked parity on the host. |
| Could I play both roles? | I could transmit, then load a receiver and replay a recording. | Two programs run at once. Either engine can play either role. |
| How much could I keep? | 16 program bytes and the latest 8-bit timestamp. | Each engine has 32 instructions and 16 records containing time, a label and data. |
| How quickly must the host respond? | My SENT receiver needed two reads within 1.28 µs. | I recorded all nine edges of a frame before the first host read. |

### What each iteration made possible

| Version | Question I could answer | Evidence I had |
|---|---|---|
| V1 | Which request succeeded? | One timestamp and a known retry schedule |
| V2 | Was the answer valid? | The captured word, the missed requests and a synchronised trigger |
| V3 | Was the next exchange clean? | A record around the interruption and a pin trace covering the next command and reply |

### What each improvement cost

[Core use rose from 1.70% to 34.80%](docs/physical-results.md) when I added the two engines and revised the layout. Guarding the SPI output brought V2 to 35.24%. V3 took 35.76%. The expensive decision was giving the two programs independence. Reusing the event memory made the next change much cheaper in area.

### Why I chose V3

For a single deadline check I’d still use V1. For an interrupted transfer I want the host to stay out of the way until I’ve seen the next request. V3 gave me that option for another 0.52 percentage points of core area. I kept the [frozen V2 source](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/39bdc82) as a control.

## 8. Putting the design to the test

### Designing fair and reproducible experiments

I wrote down what would count as a pass before looking at the final words. The sensor had to stay quiet throughout the next command **and** return the right 16 bits. I checked both at the pins so the score didn’t depend on what each engine said it had done.

| Research question | How I tested it |
|---|---|
| What information did I lose? | I found two different words that gave the same angle and response time. |
| Could I isolate the cause? | I held the controller program fixed and changed one bit of the sensor reply. |
| Where does the decision change? | I moved a reply across the deadline one clock at a time and included complete silence. |
| Could I replay a failure? | I fixed the random seed and calculated expected timing from the input schedule. The chip follows deterministic rules. |
| Did the model survive implementation? | I checked the chip pins in the original logic simulation and repeated the experiments on the routed gates. |

### V2 vs V3 vs Raspberry Pi PIO

I compiled V2 from `39bdc82`, changing two program constants to send the same word as V3. Both passed a two-frame control without interruptions. For the RP2040 I wrote a polling program that checks whether the controller still wants a reply. I tried several places for that check and used the best result from this sweep.

### The 180-interruption experiment

I sent `0x25`, cut the reply short and sent `0x25` again. I tried 15 cut positions, two clock levels and six gaps. That gave me 180 cases per design, each with one start and no host restart.

| What I observed in simulation | V2 | V3 | RP2040 PIO |
|---|---:|---:|---:|
| Correct next word, `0x5565` | 0 | 180 | 132 |
| Quiet during the next command | 120 | 180 | 68 |
| **Both conditions met** | **0** | **180** | **68** |

V2 stopped by design. At the four longer gaps it stayed quiet, which explains the 120. It needed the host to start it again.

### The 64 hidden failures

I would have given PIO credit for 132 successes if I’d only checked the word. In **64 of those 132**, the responder drove the wire during the controller’s question. The final answer looked fine. Watching the whole exchange changed my verdict.

[Every interruption side by side](bench/v3/three_way.csv) · [Shared pin monitor](test/three_way.v)

### Stress testing timing and recovery

![V3 and PIO recovery by gap and the shared effect of delaying a parity bit](bench/v3/sweeps.png)

On the left, look at the 80 ns gap. My PIO program returned 26 correct words out of 30, but only eight handovers were clean. At 160 ns and 520 ns, both V3 and PIO passed all 30 cases per gap.

On the right, I delayed the last bit and varied the sampling instant. I added three clocks to PIO’s faster starting path so both programs applied the same delay. Out of 20 trials at each setting, both rejected **0, 0, 2, 5, 16 and 20** replies as the extra delay rose from 0 to 480 ns. They agreed on all 120 decisions. I scheduled a follow-up every time so both saw identical inputs.

### Understanding the results

V3’s average time from deselection to the last sample of the next valid reply was 15.19 µs. The 95th and 99th percentiles were both 15.56 µs. Most of that time was the controller sending the frame. At a given gap, successful replies finished together. V3’s advantage was how often it could start again cleanly at short gaps.

[Three-way comparison](bench/v3/README.md#three-way-replay) · [How I tested it](bench/v3/README.md) · [All 300 paired trials](bench/v3/trials.csv) · [Compile a scenario](tools/resilience.py) · [Decode a trace](tools/trace_v3.py)

## 9. What makes this design different?

### Reproducing rare failures on demand

I can hand someone the program that corrupts request 100, the trigger that marks the fault and the expected next reply. They can change one thing, like the clock speed, and run it again. [See the 100th request](#what-if-the-controller-gets-no-warning).

### Measuring the quality of recovery

I can distinguish a controller that gives up, one that retries successfully and one that gets the right answer after a messy handover. The event records tell me where to look. The independent pin monitor tells me whether the wire really stayed quiet.

### Supporting new protocols after fabrication

My test for flexibility was to leave the circuit alone and change the program.

**Can I add a protocol after layout?** I loaded a [nine-word 1-Wire program](examples/v2/presence.asm) into the same design. At 5 MHz I pulled the line low for 480 µs, released it, sampled 70 µs later and checked that the line returned high. A disconnected device, a presence pulse and a stuck wire gave three different results. I tested reset and presence only. [Timing reference](https://www.analog.com/en/resources/technical-articles/1wire-communication-through-software.html) · [Pin test](test/v2_presence.v)

**What if the other device controls the clock?** On an I²C bus either end can keep a wire low. I made a high output release the wire and waited until I actually observed it rise. One program selected a sensor register. Only after the sensor accepted it did the other program take over and read the value. When the sensor refused, the read never began. [34 I²C cases, including a one-clock change from success to timeout](docs/i2c.md)

### Where existing tools still perform better

For the interruption test my PIO responder used 23 instructions of 16 bits. V3 used 27 instructions of 24 bits plus 11 for the second engine watching the test. PIO was smaller. For a long recording I’d still connect a logic analyser. The reason I’d use this chip alongside it is that I can program the fault and the trigger together.

## 10. From an idea to manufacturable silicon

### Designing within the 8×4 allocation

The hardest memory decision was how much evidence to keep. I used a real sensor frame to set the minimum.

**What if I cannot service the chip in time?** My first SENT sensor receiver needed two host reads in 1.28 µs. A frame contains eight time intervals, which need nine edges to measure. That ruled out an eight-entry log. With 16 entries I captured all nine edges before the host read anything. I replayed the same **1,088 frames** at 17 sender speeds and four starting phases. All **9,792 timestamps** matched the independent schedule on both RTL and [the routed gate model](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49626883113). [One frame worked through by hand](docs/paired.md#why-i-needed-room-for-nine-timestamps)

The [1,088 sensor frames](docs/paired.md#why-i-needed-room-for-nine-timestamps) form a grid of deliberately chosen cases. Passing them gives me confidence about those combinations. It does not tell me the probability of failure in a fleet of 10,000 sensors.

### Verification from RTL to gate-level simulation

I tested the Verilog description first, then repeated pin tests on the gates produced by the layout tools. I learnt early on that a passing layout check could still leave me with a broken conversation.

**What if both ends share the same mistake?** Connecting my two engines together was useful, but they share a clock and a design. I added independent simulated devices. I shifted the SPI clock relative to mine, checked which end drove each wire and tried all four SPI modes. An independent I²C peer exposed a clock period one cycle too short. I allowed an extra clock on the acknowledgement and data paths and ran both speeds again. [Paired and independent tests](docs/paired.md#how-i-challenged-the-model)

- **I challenged the deadline rule.** I used randomness in the tests and kept the chip deterministic. In [128 seeded trials](test/v2_stress.py), 31 replies and 25 inter-engine signals arrived on their final allowed sample. I also proved that a match wins on the last sample in one engine and deliberately broke it in a temporary copy. The check caught the change. [Proof and assumptions](docs/v2-proof.md)
- **I challenged the model itself.** My first layout passed precheck and failed its first simulated UART frame. Later I found that reading a timestamp could accidentally release the sensor. Those failures changed how I check reset, timing and pin ownership. [The eight steps through V1](V1.md#how-the-design-evolved) · [How I redesigned the model for V2](docs/evolution.md)
I kept the [failed experiments and revisions](docs/evolution.md) alongside the passing results so someone else can challenge the same assumptions.

### Solving timing and fanout violations

My first V2 layout passed Tiny Tapeout precheck. I still rejected it. Four drivers had too many loads after the router added protection diodes. That is a fanout violation. Three pins on another wire changed level too slowly, a slew violation. I split long signal paths into shorter sections. All four failures disappeared, along with three slow transitions. [What I changed, what it cost and the timing margins](docs/physical-results.md)

![Across V1 and the first and revised V2 layouts, core use rose from 1.70% to 32.04% to 34.80%. The revised route cleared four fanout and three slew violations.](docs/figures/design-tradeoffs.png)

I read the two timing rows together. **Setup** tells me how early data arrived before the clock sampled it. **Hold** tells me how much longer it stayed stable than required. Both need margin. I spent another 2.76 percentage points of core area on shorter routes. Setup improved, but hold fell to 0.089 ns. That is the first number I would check after another layout change. [Dashboard source](tools/plot_tradeoffs.py) · [Route lengths and measurements](docs/physical-results.md#what-the-extra-area-bought)

### Physical design results and Tiny Tapeout prechecks

The graph above ends at the revised dual-engine layout. I kept the later builds separate so each result points to the design I actually tested.

For the earlier V2 release, the two engines and the original byte engine together occupied **34.80% of the 8×4 core** after routing. I kept the 50 MHz target. The [revised layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d) passed [all ten Tiny Tapeout prechecks](docs/verification/174e84d/precheck.md), [timing at three corners](docs/physical-results.md) and [the gate-level tests](docs/verification/174e84d/pin-tests.txt).

**With guarded SPI I used 35.24% of the 8×4 core at 50 MHz.** I spent another 0.44 percentage points to separate frame and bit counting and release the wire on deselection. The new layout passed [all ten prechecks](docs/verification/6fd4062/precheck.md), [timing at three corners](docs/physical-results.md) and [all eight routed pin suites](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734910377). I repeated [the full SENT replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734845695) on the new layout too.

**V3 fits the 8×4 core at 50 MHz.** It uses 35.76% of the core, up 0.52 percentage points from the guarded V2 layout. Worst setup slack fell from 3.97 ns to 2.68 ns. I accepted that cost after [all three corners](docs/physical-results.md) and [all ten prechecks](docs/verification/80a4909/precheck.md) passed. The [routed replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49886543438) includes all 304 new cases and the fine-delay interface. [Archive and checksum](docs/physical-results.md#v3-recovery-and-capture) · [Build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360)

## 11. Pushing the boundaries — Lessons from CERN

### Why I wanted to go beyond nanosecond timing

At 50 MHz, moving a reply by one clock shifts it 20 ns. Suppose a sensor works at one setting and fails at the next. I’d like to know where in those 20 ns the change happened.

### Reproducing CERN’s programmable delay interface

I studied [CERN’s two-channel pulse delay module](https://ohwr.org/projects/fmc-del-1ns-2cha/). It gave me a practical way to split the job. My chip could choose a delay while external components moved the edge. I used a separate wiring configuration and ordinary V3 programs to send a shared ten-bit setting to four modelled delay paths, one for each leading and trailing edge of two channels.

### Exploring picosecond timing

I modelled an ideal 10 ps step. I then compared the data and latch signals from my program with CERN’s simulated controller. All 64 writes matched.

### What I demonstrated and what remains experimental

I reproduced the programming sequence. The 10 ps figure is an assumption in the model. I haven’t measured the delay, jitter or accuracy of a physical circuit. The ASIC still runs at 50 MHz. [Fine-delay experiment](bench/fine/README.md)

## 12. Where the design falls short

### Limitations of the architecture

| How the experiment can mislead me | What I do about it |
|---|---|
| A seventeenth event arrives. | By default I keep the first 16. With V3 WINDOW I overwrite the oldest until capture freezes. In either case I check for lost history. |
| Two signals reach a busy engine before it consumes the first. | They can merge into one pending signal. I need a queue if every signal must be counted. |
| Two bits flip in the same word. | Parity can still pass. I would use a stronger check where the protocol supports one. |
| A signal changes very close to a sampling edge. | Two input registers reduce the risk of an unsettled signal. I need hardware measurements to quantify the uncertainty. |
| A program needs more work than fits between two edges. | A predictable schedule still has a cost. In my I²C controller I added a guard clock and accepted [396.8 kHz instead of 400 kHz](docs/i2c.md) on ordinary data bits. |

### Limitations of simulation

I can specify exactly which value the simulator reads when two edges coincide. On a board, that decision can depend on tiny variations in the signal and the sampling circuit. **All my results come from simulation and design tools. I haven’t measured fabricated silicon.**

### Limitations of the benchmark

I compared specific programs on an emulated RP2040 and simulated ASIC. Another PIO state machine, external gating or a different program could change the outcome. I also chose the gaps deliberately. The 180 cases tell me where these implementations differed under those conditions. They can’t tell me how often a customer would encounter them.

## 13. What I would improve next

### Continuous event recording

Two continuous SENT frames share an edge and need 17 records. I would test a second buffer that the host can empty while the next frame arrives. I would measure the longest host pause it can tolerate before dropping a reading.

### Adaptive fault injection

I’d start with a coarse sweep, then spend more trials where the result changes. In the last-bit experiment I’d go straight back to the region between 160 and 480 ns and narrow the steps.

### Exploring stochastic testing

I’d draw bursts of missed requests and clock pauses from recorded traffic, save the seed and replay any failure with the same deterministic program. That way I could explore surprises and still reproduce one on demand.

### Physical hardware validation

I’d start with a separate controller and logic analyser. I’d interrupt a reply, shorten the gap and measure when the output actually stops driving. Then I’d move a reply across the sampling edge and plot how often the verdict changes at each setting.

## 14. Why this chip should be fabricated

### The problem it solves

I started with two identical angles and one bad bit. I ended up finding 64 cases where even the **entire word** was right and the exchange still went wrong. That’s why I want a programmable instrument that can create the fault and mark the moment it happens.

### What fabrication would allow us to discover

The first result I’d try to disprove on a bench is the clean recovery at a 20 ns gap. It’s the shortest gap I tested, and the one where real pin delays could teach me the most.

### What others could build with it

I’d love someone to take a sensor I’ve never used, write down the failure they can’t reproduce and turn it into a short program. If they can pass that test to another engineer who can replay it without changing the silicon, the design has done its job.

## 15. Reproducing my results

From the repository root, with Python 3.10+, Icarus Verilog and a POSIX shell, run

```sh
sh examples/review.sh
```

The review script runs the original nine demonstrations on RTL without a board. To start with just the seven-command experiment, run `python3 -B test/v2_reactive.py`. The [example guide](examples/README.md) shows how to assemble the programs.

Run `python3 -B test/v2_resilience.py` for 304 V3 cases and `python3 -B test/v2_fine.py` for the external delay interface. [V3 reproduction guide](bench/v3/README.md#how-to-rerun-it)

The 304 cases cover 180 interruptions, 120 delayed replies, three recording windows and one stalled clock. To check the comparison against V2, follow the [three-way replay instructions](bench/v3/README.md#how-to-rerun-it).

Run `python3 -B test/v2_guard.py` for the clock sweep and interruptions. For the additional fault and presence experiments run `python3 -B test/v2_recovery.py` and `python3 -B test/v2_presence.py`. [RTL and PIO run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49721350770) · [Routed tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49721343824)

[Passing RTL and formal checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744848) · [V2 physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) · [Results and scope](docs/physical-results.md)

## 16. References and acknowledgements

I’ve collected the [papers, datasheets, open-source projects and test evidence](docs/sources.md) in one place. The [implementation history](docs/provenance.md) explains which ideas I borrowed, what I changed and how I checked the result. I’m grateful to the people who published the tools and designs that let me run these experiments.

## 17. How I used AI

I used Codex for research, design exploration, RTL, host tools, test development, debugging, workflow execution, figures and editing. I have included the source, the failed experiments and the evidence behind the claims so the work can be checked independently.
