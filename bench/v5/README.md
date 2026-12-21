# What happens between two clock ticks?

[Main write-up](../../README.md) · [Results by gap](results/summary.csv) · [Hardware change](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/commit/d3176133ea423bf03b1fdfdefc96d42a20b71e51) · [Independent repeat](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651934297) · [V4 fallback](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c)

## The mistake I made

I used to think that if I could see a signal turn off, the program must know it had turned off too. In V4, those jobs belonged to two different parts of the chip.

Imagine a controller asking a sensor for its angle. The controller pulls a wire called **chip select** low to start a conversation. Raising it ends the conversation. The sensor must then stop driving its reply wire, called MISO. If the controller asks a new question, the sensor has to start from the beginning.

At 50 MHz my program takes one sample every 20 ns. In case 1,365 the controller raised select for 5 ns. The output switch reacted to the wire immediately in the digital model. Both neighbouring samples still read low. As soon as the output switch could reopen, the program continued its previous reply.

![V4 reasserts its output inside the next command, V5 stays quiet](results/handover.png)

Both replies contained sixteen zeroes. If I'd checked only the number, I would have accepted both. In the [original data](results/original-cases.csv.gz), search for ID 1365. The [pin changes](results/original-pins.csv.gz) show V4 driving at 48.75 ns and V5 first driving at 4,608.75 ns. The new command occupied 5 to 4,485 ns. That extra silence is the intended behaviour.

## Why I changed the circuit

A program can only act on information it gets. Adding more instructions would still leave a blind spot between clock edges. I already had a piece of hardware that changed state on deselection. I decided to use that state twice.

1. **Stop the output.** A high select still closes the output gate directly and clears a short chain of permission bits.
2. **Remember the stop.** The first bit stays cleared until at least the next rising edge. I pass that evidence through two clocked registers. The program can now react even if the external wire is already low again.
3. **Decide what the stop meant.** Inside an unfinished frame, AUTO discards the partial word, records `FD` and jumps to the recovery label. At the normal release wait, the same event finishes the frame. The register that enables the reply is cleared in both cases.
4. **Wait before driving again.** Permission needs four consecutive low clock edges, up from three. This leaves an extra clock for clearing the stale output. A program must still explicitly enable the pin.

