"""Reject stale results and check the saved traces against event-level verdicts."""

import gzip
from pathlib import Path
import sys
from audit import read

ROOT = Path(__file__).resolve().parent


def check(folder):
    for name in ["cases", "pins", "active", "policies", "queries", "summary"]:
        expected = ROOT / "results" / (name + ".csv")
        observed = (folder / expected.name).read_bytes()
        compressed = Path(str(expected) + ".gz")
        archive = (
            gzip.decompress(compressed.read_bytes())
            if compressed.exists()
            else expected.read_bytes()
        )
        assert archive.replace(b"\r\n", b"\n") == observed.replace(b"\r\n", b"\n"), name
    archive = (ROOT / "results/protocols.csv").read_text()
    assert (folder / "protocols.csv").read_text() == archive
    rows, changes = read(folder)
    for i, steps in changes.items():
        r = rows[i]
        start = r["select"]
        half = (16 if i < 180 else r["half"]) * 16
        end = start + 8 * 2 * half
        # Reconstruct the entire command window from saved changes,
        # including intervals with no transition during the command.
        for col, key in enumerate(["v2", "v3", "pio", "dual", "gate"], 2):
            first = next(
                (
                    max(a[0], start)
                    for a, b in zip(steps, steps[1:])
                    if a[0] < end and b[0] > start and a[col] != 2
                ),
                -1,
            )
            assert first == r[key + "_first"] and (first == -1) == r[key + "_quiet"], (
                i,
                key,
            )
            word = all(
                next(
                    s[col] for s in reversed(steps) if s[0] < end + (1 + 2 * bit) * half
                )
                == (r["word"] >> (15 - bit)) & 1
                for bit in range(16)
            )
            assert word == r[key + "_word"], (i, key, word)
    print(
        f"PASS seven data files and {len(changes)} saved traces, five output rules per trace"
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
