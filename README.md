# The Sensor Answered. Can I Trust It?

*My design for a programmable protocol emulator for the [Jane Street ASIC competition](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)*

**V5.2 in 30 seconds.** I gave my simulated chip 10,000 requests without restarting it. The controller abandoned 2,784. On all 2,007 occasions when a full read came immediately after an incomplete one, my sensor stayed quiet through the question and answered correctly. I could still inspect the interruption on request 100 when the run ended. I then loaded a different program and used the same hardware to check keyboard messages.

[Try the demo](#8-try-it-yourself--an-interactive-demonstration) · [See the results](#5-putting-my-design-to-the-test) · [Read the program](bench/v52/sensor.asm) · [Four successful runs](#how-i-verified-v52) · [Check my work](docs/submission.md)

## 1. The Problem — What Happens When Hardware Misbehaves?

I asked a simulated sensor for an angle. It ignored my first three requests. On the fourth, it answered **341**.

I ran the experiment again. Same three missed requests. Same reply time. Same angle. This time I rejected the reading.

![Two fourth replies arrive at the same time and report 341. Only the final bit changes.](docs/figures/v2-fourth.png)

I’d deliberately flipped the last bit. It’s called a *parity bit*. Count all the ones in the reply and the total should be even. In the second reply it was odd, so my software flagged the error. If I’d saved just the angle and the time, I’d have had two identical records.

That’s the problem I wanted to solve. When a device fails once in a thousand requests, how do I get it to fail again, exactly when I want it to, so I can check what the rest of the system does next?

**I designed a chip that lets me program the failure, repeat it and watch the recovery.** The most useful bug I found was in my own design.

## 2. Starting from First Principles — What Does a Protocol Emulator Actually Need to Do?

Imagine a controller asking a sensor for a reading. All either device can see is a handful of wires carrying high and low voltages. How does the sensor know when the question starts? Which wire carries the answer? When should the controller read it?

The rules they agree on are the **protocol**. An **emulator** takes the place of one of those devices. I can plug it into the conversation and decide how it behaves.

I broke that job into three questions.

| What do I need to control? | What I want to be able to say |
|---|---|
| Timing | “Ignore the first three requests. Answer on the last allowed clock tick of the fourth.” |
| Data | “Keep the angle the same. Change just the check bit.” |
| Recovery | “Stop halfway through the reply. When I ask again, start fresh.” |

What drew me to the competition was the idea that someone could invent a new protocol after my chip was manufactured and still teach it how to respond. So I built a small set of operations for driving pins, waiting, reading bits, making decisions and recording events. I could then write a different program for each device.

![V5.2 follows the request from the controller through the sensor, captured history and analyser trigger.](bench/v52/results/architecture.svg)

The external controller keeps the full record. My chip remembers just 16 events per engine. The challenge was choosing which 16 I’d want to see.

[Chip design in Verilog](src/project.v) · [Instruction set and pins](docs/isa-v2.md) · [Python assembler](tools/assemble_v2.py) · [Example programs](examples/README.md)

## 3. My Approach — Thinking About Hardware Like a Quantitative Researcher

In quantitative finance, suppose I want to know how quickly my orders get filled. I average the waiting times of all the orders that traded. The number looks great. Then someone asks, “What about the orders that never filled?”

I’ve left out the very cases that might change my conclusion.

I recognised the same problem here. If I kept only successful readings, I’d lose the timeouts. If I checked only the final number, I’d lose the bad check bit. Later, I found that even saving the entire answer could hide a failure.

So I tried to keep the experiment simple. I’d hold one side fixed, change one thing on the other and keep enough of the history to explain the difference. I used randomness to vary the tests. I wanted the chip itself to repeat the same sequence whenever I gave it the same inputs.

## 4. Building the Design, One Failure at a Time

### V1 — What If the Sensor Never Responds?

My first program stopped after one missed reply. I could tell it to give up, but I couldn’t run my fourth-request experiment. The sensor never got a second chance.

I gave the chip a choice. It could stop on a timeout or try again on its own. I kept the computer out of that loop because I didn’t want the time it took to restart the test to become part of the measurement.

![V1 sends a request, waits for the reply and records its arrival time.](docs/figures/architecture.png)

Predictable retries gave me a useful shortcut. If I know how long each miss takes, the arrival time tells me both **which attempt worked** and **when the reply arrived within it**. I could distinguish 192 combinations with one byte, then [256 in a later program](V1.md#how-i-fit-256-outcomes-in-one-byte). I limited the number of attempts because a small counter eventually wraps around.

<details>
<summary>See the fourth reply, the timing graphs and how I lost an apparent speed advantage</summary>

I compared my program with the Raspberry Pi RP2040’s programmable input/output hardware, or PIO. In the original test both released the sensor at 2,680 ns.

![Fourth-request timing with a timeout report from PIO on each miss.](docs/figures/fourth-reply.png)

I shortened the pause between requests. That moved the fourth reply earlier even though the sensor was just as fast as before.

![Three V1 schedules finish the fourth request at 2,680, 2,560 and 2,320 ns.](docs/figures/requests.png)

My first comparison showed a 40 ns advantage per miss. That added up to 120 ns by attempt four and 2.52 microseconds by attempt 64.

![Where one extra PIO clock appeared on each missed request.](docs/figures/optimized-retry.png)

![Cumulative times over 64 attempts for my first pair of short-gap programs.](docs/figures/retry64.png)

Then I let PIO release the wire earlier. The lead disappeared. I kept both graphs because they show how easily a choice in the comparison program can look like an advantage in the chip. In the [matched reporting test](bench/as5040/README.md#give-pio-the-same-diagnostic-job), both retried every 800 ns at 25 MHz. My program took four bytes and PIO took 30.

There was another trade-off. Changing the gap changed how soon two different replies could leave the same timestamp.

![Where the first duplicate timestamp appears under three retry schedules.](docs/figures/timestamps.png)

[Original V1 experiments](V1.md) · [64-attempt data](bench/as5040/retry64.csv) · [Revised PIO program](bench/as5040/early_release.pio)

</details>

I could now tell when the answer arrived. I still couldn’t tell which reading of 341 to trust.

### V2 — What If I Could Control Both Sides of the Experiment?

I wanted to keep the controller’s question exactly the same and change just one bit of the sensor’s answer. If one program did both jobs, adding an instruction to one side could change the timing of the other. How would I know which change caused the failure?

I gave each side its own program and put both on the same clock. It’s like giving two musicians separate scores and one metronome. I can change a note in one part without moving the beat for the other.

![V1 waits for another device. V2 can play both sides of an exchange.](docs/figures/v1-v2-architecture.png)

Each engine controls four pins, holds 32 instructions and can record 16 events. I load both programs from a computer. Once they start, one engine can signal the other directly.

![The host loads two programs. Their engines control separate pin groups and record events.](docs/figures/v2-architecture.png)

That gave me another way to use the same hardware. I could let a separate controller ask the questions, have engine A play the sensor and use engine B to tell a logic analyser when to start recording.

<details>
<summary>See how I marked a faulty reply and made the hundredth request fail</summary>

In my [command-driven V2 test](docs/reactive.md), I asked for a faulty reply. A started sending while B raised an 80 ns pulse. The first data bit was zero, so the trigger made the start easy to spot.

![V2 starts the reply and raises the analyser trigger on the same clock.](docs/figures/v2-trigger.png)

Asking for a fault gave the controller advance warning. In a [second program](bench/recovery/README.md), I made all the requests identical. I sent 99 ordinary replies, flipped the check bit on request 100 and watched the controller ask again. Request 101 was clean. When I disabled the retry, the event history showed the timeout.

![The hundredth reply fails its parity check and the controller retries.](docs/figures/recovery.png)

</details>

Then I stopped the controller halfway through a reply. V2 let go of the wire in all 32 trials. I’d also given it 26 clocks to settle. What would happen if I asked again straight away?

### V3 — What If a Transaction Is Interrupted?

I used a protocol called SPI. The controller sets the pace with a clock signal and chooses a sensor using a wire called *chip select*. When the controller raises that wire, the sensor should stop driving its output. For my particular sensor, it must also stay quiet through all eight bits of the next question.

Letting go of the wire was only half the job. V2 could stop driving the output and still be halfway through the old answer when the next question arrived. On a shared wire, a sensor that starts driving too early could interfere with another device.

I added an automatic restart point. On an interruption the engine could discard the unfinished answer and return to listening. I also kept a rolling history so I could see what happened just before a fault, even if it took 100 requests to appear.

With no help from the computer, V2 completed **0 of 180** immediate restarts cleanly. V3 completed **180 of 180**. Then I looked at how I’d picked those 180 cases.

<details>
<summary>See how the time between requests affected V3 and PIO</summary>

![V3 and PIO recovery as the gap changes, alongside the effect of delaying a check bit.](bench/v3/sweeps.png)

[Recovery experiments](bench/v3/README.md) · [Full V1–V3 journal](V3.md)

</details>

### V4 — What If My Tests Were Giving Me False Confidence?

Every interruption I’d tried lasted at least one tick of my chip’s clock. I’d accidentally given the chip a chance to see every single one.

For V4 I froze the V3 hardware and changed the experiment. I varied where I cut the reply, how fast the controller ran, which way its clock stopped, the reply itself and exactly when the interruption fell between clock ticks.

![The V4 study shows how changing the gap and its position relative to the clock changes the outcome.](bench/v4/results/recovery.png)

I found **5,400 failures in 48,000 cases**. All were at gaps of 5 or 12.5 nanoseconds (ns). In **2,700** of them the next answer was correct.

That was the hardware version of counting only the orders that filled. I’d have missed half my failures by looking at the final word alone.

#### Could I find the same boundary with fewer experiments?

This became a second research question. If I were paying for time on a real test bench, which experiment would I run next? I treated the shortest working gap as an unknown. A pass gave me a reason to try a shorter gap. A failure told me to look further out.

I tried to predict the shortest safe gap for each set of conditions. After every result I chose which gap to try next, giving more weight to boundaries I’d seen before.

![Number of simulator queries and distribution of completion times for the search methods.](bench/v4/results/search.png)

I used **9,614 queries to predict 48,000 outcomes** on this design. That’s about 80% fewer exploratory queries. I then paid the cost of running the full grid to check those predictions. The search assumes that once a gap is safe, longer gaps stay safe. I included a [counterexample](bench/v4/active.py) because I wouldn’t take that assumption for granted on a board.

[Controls and alternative methods](bench/v4/README.md#how-i-challenged-the-comparison) · [Raw data](bench/v4/results/cases.csv.gz) · [Simulator](bench/v4/campaign.cpp)

### V5 — What If the Chip Could Remember an Event Between Clock Cycles?

I went back to case 1,365. The controller left just 5 ns between requests. My sensor returned zero, exactly as expected. But it had briefly started sending the old answer while the controller was still asking the new question.

![At a 5 ns gap V4 drives too early. V5 stays quiet through the command.](bench/v5/results/handover.png)

My chip runs at 50 MHz, so its clock ticks every 20 ns. Imagine looking at a door every 20 seconds. Someone can open it for five seconds and close it again between your looks. You’d see a closed door both times. What would help is a flag that pops up when the door opens and stays up until you reset it.

I gave the chip that memory. The same signal that switches off the output now clears a bit that stays cleared long enough for the engine to notice. I also made the output wait one more clock before it could switch back on.

That cost six small storage elements across the two engines. I kept the same clock, pins and sensor program. **All 5,400 failures disappeared in simulation**, and every case that had passed before still passed.

### V5.1 — Can I Combine Everything Without Changing the Hardware?

The recovery test had a shortcut. I’d told the sensor what to say before I started. Could it listen to the question, choose a reply, mark a fault and still recover if I interrupted it?

I also realised I’d treated a quiet bus like a broken one. The old program could give up after 81.92 microseconds while waiting for a request. I changed the program to keep listening between requests and start the deadline once an exchange was under way.

Here’s the small command set I invented for this experiment. The numbers are in hexadecimal.

| I send | I get back | What happens |
|---|---|---|
| `25` | `5560` | I ask for a normal reading. |
| `A5` | `5561` | I change one bit and ask engine B for an 80 ns trigger. |
| Any other byte | `FFFF` | I get an error reply without a trigger. |

[Engine A](bench/v51/sensor.asm) uses 30 of its 32 instructions. [Engine B](examples/v2/trigger.asm) uses seven. I can switch between all three behaviours without reloading either engine. **V5.1 runs on the exact V5 layout.**

### V5.2 — What if the question never starts?

My next test was almost embarrassingly simple. Select the sensor for 40 ns, send no clock pulses, leave it alone for 100 microseconds, then ask for a reading. V5.1 never answered. My program had seen the selection, but the controller had already left by the time I checked again.

I changed the order of two checks. Now I wait for the first clock while still watching for the controller to leave. That fixed the abandoned selection in both the original simulation and the routed model.

Then I tried eight ordinary reads before causing a fault. The sensor recovered. Its log showed eight perfectly ordinary reads. I’d filled all 16 spaces before the interesting part began.

I wanted the equivalent of a dashcam. I used the chip’s existing rolling memory to keep nine events before the first fault, the fault itself and six events after it. Recording stops there. The program keeps running. I used the last two instructions on A for these changes. [The new program](bench/v52/sensor.asm) fills all 32 slots.

## 5. Putting My Design to the Test

### How I Tried to Prove Myself Wrong

Before I trusted the new test, I ran it on [frozen V4](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c). I wanted to see it catch the old mistake. A separate controller caught the stale reply on its first trial. I also deliberately broke two parts of the new logic and checked that my [formal tests](test/prove_v2.py) caught both changes.

The [Pico de Gallo examples](docs/provenance.md#design-references) gave me the idea of testing against a second device with its own schedule. I used a separate simulated controller and scored each exchange from the signals it could observe on the pins.

1. **Before the interruption**, did I get every bit I should have received so far?
2. **During the next question**, did the sensor leave the reply wire alone?
3. **After the question**, did I get the entire answer I expected?

A pass required all three. The silence rule belongs to this sensor. Other SPI devices can use the reply wire during a command.

### 144,180 Tests — What Did I Learn?

I kept the 180 original cases as controls, repeated the 48,000 V4 cases and added 96,000 more. In the last group I changed speed between requests and moved interruptions close to clock edges. I deliberately chose 19 of the 20 gaps to be 40 ns or shorter.

For each run I sent the same read command twice and interrupted the first reply. I rotated through four test words across runs. That let me compare recovery fairly. It left a separate question about what would happen if I changed the command.

So I ran [277 additional sessions](test/v51.py) covering every possible command byte, interrupted questions, changing speeds and repeated 1 ms pauses. My favourite test cut off a normal reply, waited 5 ns, asked for the faulty word and then sent an unknown command. I saw the faulty reply (`5561`), a trigger pulse lasting four clock ticks and then the error reply (`FFFF`). I never had to restart the chip.

**V5.1 passed all 144,180 recovery cases and all 277 additional sessions in simulation.** I repeated the 144,180 cases and four selected live sessions on a model of the routed circuit. Both result tables and both sets of saved pin traces from the large comparison matched the original simulation byte for byte.

[RTL tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733155415) · [Full routed comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733162590) · [13 standard checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733169730) · [Five extended checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733176168) · [Saved results](bench/v51/results)

### How I verified V5.2

I froze [V5.2 at commit 31d6cbe](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.2-frozen-31d6cbe) after all four GitHub Actions runs passed. All 22 applicable jobs passed. Three older V4 experiments run only on their own branch.

| What I checked | Result | GitHub Actions |
|---|---|---|
| RTL and continuous operation | 296 live sessions and two 10,000-request runs passed. Both event histories and the demo matched my saved copies. | [2 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844006154) |
| Routed pins | All eight V5.2 live sessions passed, including recovery after a selection with no clock. | [14 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844022185) |
| Extended tests | The SENT replay captured 9,792 timestamps across 1,088 complete frames. | [5 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844031334) |
| Recovery on the routed circuit | All 48,000 original cases, 96,000 stress cases and 180 controls passed. | [1 job passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844013219) |

I compared the four recovery results and pin-trace files from both the RTL and routed runs with my saved files. Every byte matched. I reused the verified V5 layout because the hardware stayed the same. These are simulations. I still need to check the timing on silicon.

[Verification methods and evidence](bench/v52/evidence.md)

### Would it still work on the ten-thousandth request?

Passing 144,180 separate cases left me with one question. What if I never restarted the chip between requests?

I loaded the two engines once. I sent 99 ordinary requests, interrupted the hundredth, requested a bad reading on 101 and asked for a good one on 102. Then I mixed in unknown commands, partial questions, long pauses and consecutive failures using a repeatable random schedule.

| What I counted | Result in the mixed run |
|---|---:|
| Complete exchanges | 7,216 |
| Interrupted replies | 1,451 |
| Unfinished questions | 736 |
| Selections without a clock | 597 |
| Full reads immediately after incomplete attempts | **2,007 of 2,007 clean** |
| Deliberate one-bit faults with the expected trigger length | **897 of 897** |

The last two rows are checks within the run. I also hid 473 completed replies from the software receiver after checking the pins. This simulates lost observations. The schedule was fixed in advance, so I measured the emulator’s recovery rather than a controller’s ability to choose when to retry.

The part I cared most about was what I saw after request 10,000. I read the log and found the interruption, the bad request and the clean reply still there. I repeated both the mixed and fixed runs using the logic from the routed chip. The results and saved histories matched the RTL simulation byte for byte. [Inspect the 16 events and replay the run](bench/v52/results/viewer.html).

### How My Design Compared with Raspberry Pi PIO

I chose Raspberry Pi’s RP2040 because its programmable input/output (PIO) hardware can run small programs that control pins independently of the main processor. That makes it a useful comparison for what I built.

I simulated one PIO program that repeatedly checks the pins (polling) and a second version with a helper watching for interruptions. I gave both the reply in advance. I asked them to recover cleanly. They didn’t have to decode the fault request or generate a trigger.

| Clean exchanges at 50 MHz | 180 controls | 48,000 original | 96,000 extended |
|---|---:|---:|---:|
| **V5.2 with rolling capture** | **180** | **48,000** | **96,000** |
| V5.1 with command decoding | **180** | **48,000** | **96,000** |
| V5 with a preset reply | 180 | 48,000 | 96,000 |
| V4 | 180 | 42,600 | 59,400 |
| RP2040 PIO with a helper | 86 | 14,848 | 3,136 |
| RP2040 PIO polling | 68 | 11,264 | 3,136 |

![Clean handovers by gap for V4, V5 and the two PIO programs. V5.1 matched V5 across these cases.](bench/v5/results/recovery.png)

Some PIO runs failed before I even interrupted the reply. To isolate recovery, I looked at the 28,800 original cases where all the programs could send the first part correctly. V5 and V5.1 each passed all 28,800, V4 passed 25,560 and PIO with a helper passed 11,136. At the two longest gaps in that subset, all three tied.

I’d use these numbers to choose a design for a particular timing requirement. I wouldn’t use them to predict how often a sensor will fail in the field.

### What did the longer run change?

I asked each program the same question on the same schedule. I gave PIO an ideal supply of the right answers, even after an interruption. It never had to wait for data. I measured whether it took control of the wire at the right time and sent the correct bits.

| Simulated responder | Clean next reads out of 2,007 | Median time to start a clean reply |
|---|---:|---:|
| V5.2 at 50 MHz | **2,007** | 190 ns |
| PIO polling at 50 MHz | 834 | 130 ns |
| PIO with a helper at 50 MHz | 907 | 130 ns |
| PIO polling at 125 MHz | 1,280 | 52 ns |
| PIO with a helper at 125 MHz | 1,341 | **52 ns** |

Latency starts at the final falling edge of the command. I’m deliberately showing how many reads qualified for each median. A fast answer tells me very little if I leave out the occasions when the device couldn’t answer cleanly.

I repeated the schedule with just one command and one fixed reply. The fastest PIO pair again recovered 1,341 times. V5.2 again recovered 2,007 times. [Results for both streams](bench/v52/results/summary.csv) · [How I scored them](bench/v52/README.md#how-i-compared-pio)

### Where PIO Performed Better

In an earlier [variable-clock test](bench/recovery/guard.md), PIO launched the faulty bit in **100 ns**. My design took **160 ns**. If I needed that bit on the wire as soon as possible, I’d pick PIO for that job.

I also tried [running PIO at 125 MHz](bench/v51/idle.csv) while my chip stayed at 50 MHz. In that smaller test, both PIO programs recovered at a 40 ns gap where their 50 MHz versions had failed. Both still missed 5 and 20 ns. Everyone handled the 100 microsecond and 1 millisecond pauses.

That’s a result for one clock alignment. I’ve recorded the [timing assumptions, including a 5 ns scheduling difference](bench/v51/README.md#how-i-kept-the-comparison-fair), so you can judge the comparison for yourself.

I pushed both designs until each struggled. In the picture below, gold marks the faster serial clocks where I’d choose PIO. Blue marks shorter gaps where I’d choose my chip. At 2.5 MHz I had only 10 ns between first drive and the first sample in the continuous run. I wouldn’t promise that margin on a board.

![Across 207 speed and gap combinations, V5.2 alone passed every case in 51 cells and the faster PIO pair alone did so in 24.](bench/v52/results/boundary.svg)

## 6. Beyond One Protocol — How Flexible Is the Chip?

To test flexibility, I froze the circuit and gave myself a new job. Could I make it work with only the instructions I already had?

| What I loaded | What I could do |
|---|---|
| [PS/2 keyboard](bench/v52/ps2.asm) | Read a byte, check odd parity and reject bad framing on the chip. |
| [SPI and UART](docs/paired.md) | Run a clocked transfer alongside a serial transmitter. |
| [I²C](docs/i2c.md) | Ask for a register, change direction to read it and handle a refused request. |
| [SENT](docs/sent.md) | Capture the intervals between pulses and let the host decode a sensor reading. |
| [DHT22](examples/v4/dht22.asm) | Start a sensor exchange and read 40 bits for a checksum test. |
| [NEC infrared](examples/v4/nec.asm) | Decode a remote-control message and recognise a repeat. |
| [1-Wire](examples/v4/rom-0.asm) | Recognise a request and return a 64-bit identity with [engine B](examples/v4/rom-1.asm). |

For V5.2 I picked a protocol I hadn’t tried before. How could I check a keyboard’s parity bit with no instruction for computing parity? I wrote two loops. One means “I’ve counted an even number of ones” and the other means “odd”. Each one makes me switch loops. Each zero leaves me where I am. At the end, the loop I’m in gives me the answer.

I tried every byte with a valid frame, a bad start, a bad parity bit and a bad stop. All [1,024 decisions](bench/v52/README.md#what-i-taught-the-frozen-chip-about-ps2) matched. I also taught [engine B](bench/v52/keyboard.asm) to send one keyboard scan code to A. I changed the programs and clock setting. I left the circuit alone.

The 1-Wire example taught me about the cost of that flexibility. My sensor heard the end of its own pulse and mistook it for the start of the controller’s question. I used the last available instruction on engine A to wait until the wire was free. That fixed the test and told me exactly how little room I had left.

I first tried DHT22, NEC and 1-Wire on the frozen V3 circuit. All 20 cases also passed on the [routed V5 model](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664881). These are [specific transactions](bench/v4/README.md#what-i-could-program-without-changing-the-layout). I’d need more tests to claim full support for any protocol.

<details>
<summary>See how changing one pulse changes a SENT reading</summary>

![One interval grows from 13 to 14 ticks, changing the reading and failing the original checksum.](docs/figures/sent.png)

</details>

## 7. From Code to Silicon

### Inside the Physical Chip

![Four layers of wiring extracted from the V5 layout, including the regular power grid.](bench/v5/results/metals.png)

I made this picture from the [actual layout file](docs/verification/d317613/README.md#how-i-made-the-layout-views). Each colour represents a layer of wiring. The regular grid carries power. The finer routes connect the logic. This is the design before fabrication.

I wanted to see what it cost to remember an interruption. In the enlarged views below, each engine has [two registers to remember the release and one to delay driving again](bench/v5/results/capture.csv).

![V5 program storage, event storage and the three additional registers per engine.](bench/v5/results/placement.png)

### How I Used AI to Challenge My Design Decisions

One idea I took from [OpenAI’s chip design work](https://openai.com/index/advancing-chip-design-with-our-models/) was to decide how I’d judge an improvement before looking at alternatives. I used Codex to help with research, hardware and software, tests, debugging, diagrams and writing. I checked the suggestions against the actual designs with Icarus, Verilator, Yosys and the Tiny Tapeout tools.

For example, I tried rewriting the way the chip checks a group of pins. I [proved the two versions agreed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/blob/v4-frozen-3d2522c/bench/v4/variants.py). The rewrite used [about 104 µm² more cell area](bench/v4/results/mapping.csv) and left the logic just as deep. I kept the original.

<details>
<summary>See the placement and memory experiments I decided against</summary>

Reading about [AlphaChip](https://deepmind.google/blog/how-alphachip-transformed-computer-chip-design/) and [VeoPlace](https://kempnerinstitute.harvard.edu/news/rethinking-chip-design-with-ai-that-can-see/) made me curious about where the storage sat. I used my own simple experiments on individual registers.

![The V3 placement that I studied in V4, coloured by the kind of information each register stores.](bench/v4/results/floorplan.png)

I tried [1,800 proposed swaps](bench/v4/results/placement.csv). The best reduced my rough wiring estimate by less than 0.002%. I also compared [four program sizes and four log sizes](bench/v4/results/banks.csv) across [16 combinations](bench/v4/results/capacity.csv).

![How the example programs fit and how much area extra storage would use.](bench/v4/results/capacity.png)

Neither shorter wires nor a larger program could tell me about an interruption the engine had never seen. That’s why I spent the extra area on remembering the event.

[Full V4 study](bench/v4/README.md#what-the-layout-taught-me) · [Research, open designs and tools](docs/sources.md)

</details>

### Timing, Area and Fabrication Readiness

I built the layout for an **8×4 Tiny Tapeout allocation on IHP CMOS5L**. The [V5 build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156) passed [all ten prechecks](docs/verification/d317613/precheck.md). V5.1 and V5.2 change the loaded programs, so those same physical results apply.

| What I measured | V4 | V5 through V5.2 |
|---|---:|---:|
| Storage registers | 3,311 | 3,317 |
| Core area used | 35.76% | 35.91% |
| Smallest setup margin at 50 MHz | +2.675 ns | +3.455 ns |
| Smallest hold margin at 50 MHz | +0.108 ns | +0.107 ns |

A receiving circuit needs its input to settle before the clock tick and stay steady briefly afterwards. Those are the setup and hold checks. Both had time to spare across [all three operating conditions](docs/physical-results.md#v5-short-pulse-capture). The extra cells used [about 1,900 µm²](docs/verification/d317613/README.md#how-much-did-the-change-cost).

<details>
<summary>Trace the tightest timing path and see how I fixed earlier wiring problems</summary>

The tightest setup check involved reading the event history. The signal arrived 3.455 ns before its deadline. The placement also changed, so I can’t credit the extra registers for the bigger margin.

![The path from the event index to output bit zero in the V5 layout.](bench/v5/results/readback.png)

In V2 I’d found some signals were driving too many connections. I added buffers to share the load and split long runs into shorter ones. I paid for that with extra area.

![Core use and the earlier repair of four fanout and three slew violations.](docs/figures/design-tradeoffs.png)

![The number of connections longer than 300 micrometres fell from 903 to 12 after the V2 routing changes.](docs/figures/v2-routing.png)

[Timing and fanout repair](V3.md#solving-timing-and-fanout-violations) · [Physical reports](docs/physical-results.md)

</details>

## 8. Try It Yourself — An Interactive Demonstration

**[Download the V5.2 interactive replay](bench/v52/results/viewer.html)** using GitHub’s **Download raw file** button. Open the saved file in a browser. Start at request 100, step through 101 and 102, then select **No clock** and **After 100 µs**. Click the red FD tag to see what the chip kept. Try the speed map at the bottom to find a setting where PIO wins.

**[Open the V5.1 viewer](bench/v51/viewer.html)** on GitHub, choose **Download raw file** and open the saved HTML file in a browser. It runs offline. You don’t need a board.

1. Start with **case 1365**. The gap is 5 ns and the expected reply is zero.
2. Look at **Word** first. Now look at **Quiet**. V4 and both PIO programs got the word right while driving too early. A dashed line means the sensor has let go. A solid line means it’s driving the wire, even if the value is zero.
3. Change the gap to **520 ns**. The hidden failure disappears. Now try changing the reply or shifting the clock.

I included 160 recorded cases. In the [original V4 explorer](bench/v4/results/viewer.html), try **Hidden failure**, **Missed pulse** and the 1-Wire handover to see the earlier experiments.

## 9. What I Still Haven’t Solved

- **Memory.** My live sensor fills its 32 instructions. The log preserves one window around the first event. I’d need to rearm recording for a later fault.
- **The shortest safe pulse.** I simulated pulses as short as 1 ns. The [functional model leaves out physical delays](docs/verification/d317613/README.md#why-i-still-need-a-board). I don’t know the shortest pulse a real chip can reliably catch.
- **A controller that freezes mid-request.** I can wait through a long idle gap. If the controller keeps the sensor selected and stops its clock, a 4,096-clock deadline can still stop engine A.
- **Long waits for a fault.** Engine B stops waiting after about 20.97 ms without a notification. I’d arm it close to the test. My live tests check the trigger duration. I’d measure its exact alignment on a board.

## 10. What I Would Do with Fabricated Silicon

I’d start with case 1,365. I’d connect an independent controller, the [passive test board I designed](bench/v4/fixture/README.md) and an oscilloscope. I’d move the interruption across a clock tick and measure when the output actually lets go. Then I’d repeat that at different temperatures and supply voltages to find a timing range I could recommend.

My second test would involve another person. I’d give an engineer the assembler and a device with an intermittent fault. Could they describe the fault in a short program, send it to me and have me reproduce it without changing the circuit?

<details>
<summary>Check my sources, earlier versions and verification records</summary>

- [Research papers, datasheets and open designs](docs/sources.md) · [What I borrowed and what I wrote](docs/provenance.md) · [CERN-inspired external timing experiment](bench/fine/README.md)
- [V1 design journal](V1.md) · [V1 through V3](V3.md) · [Original V1–V5 account](V5.md) · [Earlier AI experiments](V5.md#how-i-used-ai)
- [Frozen V3](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b) · [V3 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) · [Frozen V4](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c) · [Frozen V5](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5-frozen-c11cc5b)
- [V5 study](bench/v5/README.md) · [Scores by gap](bench/v5/results/summary.csv) · [V5 reproduction steps](bench/v5/README.md#reproduce-the-study) · [Checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651934297) · [Repeat on main](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50729195551)
- [480 interrupted transfers](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664828) · [120 streams](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901/job/156323664580) · [V5 routed replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495) · [Trace comparison](docs/verification/d317613/comparison.csv)
- [V5.2 experiments and reproduction steps](bench/v52/README.md) · [Verification record](bench/v52/evidence.md) · [Frozen V5.1](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.1-frozen-4a03012)
- [Layout evidence](docs/verification/d317613/README.md) · [Verification guide](test/README.md) · [V5.1 comparison and reproduction steps](bench/v51/README.md)

</details>

## 11. What Makes My Design Different — And Why It Deserves to Be Built

I started with two readings of 341. I knew I could make a sensor give the wrong answer. What I wanted to find out was whether the system using that sensor would notice, recover and accept the next good reading.

PIO could send the faulty bit faster in one test. What I kept coming back to was the moment after the fault. Would the sensor be ready if the controller tried again immediately?

**I can choose the exact request that fails, mark the fault on a pin and watch the next exchange without a computer stepping in.** The same six registers that caught the missed interruption in V5 still protect the reply wire when I change the program. In V5.1 I taught the sensor to choose its answer on the fly and kept all 144,180 recovery cases passing on the same layout.

In V5.2 I could still recover the history of request 100 after another 9,900 attempts. I’d use a fabricated chip to run that experiment against a real controller, where wire delays, noise and clock alignment can all matter.

I’d like the next person who finds a fault like mine to be able to send more than a screenshot. I want them to send the program that makes it happen again.
