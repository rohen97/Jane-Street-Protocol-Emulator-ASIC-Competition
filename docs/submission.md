# Review my competition entry

1. Download the [offline viewer](../bench/v52/results/viewer.html) and step through requests 100–102. Look for the interruption, deliberate error and normal reply.
2. Try the [live lab and post-freeze exercise](../bench/v53/README.md). I use the same chip to answer a variable-length checksum request.
3. Check [all five V5.3 verification runs](../README.md#9-how-i-verified-the-design--and-why-i-trust-the-results), the [physical design](verification/d317613/README.md) and [prechecks](verification/d317613/precheck.md). V5.3 extends the experiments on frozen V5.2 hardware.
4. Explore [previous versions](earlier-reviews.md) or [my full design journal](../V52.md).

| Question | Evidence |
|---|---|
| Why did I build it? | [The opening experiment](../README.md) and [how my model changed](evolution.md) |
| How can I reprogram it? | [Architecture and pins](isa-v2.md), [RTL](../src/project.v), [assembler](../tools/assemble_v2.py), [sensor program](../examples/v2/responder.asm) and [trigger program](../examples/v2/trigger.asm) |
| Can I change roles or run two things at once? | [SPI, UART, encoder and SENT cases](paired.md), [live responses](reactive.md) and [I²C controller and target](i2c.md) |
| What still runs on the host? | [Parity, measurements and logs](paired.md), [SENT decoding](sent.md) and [host interface](isa-v2.md#host-operations) |
| How did I check the design? | [Verification instructions](../test/README.md), [formal properties and negative control](v2-proof.md), [archived observations](verification/v2), [routed gate results](verification/174e84d/pin-tests.txt) and [RTL run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744848) |
| Does it fit? | [V2 physical flow](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49608744961) with [all ten prechecks](verification/174e84d/precheck.md) and [results by revision](physical-results.md) |
| How did the original timing experiment compare with RP2040 PIO? | [Matched reporting duties](../bench/as5040/README.md#give-pio-the-same-diagnostic-job) and [the test that removed my speed advantage](../V1.md#what-i-learned-by-trying-to-beat-my-own-result) |
| Which ideas came from earlier work? | [Sources and implementation record](provenance.md) and [AI assistance](../V52.md#how-i-used-ai-to-challenge-my-design-decisions) |
| What would I change next? | [Physical measurements](../V52.md#10-what-i-would-do-with-fabricated-silicon) |

I keep [the original design journal](../V1.md) and [the V1 release](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3) separate so their measurements remain tied to the smaller layout.
