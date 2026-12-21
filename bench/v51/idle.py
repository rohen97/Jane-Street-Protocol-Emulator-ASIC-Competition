"""Sample the same physical controller schedule on two PIO clocks."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v4"))
from audit import pins


def trial(period, gap, cut):
    events = []
    samples = []
    t = 200
    for attempt in range(2):
        start = t
        for bit in range(24 if attempt else 8 + cut):
            x = 4 * int(bit < 8 and bool(37 & (128 >> bit)))
            events.append((t, x))
            t += 320
            if attempt and bit >= 8:
                samples.append(t)
            events.append((t, x | 2))
            t += 320
        if cut < 16 and not attempt:
            events.append((t, 0))
            t += 140
        events.append((t, 1))
        t += gap
    bus = []
    i = 0
    state = 1
    for ns in range(period // 2, t, period):
        while i < len(events) and events[i][0] <= ns:
            state = events[i][1]
            i += 1
        bus.append(state)
    history = list(pins(bus, 0x5560))

    def index(ns):
        return (ns - 1 - period // 2) // period

    for lane in range(2):
        quiet = all(
            row[lane] == 2
            for row in history[index(start) : index(samples[0] - 320) + 1]
        )
        data = [history[index(ns)][lane] for ns in samples]
        yield int(quiet and data == list(map(int, f"{0x5560:016b}")))


if __name__ == "__main__":
    print("MHz,first_bits,gap_ns,poll,paired")
    for period in (20, 8):
        for cut, gaps in [(8, [5, 20, 40, 80, 160, 520]), (16, [520, 100000, 1000000])]:
            for gap in gaps:
                print(
                    1000 // period,
                    cut,
                    gap,
                    *trial(period, gap, cut),
                    sep=",",
                    flush=True,
                )
