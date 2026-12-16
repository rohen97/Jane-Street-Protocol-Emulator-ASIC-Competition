# Would a controller recover from a fault it never asked for?

[Back to the write-up](../../README.md) · [Raw observations](results.csv) · [Controller and pin checks](../../test/v2_recovery.v) · [PIO comparison](compare.py)

This is the original fixed-rate benchmark. [See how I removed the fixed clock assumption and gated MISO](guard.md).

My first test let the controller order a bad reply with a special command. That proved the sensor could change its mind during a transfer. It also gave away the surprise. I wanted a controller to encounter an error in an ordinary stream of reads.

I made the sensor count requests. I made the simulated controller check even parity, so its retry depends on the bits it reads. The test separately checks the exact word, pulse and log against the expected request number. A missing fault fails the test even if the controller happily accepts every reading.

![Timing from the bad bit through the clean retry](../../docs/figures/recovery.png)

## Follow request 100

1. I load both programs once. My controller sends `0x25` 99 times. Every reply is `0x5560`. I save no events for these ordinary reads.
2. On the identical hundredth request, A changes just the final bit. B pulses a trigger wire for four clocks as that bit goes high. The controller samples `0x5561` half a microsecond later.
3. The controller releases select 1 µs after the trigger. After another 26 clocks it asks again. The retry starts **1.52 µs after the trigger**. Of that, 0.52 µs is a delay I chose for the controller.
4. At **25.02 µs** the controller samples the last bit of `0x5560`. I can call this a recovery because the controller checked the data. B alone sees only the next selection and release. In another application those could be an unrelated transaction.

## How I measured it

I used a 50 MHz chip clock and a fixed 1 MHz mode-0 fixture. I connected select to A0 and B1, clock to A1 and command data to A2. A3 returns data. B0 has an external pull-down. The host stays idle until the experiment ends.

A has one loop counter. I spent it on requests and wrote out the first 15 bit operations individually. The [compiler](../../tools/recovery.py) shortens the last data instruction by four ticks to leave time for the counter decision, signal, reload and timestamp. B consumes the signal a tick later. Both lanes record the tick before parity launch. This is a **fixed schedule from select**. Neither timed responder decodes the command or follows pauses in the serial clock. For variable clocks I use my [command-driven program](../../docs/reactive.md).

The trigger at tick 122,532 comes after a wrap of the 16-bit timer. A1 and B1 hold tick 56,995. B2 holds 57,075 because the select transition passes two input registers and a wait instruction. I subtract the two records modulo 65,536 and remove four ticks of fixed offset. That gives 76 ticks. B3 records release 1,200 ticks after B2. I know the absolute trigger tick from the external testbench. The chip alone cannot reconstruct an unknown number of wraps.

## What PIO does just as well

I ran [a 20-word responder](sensor.pio) and [a 10-word observer](observer.pio) in the RP2040 PIO emulator. The observer replays the measured pulse and controller select edges separately, with two clocks of input delay. It only watches the wires. Both programs fit the 32-word budget by instruction count. I emulated each at origin zero. A board implementation needs relocation and pin setup. The observer starts with 2,047 in X and reports its remaining count through the FIFO. An exhausted count gives `0xffffffff`.

| Fault on request | Idle clocks | Trigger to retry, both simulations | PIO upper estimate | Last good sample from trigger |
|---:|---:|---:|---:|---:|
| 2 | 8 | 58 ticks | 59 | 24.66 µs |
| 4 | 26 | 76 ticks | 77 | 25.02 µs |
| 10 | 100 | 150 ticks | 151 | 26.50 µs |
| 53 | 400 | 450 ticks | 451 | 32.50 µs |
| 100 | 26 | 76 ticks | 77 | 25.02 µs |
| 255 | 4,095 | 4,145 ticks | 4,145 | 106.40 µs |
| 5 | silent | no retry | exhausted | none |

Both generated the intended fault and 80 ns pulse in all seven runs. The same controller policy sets the pace. PIO uses **30 × 16 bits** and V2 uses **40 × 24 bits**, excluding configuration and data. I would choose PIO for instruction storage here. Its two-instruction counting loop brackets retry within two adjacent ticks. V2 resolves each tick and retains the fault on both lanes, retry start and retry end, with no separate counting loop. This PIO observer reports one interval. Other PIO implementations could use more resources to record more. I make no general speed, area or power claim.

## What can still go wrong?

- Silence produces terminal records on both lanes. B's wait for another select allows 4,096 samples. This is distinct from its longer wait for a fault signal. A late select cannot be recovered by that stopped program.
- I cancelled select after 100 clocks. The final pre-response check blocked the transfer. I also aborted an active response through the host interface and checked release. **Early deselection during the timed data bits can still leave MISO driven.** I use a dedicated link. I would add immediate output gating before trying a shared bus.
- Each case starts fresh and checks one scheduled fault. A reloads its period but I have not characterized indefinite operation. The log has room for five complete three-record B sequences. A sixth would overflow it. For a future revision I would prioritize safe deselection and draining records during operation. Neither requires changing how I define a successful retry.
- These are deterministic scenarios, not field failure rates. The controller is a model. Analog timing, pad skew and real firmware remain unmeasured.

## Reproduce

From the project root with Icarus Verilog and Python 3.11 in a virtual environment, run

```sh
python -B tools/recovery.py --legacy --every 100
python -B test/v2_recovery.py
python -m pip install -r bench/as5040/requirements.txt
python -B bench/recovery/compare.py > observed.csv
diff -u bench/recovery/results.csv observed.csv
```

The first command emits synchronous host bytes. Each run uses one start. In the CSV, −1 means no retry. The last column uses the verified sample position 1,175 ticks after select. [Plot generator](plot.py) needs Matplotlib. The [routed replay](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49720762033) covers request 100 and silence using the existing V2 netlist. The full sweep runs in RTL.
