# Jane Street protocol emulator ASIC competition

[Read my submission](../README.md) · [Run the examples](../examples/README.md) · [Download the routed design](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-e951ff3)

I built a programmable timing engine for investigating sensors that eventually pass a test. I used the same released gate netlist to answer two different questions. How many requests went unanswered? Can I reproduce a reading that looks plausible but fails its checksum?

| Review question | Where to look |
|---|---|
| Why build this chip? | [The problem](../README.md#what-does-a-pass-hide) and [the circuit](../README.md#from-wires-to-instructions) |
| What makes the approach distinctive? | [Encoding a diagnosis in one byte](../README.md#how-i-fit-256-outcomes-in-one-byte) and [the schedule search](../examples/README.md#plan-a-diagnostic-from-timing-constraints) |
| What could I add after routing? | [SENT transmit and capture](sent.md) and [LIN headers](../README.md#what-else-fits-in-16-bytes) |
| How does it compare with RP2040 PIO? | [Equivalent reporting task](../bench/as5040/README.md#give-pio-the-same-diagnostic-job) and [an alternative release policy](../bench/as5040/README.md#could-pio-remove-the-time-difference) |
| Where are the implementation and toolchain? | [RTL](../src/project.v), [instructions and pins](info.md), [assembler](../tools/assemble.py), [programs](../examples/README.md) |
| What did I verify? | [Test instructions](../test/README.md), [GDS and precheck](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/48942886195), [physical results](physical-results.md), [new pin data](verification/e951ff3) and [gate replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49575510630) |
| What did I learn from failures? | [Iteration history](../README.md#how-the-design-evolved) and [design record](provenance.md#implementation-record) |
| Which ideas came from elsewhere? | [Research and source credits](provenance.md) and [AI assistance](../README.md#ai-assistance) |
| What would I change next? | [Limitations and next experiment](../README.md#what-i-would-improve-next) |
