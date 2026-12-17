# A correct reply can still hide a bad handover

[Back to the story](../../README.md) · [References](../../docs/sources.md) · [Routed verification](../../docs/physical-results.md#v3-recovery-and-capture) · [Compiler](../../tools/resilience.py) · [Instructions](../../docs/isa-v2.md) · [Raw trials](trials.csv) · [Summary](summary.csv)

I was happy when V2 released the return wire on all 32 interruptions. Then I noticed that I had always given it 26 clocks to settle. What would happen if the controller immediately asked again?

I tried shortening that gap in simulation. With the earlier guard the previous output could reappear before the synchronized input told the engine to stop. It took three system edges in the cuts I tried. More importantly, I had to restart the program. In a stress test I want to keep watching the device at the very moment it is most likely to fail.

## My two rules

1. When the controller lets go, I must let go too. No clock should be required to turn off the driver.
2. When the controller comes back, I must treat the request as new. A correct final word is only half the test. I also check that the sensor stays quiet while the controller asks the next question.

I kept the direct select gate from V2. In `AUTO` mode a high select also clears a three-stage permission register asynchronously. Reopening requires three low samples, giving the synchronized control path time to discard the partial transfer. On a sampled interruption I clear the partial bits, disable the outputs, record where the program stopped and jump to the recovery label. I keep the program, frame counter and history. A stopped clock while select stays **low** still has a finite timeout. A timeout and a deselection have different meanings.

## Three-way replay

I gave all three responders the same 180 interruptions with one start per trial and no host restart before the next request.

| Result | Frozen V2 | V3 | RP2040 PIO |
|---|---:|---:|---:|
| Correct next word | 0 | 180 | 132 |
| Quiet throughout the next command | 120 | 180 | 68 |
| Both conditions met | **0** | **180** | **68** |

V2 intentionally stops on a cancelled clock wait. Its terminal flag appeared in all 180 trials. At 20 and 40 ns the old output also reappeared during the next command. At longer gaps the wire stayed quiet, but the engine was still stopped. This test measures autonomous recovery. V2 can recover with a host restart.

I compiled V2 directly from commit 39bdc82 and adjusted two program constants to send the same 0x5565 word. Both RTL versions passed an extra two-frame uninterrupted control. I set the fault period to 255 so only the interruption affected the result. This comparison uses RTL and emulated PIO. The separate routed replay checks the V3 outcomes.

[Shared pin monitor](../../test/three_way.v) · [Replay code](three_way.py) · [180 side-by-side observations](three_way.csv)

## First test · how soon can I ask again?

I used one mode-0 SPI controller model. In each run I cut the first reply at one of 15 data bits, held the serial clock high or low, then sent a fresh request after a known gap. Each of the six gaps gets all 30 combinations. The controller sends `0x25` both times. The clean word is `0x5565`. The second frame uses 16 system ticks per half-cycle. I checked the first reply up to the cut, the next command interval and all 16 bits of the next reply. I never issue a second host start.

![Clean follow-up rate and missed parity deadline under two controlled sweeps](sweeps.png)

| Gap at 50 MHz | V3 clean | PIO correct word | PIO clean |
|---:|---:|---:|---:|
| 20 ns | 30 | 8 | 0 |
| 40 ns | 30 | 16 | 0 |
| 60 ns | 30 | 22 | 0 |
| 80 ns | 30 | 26 | 8 |
| 160 ns | 30 | 30 | 30 |
| 520 ns | 30 | 30 | 30 |
| **Total** | **180** | **132** | **68** |

I could have reused my [earlier PIO program](../recovery/clocked.pio), which waits for the serial clock. Instead I wrote [a polling responder](poll.pio) that checks select during the reply and before driving another bit. I tried several placements of that check and chose the one with the most clean handovers in this sweep. I preloaded two words into its FIFO. At 160 ns and 520 ns both designs passed every case. At shorter gaps the polling program can miss deselection or release too late. In 64 trials it still returned the correct next word despite driving during the command. That is precisely the information a final-word test loses.

PIO uses 23 instructions of 16 bits in one state machine. The V3 responder uses 27 instructions of 24 bits plus 11 for the independent witness. PIO is smaller for this task. I did not try every PIO architecture, extra state machines, DMA or external gating. I used the RP2040 emulator at divider one, modeled a two-clock input delay and compared the **same external traces**. These are program comparisons, not board measurements.

My V3 mean time from deselection to the last sample of the new valid frame was 15.19 µs. The 95th and 99th percentiles were both 15.56 µs. Most of that is the controller sending a new frame. Within any one gap successful implementations have identical completion times. I show success counts beside the conditional latency statistics so a missing reply cannot improve the score by disappearing from the denominator.

## Second test · how late is too late?

I then held the data constant and moved the final transition. The good word ends in `01`. If the last bit arrives too late the controller reads `00` and rejects the word. In a separate parity experiment I deliberately change `0x5560` into `0x5561`. One error is about time and the other about content.

I set the second frame as the target. My [timing PIO program](delay.pio) deliberately adds three clocks to its faster five-clock base path to match V3's eight clocks. I added the same programmed delay on each platform. In 20 trials per setting I varied the final sampling offset between 20 and 30 clocks and the next-request gap between 10 and 150 clocks using seed 271828. A sample coincident with a system edge reads the old value. This digital convention does not predict metastability. Both programs agreed on all 120 outcomes.

| Extra delay | 0 ns | 160 ns | 240 ns | 320 ns | 400 ns | 480 ns |
|---|---:|---:|---:|---:|---:|---:|
| Rejected out of 20 | 0 | 0 | 2 | 5 | 16 | 20 |

For the 43 rejected samples, the average time to the next valid final sample was 25.62 µs. The 95th and 99th percentiles were 26.64 and 26.98 µs. The follow-up is scheduled in **every** trial, including successes, to keep both inputs identical. The [older closed-loop test](../recovery/README.md) separately checks the decision to retry. These rates describe the chosen input grid. They are not estimates of field reliability. With only 20 trials per delay the nearest-rank 99th percentile is just the maximum.

## What I kept around the fault

I gave each lane the option to reuse its existing 16 physical records as a circular buffer. A first trip, interruption or timeout anchors the recording. Once I have the chosen number of later events, recording freezes while execution continues. I tested zero, three and fifteen post-trigger events, injecting on frame 60 of 70 so both the physical slots and 16-bit timestamp wrap. I checked every retained record against the pin schedule. The last case leaves room only for the trigger and the 15 later events.

I ran 304 cases in total. There are 300 paired trials, three long ring tests and one held-select stall. The stall checks the terminal timeout tag. The interruption tests check the instruction number, remaining bit count and recovery timing. [Icarus pin test](../../test/v2_resilience.v) · [Independent expectations](../../test/v2_resilience.py) · [Plot source](plot.py)

## How to rerun it

Use Python 3.11 and Icarus Verilog from the project root. I install the pinned PIO dependencies into a virtual environment. The plotting step also needs Matplotlib.

```sh
python -B tools/resilience.py --every 2 --skew 16 --post 3
python -B tools/resilience.py --every 60 --parity-fault
python -B test/v2_resilience.py
python -m pip install -r bench/as5040/requirements.txt
mkdir -p /tmp/compare-v3
# Use a full Git clone containing the frozen commit.
python -B bench/v3/three_way.py > /tmp/compare-v3/three_way.csv
diff -u bench/v3/three_way.csv /tmp/compare-v3/three_way.csv
python -B bench/v3/compare.py /tmp/compare-v3
diff -u bench/v3/trials.csv /tmp/compare-v3/trials.csv
diff -u bench/v3/summary.csv /tmp/compare-v3/summary.csv
```

The compiler emits synchronous host bytes. Connect select to A0 and B1, clock to A1, MOSI to A2, MISO to A3 and a pulled-down trigger to B0. Use a compatible fixture. The test counts command edges without decoding the command value. The selected request number advances at the parity decision. A cut before that point does not count. A cut after it can consume the scheduled fault. The trigger marks a programmed event. I still need an independent receiver to tell me what was sampled.

I tested 20 ns gaps aligned to a 50 MHz clock. A shorter pulse that never reaches the input sampler may briefly suppress drive without resetting the program. Select must meet the real input and asynchronous clear timing. The next step is to sweep the phase against the system clock on a physical board.
