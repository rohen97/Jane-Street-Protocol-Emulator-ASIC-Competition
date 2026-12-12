# Jane Street protocol emulator ASIC competition

The [full competition write-up](../README.md#when-a-sensor-finally-answers-what-did-we-miss) lives on the repository landing page. It follows an intermittent sensor failure from the first timing decision through the routed experiments.

| Review question | Where to look |
|---|---|
| What problem does the engine solve? | [First principles and instructions](../README.md#from-wires-to-instructions) |
| What makes the approach distinctive? | [Recovering 64 attempts from an eight-bit timestamp](../README.md#recovering-the-missing-attempts) |
| Can it support a new protocol after routing? | [LIN header experiment](../README.md#a-protocol-we-added-after-routing) |
| How does it compare with RP2040 PIO? | [Program sizes and reporting costs](../README.md#four-bytes-four-requests) · [Measured recovery latency](../README.md#where-we-saved-360-ns) |
| How did the design evolve from version 1? | [Seven iterations](../README.md#how-the-design-evolved) · [Changes and measurements](provenance.md#implementation-record) |
| How do I run it? | [Assembler and programs](../examples/README.md) · [Architecture and pins](info.md) |
| Which studies and designs informed the work? | [Research review](../README.md#what-the-research-changed) · [Source history](provenance.md) |
| What passed and what remains open? | [Physical evidence](physical-results.md) · [Routed program tests](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48942886195/job/150545894930) |
| What would change in the next revision? | [Future work](../README.md#what-we-would-improve-next) · [AI assistance](../README.md#ai-assistance) |
