"""Record a SENT waveform, reprogram the same DUT and replay it through its pins."""
import argparse
import csv
from itertools import accumulate
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble
import sent


class Trial(NamedTuple):
    status: int
    data: int
    stretch: int = 0  # one-based pulse to lengthen by a tick, zero for clean
    error: str = ""


# Exercise every hexadecimal value in each data position, plus a nonuniform
# example. The single fault is always in frame one. Frame two must recover.
TRIALS = [Trial(0, 0x12345)] + [Trial(n, n * 0x11111) for n in range(16)] + [
    Trial(0, 0x12345, 3, "CRC mismatch"),
    Trial(0, 0x12345, 2),  # status is outside the checksum
    Trial(0, 0x12345, 1, "invalid sync interval"),
    Trial(0, 0xFFFFF, 3, "invalid nibble interval"),
]


def reference(trial):
    # Independent nibble recurrence from Microchip DS70005145B, example 4-1.
    # The generator and decoder instead perform bitwise polynomial division.
    advance = (0, 13, 7, 10, 14, 3, 9, 4, 1, 12, 6, 11, 15, 2, 8, 5)
    digits = [int(char, 16) for char in f"{trial.data:05x}"]
    crc = 5
    for digit in digits:
        crc = advance[crc] ^ digit
    crc = advance[crc]
    lengths = [56] + [12 + n for n in [trial.status, *digits, crc]]
    frame = "".join("00000" + "1" * (length - 5) for length in lengths)
    # The next sync provides the closing edge and time for the final read.
    trace = frame * 2 + frame[:10]
    edges = list(accumulate(lengths * 2, initial=0))
    return crc, trace, edges


def write_trials(path):
    rx = assemble(sent.receive())
    with path.open("w", encoding="ascii") as output:
        for index, trial in enumerate(TRIALS):
            tx = assemble(sent.transmit(trial.data, trial.status))
            assert len(tx) == len(rx) == 16
            _, trace, edges = reference(trial)
            stretch = edges[trial.stretch] if trial.stretch else -1
            print(index, len(trace), stretch, tx.hex(" "), rx.hex(" "), file=output)


def check_trial(trial, trace, stamps):
    crc, expected, edges = reference(trial)
    assert trace == expected, trial
    if trial.stretch:
        edges = [t + int(i >= trial.stretch) for i, t in enumerate(edges)]
    # Two synchronization clocks per falling edge. Check each observation,
    # including the wrap, before handing the byte stream to the host decoder.
    assert stamps == [(t + 2) % 256 for t in edges], (trial, stamps)
    assert any(b < a for a, b in zip(stamps, stamps[1:]))
    assert sent.decode(stamps[8:]) == (trial.status, trial.data, crc)
    try:
        first = sent.decode(stamps[:9])
    except ValueError as error:
        assert str(error) == trial.error, (trial, error)
    else:
        assert not trial.error, trial
        assert first == (trial.status + int(trial.stretch == 2), trial.data, crc)
    if trial == TRIALS[0]:
        assert stamps[:9] == [2, 58, 70, 83, 97, 112, 128, 145, 168]
        print("Observed timestamps", *stamps[:9])
        print(f"Host decoded status={first.status:X} payload=0x{first.payload:05X} crc={first.crc:X}")
    if trial.stretch:
        result = trial.error or "status changed, CRC still valid"
        print(f"Pulse {trial.stretch} extended by 1 tick -> {result}. Next frame OK.")


def check_log(log, csv_path):
    observed = {}
    for line in log.splitlines():
        if line.startswith(("TX ", "RX ", "STOP ")):
            kind, index, *values = line.split()
            key = kind, int(index)
            assert key not in observed, key
            observed[key] = values
    rows = []
    for i, trial in enumerate(TRIALS):
        trace, = observed["TX", i]
        stamps = list(map(int, observed["RX", i]))
        assert observed["STOP", i] == []
        check_trial(trial, trace, stamps)
        rows.append((f"0x{trial.data:05X}", trial.status, trial.stretch,
                     trial.error or ("status changed" if trial.stretch else "ok"), *stamps))
    if csv_path:
        with csv_path.open("w", encoding="ascii", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["payload", "status", "extended_pulse", "first_frame",
                             *(f"stamp{i}" for i in range(17))])
            writer.writerows(rows)
    print(f"PASS {len(TRIALS)} two-frame replays, timestamp wraps and disconnects")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    parser.add_argument("--csv", type=Path, help="write all captured stamps")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        write_trials(work / "sent.txt")
        sources = args.sources or [ROOT / "src/project.v"]
        subprocess.run(["iverilog", "-g2012", "-DFUNCTIONAL", "-DSIM", "-s", "sent_replay",
                        "-o", work / "sim", *sources, ROOT / "test/sent_replay.v"], check=True)
        result = subprocess.run(["vvp", "sim"], cwd=work, text=True, stdout=subprocess.PIPE,
                                timeout=120)
        if result.returncode:
            sys.exit(result.stdout[-1000:])
        check_log(result.stdout, args.csv)
