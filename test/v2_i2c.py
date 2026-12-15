"""Check I2C programs against each other and independent pin-level peers."""
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from pin_sim import simulate
from v2_i2c import controller_read, controller_write, register_read, target

ADDRESS = 0x52
POINTER = 0x37
PAIRED, PEER_TARGET, PEER_CONTROLLER = range(3)


def last_stretch(speed):
    # A 4,096-cycle wait starts after the controller's nominal low
    # phase. Leave two clocks for the external release to synchronize.
    return (250 if speed == 100 else 70) + 4096 - 2


@dataclass(frozen=True)
class Trial:
    speed: int
    fixture: int
    op: str
    payload: int
    nack: int = 0
    stretch: int = 0
    stretch_after: int = 8
    late_setup: int = 0

    @property
    def address_byte(self):
        address = ADDRESS + int(self.fixture == PEER_CONTROLLER and self.nack == 1)
        return address << 1 | int(self.op == "read")

    @property
    def expired(self):
        return self.stretch > last_stretch(self.speed)

    def programs(self):
        if self.op == "register":
            return register_read(ADDRESS, POINTER, self.speed)
        responder = target(ADDRESS, self.payload, self.stretch if self.fixture == PAIRED else 0)
        if self.fixture == PEER_CONTROLLER:
            return responder, []
        request = (controller_read(ADDRESS, self.speed) if self.op == "read"
                   else controller_write(ADDRESS, self.payload, self.speed))
        return request, (responder if self.fixture == PAIRED else [])


def cases(subset):
    for speed in (100, 400):
        yield Trial(speed, PAIRED, "write", 0x5A)
        yield Trial(speed, PAIRED, "read", 0xC3, stretch=320)
        if subset and speed == 100:
            continue
        yield Trial(speed, PEER_CONTROLLER, "read", 0x39)
        yield Trial(speed, PEER_CONTROLLER, "write", 0xA7)
        yield Trial(speed, PEER_CONTROLLER, "write", 0xFF, nack=1)
        yield Trial(speed, PEER_TARGET, "read", 0xBC, stretch=350)
        # With 0x93 the next bit changes from a zero to a one. Release
        # SDA at the minimum legal setup interval before releasing SCL.
        yield Trial(speed, PEER_TARGET, "read", 0x93, stretch=350,
                    stretch_after=15, late_setup=13 if speed == 100 else 5)
        yield Trial(speed, PEER_TARGET, "write", 0x93, stretch=350, stretch_after=15)
        yield Trial(speed, PEER_TARGET, "write", 0x00)
        yield Trial(speed, PEER_TARGET, "read", 0x00, nack=1)
        yield Trial(speed, PEER_TARGET, "write", 0xFF, nack=1)
        yield Trial(speed, PEER_TARGET, "write", 0xFF, nack=2)
        yield Trial(speed, PEER_TARGET, "read", 0xAA, stretch=5000)
        yield Trial(speed, PEER_TARGET, "register", 0x8D)
        yield Trial(speed, PEER_TARGET, "register", 0x8D, nack=2)
        if not subset:
            last = last_stretch(speed)
            yield Trial(speed, PEER_TARGET, "read", 0xAB, stretch=last)
            yield Trial(speed, PEER_TARGET, "read", 0xAB, stretch=last + 1)


def stretch_sweep():
    # 0xAA alternates bits and releases its last zero for a NACK. Exercise
    # the low period before each data bit, the ACK/NACK and the STOP.
    for speed in (100, 400):
        setup = 13 if speed == 100 else 5
        for op in ("read", "write"):
            for edge in range(9, 19):
                yield Trial(speed, PEER_TARGET, op, 0xAA, stretch=350, stretch_after=edge,
                            late_setup=setup if op == "read" and edge < 18 else 0)


