# A short guide to my competition entry

## How I would review V5.2 in two minutes

1. [Download the offline replay](../bench/v52/results/viewer.html) and step through requests 100–104. I can still read the interruption from the chip’s final 16-event history.
2. [Compare both PIO speeds](../bench/v52/results/boundary.svg). I’d pick PIO in the gold region and my design in the blue one.
3. Inspect the [sensor](../bench/v52/sensor.asm) and [keyboard receiver](../bench/v52/ps2.asm) running on the same design. Check the [local evidence](../bench/v52/evidence.md) and [reproduction instructions](../bench/v52/README.md#reproduce-it).

## How I would review V5.1 in two minutes

1. I would open the [offline viewer](../bench/v51/viewer.html) and switch between 5 and 520 ns. I want to see both the correct answer and a quiet line.
2. I would compare [the program](../bench/v51/sensor.asm) with [the independent controller](../test/v51.py). The big sweeps exercise one command. The smaller tests check how I interpret every command.
3. I would check [the RTL and routed evidence](../bench/v51/README.md) before drawing conclusions about the shortest pulse. The layout below is unchanged.

## How I would review V5 in two minutes

1. [Look at case 1,365](../bench/v5/results/handover.png). Both sensors returned zero. One sent it while the controller was still talking.
2. [Read how I changed the hardware](../bench/v5/README.md#why-i-changed-the-circuit) and [AUTO timing](isa-v2.md#v5-short-deselections). I kept the same sensor program.
3. [Compare the four programs](../bench/v5/results/summary.csv) and [inspect the full routed replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495). I deliberately included conditions where PIO ties my chip.
4. [Check the physical results](physical-results.md#v5-short-pulse-capture) and [ten passing prechecks](verification/d317613/precheck.md) from the [V5 build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156). [Frozen V4](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c) remains available separately.

For a closer look, I explain [how I used Codex and tested its suggestions](../README.md#how-i-used-ai-to-challenge-my-design-decisions). The [physical views](verification/d317613/README.md#how-i-made-the-layout-views) show the four metal layers, the six new registers and the slowest setup path. [The main branch repeats the original and extended comparisons](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50729195551).

## How I would review V4 in two minutes

1. [Download the offline replay](../bench/v4/results/viewer.html). Compare **Hidden failure** and **Missed pulse**. One challenges PIO and the other challenges my own design.
2. [Read the three new programs](../bench/v4/README.md#what-i-could-program-without-changing-the-layout). Watch the 1-Wire handoff. The program fills all 32 words on A.
3. Inspect the [48,000 results per responder](../bench/v4/results/summary.csv), [search decisions](../bench/v4/results/active.csv.gz) and [V4 checks](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50644322245).
4. [Reproduce the study](../bench/v4/README.md#reproduce-the-study). The [frozen V3 fallback](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b) and V4 use the same [GDS run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360) and [ten passing prechecks](verification/80a4909/precheck.md).

## Earlier builds and experiments

[Read the story](../README.md) · [Run the examples](../examples/README.md) · [Inspect the physical evidence](physical-results.md) · [Download the V2 fallback](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6fd4062)

**[Sources and evidence](sources.md)** · [Verified V3 layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/v3-resilience-80a4909) · [Routed reports](physical-results.md#v3-recovery-and-capture)

**V3.** I added [automatic recovery and timing sweeps](../bench/v3/README.md) and a separate [fine-delay prototype](../bench/fine/README.md). [V3 physical run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360). The original submission is preserved at [submission-freeze-v1](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/submission-freeze-v1).

**V2 baseline.** I tested [variable clocks and interrupted SPI transfers](../bench/recovery/guard.md) on the [guarded layout](verification/6fd4062/commit_id.json). [V2 precheck](verification/6fd4062/precheck.md) · [V2 gate tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734910377). The older V2 references below trace my development history.

**If you have two minutes**, compare the last two rows of the [fourth-reply diagram](figures/v2-fourth.png). The sensors agree on time and angle. Only the final bit changes. Then try `python3 -B test/v2_reactive.py` to see how I choose the bad reading during a live exchange.

| Question | Evidence |
|---|---|
| Why did I build it? | [The opening experiment](../README.md) and [how my model changed](evolution.md) |
| How can I reprogram it? | [Architecture and pins](isa-v2.md), [RTL](../src/project.v), [assembler](../tools/assemble_v2.py), [sensor program](../examples/v2/responder.asm) and [trigger program](../examples/v2/trigger.asm) |
| Can I change roles or run two things at once? | [SPI, UART, encoder and SENT cases](paired.md), [live responses](reactive.md) and [I²C controller and target](i2c.md) |
| What still runs on the host? | [Parity, measurements and logs](paired.md), [SENT decoding](sent.md) and [host interface](isa-v2.md#host-operations) |
| How did I check the design? | [Verification instructions](../test/README.md), [formal properties and negative control](v2-proof.md), [archived observations](verification/v2), [routed gate results](verification/174e84d/pin-tests.txt) and [RTL run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744848) |
| Does it fit? | [V2 physical flow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) with [all ten prechecks](verification/174e84d/precheck.md) and [results by revision](physical-results.md) |
| How did the original timing experiment compare with RP2040 PIO? | [Matched reporting duties](../bench/as5040/README.md#give-pio-the-same-diagnostic-job) and [the test that removed my speed advantage](../V1.md#what-i-learned-by-trying-to-beat-my-own-result) |
| Which ideas came from earlier work? | [Sources and implementation record](provenance.md) and [AI assistance](../README.md#how-i-used-ai-to-challenge-my-design-decisions) |
| What would I change next? | [Physical measurements](../README.md#10-what-i-would-do-with-fabricated-silicon) |

I keep [the original design journal](../V1.md) and [the V1 release](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3) separate so their measurements remain tied to the smaller layout.
