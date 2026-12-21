# Can I change the question halfway through a test?

I used to load the reply before the test. That let me isolate the handover, but it left a fair question. Would I still have time to work out which answer to send?

I loaded [this program](sensor.asm) into engine A and [a trigger](../../examples/v2/trigger.asm) into B. A reads eight bits with the clock idle low, most significant bit first. I sample the reply on rising edges. On a fault request, A signals B before loading the corrupted reply. I count four high clocks on the trigger pin in the live tests. That check alone doesn’t establish edge alignment.

I moved the start marker before the command loop so it doesn’t cost a clock between decoding and replying. Tag A1 now records entry into a selected frame, 11 marks completion and FD records automatic recovery. I use A0 for select, A1 for clock, A2 for command data, A3 for the reply and B0 for the trigger. I pull B0 low when released.

I poll select while idle. Within the frame each edge wait has a 4,096-clock limit. Holding the device selected and stopping its clock can still halt A. B's separate wait expires after 1,048,576 clocks. I test pauses up to 1 ms. I wouldn't rely on an unattended trigger after a long idle.

## What I measured

- [RTL tests and comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733155415) passed. I ran 180 controls, 48,000 original and 96,000 extended cases. I checked the bits before the cut, silence during the new command and the entire next word. V5.1 passed all three in every case. I compare each V4 and PIO field with its original value before accepting the result.
- [My independent controller](../../test/v51.py) ran 277 sessions. I used 256 commands with seeded timing, seven cuts during the command, three 5 ns interruptions before a different command, two longer idle scenarios and nine matched pause tests. These cases exercise different behaviour from the big sweeps. I wrote them during development. They are additional directed tests, not a blind estimate of reliability.
- I ran four of those sessions locally against the routed netlist with functional IHP cell models. All passed. They cover 100 microseconds of silence and 5 ns cuts after bits 1, 8 and 15. I also checked that the [V5 layout archive](../../docs/verification/d317613/README.md) still matched the RTL and timing reports.
- I passed the [full routed sweep](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733162590), [standard routed diagnostics](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733169730) and [extended routed tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50733176168). All 13 standard and five extended jobs passed. I compared the two case tables and both sets of saved pin traces from the routed run with the decompressed RTL archive. All four files matched byte for byte. They reuse the [V5 build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50650929156). I use functional gate models without path delays. I still need physical measurements to specify a minimum pulse width.

## How I kept the comparison fair

I used the [same controller and scoring code](../v4/trial.hpp) for each responder. On each run I sent 25 hex twice and interrupted the first transfer. I varied the normal reply between 5565, 0000, FFFF and A55A hex by changing one LOAD instruction before loading the image. That differs from the default 5560 in the live tests. I gave PIO the same words in advance. I didn’t ask it to decode the fault command or generate a trigger. I’m comparing these programs, not every possible PIO implementation.

I also checked [two PIO rates](idle.csv) using [pioemu](../v4/audit.py). I kept the half-period at 320 ns, held the clock low for 140 ns after eight reply bits, then deselected. For the idle tests I completed all 16 bits instead. I checked silence on the next command and the 16 sampled bits of 5560. The 5 ns live controller inserts the pulse inside the first low interval, so its next rising edge is 5 ns earlier than the equivalent PIO schedule. The clocked PIO model sees changes coinciding with a sample on that sample. I treat this as a small timing sensitivity check at one phase.

| Gap after bit 8 | V5.1 at 50 MHz | PIO polling / paired at 50 MHz | PIO polling / paired at 125 MHz |
|---|---|---|---|
| 5 or 20 ns | Pass | Fail / Fail | Fail / Fail |
| 40 ns | Pass | Fail / Fail | Pass / Pass |
| 80 ns | Pass | Fail / Pass | Pass / Pass |
| 160 or 520 ns | Pass | Pass / Pass | Pass / Pass |

Both PIO rates and my program passed all three complete-frame gaps of 520 ns, 100 microseconds and 1 ms.

## How I rerun it

I use Python 3.11, Icarus Verilog, Verilator and the [workflow dependencies](../../.github/workflows/test.yaml) in a full clone with history. From the repository root I run

```sh
python3 -m pip install -r bench/as5040/requirements.txt
python3 -B test/v51.py
python3 -B bench/v51/idle.py > /tmp/idle.csv
diff -u bench/v51/idle.csv /tmp/idle.csv
out=$(mktemp -d)
sh bench/v5/run.sh "$out"
python3 -B bench/v51/grid.py "$out"
python3 -B bench/v51/demo.py "$out"
```

For the four routed sessions I pass the UDP model, cell model and routed Verilog paths to test/v51.py in that order. I use the [same models as the routed workflow](../../.github/workflows/v2-gates.yaml).

I saved the [V5.1 CSVs](results) from [the first corrected sweep](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50732816446). The shared harness calls its second device slot v5. In these files it runs V5.1. In [the old files](../v5/results) it runs V5. The [viewer](viewer.html) joins these two runs by case ID and checks the control fields. Times use 1.25 ns per unit on the original grid and 0.125 ns on the extended grid. In the traces 2 means released. The smaller time step is simulation resolution.
