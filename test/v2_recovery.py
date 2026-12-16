"""Exercise one fault per run and check the external controller's reaction."""
import sys
import tempfile
from pathlib import Path

from pin_sim import simulate
from recovery import programs, host_bytes

CASES = [(2, 8), (4, 26), (10, 100), (53, 400), (100, 26), (255, 4095), (5, -1)]


def run(sources=()):
    cases = [(100, 26), (5, -1)] if sources else CASES
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        with (work / "cases.txt").open("w") as stream:
            for n, gap in cases:
                image = host_bytes(*programs(n, guarded=False))
                print(n, gap, len(image), image.hex(" "), file=stream)
        log = simulate("v2_recovery", work, list(map(Path, sources)))
    assert "PASS cancellation and abort" in log
    results = [tuple(map(int, line.split()[1:])) for line in log.splitlines()
               if line.startswith("RESULT ")]
    assert [(n, gap) for n, gap, *_ in results] == cases
    for n, gap, pulse, retry in results:
        assert pulse == 8 + (n - 1) * 1226 + 1150
        assert retry == (-1 if gap < 0 else gap + 50)
    return results


if __name__ == "__main__":
    for result in run(sys.argv[1:]):
        print("PASS N, idle clocks, pulse tick, clocks to retry", *result)
