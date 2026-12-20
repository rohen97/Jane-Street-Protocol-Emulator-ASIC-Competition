"""Emit the exact assembled words for the two frozen designs and the two PIO SMs."""

from pathlib import Path
import sys

from adafruit_pioasm import Program

HERE = Path(__file__).resolve().parent

sys.path.insert(0, str(HERE.parents[1] / "tools"))
from resilience import Scenario, host_bytes  # noqa: E402
from recovery import programs  # noqa: E402

WORDS = [0x5565, 0x0000, 0xFFFF, 0xA55A]
POLL = Program((HERE.parent / "v3/poll.pio").read_text())
WATCH = Program((HERE / "helper.pio").read_text())


def images(word):
    for old in [True, False]:
        a, b = programs(255) if old else Scenario(every=255, post=2).images()
        load, last = (7, 19) if old else (9, 21)
        assert a[load] in (0x405560, 0x405565) and a[last] in (0x180000, 0x188000)
        a[load] = 0x400000 | word
        a[last] = 0x180000 | ((word & 1) << 15)
        yield host_bytes(a, b)


if __name__ == "__main__":
    assert len(POLL.assembled) + len(WATCH.assembled) <= 32
    for p in (POLL, WATCH):
        assert (
            p.pio_kwargs["wrap_target"] == 0
            and p.pio_kwargs["wrap"] == len(p.assembled) - 1
        )
        print(len(p.assembled), *p.assembled)
    for word in WORDS:
        print(word)
        for image in images(word):
            print(len(image), *image)
