# How I changed the model when the evidence changed

[Main write-up](../README.md) · [V1 design journal](../V1.md) · [V2 instructions](isa-v2.md)

I began with an observation about testing. If I keep only the final answer, I can make two different behaviours look identical. I improved the chip by finding pairs of experiments that my current design could not distinguish.

## 1. A list of delays was enough until the other device got a vote

I started with UART. To send a byte I can work out every required voltage level and how long it must last before the first bit leaves the chip. A list of levels and durations is a good model for that job.

A sensor breaks that model. I can choose when to ask, but the sensor chooses when to answer. My next instruction waited for an input and gave it a deadline. A match on the last allowed sample counted as success. I could now describe both predictable output and an unpredictable arrival without a general-purpose processor.

The first routed version passed precheck, then failed a UART simulation. An uninitialised counter had contaminated the first frame. I corrected the reset logic, left the stored program intact and tested reset with the clock stopped. That experience is why I use both [gate simulation and formal checks](../test/README.md). They expose different faults.

## 2. Resetting the test was hiding the problem

My early fixture supplied one response and reset between trials. That answered whether one request worked. It could never tell me whether a fourth request would happen after three misses.

I gave the simulated sensor a memory of how many requests it had seen. It would ignore the first three. My old program stopped at the first timeout, exactly as designed. I needed a choice. When debugging a failure I might want to freeze there. When testing recovery I want to release, wait and try again. I kept both policies in the byte engine.