def write_cases(path, trials):
    with path.open("w", encoding="ascii") as f:
        for i, trial in enumerate(trials):
            left, right = trial.programs()
            assert 1 <= len(left) <= 32 and len(right) <= 32
            print(i, trial.fixture, trial.speed, f"{trial.address_byte:02x}",
                  f"{trial.payload:02x}", trial.nack, trial.stretch, trial.stretch_after,
                  trial.late_setup, len(left), len(right),
                  *(f"{w:06x}" for w in left + right), file=f)


def expected_messages(trial):
    # Each group of nine sampled bits contains a byte and its ACK/NACK.
    if trial.nack == 1:
        return [[(trial.address_byte, 1)]]
    address = trial.address_byte, 0
    if trial.op == "register":
        pointer = [address, (POINTER, int(trial.nack == 2))]
        if trial.nack:
            return [pointer]
        return [pointer, [(trial.address_byte | 1, 0), (trial.payload, 1)]]
    return [[address, (trial.payload, int(trial.op == "read" or trial.nack == 2))]]


def decode_bus(trial, pins):
    """Decode only transitions on SDA and SCL, including the STOP setup edge."""
    # Minimum low, high, setup and START hold in 20 ns cycles (UM10204 Table 11).
    low, high, setup, hold = (235, 200, 13, 200) if trial.speed == 100 else (65, 30, 5, 30)
    last = 3
    falling = rising = change = start = None
    pulses, messages, samples = [], [], []
    min_low, min_high = 99999, 99999
    stops = 0
    for t, level, oe_a, oe_b, peer in pins:
        assert level == 3 ^ (oe_a | oe_b | peer)
        assert last ^ level != 3, ("simultaneous SDA and SCL changes", t)
        if (last ^ level) & 1:
            change = t
            if level & 2:
                if samples:
                    assert t - rising >= (low if level == 2 else hold)
                    # Clock rose once more to prepare STOP or repeated START.
                    assert len(samples) % 9 == 1
                    bits = "".join(str(bit) for bit in samples[:-1])
                    messages.append([(int(bits[i:i+8], 2), int(bits[i+8]))
                                     for i in range(0, len(bits), 9)])
                    samples = []
                if level == 2:
                    assert t >= low
                    start = t
                else:
                    assert start is not None
                    stops += 1
                    start = None
        if (last ^ level) & 2:
            if level & 2:
                assert t - falling >= low
                assert t - change >= setup
                if trial.late_setup and len(samples) == trial.stretch_after:
                    assert t - change == trial.late_setup
                pulses.append(t - falling)
                min_low = min(min_low, t - falling)
                if rising is not None:
                    assert t - rising >= 50_000 // trial.speed, (rising, falling, t)
                rising = t
                samples.append(level & 1)
            else:
                assert start is not None
                if samples:
                    assert t - rising >= high
                    # The external controller runs at the exact nominal
                    # rate. Our own unstretched data clocks have a guard.
                    stretched = trial.stretch and len(samples) == trial.stretch_after + 1
                    if trial.fixture != PEER_CONTROLLER and len(samples) % 9 and not stretched:
                        expected = 501 if trial.speed == 100 else 126
                        assert t - falling == expected
                    min_high = min(min_high, t - rising)
                else:
                    assert t - start >= hold
                falling = t
        last = level
    if trial.expired:
        # The late line has risen, but the input synchronizer has not
        # delivered it by the deadline. The stuck line remains low.
        if trial.stretch == last_stretch(trial.speed) + 1:
            assert last & 2 and len(samples) == 9 and pulses[8] == trial.stretch
        else:
            assert last & 2 == 0 and len(samples) == 8
        assert not stops
        assert pins[-1][2:4] == [0, 0]
    else:
        assert stops == 1 and last == 3 and start is None
        assert messages == expected_messages(trial), messages
        if trial.stretch:
            assert pulses[trial.stretch_after] >= trial.stretch
    return min_low, min_high, max(pulses)


