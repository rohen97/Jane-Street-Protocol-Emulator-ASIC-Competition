"""Previously unused protocol programmes. Generate wire timings independently of RTL."""

import sys
import csv
import os
import tempfile
from pathlib import Path
from pin_sim import ROOT, simulate
from assemble_v2 import assemble, host_bytes


def bits(x):
    return [(x >> i) & 1 for i in range(8)]


def reverse(x):
    return int(f"{x:08b}"[::-1], 2)


def crc(data):
    r = 0
    for value in data:
        for bit in bits(value):
            r = (r >> 1) ^ (0x8C if (r ^ bit) & 1 else 0)
    return r


def cases():
    for width in [26, 27, 28]:
        for bad in (0, 1):
            body = [2, 35, 0, 214]
            payload = body + [(sum(body) & 255) ^ bad]
            # The peer starts after a released 30 us response gap.
            wave = [(0, 1232), (1, 80), (0, 80)]
            for x in payload:
                for b in reversed(bits(x)):
                    wave.extend([(1, 50), (0, 70 if b else width)])
            yield "dht22", 500, wave + [(1, 50), (0, 200)], payload, bad
    yield "dht22", 500, [(0, 1600)], [], True
    for addr, code in [(0, 0x45), (0x80, 0x13), (0xFF, 0xAA)]:
        for bad in (0, 1):
            payload = [addr, addr ^ 255, code, code ^ 255 ^ bad]
            wave = [(0, 20), (1, 1800), (0, 900)]
            for x in payload:
                for b in bits(x):
                    wave.extend([(1, 112), (0, 338 if b else 113)])
            yield "nec", 2500, wave + [(1, 112), (0, 500)], payload, bad
    yield "nec", 2500, [(0, 20), (1, 1800), (0, 450), (1, 112), (0, 500)], [], False
    for slot in (64, 70, 90):
        for command in (0x33, 0x32):
            wave = [(0, 16), (1, 960), (0, 960)]
            for b in bits(command):
                low = 12 if b else 120
                wave.extend([(1, low), (0, 2 * slot - low)])
            start = sum(t for _, t in wave)
            wave.extend([(1, 6), (0, slot * 2 - 6)] * 64)
            yield "rom", 250, wave + [(0, 100)], [start, slot], command != 0x33


def image(name):
    def read(stem):
        return assemble((ROOT / "examples/v4" / f"{stem}.asm").read_text())

    return (read("rom-0"), read("rom-1")) if name == "rom" else (read(name), [])


def check(case, block, idx, recordings):
    name, _, _, target, bad = case
    drives = {}
    events = []
    for line in block.splitlines():
        if line.startswith("DRIVE "):
            _, t, lane = line.split()
            drives[int(t)] = int(lane)
        if line.startswith("EVENT "):
            events.append(tuple(map(int, line.split()[1:])))
    # Each row is the input and observed pin direction after a clock.
    previous = None
    tick = 0
    for low, duration in case[2]:
        for _ in range(duration):
            current = (low, drives.get(tick, 0))
            if current != previous:
                recordings.append((idx, name, case[1] * 2, int(bad), tick, *current))
                previous = current
            tick += 1
    recordings.append((idx, name, case[1] * 2, int(bad), tick, *previous))
    if name == "dht22":
        assert len(drives) == 1200 and set(drives.values()) == {1}
        assert min(drives) == 0 and max(drives) == 1199
        if not target:
            assert events == [(0, 254, 0)]
            return
        assert events == [(0, 0xD0, x) for x in target]
        assert bool((sum(target[:-1]) & 255) != target[-1]) == bad
    elif name == "nec":
        assert not drives
        if not target:
            assert [tag for _, tag, _ in events] == [10]
            return
        assert events == [(0, 11, reverse(x)) for x in target]
        assert bool(target[2] ^ target[3] ^ 255) == bad
    else:
        start, slot = target
        presence = [t for t in drives if t < start]
        assert len(presence) == 240 and 30 <= min(presence) - 976 <= 120
        if bad:
            assert len(drives) == 240 and events == [(0, 238, 0xCC ^ 0x80)]
            return
        assert [e[:2] for e in events] == [(0, 170), (1, 187)]
        data = []
        for i in range(64):
            t = start + 2 * i * slot
            # Controller samples at 12 us and tests release near slot end.
            assert drives.get(t + 24, 0) in (0, 1 if i < 32 else 16)
            data.append(int(t + 24 not in drives))
            assert t + 2 * slot - 2 not in drives
        rom = bytes(sum(data[j + k] << k for k in range(8)) for j in range(0, 64, 8))
        assert rom.hex() == "280a319276110557" and crc(rom) == 0, rom.hex()
        assert "BUSY 0" in block


def main():
    suite = list(cases())
    with tempfile.TemporaryDirectory() as d:
        with (Path(d) / "inputs.txt").open("w") as f:
            for i, (name, rate, wave, *_) in enumerate(suite):
                program = host_bytes(*image(name))
                print(i, rate, len(program), program.hex(" "), len(wave), file=f)
                for item in wave:
                    print(*item, file=f)
        logs = simulate("v4_protocol", Path(d), list(map(Path, sys.argv[1:]))).split(
            "RUN "
        )[1:]
    assert len(logs) == len(suite) == 20
    fails = []
    recordings = []
    for i, (case, log) in enumerate(zip(suite, logs)):
        try:
            check(case, log, i, recordings)
        except AssertionError:
            print(i, case[0], log[:70], log[-220:])
            import traceback

            traceback.print_exc()
            fails.append(i)
    assert not fails, fails
    if dest := os.environ.get("V4_PROTOCOL_CSV"):
        with open(dest, "w", newline="") as stream:
            w = csv.writer(stream, lineterminator="\n")
            w.writerow("case protocol clock_ns bad tick peer_low oe".split())
            w.writerows(recordings)
    for name in ["dht22", "nec", "rom"]:
        print(
            "PASS",
            name,
            sum(c[0] == name for c in suite),
            "cases, A/B words",
            *map(len, image(name)),
        )


if __name__ == "__main__":
    main()
