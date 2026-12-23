# Can someone else make my bug happen?

I froze the [V5.2 circuit](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.2-frozen-31d6cbe) before these experiments. I changed the software I use to ask questions about it. I left the RTL, layout settings and assembler alone.

## Run the experiment

From the repository root on Linux or WSL, with Python 3.11 or later and Icarus Verilog installed, run

```sh
python3 bench/v53/serve.py
```

Open [the local lab](http://127.0.0.1:8053/). The server listens only on this machine. Start at 500 ns, then try 100 ns. Save the JSON to share the program, load bytes, settings and sample record. A colleague running the same branch can open the same local URL with its query parameters. Stop with Ctrl+C.

I send three requests through the actual RTL in [Icarus](lab.py). I cut a normal reply after a chosen bit, ask for a deliberate error and check the normal word again. I flip the low bit regardless of the starting word. I sample the reply wire before each rising edge and at the end of each gap. The check covers those samples only. A dash means released. The 140 ns tail after the cut follows my V5.2 bench. The 50 MHz chip clock is independent of the serial clock. Offset adds to a 200 ns initial delay. A passing run means the observed pins matched the expected sequence, including the intentional error.

## Teaching the chip a new rule

I wrote [the exercise](challenge.md) after the freeze and committed it before [the implementation](xor.asm). I wrote both, so this is a post-freeze exercise. A blind human trial remains open.

The sender can stop after any of eight bits. How can I keep a running checksum when I have no XOR instruction? I made the program location remember whether the count of ones was even or odd. A one sends me to the other path. The last symbol tells me when to drive the result. I adapted that idea from my [PS/2 program](../v52/ps2.asm). This time the length comes from the wire and the result goes back onto a pin.

I used 20 of 32 slots on A and left B free. A Python reference counts ones independently. One continuous simulation covered all 510 nonempty strings up to eight bits, plus a repeat and a flipped-bit control. All 7,190 sample checks passed across 513 messages. A final 5,000-tick silence halted the receiver with the pins released. This example demonstrates parity and variable framing. General arithmetic and arbitrary checksums remain open.

## Where I would trust a reading

I started each three-request episode from reset. I used 100 draws per profile with the same seed, random cut positions 1–15, 1–19 ns offsets, half-period jitter of ±10 ns and gap jitter of ±5 ns. Each draw uses the same timing throughout its episode. These are synthetic operating assumptions. I have no field distribution.

| Half-period and gap | Clean episodes | Approximate 95% Wilson interval |
|---|---:|---:|
| 500 ns and 1,000 ns | 100/100 | 96.3–100% |
| 200 ns and 40 ns | 64/100 | 54.2–72.7% |
| 160 ns and 40 ns | 0/100 | 0–3.7% |

The [original stream](../v52/schedule.py) used half-periods of at least 200 ns for clocked transfers. The middle profile crosses that limit. I would start a board test at 500 ns. These intervals describe sampling uncertainty for the specified random draws only. [Generator](profiles.py) · [Results](profiles.txt)

## Which experiment should I run next?

I let each simulated result choose the next speed. A pass led me to a shorter half-period. A failure led me to a longer one. At each of three gaps (5, 40 and 520 ns) I tried 300, 180, 240 and 200 ns. I fixed the cut at eight reply bits and used a 1 ns offset. After 12 queries I checked the remaining 57 points. All classifications matched.

I also replayed the [207-cell map](../v52/results/boundary.csv). Each query buys the result of 30 trials. I classified unvisited cells at or above the shortest passing half-period I found as safe. Uniform and random search use five samples per gap. Random figures average 100 seeds. This is a retrospective comparison on a known grid.

| Search | ASIC queries / errors | PIO pair at 125 MHz queries / errors |
|---|---:|---:|
| Uniform | 45 / 45 | 45 / 18 |
| Random | 45 / 24.66 | 45 / 16.08 |
| Binary | 36 / 0 | 45 / 0 |

Then I deliberately made 420 ns fail at every gap. Binary search called all nine failures safe. A single island of failures breaks the assumption that a slower clock always helps. I would use search to prioritise measurements and verify every point before recommending a range. [Code](study.py) · [Results](search.txt)

## What the silicon evidence covers

I rechecked the six overall setup and hold values in the [routed reports](../../docs/verification/d317613/metrics.csv). The smallest setup margin was 3.455 ns and the smallest hold margin was 0.107 ns. These describe internal timing. Using the 190 ns first-drive latency observed in successful V5.2 recovery trials, a 200 ns half-period leaves only 10 ns. An assumed additional 20 ns of aggregate delay and input setup would give a 10 ns shortfall. At 500 ns the same calculation leaves 290 ns. This is a sensitivity calculation. The board delay and minimum reliable deselection pulse remain unmeasured.

I also ran a [bounded Yosys check](prove.py). With AUTO and guarding held on and select high at the first observation, output enable stays low for all five model observations. Replacing the last grant stage with the preceding stage produced a counterexample. This uses the existing async2sync abstraction. It does not model metastability or prove eventual recovery.

## Where the PIO models disagree

I used [Nathan Young's RP2040 PIO emulator](https://pypi.org/project/rp2040-pio-emulator/0.88.0/) as a second implementation. I ran the same assembled polling and helper programs separately on 48 input schedules each. I compared the program counter and output direction after every instruction cycle. Both matched through **232,824 machine cycles**.

I found **18 raw driven-value differences** at program counters 8 and 9, when the polling program turned the output on before its next OUT instruction. The Python model shares the pin value with the input source while the output is off. My C++ model retains the last value written. I tracked the last explicit OUT from the Python trace separately. With that convention the driven data also matched. I kept the raw difference counter in [the test](cross.py).

I tested the instruction engines after synchronisation, with two queued replies and simplified pin inputs. This does not validate physical output behaviour, combined direction arbitration, the full 10,000-request benchmark or an optimal PIO implementation. I'd probe the first driven bit on a real Pico before relying on that convention.

## Repeat the checks

Use Python 3.12, Icarus, Yosys and a C++17 compiler. Install the packages in a virtual environment. The [workflow](../../.github/workflows/submission53.yaml) also checks the frozen paths.

```sh
python -m pip install adafruit-circuitpython-pioasm==1.3.8 rp2040-pio-emulator==0.88.0
cd bench/v53
python lab.py
python prove.py
python cross.py
python study.py
python profiles.py
```
