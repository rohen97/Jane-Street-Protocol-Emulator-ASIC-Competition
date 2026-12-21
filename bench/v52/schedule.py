"""Generate the immutable wire schedule and load images. Run from repo root."""

from pathlib import Path
import sys, random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v4"))
from inputs import POLL, WATCH
from assemble_v2 import assemble, host_bytes


def emit(seq):
    print(len(seq), *seq)


def assemble_file(name):
    return assemble((HERE / name).read_text())


def streams():
    rng = random.Random(52027)
    for i in range(1, 10001):
        kind = "normal"
        cmd = 37
        count = 24
        half = rng.choice([200, 240, 280, 320, 360, 400, 500])
        gap = rng.choice([20, 40, 80, 160, 520, 1000, 10000])
        if i == 1:
            gap = 1000
        elif i == 100:
            kind = "cut"
        elif i % 100 == 1:
            kind = "fault"
        elif i % 100 == 2:
            kind = "normal"
        elif i == 103:
            kind = "abort"
        elif i == 104:
            gap = 100000
        elif i > 104:
            kind = rng.choices(
                ["normal", "fault", "error", "cut", "partial", "abort", "drop", "idle"],
                [48, 8, 5, 15, 8, 6, 5, 5],
            )[0]
        if kind == "fault":
            cmd = 165
        if kind == "error":
            cmd = rng.choice([0, 1, 164, 255])
        if kind == "idle":
            gap = rng.choice([100000, 1000000])
        if kind == "cut":
            count = 8 + rng.randint(1, 15)
        if kind == "partial":
            count = rng.randint(1, 7)
        if kind == "abort":
            count = 0
            half = rng.choice([20, 40, 60, 80, 100])
        yield kind, cmd, count, half, gap, 0


def boundaries():
    for half in range(80, 521, 20):
        for gap in [5, 12, 20, 40, 80, 160, 320, 520, 1000]:
            for phase in range(1, 20, 2):
                for cut in (1, 8, 15):
                    yield "cut", 37, cut + 8, half, gap, phase


if __name__ == "__main__":
    emit(POLL.assembled)
    emit(WATCH.assembled)
    emit(
        host_bytes(
            assemble_file("sensor.asm"), assemble_file("../../examples/v2/trigger.asm")
        )
    )
    emit(host_bytes(assemble_file("ps2.asm"), []))
    emit(host_bytes(assemble_file("ps2.asm"), assemble_file("keyboard.asm")))
    mixed = list(streams())
    fixed = [("read" if n == 24 else k, 37, n, h, g, p) for k, c, n, h, g, p in mixed]
    for rows in [mixed, fixed, list(boundaries())]:
        print(len(rows))
        for row in rows:
            print(*row)
