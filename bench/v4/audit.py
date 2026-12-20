"""Independent RP2040 emulator cross-check of output enables and data."""

import csv
from collections import defaultdict, deque
from pathlib import Path
import sys
from inputs import POLL, WATCH, HERE
from pioemu import State, emulate


def stream(p, bus, word):
    fifo = deque([int(f"{word:016b}"[::-1], 2)] * 2)

    def gpio(c: int):
        return bus[c - 2] if c >= 2 else 1

    for before, after in emulate(
        list(p.assembled),
        initial_state=State(transmit_fifo=fifo),
        input_source=gpio,
        set_base=3,
        set_count=1,
        out_base=3,
        out_count=1,
        jmp_pin=0,
        shift_osr_right=True,
        wrap_target=0,
        wrap_top=len(p.assembled) - 1,
        stop_when=lambda _, s: s.clock >= len(bus),
    ):
        assert after.clock == before.clock + 1
        yield p.assembled[before.program_counter], after


def pins(bus, word):
    # pioemu merges the input level into pin_values when output is off.
    # Keep the output latch across high-Z intervals, exactly as the PIO does.
    latch = paired = 0
    for (op, state), (watch, _) in zip(
        stream(POLL, bus, word), stream(WATCH, bus, word), strict=True
    ):
        if op == 0x6001:
            latch = (state.pin_values >> 3) & 1
        if op in (0xE080, 0xE081):
            paired = op & 1
        if watch == 0xE080:
            paired = 0
        yield [latch if state.pin_directions & 8 else 2, latch if paired else 2]


def read(folder):
    with (folder / "cases.csv").open() as f:
        rows = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(f)]
    changes = defaultdict(list)
    with (folder / "pins.csv").open() as f:
        for row in csv.DictReader(f):
            changes[int(row["id"])].append([int(x) for x in list(row.values())[1:]])
    return rows, changes


def check(folder):
    sys.path[:0] = [str(HERE.parent / "v3"), str(HERE.parents[1] / "test")]
    from compare import quiet_command
    from v2_resilience import campaign

    c = next(campaign())
    oe = bytearray(c.t)
    assert quiet_command(c, oe)
    for offset in [0, 128, 255]:
        oe[c.selects[1] + offset] = 1
        assert not quiet_command(c, oe)
        oe[c.selects[1] + offset] = 0
    oe[c.selects[1] + 256] = 1
    assert quiet_command(c, oe)
    print("PASS late output mutation, including the final command tick")
    rows, traces = read(folder)
    assert len(rows) == 48180 and len(traces) == 340
    with (HERE.parent / "v3/three_way.csv").open() as f:
        reference = list(csv.DictReader(f))
    assert len(reference) == 180
    for row, ref in zip(rows, reference):
        assert (
            ref["case"] == f"cut-{row['gap'] // 16}-{row['stop'] * 2}-{row['bit'] + 7}"
        )
        for who in ("v2", "v3", "pio"):
            for key in ("word", "quiet"):
                k = who + "_" + key
                assert row[k] == int(ref[k]), (row["id"], k, row[k], ref[k])
    print("PASS 180 legacy controls against the two Icarus runs and PIO", flush=True)
    for i, steps in traces.items():
        if i < 180 and i % 11:
            continue
        row = rows[i]
        sampled = []
        j = 0
        for t in range(8, row["end"], 16):
            while j + 1 < len(steps) and steps[j + 1][0] <= t:
                j += 1
            sampled.append(steps[j])
        bus = [step[1] for step in sampled]
        actual = list(pins(bus, row["word"]))
        expected = [step[4:6] for step in sampled]
        assert actual == expected, (
            i,
            next((j for j, (a, b) in enumerate(zip(actual, expected)) if a != b), None),
        )
    print(
        "PASS polling and helper pin traces against pioemu for 17 controls + 160 sweep cases"
    )
    for target in ["v2", "v3", "pio", "dual", "gate"]:
        print(
            target,
            {
                key: sum(r[target + "_" + key] for r in rows[180:])
                for key in ["prefix", "quiet", "word"]
            },
        )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
