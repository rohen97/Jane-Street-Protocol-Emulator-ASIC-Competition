"""Replay the released SENT cases while the host stays idle for a whole frame."""
import argparse
import csv
from itertools import accumulate
from pathlib import Path
from tempfile import TemporaryDirectory

from pin_sim import ROOT, simulate
import sent


def cases(subset):
    with (ROOT / "docs/verification/e951ff3/sent_clock.csv").open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1088
    if subset:
        # Shorter gate regression. Keep both period limits and all phases.
        rows = [r for r in rows if int(r["tick_ns"]) in (3200, 4000, 4800) and r["status"] == "0"]
        assert len(rows) == 12
    return rows


def write_peer(rows, path):
    expected = []
    with path.open("w", encoding="ascii") as f:
        for i, row in enumerate(rows):
            tick, phase = int(row["tick_ns"]), int(row["phase_ns"])
            data = [int(c, 16) for c in row["payload"][2:]]
            widths = [56] + [12 + n for n in (int(row["status"]), *data, int(row["crc"]))]
            print(i, tick, phase, *widths, file=f)
            # Two synchronizer stages and one clock from WAIT to MARK. The
            # reference input starts at the falling edge plus a phase offset.
            stamps = [3 + (320 + phase + t*tick)//640 for t in accumulate(widths, initial=0)]
            assert [(t - 1) % 256 for t in stamps] == [int(row[f"stamp{k}"]) for k in range(9)]
            expected.append(stamps)
    return expected


def check_frames(rows, expected, log):
    observed = []
    for line in log.splitlines():
        if not line.startswith("STAMP "):
            continue
        i, *marks = map(int, line.split()[1:])
        assert i == len(observed) and marks == expected[i], line
        # Feed the measured edges to the original calibrated host decoder.
        # The extra clock from MARK cancels in every difference.
        result = sent.decode([t % 256 for t in marks], calibrated=True)
        row = rows[i]
        assert result == (int(row["status"]), int(row["payload"], 16), int(row["crc"])), line
        observed.append(marks)
    assert observed == expected
    print(f"PASS {len(rows)} complete SENT frames, {len(rows)*9} timestamps, no in-frame host commands")
    print("First frame, 16-bit timestamps", *observed[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subset", action="store_true", help="three periods x four phases")
    parser.add_argument("sources", nargs="*", type=Path, help="optional cell models and netlist")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        work = Path(folder)
        frames = cases(args.subset)
        predicted = write_peer(frames, work / "peer.txt")
        check_frames(frames, predicted, simulate("v2_buffered", work, args.sources))