I also started measuring the output during host reads. I found a read that changed chip select. Observing the experiment was changing the experiment. I separated the status bits from the timestamp data and checked the entire waveform, including the reads. [Original failure sequence](../V1.md#how-the-design-evolved)

## 3. A one-byte result could say more than I thought

I used a fixed 20-clock interval between attempts. If the first valid timestamp is 16, every miss adds 20 and every extra sample adds one. On the fourth request, a reply three samples later than the earliest one gives `16 + 3 × 20 + 3 = 79`.

That worked even across an eight-bit counter wrap for the schedule I chose. I checked every combination of 64 attempts and four possible sample positions. All 256 byte values occurred once. Shaving one clock off the interval created a collision. Two distinct histories then produced the same byte. I wrote a [schedule search](../tools/plan_probe.py) to reject those ambiguous programs.

This was a useful result and a fragile assumption. The host had to enforce the observation window. Adding another attempt would reuse a code. A very late response looked like silence.

## 4. I found a question that no timestamp could answer

I gave two simulated sensors the same delays and the same angle. One flipped its parity bit. Even an infinitely precise clock would give both devices the same score.

That told me what to store. Each V2 record has three parts.

| Field | Question it answers | Example from the fourth reply |
|---|---|---|
| Tick, 16 bits | When did I record it? | 1,783 |
| Tag, 8 bits | What was happening? | `02` means a complete word in this program |
| Data, 16 bits | What had I received? | `5560` or `5561` |

A timeout also creates a record. In the example I can read three misses, a presence observation and the completed word in order. The host checks parity and decodes the angle. [The two traces](paired.md#follow-the-fourth-request)

I separated the retry budget from the log size. A machine should be able to give up even when nobody is watching it. `LIMIT 4` allows the original attempt plus three retries. I can still accept the very last sample. A full log preserves the earliest evidence and flags loss. I must check that flag before drawing conclusions.

## 5. Moving the host freed the pins

![V1 waits for an external sensor. In V2 the controller and sensor run independently on one clock. Capturing both words reveals the parity error that timing alone misses.](figures/v1-v2-architecture.png)

I kept the green controller program fixed and changed only the purple sensor’s reply. The second engine let me control the fault. Saving the whole word let me detect it. [Figure source](../tools/plot_architecture_comparison.py)

The old loader borrowed all eight bidirectional pins. That was convenient until I wanted to leave two devices attached. I moved loading to the dedicated input bus. Six commands carry one 24-bit instruction. Programming takes longer, but it happens before the timing experiment starts.

I considered what a larger single engine could do. It could remember a whole reading. It could even run both sides of a carefully scheduled exchange. The difficulty was keeping one side’s timing fixed while I changed the other. In V1 a wait occupied the sequencer until a reply or a timeout. While it waited, that same sequencer could not execute the sensor program that was supposed to answer.

I chose two engines so each could wait on a different event. A waits for data. B waits for a request. Each has its own instruction position, timer and memory. I gave them one shared clock so I could compare their observations directly.

Why two groups of four pins? A full SPI connection uses four wires for select, clock and data in each direction. Eight bidirectional pins gave me room for two complete connections. I could link corresponding pins externally for a controller and sensor test, or leave them separate to run SPI and UART together. [Block diagram](figures/v2-architecture.png)

I checked that separation with a controlled experiment. I kept the controller program fixed and changed the sensor’s reply. In [the two fourth-reply traces](paired.md#follow-the-fourth-request), the controller selected the sensor at tick 147, the sensor asserted presence at tick 151 and the controller logged the word at tick 1,783. Those times agreed across both runs. Only the parity bit changed. That let me isolate a data error from a timing error.

I considered how often I would need the host. My first calibrated SENT receiver gave it two 640 ns clocks to collect a timestamp. The shortest complete record I wanted was a frame with eight intervals. Nine edges define those intervals. A depth of eight would miss the last one. Sixteen entries give room for the frame and seven more events.

There is an area cost. Two 32-word programs use 1,536 bits. Two 16-entry logs use another 1,280 bits. Together those stores account for 2,816 bits before the counters and control logic. I used registers so both engines have independent writes and the host can read stored entries directly. I measured the resulting design separately from the original layout. [Physical evidence](physical-results.md)

## 6. The controller needed to decide what would fail

A preloaded waveform can repeat the same bad answer. I wanted to inject one bad answer into a stream of good ones. So I shifted the incoming command into a register and added a comparison. That let a program choose which answer to send. A second engine could wait for a notification and pulse an instrument trigger.

I kept that connection deliberately small. One pending bit is enough when B finishes each pulse well before the next command. If A sends two signals while B is occupied, they can merge. My tests include that case. A system that must count every signal would need a queue or explicit acknowledgements. [Live command experiment](reactive.md)

The same notification solved a separate constraint. An I²C register read needs a write phase and a read phase under one bus transaction. My read program already fills its 32-word bank. I put the write phase in A and let it signal B only after both acknowledgements. If the register is rejected, A ends the transfer and B never asks for the value. [Bus sequence and timing](i2c.md)

## 7. I changed the test model too

| What could fool me | How I challenged it |
|---|---|
| Both ends use my timing assumptions. | I added external simulated controllers and targets with independently scheduled edges. |
| A correct level hides two outputs fighting. | I observed the output enables and levels separately. I checked the allowed direction rule under explicit wiring assumptions. |
| A reply is one clock early in every example. | I tested a hit on the last sample, a miss one clock later and silence. I repeated the boundary at the final retry. |
| A proof succeeds because it never reaches a failure. | I substituted a faulty timeout rule into a temporary copy. The same reachable one-sample test then failed. |
| The host quietly keeps the exchange alive. | I held the host idle through the seven-command SPI sequence and during each complete SENT frame. |
| The layout passes a basic check but has a physical violation. | After a V1 clock buffer exceeded fanout, I added a separate check of every reported timing corner. |

My [seeded test](../test/v2_stress.py) predicts results from elapsed times and sends bytes through the public interface. It checks 91,803 clock observations, including the transition from timestamp 65,535 to zero. I use the seed so I can replay a failure. The silicon still applies the same deterministic rules on each clock.

## 8. The same warning had a different cause

I had fixed a clock buffer that drove too many registers in V1. When I saw another fanout warning in V2, I counted the loads on all 536 clock buffers. Every clock buffer was within the limit. The four failing wires carried ordinary signals.

I compared the connections before and after routing. A driver with eight loads had gained four protection diodes. That made twelve loads on a driver allowed eight. A separate long wire was also changing too slowly. I asked the layout tools to break long signal paths into shorter sections. The programs, 50 MHz target and final electrical limits stayed the same. [Measured lengths and failing pins](physical-results.md#why-the-first-route-failed)

I measured the trade-off on the next layout. I spent another 2.76 percentage points of core area. The number of routes longer than 300 µm fell from 903 to 12. All four fanout failures and all three slow transitions disappeared. The smallest hold margin fell by about 0.030 ns, so I would check that number again after any change. [Before and after](physical-results.md#what-the-extra-area-bought)

## Where I would spend the next gates

I would first test a host that pauses during two continuous SENT frames. Those require 17 edges, one more than a log holds. A second bank would allow capture to continue while the first is read. I would plot dropped frames against host delay, then compare the improvement with the extra area and clock load.

I would also sweep input timing on a board. I expect probabilities near the physical sampling boundary, even with deterministic digital logic. That is where I would use repeated measurements and confidence intervals. A random decision inside the protocol engine would make exact failures harder to reproduce.