I kept the same two engines, pinout, 32-word program memories, instruction encodings and 50 MHz clock. I added three bits of state per engine in the RTL. No new host commands are required. [Programming details](../../docs/isa-v2.md#v5-short-deselections)

## What I counted

I sent SPI command `0x25`, cut the response short and immediately tried again after a chosen gap. No host restarted the sensor. One trial passes only if all three checks pass.

- **Prefix** checks every reply bit before the interruption.
- **Quiet** checks that the sensor never drives MISO during the next eight command bits.
- **Word** checks all sixteen reply bits on the next transfer.

I report a **hidden** failure whenever the next word is correct but the wire was driven during the command. The separate [independent controller](../../test/v5_edges.v) also checks release during the gap. In the primary table I kept exactly V4's scoring rules.

| Program | Original clean / 48,000 | Original hidden | Extended clean / 96,000 | Extended hidden |
|---|---:|---:|---:|---:|
| V5 | **48,000** | **0** | **96,000** | **0** |
| V4 | 42,600 | 2,700 | 59,400 | 18,300 |
| RP2040 PIO polling | 11,264 | 21,280 | 3,136 | 50,544 |
| PIO with a second state machine | 14,848 | 10,636 | 3,136 | 31,484 |
| PIO with an ideal external select gate | 11,264 | 21,280 | 3,136 | 50,544 |

![Recovery at every original gap](results/recovery.png)

The 5 ns and 12.5 ns groups accounted for all 5,400 V4 misses. V5 fixed 3,600 and 1,800 respectively. The original 38,400 cases at or above 20 ns still passed. In the earlier 180 controls V4 and V5 both scored 180. Polling scored 68 and the helper scored 86. Those controls are separate from the two grids.

## How I kept the comparison fair

I compiled [frozen V4](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c) and V5 together. I loaded the same [sensor image](../../tools/resilience.py) into both. The [polling](../v3/poll.pio) and [helper](../v4/helper.pio) programs run at the same 50 MHz with two input delay stages and preloaded reply data. The helper can release a pin but cannot rewind the polling program. The ideal external gate simply masks the pin while select is high.

I compared every original stimulus, V4 result and PIO result with the saved V4 data, including the first early drive time. I cross-checked 257 sampled PIO and helper waveforms against a separate emulator. The 160 original fractional traces were also replayed in Icarus. These checks are part of the [repeat run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50651934297/job/156295227819).

At the two fastest settings some PIO replies were already wrong before I interrupted them. On the **28,800 original cases where every implementation passed every prefix at that speed**, V5 passed 28,800, V4 passed 25,560, the helper passed 11,136 and polling passed 8,448. All four tied at 160 and 520 ns on this subset. PIO also [launched a faulty bit 60 ns earlier](../recovery/guard.md) in a different experiment.

In the extended test 19 of 20 gaps are at most 40 ns. I deliberately concentrated the cases where quick recovery is hardest. The two PIO programs tied on clean recoveries but produced different errors. The helper suppressed more early drives while also returning fewer correct words. These scores describe particular programs on a difficult grid. I wouldn't use them as failure probabilities for real sensors or a general speed ranking.

## The two grids

| Setting | Original | Extended |
|---|---|---|
| First reply interrupted after | 1 through 15 bits | Same |
| Serial clock stops | Low or high | Same |
| Clock half-period, in system ticks | 10, 12, 14, 16, 18 | Same initial choices, then 28 minus the initial value |
| Reply words | 5565, 0000, FFFF, A55A in hex | Same |
| Phase offsets from the falling edge | 1, 3, 5, 7, 9, 11, 13, 15 times 1.25 ns | 1, 19, 41, 79, 81, 119, 141, 159 times 125 ps |
| Gaps in ns | 5, 12.5, 20, 30, 40, 60, 80, 120, 160, 520 | 1, 2, 3, 4, 5, 7, 8, 10, 12, 12.5, 13, 15, 17, 19, 19.75, 20, 20.25, 30, 40, 160 |

I crossed every setting. The extended grid changes speed in four of five pairs and holds the middle speed constant. It puts the release as close as 125 ps either side of a rising edge. I avoid exact coincidences. The time step tells me where I placed a stimulus in a simulator. It says nothing about a chip's measurement resolution.

## How I tried to break the fix

- I wrote a [second controller](../../test/v5_edges.py) that generates 480 transfers from scratch and checks the bits and output direction through the pins. It catches a stale drive on V4's first trial.
- In [120 continuous streams](../../test/v5_pulse.py) I interrupted a long drive three times, then completed two transactions. I exercised A, B and both simultaneously, checked the other lane and read all event tags. I separately aborted, reset and disabled the chip with a release pending.
- I [tested the formal checks](../../test/prove_v2.py) by deliberately losing remembered pulses and reopening the pin too soon. Each broken version produced a counterexample. The proof models clocked transitions. It cannot establish analogue behaviour between samples.
- I reran 304 recovery scenarios, the 20 DHT22, NEC and 1-Wire cases and four seeds of 512 random lane programs. Those 2,048 trials checked 663,531 clock steps including timestamp rollover. The seeds were 20270118, 314159, 271828 and 8675309.

## What I checked after routing

[See the final metal layout, six new registers and readback path](../../docs/verification/d317613/README.md#how-i-made-the-layout-views). I generated the three views from the same physical build I used for the replay.

I matched the [physical source](../../docs/verification/d317613/commit_id.json) to the RTL, flow settings and pin assignment. I checked the downloaded ZIP against the digest on GitHub and [saved the verification steps](../../docs/verification/d317613/README.md). The [routed pin tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901) use Icarus with the IHP Verilog and UDP cell models. The independent SPI and repeat tests passed, as did the three other protocol programs and 512 additional random trials on the routed circuit. [All ten prechecks](../../docs/verification/d317613/precheck.md) passed. [See the individual test runs](../../docs/physical-results.md#v5-short-pulse-capture).

### Did the layout change the answer?

I ran the [complete comparison on the routed V5 circuit](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661609495/job/156325454210). Both sides used the same frozen V4 reference and the same three PIO configurations. I replaced only the V5 RTL in the compiled experiment with the physical netlist and [cell functions from the matching IHP library](models.py). All 180 controls, 48,000 original cases and 96,000 extended cases passed on V5. [All five output files matched](../../docs/verification/d317613/comparison.csv), including the selected pin traces. I used a two-state, zero-delay model for this large run.

For the [separate Icarus tests](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50661043901), I used the original IHP Verilog models with their user-defined primitives. These independent tests include a controller that knows the expected reply bits without reading the large experiment's output.

## What the simulation leaves open

The circuit remembers that at least one release occurred. Several pulses can merge before the program sees them. A glitch can also cancel a frame. A valid new command still needs time for the program to get ready. AUTO doesn't make arbitrary input pulses reliable.

I need to check the minimum clear width at the actual register, the input transition rate and how close the clear ends to a clock edge. Routing, pad delays and metastability matter. I would sweep pulse width and phase on a board before publishing a guaranteed minimum. [Physical evidence and limits](../../docs/physical-results.md)

## Reproduce the study

I use a full Git clone with the V4 commit available, Python 3.11, a C++ compiler, Make, Verilator, Icarus and Yosys. Run the following from the repository root in a Linux shell with the desired Python environment active.

```sh
python3 -m pip install -r bench/as5040/requirements.txt
out=$(mktemp -d)
sh bench/v5/run.sh "$out"
python3 -B bench/v5/archive.py "$out"
python3 -B test/v5_edges.py
python3 -B test/v5_pulse.py
python3 -B test/prove_v2.py
for seed in 20270118 314159 271828 8675309
do
  python3 -B test/v2_stress.py --cases 512 --seed "$seed"
done
```

To repeat the full routed comparison, extract the V5 `tt_submission.zip` into `layout` and use the [pinned typical library](https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib) as `typ.lib`. This replay takes considerably longer than the RTL run. Use a fresh output directory.

```sh
out=$(mktemp -d)
sh bench/v5/run.sh "$out" layout/tt_submission/tt_um_rohen_engine.v typ.lib
python3 -B bench/v5/archive.py "$out"
```

The [workflow](../../.github/workflows/test.yaml) also runs both new controllers on V4 and requires the expected early-drive failures. To redraw the figures with Matplotlib installed, run `python3 -B bench/v5/figures.py`.

[Original cases](results/original-cases.csv.gz) · [Original traces](results/original-pins.csv.gz) · [Extended cases](results/stress-cases.csv.gz) · [Extended traces](results/stress-pins.csv.gz) · [Summary](results/summary.csv) · [Scoring code](score.py)

Original IDs 0–179 are the legacy controls. Extended IDs start again at zero. Time columns in the original files use 1.25 ns units and the extended files use 125 ps. The trace column value 2 means the pin is released. The first-drive value −1 means no early drive. `dual` means PIO with the helper and `gate` means the ideal external switch. Neither column refers to the routed ASIC.
