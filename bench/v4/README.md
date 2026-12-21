# How quickly can I find the first clean reply?

[Back to the story](../../README.md) · [Run the interactive replay](results/viewer.html) · [Results](results/summary.csv) · [Search policies](results/policies.csv) · [Layout](results/floorplan.png)

**To reproduce V4 from the current main branch**, use a separate checkout of [the frozen tag](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v4-frozen-3d2522c). The V4 script checks the hardware against the V3 layout. On V5 use [the matched comparison](../v5/README.md#reproduce-the-study).

## What I changed

I froze [V3 at 6604b2b](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v3-frozen-6604b2b) before starting. The physical source is still [80a4909](../../docs/verification/80a4909/commit_id.json). I compare the RTL and physical configuration with that revision before running the tests. V4 is the experiment software, new programs, test fixtures and evidence in this branch. A board would need an external controller to apply the stimuli. All results below are simulations.

## The contract I tested

I sent the command `0x25` twice over a mode-0 SPI fixture. The first reply ended abruptly. I never restarted the responder from the host between requests. A clean exchange had to meet three conditions.

1. I received every expected bit up to the interruption.
2. The responder left its output disabled for the entire next eight-bit command.
3. All 16 bits of the next response were driven and correct. A floating line cannot pass as a zero.

The quiet interval is a rule of **this fixture**. Other SPI peripherals can legitimately drive MISO while receiving a command. Early drive here is a protocol violation. I did not measure electrical contention. These programs count command edges and send a configured response. They do not parse arbitrary SPI commands.

### Correcting the old check

I found that the previous PIO check used eight half-periods. An eight-bit command takes sixteen. I changed [the checker](../v3/compare.py) to follow the command markers in the input, then tested it with artificial output at the first, middle and last command ticks. It rejects all three and permits drive after the command. The [published 180 rows](../v3/three_way.csv) were unchanged. I retained this control, including the old first-frame clock schedule, as the first 180 rows of the new file.

### Defining the sweep

| Independent factor | Settings |
|---|---|
| Last reply bit sampled before interruption | 1 through 15 |
| Clock level while stopped | Low or high |
| Serial half-period on both frames | 10, 12, 14, 16 or 18 system clocks |
| Deselection phase | 1, 3, 5, 7, 9, 11, 13 or 15 sixteenths of a clock |
| Gap, ns | 5, 12.5, 20, 30, 40, 60, 80, 120, 160 or 520 |
| Reply | `5565`, `0000`, `FFFF` or `A55A` in hex |

This gives 48,000 cases for each implementation. I used 50 MHz on both sides. The experiment clock rises at phase 8/16. The wire goes high seven clocks plus the phase offset after the cut. I shifted the return to account for the gap. No stimulus edge coincides with a rising system clock. The first command starts at tick nine. All-zero and all-one words help distinguish a correct bit pattern from a clean handover.

The controller controls serial speed and gap. Successful devices on an identical schedule finish together. In the [summary](results/summary.csv) I give nearest-rank completion times only for the clean subset, from deselection to the last sample. For example, the V3 median was 13.22 µs and the 99th percentile was 17.44 µs. Different subsets can have different medians. The gap counts are more useful than ranking those medians.

![Clean recovery by gap and V3 phase](results/recovery.png)

### What surprised me

V3 got the next word right in 45,300 trials. **2,700 of those replies had a dirty handover.** This was the failure I had highlighted on PIO. I found it in my own design by shortening the gap again.

A raw high on select closes the gate on the output immediately in the RTL. The program recognises a cancelled transfer through a synchronised input. When a short high pulse falls between clocks, the gate can close without the program ever seeing the cancellation. Three low samples later the old output can come back. At 5 ns V3 passed 1,200 of 4,800 cases. At 12.5 ns it passed 3,000. At 20 ns and above it passed every tested case. A digital sweep cannot quantify pad delays, metastability or minimum asynchronous clear pulse width.

### How I challenged the comparison

- **V2** uses [39bdc82](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/39bdc82) with matching program constants. Its intentional stop on a sampled interruption needs a host restart. If V2 misses a pulse it can still emit the expected data by coincidence.
- **V3** uses the [frozen responder](../../tools/resilience.py) and witness, with two program constants selected for each reply. I set the periodic fault counter to 255 to isolate interruption effects.
- **PIO** runs [23 instructions](../v3/poll.pio) at divider one with a two-clock input delay and two preloaded, bit-reversed words.
- **PIO + helper** adds [three instructions](helper.pio) on SM1. It watches select and clears output direction. It wins simultaneous direction writes, following [RP2040 section 3.2.5](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf). It cannot rewind SM0. Across the sweep it improved clean recovery by 3,584 cases but returned fewer correct words. I would use the extra state machine if clean ownership were the priority.
- **PIO + gate** is a separate idealised control. It masks output when deselected and immediately reopens it on selection. It left the clean count unchanged. It has no memory of the interruption. I did not build this gate or exhaust all possible PIO architectures.

The original poll program was tuned on the 180 controls. I also report the **28,800 cases with half-periods of at least 14 clocks** because every responder passed every prefix there. V3 passed 25,560, PIO passed 8,448 and the helper passed 11,136. At 160 and 520 ns in this subset, the three all recovered cleanly. This is a program comparison under one test contract. Other programs, DMA or a different system clock could change the ranking.

### How I checked the fast simulator

I used Verilator on both revisions and a small [PIO instruction interpreter](campaign.cpp) scoped to the two assembled programs. It rejects unsupported instructions. I checked the 180 aligned controls against Icarus and the earlier emulator. For 17 controls and 160 phase cases I compared every sampled polling and helper output against [pioemu](../as5040/requirements.txt), modelling the two shared direction writes separately. I caught a mismatch on re-enabling the output. The emulator merges inputs while a pin floats, so I preserved the last OUT value separately across that interval. I also regenerated 160 fractional input schedules independently for [Icarus](phase.py) and checked the V3 output at clock and pin events. These cross-checks are subsets. They do not establish full RP2040 equivalence.

[Raw cases](results/cases.csv.gz) · [340 pin histories](results/pins.csv.gz) · [Test oracle](verify.py)

CSV times, gaps and phases use 1.25 ns units. Half-periods use system clocks. The first 180 cases use a 16-clock second half-period. Each trace encodes a released return wire as 2. Input bus bits 0, 1 and 2 carry select, clock and request. A first drive time of −1 means no drive during the next command. The viewer includes all the verdicts and only the saved waveforms.

## How I asked fewer questions

I fixed the bit, clock level, speed, phase and reply. That left ten gaps. If recovery improves monotonically with the gap, the answer is one of eleven possible positions, including “none pass”.

I began with equal weights. I picked the gap that split the weight as evenly as possible. A pass ruled out later boundaries. A failure ruled out earlier ones. Once I had one position left, I added one vote to it before the next experiment. I reset the weights between programs and kept a fixed traversal order.

[The live driver](active.py) sends one query at a time and sees only the chosen implementation’s pass bit. Each query starts a fresh two-frame trial. I opened the exhaustive labels after the last prediction. The full validation cost is extra, and each simulator call internally runs all responders. Query counts are neither elapsed time nor energy measurements.

| Search method | V3 queries | V3 boundaries exact | PIO exact | PIO + helper exact |
|---|---:|---:|---:|---:|
| All ten | 48,000 | 4,800 | 4,800 | 4,800 |
| Four random gaps | 19,200 | 1,910 | 2,500 | 2,557 |
| Four evenly spaced indices | 19,200 | 1,200 | 1,984 | 4,288 |
| First three gaps | 14,400 | 4,800 | 960 | 960 |
| Bisection | 14,400 | 4,800 | 4,800 | 4,800 |
| Weighted search | 9,614 | 4,800 | 4,800 | 4,800 |

Weighted search needed 11,751 queries for PIO and 10,434 for the helper. I varied the random baseline by line with seed 173 plus the line index. Fixed schedules report the earliest observed pass and conservatively treat earlier unobserved gaps as failures. Bisection and the fixed schedules use replay. I ran weighted search both ways.

![Queries and conditional time distribution](results/search.png)

**The assumption is the limitation.** If a later gap fails after an earlier one passed, one threshold cannot describe that line. The negative control inserts such a hole. A real test plan should include audits away from the boundary, then fall back to a sweep when ordering breaks. This study uses the same designed grid for development and validation. It gives no out-of-sample reliability guarantee.

[All live decisions](results/active.csv.gz) · [Selected bisections](results/queries.csv) · [Policies and mistakes](results/policies.csv)

## What I could program without changing the layout

I wanted a different job for the chip each time. These are bounded demonstrations with independent digital peers. The programs use the existing assembler. They are not full compliance suites.

| Program | A / B words | What I checked on the pins |
|---|---:|---|
| [DHT22](../../examples/v4/dht22.asm) | 17 / 0 | At 1 MHz the chip pulls low for 1.2 ms and reads 40 bits. Three zero widths, good and bad checksum pairs, and silence make seven tests. The host checks the sum. |
| [NEC](../../examples/v4/nec.asm) | 18 / 0 | At 200 kHz I read four bytes of a demodulated envelope, including inverse bytes, and distinguish the repeat pulse. Six full frames and one repeat. No optical carrier. |
| [1-Wire A](../../examples/v4/rom-0.asm) and [B](../../examples/v4/rom-1.asm) | 32 / 18 | At 2 MHz a single emulated device responds to reset and Read ROM 0x33. Two open-drain pins share one wire. A hands the remaining 32 bits to B. I tested 64, 70 and 90 µs slots, a wrong command at each width and the returned ROM CRC. |

The ROM program sends one fixed identity. On a wrong command the responder stays silent and the witness waits until host abort or its timeout. The fixture checks selected timing patterns, not arbitrary malformed resets. The first attempt sampled my own presence pulse as the first command bit. I learnt to wait until the synchronised input also showed release before starting another slot. I made the same correction when receiving the DHT22 response.

[Independent peer schedules](../../test/v4_protocol.py) · [Pin harness](../../test/v4_protocol.v) · [Wire histories](results/protocols.csv)

## What the layout taught me

![Register locations from routed V3 DEF](results/floorplan.png)

I matched named Q pins to standard-cell origins in the final DEF. The labels refer to net names. A control signal can cross engines and many gates have anonymous names, so I left unclassified cells grey. There are 1,664 program bits including the original engine and 1,280 event bits. The wide empty-looking regions contain filler cells which I intentionally hid.

![Cell and wire maps, readback path and length distribution](results/physical.png)

The routing heatmap sums horizontal and vertical segment lengths in 72 × 30 bins across metal layers. I reconstructed about 1,031,382 µm against 1,031,423 µm reported by the router. This is a wire-density proxy. I lack per-track capacity for a true congestion map. The fanout view averages internal pin count minus one over connected pins at each cell origin. The red lines include branches on the slowest setup data path, from the selection register to host readback. The slight wire-length discrepancy is why I use the original router figures for sign-off.

I tried three policies for 600 hypothetical same-cell storage swaps each. I scored the sum of half-perimeters of internal connection boxes using cell origins. I excluded the reported critical net endpoints. Random proposals found no improvement, local search saved 17.22 µm of the 984,703.44 µm proxy and a three-choice upper-confidence bandit saved 7.56 µm. This is a single seeded experiment on a placement proxy without route, slew or hold checks. I found no case for changing the physical layout.

[Placement trials](results/placement.csv) · [Extraction and rendering](silicon.py)

## What a larger program would cost

![Program sizes and the cost of different storage capacities](results/capacity.png)

I proved the two masked equality expressions equivalent for every binary input and reran the 304 resilience cases and 20 protocol tests on the alternative RTL. I mapped the two versions at four requested ABC delays. The original used 273,959 µm² against 274,062 µm² for the alternative. Both had 16 mapped combinational levels in this graph count. The targets produced identical results within each implementation. These figures measure synthesis only. They do not establish a clock above 50 MHz. I discarded the alternative.

I also synthesised eight standalone asynchronous-read banks and summed four banks for each of 16 candidate combinations. This lets me estimate the storage trade-off before changing an address format. The frontier compares area and raw capacity. An instruction bit and an event bit serve different purposes. I did not enlarge the chip, add a queue, claim power savings or route any scratch variant.

[Mapped candidates](results/mapping.csv) · [RAM estimates](results/banks.csv) · [Capacity options](results/capacity.csv) · [Physical sign-off](../../docs/physical-results.md#v3-recovery-and-capture) · [Proposed KiCad test fixture](fixture/README.md)

## Reproduce the study

Use a full clone of this branch on Linux, Python 3.11, Icarus, Verilator, a C++ toolchain and Yosys with ABC. The mapping experiment downloads a checksum-pinned IHP Liberty file. From the repository root I run the following in a fresh environment.

```sh
python3 -m pip install -r bench/as5040/requirements.txt numpy matplotlib
sh bench/v4/review.sh /tmp/asic-v4-review
```

The script expects a fresh output directory. It runs the lane proofs, three protocol tests, both RTL revisions, PIO models, search, saved-data checks and scratch mappings, then rebuilds the viewer. For the historical tests use `sh examples/review.sh`. The [GitHub workflow](../../.github/workflows/test.yaml) also downloads the archived V3 gate model, checks its checksum, runs the 20 new cases and runs KiCad DRC. No physical instrument is required.

I saved [the final DEF](layout/tt_um_rohen_engine.def.gz) and [the slow-corner path report](layout/max.rpt.gz) in this branch so the maps can be rebuilt even after the archive expires. To check my extraction, download the [V3 GDS logs](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49862798360) while the Actions archive is available. The extractor accepts the original ZIP. The renderer checks the DEF and slow-corner path report by hash.

```sh
python3 bench/v4/layout_inputs.py GDS_logs.zip /tmp/layout
python3 bench/v4/silicon.py /tmp/layout /tmp/figures
```

[Research and protocol references](../../docs/sources.md) · [V3 comparison details](../v3/README.md)
