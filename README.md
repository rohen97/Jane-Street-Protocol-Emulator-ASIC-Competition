# The sensor answered. Can I trust it?

**A programmable protocol emulator for investigating intermittent failures**

Jane Street ASIC Competition · IHP CMOS5L · Tiny Tapeout 8×4 · V2

[Compare V1 and V2](#v1-and-v2-side-by-side) · [Run the demo](#reproduce-the-results) · [RTL](src/project.v) · [Instructions and pins](docs/isa-v2.md) · [Assembler](tools/assemble_v2.py) · [Verification](test/README.md) · [Review guide](docs/submission.md) · [Verified layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d)

I asked a simulated angle sensor for a reading. It ignored three requests. On the fourth, it signalled that it was ready after 80 ns. I finished recording its answer 32.72 µs after that fourth request. The angle was 341.

I ran the test again. Same three misses. Same timing. Same angle.

**I accepted the first reading and rejected the second.**

The difference was the last bit on the wire. My host software checks that the complete word contains an even number of ones. I had deliberately flipped that bit. A test that checked only the response time or the angle would have accepted both readings.

I built a chip that can play either side of that conversation. I can make a sensor misbehave on cue, see how a controller reacts and recover the sequence of events afterwards. To try another protocol I load another program.

![Three timeouts precede two fourth replies. Both encode angle 341. Only the last parity bit changes.](docs/figures/v2-fourth.png)

[Follow the fourth request clock by clock](docs/paired.md) · [Inspect the measured pins and event records](docs/verification/v2/paired.txt)

## Why I changed the design

My first question was simpler. **What does a pass hide?** One board might answer immediately. Another might need four attempts. A single green light discards the difference. Once the test has finished, no analysis can recover information I never recorded.

So I started with the smallest useful measurement. I pulled a wire low to ask for a reply, waited for another wire to rise and wrote down the time. Each missed request cost a known number of clocks. That let me work backwards from a single timestamp to the attempt and the sample that succeeded.

I got [256 distinguishable outcomes out of one byte](V1.md#how-i-fit-256-outcomes-in-one-byte). Then I found the limit of that model. **Two different replies can arrive at exactly the same time.** A better timer could never tell those two readings apart. I needed to keep the bits as well as the time.

### Why I chose two engines

One engine with more memory could have recorded the whole reply. So why build a second one?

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

## How I tested whether the idea travels

I wanted to find out which decisions were general enough to reuse. I changed the device, the clock and which end of the connection my chip played.

**What if the other device controls the clock?** On an I²C bus either end can keep a wire low. I made a high output release the wire and waited until I actually observed it rise. One program selected a sensor register. Only after the sensor accepted it did the other program take over and read the value. When the sensor refused, the read never began. [34 I²C cases, including a one-clock change from success to timeout](docs/i2c.md)

**What if I cannot service the chip in time?** My first SENT sensor receiver needed two host reads in 1.28 µs. A frame contains eight time intervals, which need nine edges to measure. That ruled out an eight-entry log. With 16 entries I captured all nine edges before the host read anything. I replayed the same **1,088 frames** at 17 sender speeds and four starting phases. All **9,792 timestamps** matched the independent schedule on both RTL and [the routed gate model](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49626883113). [One frame worked through by hand](docs/paired.md#why-i-needed-room-for-nine-timestamps)

**What if both ends share the same mistake?** Connecting my two engines together was useful, but they share a clock and a design. I added independent simulated devices. I shifted the SPI clock relative to mine, checked which end drove each wire and tried all four SPI modes. An independent I²C peer exposed a clock period one cycle too short. I allowed an extra clock on the acknowledgement and data paths and ran both speeds again. [Paired and independent tests](docs/paired.md#how-i-challenged-the-model)

## What I learned by trying to disprove it

- **I challenged the speed claim.** An early RP2040 PIO comparison gave me a 120 ns lead after three misses. Changing when PIO released the device erased it for that reply. I kept both results. For the same 256-outcome timing task my original program uses four bytes and the PIO program uses 30. That compares those two programs only. [PIO controls and timing graphs](V1.md#what-i-learned-by-trying-to-beat-my-own-result)
- **I challenged the deadline rule.** I used randomness in the tests and kept the chip deterministic. In [128 seeded trials](test/v2_stress.py), 31 replies and 25 inter-engine signals arrived on their final allowed sample. I also proved the match rule for one engine and deliberately broke it in a temporary copy. The check caught the change. [Proof and assumptions](docs/v2-proof.md)
- **I challenged the model itself.** My first layout passed precheck and failed its first simulated UART frame. Later I found that reading a timestamp could accidentally release the sensor. Those failures changed how I check reset, timing and pin ownership. [The eight steps through V1](V1.md#how-the-design-evolved) · [How I redesigned the model for V2](docs/evolution.md)

## What the research changed

Pico de Gallo suggested testing with an independent peer. Linux's I²C fault injector showed why it is useful to choose the failure deliberately. Research on programmable sensor interfaces pushed me to specify what still runs on the host. [Papers, open-source references and design record](docs/provenance.md)

Programmable I/O, timestamps and fault injection all have precedents. **My contribution is the experiment I can run with them together.** I can specify which request fails, decide on the wire how to respond, mark that transfer on another pin and read back what each side saw on a shared clock. I can change the experiment by replacing two small programs.

## Did it fit?

Yes. The two engines and the original byte engine together occupy **34.80% of the 8×4 core** after routing. I kept the 50 MHz target. The [revised layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-174e84d) passed [all ten Tiny Tapeout prechecks](docs/verification/174e84d/precheck.md), [timing at three corners](docs/physical-results.md) and [the gate-level tests](docs/verification/174e84d/pin-tests.txt).

My first V2 layout passed Tiny Tapeout precheck. I still rejected it. Four drivers had too many loads after the router added protection diodes. I split long signal paths into shorter sections. All four failures disappeared, along with three slow transitions. [What I changed, what it cost and the timing margins](docs/physical-results.md)

## Reproduce the results

From the repository root, with Python 3.10+, Icarus Verilog and a POSIX shell, run

```sh
sh examples/review.sh
```

This runs all nine demonstrations on RTL without a board. To start with just the seven-command experiment, run `python3 -B test/v2_reactive.py`. The [example guide](examples/README.md) shows how to assemble the programs.

[Passing RTL and formal checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744848) · [V2 physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) · [Results and scope](docs/physical-results.md)

## What I would improve next

Each log keeps the first 16 events. The seventeenth sets an overflow flag. Two continuous SENT frames share an edge and need 17 records. I would test a second buffer that the host can empty while the next frame arrives. I would measure the longest host pause it can tolerate before dropping a reading.

On a board I would move a reply across the deadline in small steps and measure how often the decision changes. Digital simulation can show what happens after an input is sampled. It cannot tell me how an actual pin behaves near that edge. **All results here come from design tools and simulation. I have no fabricated-silicon measurements.**

## AI assistance

I used Codex for research, design exploration, RTL, host tools, test development, debugging, workflow execution, figures and editing. I have included the source, the failed experiments and the evidence behind the claims so the work can be checked independently.
