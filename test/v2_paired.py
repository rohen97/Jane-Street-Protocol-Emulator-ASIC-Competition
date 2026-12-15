"""Compare two loaded pin programs and an independent, off-clock SPI peer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pin_sim import ROOT
from v2_programs import encoder_controller, encoder_target, spi_controller, spi_target, uart_tx

ARCHIVE = ROOT / "docs/verification/v2/paired.txt"
ISOLATED, PAIRED, EXTERNAL_SPI = range(3)
READINGS = {
    0x5560: "valid", 0x5561: "parity error",
    0x5563: "valid", 0x5565: "valid",
    0x5566: "field out of range", 0x5541: "startup incomplete",
    0x5571: "CORDIC overflow", 0x5569: "linearity warning",
}


@dataclass
class Case:
    kind: str
    left: list[int]
    right: list[int]
    fixture: int = ISOLATED
    expected: tuple = ()

    def encode(self, index):
        assert 0 < len(self.left) <= 32 and 0 < len(self.right) <= 32
        words = self.left + self.right
        assert all(0 <= word < 1 << 24 for word in words)
        mode, phase = self.expected if self.fixture == EXTERNAL_SPI else (0, 0)
        return (f"{index} {self.fixture} {len(self.left)} {len(self.right)} {mode} {phase} "
                + " ".join(f"{x:06x}" for x in words) + "\n")


def cases():
    for word in READINGS:
        for misses in (0, 3):
            yield Case("ssi", encoder_controller(), encoder_target(word, misses),
                       PAIRED, (misses, word))
    for mode in range(4):
        for mosi in (0, 0xA5, 0x37, 0xFF):
            miso = (0x5C + mosi) & 255
            controller, target = spi_controller(mosi, mode), spi_target(miso, mode)
            yield Case("spi", controller, target, PAIRED, (mode, mosi, miso, 0))
            yield Case("spi", target, controller, PAIRED, (mode, mosi, miso, 1))
        yield Case("concurrent", spi_controller(0xB3, mode), uart_tx(0xA6),
                   ISOLATED, (mode, 0xB3, 0, 0))
        for phase in (1, 9, 17):
            yield Case("external", spi_target(0xB2, mode), [0], EXTERNAL_SPI, (mode, phase))

    # All four shared wires change owner twice. Leave two idle clocks per change.
    yield Case("handover", [0x1FA007, 0x10000B, 0x1FC007, 0],
               [0x100009, 0x1F5007, 0x100009, 0], PAIRED)
    # Configure open drain. Drive low, ask for high, then drive low again.
    yield Case("drain", [0xE00001, 0x110007, 0x111007, 0x110007, 0], [0])
    # Sample a falling edge on each group's pin 0. At sample 3 the final
    # allowed sample wins. A two-sample budget must time out instead.
    yield Case("deadline", [0x110000, 0x210002, 0x900055, 0], [0x110000, 0x210001, 0])
    yield Case("overflow", [0x700011, 0x900011, 0x800001, 0], [0])


def classify(word):
    """Strict host policy for the 16-bit encoder word."""
    if word.bit_count() % 2:
        return "parity error"
    if not word & 32:
        return "startup incomplete"
    if word & 16:
        return "CORDIC overflow"
    if word & 8:
        return "linearity warning"
    if word & 6 == 6:
        return "field out of range"
    return "valid"


def check(case, states, flags, events):
    def line(bit, start, end):
        return [(pins >> bit) & 1 for _, pins in states[start:end]]

    def bits(pin, clocks):
        return int("".join(str((states[t][1] >> pin) & 1) for t in clocks), 2)

    if case.kind == "overflow":
        assert flags == [0x90, 0]
        assert events == [[(1+2*i, 0x11, 0) for i in range(16)], []]
        return
    if case.kind == "deadline":
        assert flags == [1, 0x41], (flags, events)
        assert events == [[(4, 0x55, 0)], [(2, 0xFE, 0)]], events
        return
    assert flags == list(map(len, events)), (flags, events)
    if case.kind == "drain":
        assert [o for o, _ in states] == [0] + [1]*8 + [0]*8 + [1]*8 + [0]
        assert line(0, 1, 25) == [0]*8 + [1]*8 + [0]*8
        return
    if case.kind == "handover":
        assert states == ([(0x0F, 0xAA)]*8 + [(0, 0x33)]*2 + [(0xF0, 0x55)]*8
                          + [(0, 0x33)]*2 + [(0x0F, 0xCC)]*8 + [(0, 0x33)])
        return
    if case.kind == "external":
        mode, phase = case.expected
        # Controller timing is independent of the DUT. From the first sampled
        # CS to the target's change of direction takes three engine cycles.
        select_ns = 620 + phase
        release_ns = select_ns + 17*492
        drive_ns = select_ns + (mode & 1)*492
        first_drive = (drive_ns + 9)//20 + 3
        release = (release_ns + 9)//20 + 3
        assert all(o == (8 if first_drive <= t < release else 0)
                   for t, (o, _) in enumerate(states))
        assert events == [[(release+1, 3, 0x96)], []], events
        return

    cs = line(0, 0, len(states))
    assert cs[0] == cs[-1] == 1
    selects = [t for t, b in enumerate(cs) if not b and cs[t-1]]
    releases = [t for t, b in enumerate(cs) if b and not cs[t-1]]
    if case.kind == "ssi":
        misses, word = case.expected
        start = 30 + misses*39
        assert selects == [30 + i*39 for i in range(misses+1)]
        assert releases == [x + 9 for x in selects[:-1]] + [start + 1635]
        assert line(1, 0, start+35) == [1]*(start+35)
        assert line(1, start+35, releases[-1]) == ([0]*50 + [1]*50)*16
        # The target must be high impedance during the silent requests.
        assert all(o & 0xF0 == 0 for o, _ in states[:start+4])
        assert states[start+4][0] == 0x83 and states[start+4][1] & 8
        assert states[releases[-1]+4][0] == 0x03
        assert bits(3, [start + 115 + i*100 for i in range(16)]) == word
        assert events[0] == [(s+8, 0xFF, 0) for s in selects[:-1]] + [
            (start+8, 1, 0), (start+1636, 2, word)], events
        assert events[1] == [(start+1640, 3, 0)], events
        verdict = classify(events[0][-1][2])
        assert verdict == READINGS[word]
        if misses:
            print(f"  reply 4   0x{word:04x}   angle={word>>6:3d}   {verdict}")
        return

    mode, mosi, miso, swap = case.expected
    assert selects == [30] and releases == [455]
    polarity = mode >> 1
    assert line(1, 0, 455) == [polarity]*55 + ([1-polarity]*25 + [polarity]*25)*8
    samples = [55 + 25*(mode & 1) + 50*i for i in range(8)]
    for offset in (-1, 0, 1):
        assert bits(2, [t+offset for t in samples]) == mosi
        assert bits(3, [t+offset for t in samples]) == miso
    assert events[swap] == [(456, 2, miso)], events
    if case.kind == "spi":
        assert events[1-swap] == [(460, 3, mosi)], events
    else:
        assert not events[1]
        expected = [0] + [(0xA6 >> i) & 1 for i in range(8)] + [1]
        assert line(4, 0, 4370) == [1]*30 + [bit for bit in expected for _ in range(434)]
        assert all(o & 16 for o, _ in states[:4370])
        assert any(o & 0x17 == 0x17 for o, _ in states)


def simulate(executable, batch):
    with TemporaryDirectory() as folder:
        (Path(folder) / "vectors.txt").write_text("".join(batch), encoding="ascii")
        result = subprocess.run(["vvp", executable], cwd=folder,
                                capture_output=True, text=True, timeout=7200)
        if result.returncode or "SAFE" not in result.stdout:
            raise RuntimeError(result.stdout[-800:] + result.stderr[-800:])
        return result.stdout


def measure(scenarios, sources, jobs):
    """Batch independent trials to keep functional gate simulation practical."""
    # Keep similar durations together before splitting round-robin. Otherwise
    # all four long UART trials land on the same worker with four jobs.
    ordered = sorted(enumerate(scenarios), key=lambda item: item[1].kind)
    vectors = [c.encode(i) for i, c in ordered]
    batches = [vectors[i::jobs] for i in range(jobs)]
    with TemporaryDirectory() as folder:
        executable = Path(folder) / "sim"
        subprocess.run(["iverilog", "-g2012", "-DFUNCTIONAL", "-DSIM", "-s", "v2_paired",
                        "-o", executable, *sources, ROOT / "test/v2_paired.v"], check=True)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            logs = list(pool.map(lambda batch: simulate(executable, batch), batches))
    records = {}
    for log in logs:
        for part in log.split("CASE ")[1:]:
            rows = part.splitlines()
            i = int(rows[0])
            assert i not in records
            records[i] = [r for r in rows[1:] if r.startswith(("P ", "E ", "S "))]
    assert sorted(records) == list(range(len(scenarios)))
    return records


def parse(rows):
    """Reconstruct levels from pin transitions and read both banks of events."""
    states, flags, events = [], [], [[], []]
    for row in rows:
        fields = row.split()
        if fields[0] == "P":
            t = int(fields[1])
            if t:
                assert t >= len(states)
                states.extend([states[-1]] * (t-len(states)))
            states.append(tuple(int(x, 16) for x in fields[2:]))
        elif fields[0] == "S":
            assert int(fields[1]) == len(flags)
            flags.append(int(fields[2], 16))
        elif fields[0] == "E":
            events[int(fields[1])].append((int(fields[2]), int(fields[3], 16), int(fields[4], 16)))
    return states, flags, events


def run(sources, jobs, trace):
    scenarios = list(cases())
    records = measure(scenarios, sources or [ROOT / "src/project.v"], jobs)
    lines = []
    for i, case in enumerate(scenarios):
        lines.extend([f"CASE {i} {case.kind}", *records[i]])
        try:
            check(case, *parse(records[i]))
        except AssertionError as exc:
            raise AssertionError(f"case {i} {case.kind} {case.expected}") from exc
    raw = "\n".join(lines) + "\n"
    if trace:
        trace.write_text(raw, encoding="ascii", newline="\n")
    else:
        assert ARCHIVE.read_text(encoding="ascii") == raw, "pin or event trace changed"
    print("PASS 16 SSI transfers, 32 paired SPI exchanges and 12 independent SPI peer runs")
    print("PASS four simultaneous SPI + UART transmit cases, pin handover, open-drain release,")
    print("     wait boundary, log overflow, abort, deselect and reset")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path, help="optional cell models and netlist")
    parser.add_argument("--trace", type=Path, help="save checked observations instead of comparing archive")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    run(args.sources, args.jobs, args.trace)
