"""Pin-only fault campaign, identical stimuli for RTL, gates and PIO."""
from dataclasses import dataclass, field
from pathlib import Path
import random
import sys
import tempfile

from pin_sim import simulate
from trace_v3 import decode, intervals
from resilience import Scenario, chronological, describe, host_bytes


@dataclass
class Trial:
    name: str
    config: Scenario
    runs: list = field(default_factory=list)
    selects: list = field(default_factory=list)
    releases: list = field(default_factory=list)
    samples: list = field(default_factory=list)
    expected: list = field(default_factory=list)
    events: list = field(default_factory=list)
    pulse: int = 0
    cut: int = -1
    t: int = 1
    gap: int = 26
    idle: bool = False

    def hold(self, pins, ticks):
        self.runs.append((pins, ticks))
        self.t += ticks

    def frame(self, *, cut=-1, stop=0, half=25, low=None, inject=False):
        self.selects.append(self.t)
        self.events.append((self.t+3, 0x10))
        word = 0x5560 if self.config.parity_fault else 0x5565
        for bit in range(24):
            width = low if bit == 23 and low else half
            mosi = ((0x25 >> (7-bit)) & 1) << 2 if bit < 8 else 0
            if bit == 23 and inject:
                self.pulse = self.t+8+self.config.skew
                self.events.append((self.pulse-1, 0xa1))
                # External master samples before the coincident system edge.
                word = (word & ~1) | int(self.pulse < self.t+width)
            self.hold(mosi | (16 if bit < 8 else 0), width)
            if bit >= 8:
                self.samples.append(self.t)
                self.expected.append((word >> (23-bit)) & 1)
            self.hold(mosi | 2 | (8 if bit >= 8 else 16), half)
            if bit == cut:
                self.hold(stop, 7)
                self.cut = bit
                break
        self.releases.append(self.t)
        self.events.append((self.t+(2 if cut >= 0 else 4), 0xfd if cut >= 0 else 0x11))
        self.hold(1 | stop | (32 if cut >= 8 else 0), self.gap if cut >= 0 or inject else 26)


def campaign():
    # All cut positions x both stopped levels x six gaps. Shift the cut
    # against the PIO polling loop by changing the half-period.
    for gap in (1, 2, 3, 4, 8, 26):
        for stop in (0, 2):
            for bit in range(8, 23):
                case = Trial(f"cut-{gap}-{stop}-{bit}", Scenario(every=255, post=2), gap=gap)
                case.hold(1, 8)
                case.frame(cut=bit, stop=stop, half=13+bit%4)
                case.frame(half=16)
                yield case
    # Balanced skew sweep with independent, reproducible sampling jitter.
    rng = random.Random(271828)
    for skew in (0, 8, 12, 16, 20, 24):
        for rep in range(20):
            case = Trial(f"late-{skew}-{rep}", Scenario(skew=skew), gap=rng.randint(10, 150))
            case.hold(1, 8)
            case.frame()
            case.frame(inject=True, low=rng.randint(20, 30))
            case.frame()
            yield case
    for post in (0, 3, 15):
        case = Trial(f"wrap-{post}", Scenario(60, 0, True, post))
        case.hold(1, 8)
        for frame in range(1, 71):
            case.frame(inject=frame == 60)
        yield case
    idle = Trial("stalled", Scenario(post=0), idle=True)
    idle.hold(1, 8)
    idle.hold(0, 4110)
    yield idle


def check(case, lines):
    slots = [[], []]
    flags, cursors, bits, pulses = [], [], [], []
    busy = None
    for line in lines:
        kind, *values = line.split()
        if kind not in ("BANK", "LOG", "BIT", "PULSE", "BUSY"):
            continue
        vals = tuple(map(int, values))
        if kind == "BANK":
            bank, f, c = vals
            flags.append(f)
            cursors.append(c)
        elif kind == "LOG":
            slots[bank].append(vals)
        elif kind == "BIT":
            bits.append(vals)
        elif kind == "PULSE":
            pulses.append(vals[0])
        else:
            busy = vals[0]
    a, b = [chronological(slots[i], flags[i], cursors[i]) for i in range(2)]
    # Reconstruct C0..C4 bytes independently to exercise the user decoder.
    decoded = []
    for i in range(2):
        data = bytes([flags[i],cursors[i]])
        for stamp,tag,payload in slots[i]:
            data += payload.to_bytes(2,"little")+bytes([tag])+stamp.to_bytes(2,"little")
        decoded.append(dict(intervals(decode(data))))
    if case.idle:
        assert busy == 2 and flags == [66, 0] and cursors == [226, 128]
        assert a == [(12,16,0),(4109,254,0)] and not pulses, a
        return
    assert busy == 3 and bits == list(zip(case.samples, case.expected)), (case.name, bits[-16:])
    assert pulses == (list(range(case.pulse, case.pulse+4)) if case.pulse else [])
    trigger = next(i for i, (_, tag) in enumerate(case.events) if tag in (0xfd, 0xa1))
    end = trigger+1+case.config.post
    history = case.events[:end][-16:]
    assert [(stamp, tag) for stamp, tag, _ in a] == [(t%65536, tag) for t, tag in history], (case.name,a,history)
    assert flags[0] == (len(history) | (128 if len(case.events)>16 or end<len(case.events) else 0))
    assert cursors[0] == 224 + end%16
    if case.cut >= 0:
        assert decoded[0]["cut to reselect"] == case.gap
        payload = a[1][2]
        high = case.name.split("-")[2] == "2"
        # A low stop completes the current bit and advances the loop.
        pc = 13 if high else (12 if case.cut < 22 else 22)
        remaining = 23-case.cut if high else max(1, 22-case.cut)
        assert payload == (pc << 8 | remaining), (case.name,describe(0xfd,payload))
        assert not b and flags[1] == 0 and cursors[1] == 128
    else:
        i = case.config.every
        assert decoded[1]["trigger to next select"] == case.selects[i]-case.pulse
        assert decoded[1]["next select width"] == case.releases[i]-case.selects[i]
        expected_b = [(case.pulse-1,177), (case.selects[i]+3,178), (case.releases[i]+3,179)]
        assert b == [(t%65536,tag,0) for t,tag in expected_b], b
        assert flags[1] == 3 and cursors[1] == 227
    return a, b, bits, pulses


def run(sources=()):
    cases = list(campaign())
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        with (work/"scenarios.txt").open("w") as stream:
            for case in cases:
                image = host_bytes(*case.config.images())
                print(len(image),image.hex(" "),len(case.runs),file=stream)
                for segment in case.runs:
                    print(*segment,file=stream)
        log = simulate("v2_resilience", work, list(map(Path, sources)))
    parts = log.split("RUN ")[1:]
    assert len(parts)==len(cases)
    for i, (case, part) in enumerate(zip(cases,parts)):
        index, *lines = part.splitlines()
        assert int(index)==i
        yield case, check(case,lines)


if __name__ == "__main__":
    count = 0
    for trial, result in run(sys.argv[1:]):
        count += 1
        if count in (1,180,300,301,302,303,304):
            print("PASS",count,trial.name)
    assert count == 304
