"""Build pin stimuli independently of campaign.cpp. Replay sampled and unsampled cuts."""

from pathlib import Path
import sys
import tempfile
from audit import read
from inputs import HERE, images

sys.path.insert(0, str(HERE.parents[1] / "test"))
from pin_sim import simulate


def schedule(row):
    bus = {0: 33}
    t = 9 * 16
    for part in range(2):
        for bit in range(8 + row["bit"] if not part else 24):
            value = 4 if bit < 8 and (0x25 & (128 >> bit)) else 0
            bus[t] = value
            t += row["half"] * 16
            bus[t] = value | 2
            t += row["half"] * 16
        if not part:
            bus[t] = 2 * row["stop"]
            t += 112 + row["phase"]
            assert t == row["release"]
            bus[t] = 33 + 2 * row["stop"]
            t += row["gap"]
    bus[t] = 33
    return bus


def run(folder, sources):
    rows, traces = read(folder)
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        with (Path(tmp) / "phase.txt").open("w") as f:
            for i, changes in traces.items():
                if i < 180:
                    continue
                row = rows[i]
                bus = schedule(row)
                state = {e[0]: e[3] for e in changes}
                times = sorted(set(bus) | set(state) | set(range(0, row["end"], 8)))
                image = list(images(row["word"]))[1]
                print(i, len(image), len(times), *image, file=f)
                for t in times:
                    if t in bus:
                        levels = bus[t]
                    if t in state:
                        pin = state[t]
                    print(t, levels, pin, file=f)
                count += 1
        simulate("v4_phase", Path(tmp), sources)
    assert count == 160
    print("PASS 160 independent Icarus phase replays including old-word exposure")


if __name__ == "__main__":
    run(Path(sys.argv[1]), [Path(arg).resolve() for arg in sys.argv[2:]])