def check_events(trial, flags, logs):
    results = [[(tag, data) for tick, tag, data in lane] for lane in logs]
    for flag, lane in zip(flags, results):
        assert flag == len(lane) + (64 if lane and lane[-1][0] == 0xFE else 0)
    assert len(flags) == 2
    if trial.fixture in (PEER_CONTROLLER, PAIRED):
        addr = trial.address_byte
        value = addr if trial.op == "read" else addr << 8 | trial.payload
        responder = 1 if trial.fixture == PAIRED else 0
        assert results[responder] == ([] if trial.nack else [(0x23, value)])
        if trial.fixture == PEER_CONTROLLER:
            assert not results[1]
            return
    if trial.expired:
        assert results == [[(0xFE, 0)], []]
        return
    if trial.op == "read":
        expected = [(0x21, 1)] if trial.nack else [(0x21, 0), (0x22, trial.payload << 1 | 1)]
        assert results[0] == expected
    elif trial.nack == 1:
        assert results[0] == [(0x21, 3)]
    else:
        assert results[0] == [(0x21, 2), (0x21, 5 if trial.nack else 4)]
    if trial.op == "register":
        if trial.nack:
            # Tick zero enables open drain. The next 20,000 ticks wait.
            assert logs[1] == [(20000, 0xFE, 0)]
        else:
            assert results[1] == [(0x21, 0), (0x22, trial.payload << 1 | 1)]
            assert logs[0][-1][0] < logs[1][0][0]
    elif trial.fixture != PAIRED:
        assert not results[1]


def check_results(log, trials):
    rows = []
    for line in log.splitlines():
        if line.startswith("CASE "):
            assert int(line.split()[1]) == len(rows)
            pins, flags, logs = [], [], [[], []]
            rows.append((pins, flags, logs))
        elif line.startswith("PIN "):
            pins.append(list(map(int, line.split()[1:])))
        elif line.startswith("FLAGS "):
            flags.append(int(line.split()[2]))
        elif line.startswith("LOG "):
            lane, tick, tag, payload = map(int, line.split()[1:])
            logs[lane].append((tick, tag, payload))
    assert len(trials) == len(rows)
    observed = []
    for trial, (pins, flags, logs) in zip(trials, rows):
        try:
            timing = decode_bus(trial, pins)
            check_events(trial, flags, logs)
        except AssertionError as exc:
            raise AssertionError((trial, flags, logs, pins[-8:])) from exc
        observed.append([trial.speed, ("paired", "external_target", "external_controller")[trial.fixture],
                         trial.op, f"{trial.payload:02x}", trial.nack, trial.stretch,
                         trial.stretch_after if trial.stretch else 0, trial.late_setup, *timing,
                         flags[0], flags[1]])
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--stretch-sweep", action="store_true", help="40 data-phase stretch cases")
    suite.add_argument("--subset", action="store_true", help="shorter gate run")
    parser.add_argument("--csv", type=Path, help="write timing and final lane statuses")
    args = parser.parse_args()
    trials = list(stretch_sweep() if args.stretch_sweep else cases(args.subset))
    with TemporaryDirectory() as directory:
        work = Path(directory)
        write_cases(work / "i2c.txt", trials)
        results = check_results(simulate("v2_i2c", work, args.sources), trials)
    if args.csv:
        with args.csv.open("w", encoding="ascii", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["kHz", "fixture", "operation", "byte", "nack_at", "stretch_request",
                             "stretch_after_edge", "late_data_setup_ticks",
                             "min_low_ticks", "min_high_ticks", "max_low_ticks", "flags_A", "flags_B"])
            writer.writerows(results)
    if args.stretch_sweep:
        print(f"PASS {len(results)} clock stretches after edges 9 through 18 in both directions")
    else:
        print(f"PASS {len(results)} I2C cases at nominal 100 and 400 kHz, address filtering, ACK/NACK, "
              "stretch, timeout and two-lane repeated START")
