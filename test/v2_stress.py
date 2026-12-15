"""Seeded reply, retry and trigger races. Expectations use edge times, no RTL model."""
import argparse
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from pin_sim import simulate
from assemble_v2 import assemble, host_bytes


def loads(a, b):
    # Enter from idle byte mode on the first trial. Later 4E commands are no-ops.
    for ui in host_bytes(a, b)[:-1]:
        yield ui, 0, 0, 0, 0xa3 if ui == 0x4a else 0xa0


def records(bank, events, failed):
    # Read every record and the first unused slot to catch stale data on reuse.
    flags = (int(failed) << 6) | len(events)
    for i, (stamp, tag, rx) in enumerate(events + [(0, 0, 0)]):
        yield 0x80 + 32*bank + i, 0, 0, 0, 0xa0
        yield 0xc5, 0, 0, 0, flags
        for j, byte in enumerate((rx & 255, rx >> 8, tag, stamp & 255, stamp >> 8 & 255)):
            yield 0xc0 + j, 0, 0, 0, byte


def scenario(rng, summary):
    attempts, idle, samples = rng.randint(1, 8), rng.randint(2, 10), rng.randint(3, 12)
    od, value, width = rng.randrange(4), rng.randrange(2), rng.randint(1, 8)
    # Choose when the sensor first responds, including one observation too late.
    attempt = rng.randint(1, attempts)
    delay = rng.choice([0, rng.randrange(samples - 1), samples - 2, samples - 1, None])
    step = 2 + idle + 1 + samples    # LIMIT, DRAIN, guard, select, wait
    select = (attempt - 1)*step + 2 + idle
    arrival = select + delay if delay is not None else None
    success = arrival is not None and arrival + 2 <= attempt*step - 1
    hit = arrival + 2 if success else None
    # CAPTURE, MARK, SIGNAL, then B consumes the token on the next clock.
    expected = hit + 4 if success else attempts*step + 2
    deadline = expected + rng.choice([-1, 0, 1, 4])
    caught = success and expected <= deadline
    summary[0] += int(success)
    summary[1] += int(success and hit == attempt*step - 1)
    summary[2] += int(caught)
    summary[3] += int(caught and expected == deadline)
    a = assemble(f"""
        LIMIT {attempts}
        DRAIN {od}
        DRIVE 3 3 {idle}
        DRIVE 3 2 1
        RETRY 8 8 {samples}
        CAPTURE 2
        MARK 0x11
        SIGNAL
        DRIVE 3 3 2
        STOP
    """)
    b = assemble(f"AWAIT {deadline + 1}\nMARK 0x22\nDRIVE 1 1 {width}\nSTOP")
    yield from loads(a, b)

    end_a = hit + 6 if success else attempts*step - 1
    end_b = expected + 2 + width if caught else deadline
    for t in range(max(end_a, end_b) + 2):
        # The peer holds its reply only within its request. Independent data
        # on A2 changes between trials. A0 and A1 are never sampled here.
        ready = arrival is not None and arrival <= t < attempt*step
        pins = (int(ready) << 3) | (value << 2)
        oe = data = 0
        if t < end_a:
            if success and t >= hit + 4:
                requested = 3
            else:
                pos = t % step
                # A retry keeps the old pins until DRAIN explicitly releases.
                requested = (2 if t else 0) if pos == 0 else (
                    0 if pos == 1 else 3 if pos < idle + 2 else 2)
                if success and t >= hit:
                    requested = 2
            if requested:
                oe = 3 & ~(requested & od)
                data = requested & oe
        if caught and expected + 2 <= t < end_b:
            oe |= 16
            data |= 16
        yield 0, pins, oe, data, 0xa0 + int(t < end_a) + 2*int(t < end_b)

    misses = attempt - 1 if success else attempts
    events = [(i*step-1, 0xff if i < attempts else 0xfe, 0) for i in range(1, misses+1)]
    if success:
        events.append((hit+2, 0x11, value))
    yield from records(0, events, not success)
    yield from records(1, [(expected+1, 0x22, 0)] if caught else [(deadline, 0xfe, 0)], not caught)


def rollover():
    a = assemble("DRIVE 0 0 4096\n"*15 + "DRIVE 0 0 4095\nMARK 1\nMARK 2\nSTOP")
    b = assemble("AWAIT 65537")
    yield from loads(a, b)
    for t in range(65538):
        yield 0, 0, 0, 0, 0xa3 if t < 65536 else 0xa1 if t == 65536 else 0xa0
    yield from records(0, [(65535, 1, 0), (0, 2, 0)], False)
    yield from records(1, [(0, 0xfe, 0)], True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*")
    parser.add_argument("--seed", type=int, default=20270118)
    parser.add_argument("--cases", type=int, default=128)
    args = parser.parse_args()
    if args.cases < 1:
        parser.error("choose at least one trial")
    rng = Random(args.seed)
    summary = [0]*4
    vectors = []
    for _ in range(args.cases):
        vectors.extend(scenario(rng, summary))
    vectors.extend(rollover())
    with TemporaryDirectory() as folder:
        work = Path(folder)
        with (work/"stress.txt").open("w", encoding="ascii") as f:
            print(len(vectors), file=f)
            for row in vectors:
                print(*(f"{item:02x}" for item in row), file=f)
        log = simulate("v2_stress", work, args.sources)
        assert f"PASS {len(vectors)} pin vectors" in log
    print(f"PASS seed {args.seed}, {args.cases} trials, {len(vectors)} checked clocks including rollover")
    print(f"{summary[0]} replies ({summary[1]} final sample), "
          f"{summary[2]} peer triggers ({summary[3]} final sample)")


if __name__ == "__main__":
    main()
