"""Recreate timed SPI transfers from parameters only, independent of V5 output."""
from pathlib import Path
import sys
import tempfile

from pin_sim import simulate
from resilience import Scenario, host_bytes


def images():
    for word in (0x5565, 0, 0xFFFF, 0xA55A):
        a, b = Scenario(every=255, post=2).images()
        assert a[9] == 0x405565 and a[21] == 0x188000
        a[9] = 0x400000 | word
        a[21] = 0x180000 | ((word & 1) << 15)
        yield word, host_bytes(a, b)


def cases():
    # Cover all widths and both stopped clocks, rotating through the cut
    # positions and speeds rather than selecting examples from pass counts.
    for period, gaps, phases in [
        (1250, (4, 10, 16, 24, 32, 48, 64, 96, 128, 416), (1, 11)),
        (125, (8, 16, 24, 32, 40, 56, 64, 80, 96, 100, 104, 120, 136, 152, 158, 160,
               162, 240, 320, 1280), (79, 81)),
    ]:
        for gap in gaps:
            for phase in phases:
                for stop in (0, 2):
                    for word, image in images():
                        yield gap * period, phase * period, stop, word, image, period == 125


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with (work / "edges.txt").open("w") as f:
            for i, (gap, phase, stop, word, image, change) in enumerate(cases()):
                half = 10 + 2 * (i % 5)
                final = 28 - half if change else half
                print(len(image), image.hex(" "), gap, phase, stop, word, i % 15 + 1,
                      half, final, file=f)
        log = simulate("v5_edges", work, [Path(p).resolve() for p in sys.argv[1:]])
    assert "PASS 480 independent SPI" in log, log[-1000:]
    print("PASS 480 independent SPI transfers including 160 original and 320 extended cuts")
