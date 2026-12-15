"""Sweep independently timed SENT frames against one unchanged receiver program."""
import argparse
import csv
from itertools import product
from pathlib import Path
import tempfile

from pin_sim import simulate
from sent_replay import Trial, reference

from assemble import assemble
import sent

# Include both extremes, nonintegral clock ratios and phases between clock edges.
TICKS_NS = range(3200, 4801, 100)
PHASES_NS = (5, 165, 325, 485)
CASES = list(product(TICKS_NS, PHASES_NS, range(16)))


def stimulus(value):
    # Every data position sweeps all 16 values. Rotating the digits makes
    # a bit-order or nibble-order error visible, even within a single trial.
    digits = [(value + offset) % 16 for offset in (1, 2, 3, 4, 5)]
    trial = Trial(value, int("".join(f"{n:X}" for n in digits), 16))
    crc, _, edges = reference(trial)
    return (trial.status, trial.data, crc), edges[:9]


def write_cases(path):
    image = assemble(sent.receive(calibrated=True))
    assert len(image) == 16
    with path.open("w", encoding="ascii") as output:
        print(image.hex(" "), file=output)
        for i, (tick, phase, value) in enumerate(CASES):
            _, edges = stimulus(value)
            widths = [b - a for a, b in zip(edges, edges[1:])]
            print(i, tick, phase, *widths, file=output)


def check_results(log, csv_path):
    rows = []
    for line in log.splitlines():
        if not line.startswith("CASE "):
            continue
        i, *stamps = map(int, line.split()[1:])
        assert i == len(rows), line
        tick, phase, value = CASES[i]
        frame, edges = stimulus(value)
        # First execution edge is 320 ns after the falling clock at which
        # stimulus starts. Predict each sample independently of the decoder.
        expected = [((320 + phase + t * tick) // 640 + 2) % 256 for t in edges]
        assert stamps == expected, (i, stamps, expected)
        result = sent.decode(stamps, calibrated=True)
        assert result == frame, (i, result, frame)
        rows.append((tick, phase, value, f"0x{result.payload:05X}", result.crc, *stamps))
    assert len(rows) == len(CASES)
    if csv_path:
        with csv_path.open("w", encoding="ascii", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["tick_ns", "phase_ns", "status", "payload", "crc",
                             *(f"stamp{i}" for i in range(9))])
            writer.writerows(rows)
    print(f"PASS {len(rows)} calibrated frames, {9*len(rows)} timestamps, "
          "3.2 to 4.8 us per tick, four phases, 16 payloads per phase")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    parser.add_argument("--csv", type=Path, help="save the checked frames")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        write_cases(work / "clock.txt")
        check_results(simulate("sent_clock", work, args.sources), args.csv)
