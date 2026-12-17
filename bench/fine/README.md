# How far could I push the timing?

I wanted to try the approach in CERN's [two-channel pulse delay module](https://ohwr.org/projects/fmc-del-1ns-2cha/). A 50 MHz clock gives me a 20,000 ps period. Changing a simulation timescale cannot give me a 10 ps measurement. I can use that clock to **program** a finer external delay and choose which edge to send.

I studied the [original controller](https://gitlab.com/api/v4/projects/ohwr%2Fproject%2Ffmc-del-1ns-2cha/repository/files/hdl%2Fffpg%2Frtl%2FDelayController.vhd/raw?ref=ceb0dd43509b619c706e1ed178c9e04c21bd982c) and [top-level core](https://gitlab.com/api/v4/projects/ohwr%2Fproject%2Ffmc-del-1ns-2cha/repository/files/hdl%2Fffpg%2Frtl%2FFfpgCore.vhd/raw?ref=ceb0dd43509b619c706e1ed178c9e04c21bd982c). Four MC100EP195 paths receive a shared ten-bit code and individual latch controls for the leading and trailing edges of two channels. That is the part I attempted to reproduce. I left out the carrier, clock synthesizer, trigger conditioning, analogue output chain and original bus infrastructure.

## My interface

I used ordinary V3 programs and a separate bench wiring mode. I would disconnect the SPI fixture before switching. No new pins or analogue macros are in the GDS.

| V3 outputs | External function |
|---|---|
| B0, B2, B3 | Serial data, shift clock and storage clock for two cascaded 8-bit shift/storage registers |
| A0, A1 | Set and reset strobes for channel 1, through paths 0 and 1 |
| A2, A3 | Set and reset strobes for channel 2, through paths 2 and 3 |

I send each 16-bit word most significant bit first. Q0 is the last bit shifted in, Q0–9 are D0–9, Q10–13 select the four active-low latch windows, Q14–15 are zero. Each update uses three transfers. First I set the bus with every latch closed. Then I open only the selected path. Finally I close it without changing the data. The 12 parameter streams run sequentially. After each stream I wait for idle, leave dual mode with `4F`, send idle and start the next stream. The final stream runs A. The example uses 20 ns set and reset strobes whose leading edges are 80 ns apart.

This is a logical interface. On a board I would hold the output stage disabled until all four paths have been programmed, bias released clocks and strobes low, and use suitable translators, matched routes, differential termination and a separate supply. The [onsemi data sheet](https://www.onsemi.com/download/data-sheet/pdf/mc100ep195-d.pdf) distinguishes the selectable data input standard from the ECL latch and signal inputs. Neither level conversion nor the downstream set/reset combiner has been physically validated.

[Original references and versions](../../docs/sources.md#cern-and-the-open-hardware-repository) · [All 64 latch comparisons](reference.csv) · [Routed output](../../docs/verification/80a4909/fine.txt)

## Three different checks

| Check | What I established |
|---|---|
| Four-path programming | I simulated the upstream VHDL at 125 MHz using GHDL and the V3 serial program at 50 MHz using Icarus. Across 16 vectors the 64 selected latch/data words agreed. This compares values and destination order, not serial and parallel bus timing. |
| Fine edge model | I modelled a common illustrative 2,200 ps offset plus 10 ps per code. Codes 0 and 1 produced a 10 ps relative step by construction. Codes 0 and 1023 span 10,230 ps. The simulation checks code transport, polarity and edge arithmetic. |
| Calibration | I wrote a lookup for all 1,024 codes on each path. It uses repeated samples and searches the measured table without assuming monotonicity. I tested it with synthetic gain error, offsets, ripple and noise. These results are a software check only. |

I calculate the programmed width as coarse spacing plus end-path delay minus start-path delay. For example, start code 1023 and end code 0 turn the nominal 80 ns interval into 69.77 ns in the model. This does not establish the physical pulse width. A single path cannot cover an entire 20 ns period in 10 ps steps.

## Reproduction

From the repository root, with Python and Icarus Verilog, run

```sh
python -B tools/fine_delay.py 0 0 1 0 --width 4
python -B test/v2_fine.py
python -B bench/fine/calibrate.py --demo
```

The independent check requires GHDL with VHDL-2008. [The script](check_reference.py) downloads three upstream files from the pinned commit, verifies their hashes and compiles them in a temporary directory. To run offline pass a directory containing those files. I have not incorporated the upstream HDL into the tapeout.

```sh
python -B bench/fine/check_reference.py
```

For a real calibration capture `path,code,delay_ps` for each path 0–3 and code 0–1023 at least three times against a common reference. I would measure instrument skew with a split edge, swap cables, then repeat across temperature and supply. The tool chooses nearest measured delays for the four paths. It does not correct drift between calibration and use.

```sh
python -B bench/fine/calibrate.py --csv capture.csv --target 4500 4700 5100 5200
```

**The missing evidence is physical.** I need the delay devices, interface board and timing instrumentation to check jitter, actual step size, missing codes, cross-channel skew and drift. The ASIC's timestamp remains one 20 ns tick at 50 MHz. I make no claim of picosecond on-chip resolution or measured 10 ps accuracy.
