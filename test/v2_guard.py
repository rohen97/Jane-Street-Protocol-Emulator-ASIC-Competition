"""Generate one external mode-0 waveform for both implementations."""
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile

from pin_sim import simulate
from recovery import programs, host_bytes


@dataclass
class Trace:
    name: str
    every: int
    pins: bytearray
    samples: list
    pulses: list
    releases: list
    retries: list
    abort: bool


def trace(name, half, every=3, cut=None, periods=1):
    stop_level = 0 if name.startswith("low") else 2
    pins = bytearray([1]*8)
    samples, pulses, releases, retries = [], [], [], []
    for frame in range(1, every*periods+2 if cut is None else 2):
        if frame > 1 and (frame-1) % every == 0:
            retries.append(len(pins))
        for bit in range(24):
            low = high = half
            if name == "2M":
                high = 13
            if not half:
                low = 12 + (17*bit + frame*7) % 47
                high = 11 + (13*bit + frame) % 31
                if bit == 14:
                    low += 500
                if bit == 20:
                    high += 210
            mosi = ((0x25 >> (7-bit)) & 1) << 2 if bit < 8 else 0
            if bit == 23 and frame % every == 0:
                pulses.append(len(pins))
            pins.extend([mosi]*low)
            if bit >= 8:
                word = 0x5560 ^ int(frame % every == 0)
                samples.append((len(pins), (word >> (23-bit)) & 1))
            pins.extend([mosi | 2]*high)
            if bit == cut:
                pins.extend([stop_level]*7)  # Freeze SCK before deselecting.
                break
        releases.append(len(pins))
        pins.extend([(1 | stop_level) if cut is not None else 1]*26)
    return Trace(name, every, pins, samples, pulses, releases, retries, cut is not None)


def cases(short=False):
    return [trace("500k", 50), trace("1M", 25, 100), trace("2M", 12),
            trace("mixed", 0, periods=2), trace("stopped", 25, cut=10), trace("low", 25, cut=12)] + (
            [] if short else [trace(f"{level}{i}", 12, cut=i) for level in ("low", "high")
                              for i in range(8, 23)])


def run(sources=()):
    tests = cases(bool(sources))
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        with (work/"guard.txt").open("w") as out:
            for case in tests:
                image = host_bytes(*programs(case.every, guarded=True))
                print(len(image), image.hex(" "), len(case.pins), int(case.abort), file=out)
                checks = bytearray(case.pins)
                for tick, bit in case.samples:
                    checks[tick] |= 8 | bit << 4
                for edge in case.pulses:
                    for tick in range(edge+8, edge+12):
                        checks[tick] |= 32
                for tick in case.releases:
                    checks[tick] |= 64
                print(checks.hex(" "), file=out)
                print(len(case.pulses), file=out)
                for edge, retry in zip(case.pulses, case.retries):
                    print(edge+7, retry+3, case.releases[case.releases.index(retry-26)+1]+3, file=out)
        log = simulate("v2_guard", work, list(map(Path, sources)))
        assert log.count("PASS guard") == len(tests), log
    return tests


if __name__ == "__main__":
    for case in run(sys.argv[1:]):
        print("PASS", case.name, len(case.samples), "sampled bits", len(case.releases), "releases")
